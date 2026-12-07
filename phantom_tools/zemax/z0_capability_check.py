# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Z0: what this OpticStudio licence and version can do for the scattering scripts (issue #31).

Run by a person on the Windows PC that has OpticStudio (see ``RUN_ZEMAX_SCATTERING.md`` at the
repository root)::

    uv run --script phantom_tools\\zemax\\z0_capability_check.py --check      # connect, print licence, stop
    uv run --script phantom_tools\\zemax\\z0_capability_check.py --list       # the probes (no Zemax)
    uv run --script phantom_tools\\zemax\\z0_capability_check.py              # all probes

It probes, each in its own try/except so that one failure never stops the rest, and writes
everything it finds to ``zemax_runs/z0_capability_check/Zemax_reference_output/<date-time>/``
(``probe.json``, ``run.json``, ``run.log``), so that ``z1_sample_monte_carlo.py`` can be adjusted
without guessing:

``application``   licence edition (OpticStudio gives it as ``LicenseStatus``), versions, CPUs.
``enums``         the members of the enumerations the scripts use (names differ between versions).
``batch_trace``   the sequential batch ray trace ``CreateDirectUnpol`` (Z2 needs it).
``nsc_objects``   the NSC object types, and the parameter headers of the three the scene uses.
``volume_physics``  the bulk-scatter models of a volume, the DLLs, ``Henyey-Greenstein-bulk.dll`` and
                  its parameter names, and whether ``g`` and the mean path read back.
``sources``       the sampling methods (Sobol?) and bulk-scatter modes of the source objects.
``materials``     ways to give an NSC volume a model glass of index 1.335, and how to read the index.
``system_settings``  the NSC limits (maximum segments per ray, minimum ray power) and whether they can
                  be set.
``nsc_trace``     the NSC ray-trace tool's properties, the three ZRD formats and sizes, and the save
                  filter.
``zrd_reader``    ``Tools.OpenRayDatabaseReader``: both ways of reading (properties, tuple), whether they
                  agree, a dump of a few rays, and where a detector hit's position, direction and power
                  stand (the meaning of a segment).
``scene_trial``   Z1's own scene at 2000 rays in both modes: whether it builds, how many rays arrive,
                  the detector's own flux against the ZRD, and the energy at each interface.

This script asks Zemax questions; it imports neither RayCrafter nor evaluation.
"""

from __future__ import annotations

import argparse
import datetime
import math
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from phantom_tools.zemax import scatter_layout as layout  # noqa: E402
from phantom_tools.zemax import scatter_scene as scene  # noqa: E402
from phantom_tools.zemax.scatter_trace import (  # noqa: E402
    TOOL_PROPERTIES,
    ZRD_FORMATS,
    ZrdSource,
    detector_flux,
    find_top_face,
    trace_scene,
)
from phantom_tools.zemax.snell_index import calibrate_model_glass, measure  # noqa: E402
from phantom_tools.zemax.zemax_session import (  # noqa: E402
    LOG,
    Run,
    add_file_log,
    anonymise_path,
    connect,
    member_names,
    plain,
    software_versions,
    start_logging,
)
from phantom_tools.zemax.zrd_reading import (  # noqa: E402
    ReadSetup,
    mapping_verdict,
    read_all_segments,
    read_zrd,
    summarise_interfaces,
)

TRIAL_RAYS = 2000
MAX_SEGMENTS = 100_000
FOUND: dict[str, Any] = {}  # what earlier probes found that later ones use (the top face)
SETUP = ReadSetup(scene.DETECTOR, scene.COVERSLIP, MAX_SEGMENTS)
TRIAL_SCATTERING_LENGTH_UM = 97.90
TRIAL_DEPTH_UM = 400
DUMP_RAYS = 3
DUMP_SEGMENTS = 14
# what the Z1 scene needs, as the names OpticStudio is expected to list
NEEDED_OBJECT_TYPES = ("RectangularVolume", "SourceVolumeRectangular", "DetectorRectangle")
SOURCE_TYPES = (
    "SourceVolumeRectangular",
    "SourcePoint",
    "SourceRectangle",
    "SourceEllipse",
    "SourceTwoAngle",
)


def api(run: Run, path: str) -> Any:
    """``zos.ZOSAPI.<path>``, e.g. ``api(run, "Tools.RayTrace.RaysType")``."""
    found = run.zos.ZOSAPI
    for part in path.split("."):
        found = getattr(found, part)
    return found


def fresh_nsc(run: Run) -> None:
    """A new, empty non-sequential system."""
    run.oss.new(saveifneeded=False)
    run.oss.make_nonsequential()


# --------------------------------------------------------------------------------------------
# The probes. Each takes the Run and returns a JSON-able dictionary; Run.probe records failures.
# --------------------------------------------------------------------------------------------


def probe_application(run: Run) -> dict[str, Any]:
    """Licence edition, versions and folders (home folder replaced by ``~``)."""
    app = run.zos.Application
    found: dict[str, Any] = {
        "licence_edition": str(app.LicenseStatus),
        "valid_licence_for_api": bool(app.IsValidLicenseForAPI),
        "versions": software_versions(run.zos),
        "mode": str(app.Mode),
        "number_of_cpus": int(app.NumberOfCPUs),
        "note": "the edition is LicenseStatus (Standard / Professional / Premium ...); "
        "the non-sequential probes below show what it allows",
    }
    for name in ("ProgramDir", "ZemaxDataDir", "SamplesDir", "ObjectsDir", "ScatterDir"):
        try:
            found[name] = anonymise_path(getattr(app, name))
        except Exception as error:  # noqa: BLE001
            found[name] = f"unreadable: {error}"
    return found


def probe_enums(run: Run) -> dict[str, Any]:
    """The members of the enumerations the scripts use."""
    wanted = {
        "LicenseStatusType": "LicenseStatusType",
        "NCE.ObjectType": "Editors.NCE.ObjectType",
        "NCE.VolumePhysicsModelType": "Editors.NCE.VolumePhysicsModelType",
        "NCE.SourceSamplingMethod": "Editors.NCE.SourceSamplingMethod",
        "NCE.SourceBulkScatterMode": "Editors.NCE.SourceBulkScatterMode",
        "NCE.RayTraceModes": "Editors.NCE.RayTraceModes",
        "Tools.RayTrace.ZRDFormatType": "Tools.RayTrace.ZRDFormatType",
        "Tools.RayTrace.RayStatus": "Tools.RayTrace.RayStatus",
        "Tools.RayTrace.NSCTraceOptions": "Tools.RayTrace.NSCTraceOptions",
        "Tools.RayTrace.RaysType": "Tools.RayTrace.RaysType",
        "SolveType": "Editors.SolveType",
    }
    found: dict[str, Any] = {}
    for label, path in wanted.items():
        try:
            found[label] = member_names(api(run, path))
        except Exception as error:  # noqa: BLE001
            found[label] = f"unreadable: {error}"
    return found


def probe_batch_trace(run: Run) -> dict[str, Any]:
    """``CreateDirectUnpol``: one ray in air through a 10 mm gap, so the answer is known."""
    run.oss.new(saveifneeded=False)
    run.oss.make_sequential()
    lde = run.oss.LDE
    lde.GetSurfaceAt(1).Thickness = 10.0
    surfaces = int(lde.NumberOfSurfaces)
    batch = run.oss.Tools.OpenBatchRayTrace()
    found: dict[str, Any] = {"surfaces": surfaces}
    try:
        rays = batch.CreateDirectUnpol(
            10, api(run, "Tools.RayTrace.RaysType").Real, 1, surfaces - 1
        )
        direction_x = 0.1
        direction_z = (1.0 - direction_x**2) ** 0.5
        found["add_ray"] = bool(rays.AddRay(1, 0.0, 0.0, 0.0, direction_x, 0.0, direction_z))
        batch.RunAndWaitForCompletion()
        found["has_result_data"] = bool(rays.HasResultData)
        rays.StartReadingResults()
        reply = rays.ReadNextResult()
        found["read_next_result"] = [plain(value) for value in reply]
        found["read_returns_tuple"] = isinstance(reply, tuple | list)
        # (ok, ray, error code, vignetting code, x, y, z, l, m, n, l2, m2, n2, intensity)
        found["expected_x_mm"] = 10.0 * direction_x / direction_z
        found["x_agrees"] = abs(float(reply[4]) - found["expected_x_mm"]) < 1e-9
    finally:
        batch.Close()
    return found


def row_report(zos: Any, row: Any) -> dict[str, Any]:
    """A row's type name, its parameter headers in order, and ``AvailableParameters``."""
    columns = scene.nce_enum(zos, "ObjectColumn")
    headers = []
    for number in range(1, 41):
        try:
            cell = row.GetObjectCell(getattr(columns, f"Par{number}"))
            if cell.Header:
                headers.append(
                    {"par": number, "header": str(cell.Header), "value": plain(cell.Value)}
                )
        except Exception:  # noqa: BLE001
            break
    try:
        available = [str(name) for name in row.AvailableParameters()]
    except Exception as error:  # noqa: BLE001
        available = [f"unreadable: {error}"]
    return {"type_name": str(row.TypeName), "headers": headers, "available_parameters": available}


def probe_nsc_objects(run: Run) -> dict[str, Any]:
    """The object lists, and the parameter headers of the three types the scene uses."""
    fresh_nsc(run)
    nce = run.oss.NCE
    found: dict[str, Any] = {"rows_in_new_system": int(nce.NumberOfObjects)}
    for label in ("AllAvailableObjectNames", "AvailableSourceNames", "AvailableDetectorNames"):
        names = [str(name) for name in getattr(nce, label)()]
        found[label] = (
            names if label != "AllAvailableObjectNames" else {"count": len(names), "names": names}
        )
    scene.clear_to_rows(run.oss, len(NEEDED_OBJECT_TYPES))
    for number, type_name in enumerate(NEEDED_OBJECT_TYPES, start=1):
        try:
            row = scene.make_row(run.zos, run.oss, number, type_name)
            found[type_name] = row_report(run.zos, row)
        except Exception as error:  # noqa: BLE001
            found[type_name] = {"failed": f"{type(error).__name__}: {error}"}
    return found


def probe_volume_physics(run: Run) -> dict[str, Any]:
    """Bulk-scatter models of a volume; the DLLs; the Henyey-Greenstein DLL's parameters."""
    fresh_nsc(run)
    scene.clear_to_rows(run.oss, 1)
    row = scene.make_row(run.zos, run.oss, 1, "RectangularVolume")
    data = row.VolumePhysicsData
    found: dict[str, Any] = {"available": bool(data.IsVolumePhysicsAvailable), "models": {}}
    kinds = scene.nce_enum(run.zos, "VolumePhysicsModelType")
    for name in member_names(kinds):
        try:
            data.Model = getattr(kinds, name)
            found["models"][name] = {"accepted": True, "read_back": str(data.Model)}
        except Exception as error:  # noqa: BLE001
            found["models"][name] = {"accepted": False, "error": str(error)}

    data.Model = kinds.AngleScattering
    angle = data.ModelSettings
    angle = getattr(angle, "_S_AngleScattering", angle)
    found["angle_scattering"] = {
        "mean_path_mm": float(angle.MeanPath),
        "angle_deg": float(angle.Angle),
    }

    data.Model = kinds.DLLDefinedScattering
    dll = getattr(data.ModelSettings, "_S_DLLDefinedScattering", data.ModelSettings)
    available = [str(name) for name in dll.GetAvailableDLLs()]
    found["dll_defined"] = {"available_dlls": available}
    hg = [name for name in available if all(w in name.lower() for w in scene.HG_DLL_WORDS)]
    found["henyey_greenstein_dlls"] = hg
    if not hg:
        found["verdict"] = "NO Henyey-Greenstein DLL in the list: Z1 cannot run as written"
        return found
    dll.DLL = hg[0]
    data = row.VolumePhysicsData
    dll = getattr(data.ModelSettings, "_S_DLLDefinedScattering", data.ModelSettings)
    description: dict[str, Any] = {
        "dll": str(dll.DLL),
        "number_of_parameters": int(dll.NumberOfParameters),
        "mean_path_required": bool(dll.MeanPathRequired),
        "angle_required": bool(dll.AngleRequired),
    }
    for base in (0, 1):  # which index the parameters start at
        names = []
        for k in range(description["number_of_parameters"]):
            try:
                names.append(str(dll.GetParameterName(base + k)))
            except Exception as error:  # noqa: BLE001
                names.append(f"error: {error}")
        description[f"parameter_names_from_{base}"] = names
    description["parameter_names_by_base"] = {
        base: description[f"parameter_names_from_{base}"] for base in (0, 1)
    }
    description["mean_path_is_set_by"] = "the DLL settings' MeanPath property (not a parameter)"
    found["dll_defined"]["chosen"] = description
    # the real set-up Z1 uses, with read-back
    found["z1_set_hg_scatter"] = scene.set_hg_scatter(
        run.zos, run, row, mean_path_mm=0.0979, anisotropy=layout.ANISOTROPY_G
    )
    return found


def probe_sources(run: Run) -> dict[str, Any]:
    """Sampling methods and bulk-scatter modes of the source objects."""
    fresh_nsc(run)
    found: dict[str, Any] = {}
    scene.clear_to_rows(run.oss, 1)
    for type_name in SOURCE_TYPES:
        report: dict[str, Any] = {}
        try:
            row = scene.make_row(run.zos, run.oss, 1, type_name)
            report["row"] = row_report(run.zos, row)
            sources = row.SourcesData
            report["sources_data_available"] = bool(sources.IsSourcesAvailable)
            report["default_sampling"] = str(sources.SamplingMethod)
            report["default_bulk_scatter"] = str(sources.BulkScatter)
            report["sampling"] = {}
            sampling = scene.nce_enum(run.zos, "SourceSamplingMethod")
            for name in member_names(sampling):
                try:
                    sources.SamplingMethod = getattr(sampling, name)
                    report["sampling"][name] = {
                        "accepted": True,
                        "read_back": str(sources.SamplingMethod),
                    }
                except Exception as error:  # noqa: BLE001
                    report["sampling"][name] = {"accepted": False, "error": str(error)}
            report["bulk_scatter"] = {}
            bulk = scene.nce_enum(run.zos, "SourceBulkScatterMode")
            for name in member_names(bulk):
                try:
                    sources.BulkScatter = getattr(bulk, name)
                    report["bulk_scatter"][name] = {
                        "accepted": True,
                        "read_back": str(sources.BulkScatter),
                    }
                except Exception as error:  # noqa: BLE001
                    report["bulk_scatter"][name] = {"accepted": False, "error": str(error)}
            sources.RandomPolarization = True
            report["random_polarization_read_back"] = bool(sources.RandomPolarization)
        except Exception as error:  # noqa: BLE001
            report["failed"] = f"{type(error).__name__}: {error}"
        found[type_name] = report
    return found


def probe_materials(run: Run) -> dict[str, Any]:
    """Model glass and glass-name routes to an NSC volume of index 1.335, and reading the index.

    ``NCE.GetIndex`` needs the system's number of wavelengths and an array of that length; the
    probe reports each way of calling it and what it raised.
    """
    fresh_nsc(run)
    # the index is read at the system's first wavelength, which must be 520 nm (as in Z1)
    found: dict[str, Any] = {
        "system": scene.set_system(run.zos, run, MAX_SEGMENTS, layout.WAVELENGTH_UM)
    }
    scene.clear_to_rows(run.oss, 1)
    row = scene.make_row(run.zos, run.oss, 1, "RectangularVolume")
    nce = run.oss.NCE
    found["wavelengths_in_system"] = scene.wavelength_count(run.oss)

    def get_index() -> Any:
        errors: list[str] = []
        value = scene.read_index(run.oss, 1, errors)
        return {"index": value, "errors": errors}

    found["get_index_before"] = _try(get_index)
    found["get_glass_before"] = _try(lambda: plain(nce.GetGlass(1)))
    found["model_glass_solve"] = _try(
        lambda: scene.set_model_glass(run.zos, run, row, layout.TISSUE_INDEX)
    )
    found["get_index_after_model"] = _try(get_index)
    found["get_glass_after_model"] = _try(lambda: plain(nce.GetGlass(1)))
    found["material_text_after_model"] = _try(lambda: str(row.Material))
    for text in ("N-BK7", "1.335", "MODEL"):

        def by_name(text: str = text) -> Any:
            row.Material = text
            return {"material": str(row.Material), "index": get_index()}

        found[f"material_text_{text}"] = _try(by_name)
    return found


def probe_index_by_snell(run: Run, work: Path) -> dict[str, Any]:
    """Indices by Snell's law (a tilted ray through a slab), against ``NCE.GetIndex``.

    Pass: N-BK7 is 1.52016 within 5e-5, and each model glass reaches its target within 5e-5.
    """
    found: dict[str, Any] = {}
    cover = measure(
        run.zos, run, work, lambda row: setattr(row, "Material", layout.COVERSLIP_GLASS), "N-BK7"
    )
    found["N-BK7"] = {
        "snell_index": cover["index"],
        "expected": layout.COVERSLIP_INDEX,
        "difference": cover["index"] - layout.COVERSLIP_INDEX,
        "get_index": cover["index_by_get_index"],
        "get_index_errors": cover["get_index_errors"],
        "zrd_reader_used": cover["zrd_reader_used"],
        "points": cover["points"],
    }
    found["model_glass"] = {
        f"target_{target}": _try(
            lambda target=target: calibrate_model_glass(run.zos, run, work, target)
        )
        for target in (layout.TISSUE_INDEX, layout.DEFAULT_WATER_INDEX)
    }
    return found


def _try(function: Callable[[], Any]) -> Any:
    """The result of ``function``, or the error as a string (a probe inside a probe)."""
    try:
        return function()
    except Exception as error:  # noqa: BLE001
        return {"failed": f"{type(error).__name__}: {error}"}


def probe_system_settings(run: Run) -> dict[str, Any]:
    """The NSC limits Z1 needs to change, with what OpticStudio does when they are set."""
    fresh_nsc(run)
    data = run.oss.SystemData.NonSequentialData
    found: dict[str, Any] = {"defaults": {}}
    for name in (
        "MaximumIntersectionsPerRay",
        "MaximumSegmentsPerRay",
        "MaximumNestedTouchingObjects",
        "MinimumRelativeRayIntensity",
        "MinimumAbsoluteRayIntensity",
        "GlueDistanceInLensUnits",
        "SimpleRaySplitting",
    ):
        found["defaults"][name] = _try(lambda name=name: plain(getattr(data, name)))
    found["caps"] = {}
    for name in ("MaximumIntersectionsPerRay", "MaximumSegmentsPerRay"):
        found["caps"][name] = {}
        for asked in (4000, 10_000, 100_000, 1_000_000, 10_000_000):
            found["caps"][name][str(asked)] = _try(
                lambda name=name, asked=asked: (
                    setattr(data, name, asked),
                    plain(getattr(data, name)),
                )[1]
            )
    found["caps"]["reading"] = (
        "what each limit reads back after being set to the value in the key; the highest value "
        "that reads back as asked is the cap. A bulk-scatter event counts as an intersection "
        "(Zemax community, 'the 4,000 intersections per ray will limit the number of scattered "
        "rays generated'); the segments limit counts every segment of a ray's split tree."
    )
    found["z1_set_system"] = _try(
        lambda: scene.set_system(run.zos, run, 100_000, layout.WAVELENGTH_UM)
    )
    found["lens_units"] = _try(lambda: str(run.oss.SystemData.Units.LensUnits))
    return found


def small_trace(
    run: Run,
    mode_name: str,
    work: Path,
    *,
    rays: int,
    scatter: bool = True,
    scattering_length_um: float = TRIAL_SCATTERING_LENGTH_UM,
    depth_um: int = TRIAL_DEPTH_UM,
    **trace_options: Any,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Z1's scene for the trial point, saved and traced; return ``(scene description, trace)``.

    The scene is saved in ``work`` and the ZRD is written beside it. The tissue's faces are made
    absorbing (except the top) once the tissue_faces probe has found the top face.
    """
    point = layout.GridPoint(mode_name, scattering_length_um, depth_um)
    description = scene.build_scene(
        run.zos,
        run,
        scattering_length_um=point.scattering_length_um,
        depth_um=point.depth_um,
        ray_count=rays,
        water_index=layout.DEFAULT_WATER_INDEX,
        max_segments=MAX_SEGMENTS,
        top_face=FOUND.get("top_face"),
        absorb_tissue_faces="top_face" in FOUND,
    )
    SETUP.max_segments = description["system"]["trace_cap"]
    scene.save_scene(run.oss, work / "trial.zmx")
    name = trace_options.pop("name", f"trial_{mode_name}")
    trace = trace_scene(
        run.zos,
        run,
        layout.MODES[mode_name],
        f"{name}.ZRD",
        scatter=scatter,
        **trace_options,
    )
    return description, trace


def probe_tissue_faces(run: Run, work: Path) -> dict[str, Any]:
    """The tissue cube's faces (what they are by default) and which one is the top.

    The top face is the one that must stay open when the sides and bottom are made absorbing. It is
    the face named Back Face; ``find_top_face`` checks that making the others absorbing stops the
    light leaving into air (it cannot test the top by absorbing it: it is coincident with the
    coverslip). The faces' states are recorded before the check, so that a failed check keeps them.
    """
    scene.build_scene(
        run.zos,
        run,
        scattering_length_um=TRIAL_SCATTERING_LENGTH_UM,
        depth_um=TRIAL_DEPTH_UM,
        ray_count=TRIAL_RAYS,
        water_index=layout.DEFAULT_WATER_INDEX,
        max_segments=MAX_SEGMENTS,
        absorb_tissue_faces=False,
    )
    coat = run.oss.NCE.GetObjectAt(scene.TISSUE).CoatScatterData
    faces = scene.face_indices(coat)
    found: dict[str, Any] = {
        "number_of_faces": int(coat.NumberOfFaces),
        "face_numbering_from": faces[0],
        "defaults": [{"face": face, **scene.face_state(coat.GetFaceData(face))} for face in faces],
    }
    try:
        result = find_top_face(
            run.zos,
            run,
            work,
            water_index=layout.DEFAULT_WATER_INDEX,
            sampling="Sobol",
            max_segments=MAX_SEGMENTS,
        )
    except Exception as error:  # noqa: BLE001
        # keep what was found: the probe's own failure would drop it
        found["search_error"] = f"{type(error).__name__}: {error}"
        run.failed.append("tissue_faces: the top face was not found (see search_error)")
        return found
    FOUND["top_face"] = result["top_face"]
    found["search"] = result
    return found


def probe_nsc_trace(run: Run, work: Path) -> dict[str, Any]:
    """The tool's properties, the ZRD formats' sizes, and the save filter."""
    found: dict[str, Any] = {}
    tool = run.oss.Tools.OpenNSCRayTrace()
    try:
        found["properties_present"] = {name: hasattr(tool, name) for name in TOOL_PROPERTIES}
        found["extra_properties_present"] = {
            name: hasattr(tool, name)
            for name in (
                "SavePaths",
                "RayMultiplier",
                "IsHPCEnabled",
                "DeadRayErrors",
                "SetPartialRTMode",
            )
        }
        found["defaults"] = {name: plain(getattr(tool, name, "absent")) for name in TOOL_PROPERTIES}
    finally:
        tool.Close()
    found["formats"] = {}
    for format_name in ZRD_FORMATS:

        def trace_format(format_name: str = format_name) -> dict[str, Any]:
            _, trace = small_trace(
                run,
                "fresnel",
                work,
                rays=TRIAL_RAYS,
                zrd_format=format_name,
                name=f"format_{format_name}",
            )
            source = ZrdSource(run.oss, trace["zrd_path"])
            try:
                summary = read_zrd(source.open, SETUP, reader="auto")
            finally:
                source.close()
            return {
                "bytes": trace["zrd_bytes"],
                "seconds": trace["seconds"],
                "found_at": anonymise_path(trace["zrd_found_at"]),
                "tool_settings": trace["tool_settings"],
                "read": summary.as_dict(),
                "has_parents_and_power": summary.detected_power_w > 0
                and bool(summary.fate_power_w),
            }

        found["formats"][format_name] = _try(trace_format)
    return found


def dump_segments(results: Any) -> list[dict[str, Any]]:
    """The first segments of the first rays with the properties reader (raw values)."""
    return read_all_segments(results, max_rays=DUMP_RAYS)[: DUMP_RAYS * DUMP_SEGMENTS]


def probe_zrd_reader(run: Run, work: Path) -> dict[str, Any]:
    """Both ways of reading a ZRD, whether they agree, the filter, and what a hit's values mean."""
    description, trace = small_trace(run, "fresnel", work, rays=TRIAL_RAYS, name="reader")
    source = ZrdSource(run.oss, trace["zrd_path"])
    found: dict[str, Any] = {"zrd_bytes": trace["zrd_bytes"]}
    try:
        results = source.open()
        found["results_members_present"] = {
            name: hasattr(results, name)
            for name in (
                "ReadNextRay",
                "ReadNextRaySegment",
                "ReadNextResult",
                "ReadNextSegmentFull",
                "SegBulkScattered",
                "HitObject",
                "Intensity",
            )
        }
        found["dump_properties_reader"] = _try(lambda: dump_segments(source.open()))
        found["dump_tuple_reader"] = _try(lambda: tuple_dump(source.open()))
        found["readers"] = {}
        for reader in ("properties", "tuple"):

            def read(reader: str = reader) -> dict[str, Any]:
                started = time.monotonic()
                summary = read_zrd(source.open, SETUP, reader=reader)
                return {**summary.as_dict(), "seconds": round(time.monotonic() - started, 2)}

            found["readers"][reader] = _try(read)
        properties, tuples = (found["readers"][name] for name in ("properties", "tuple"))
        if "failed" not in properties and "failed" not in tuples:
            found["readers_agree"] = (
                all(
                    properties[key] == tuples[key]
                    for key in ("rays_read", "segments_read", "detector_segments")
                )
                and abs(properties["detected_power_w"] - tuples["detected_power_w"]) < 1e-12
            )
        summary = read_zrd(source.open, SETUP, reader="auto")
        found["auto_reader_used"] = summary.reader
        found["detector_hits"] = hit_meaning(summary, description)
        found["detector_flux_w"] = detector_flux(run.oss, scene.DETECTOR)
        found["zrd_detected_power_w"] = summary.detected_power_w
    finally:
        source.close()
    found["filter"] = _try(lambda: filter_test(run, work, found.get("detector_hits", {})))
    return found


def tuple_dump(results: Any) -> list[Any]:
    """The first segments of the first rays with the tuple reader (raw tuples)."""
    out = []
    for _ in range(DUMP_RAYS):
        header = results.ReadNextResult()
        if not header[0]:
            break
        out.append({"header": plain(header)})
        out[-1]["segments"] = []
        for _ in range(min(int(header[4]), DUMP_SEGMENTS)):
            out[-1]["segments"].append(plain(results.ReadNextSegmentFull()))
    return out


def hit_meaning(summary: Any, description: dict[str, Any]) -> dict[str, Any]:
    """Where and how detector hits sit: z against the detector's, the sign of N, hits per ray.

    The Z0 pass line: detector_hits_downward is 0 (the detector absorbs, so no light comes back
    down through it) and, with splitting off, rays_with_multiple_detector_hits is 0.
    """
    rows = [
        index for index, hit in enumerate(summary.columns["hit_object"]) if hit == scene.DETECTOR
    ]
    z = [summary.columns["z_mm"][i] for i in rows]
    n = [summary.columns["N"][i] for i in rows]
    found: dict[str, Any] = {
        "hits": len(rows),
        "detector_hits_downward": summary.detector_hits_downward,
        "rays_with_multiple_detector_hits": summary.rays_with_multiple_detector_hits,
        "coverslip_entry_segments": summary.coverslip_entry_segments,
        "detector_material": description["detector"]["material"],
        "budget_fractions": summary.budget(layout.SOURCE_POWER_W),
        "rays_truncated": summary.rays_truncated,
        "truncated_fraction_of_rays": summary.rays_truncated / max(summary.rays_read, 1),
        "truncated_power_fraction": summary.fate_power_w.get("truncated_at_segment_limit", 0.0)
        / layout.SOURCE_POWER_W,
        "segments_per_ray_percentiles": summary.segment_percentiles(),
        "rays_with_errors": summary.rays_with_errors,
    }
    if rows:
        found.update(
            z_mm_min=min(z),
            z_mm_max=max(z),
            detector_z_mm=description["detector"]["z_mm"],
            N_min=min(n),
            N_max=max(n),
            reading="z equal to the detector's and N > 0 means the segment is the arrival at the "
            "detector with the direction it arrived in",
        )
    return found


def filter_test(run: Run, work: Path, hits: dict[str, Any]) -> dict[str, Any]:
    """A trace with the save filter ``H<detector>``: how many rays it keeps."""
    filter_text = f"H{scene.DETECTOR}"
    _, trace = small_trace(
        run, "fresnel", work, rays=TRIAL_RAYS, zrd_filter=filter_text, name="filtered"
    )
    source = ZrdSource(run.oss, trace["zrd_path"])
    try:
        summary = read_zrd(source.open, SETUP, reader="auto")
    finally:
        source.close()
    return {
        "filter": filter_text,
        "rays_saved": summary.rays_read,
        "rays_hitting_detector": summary.rays_hitting_detector,
        "zrd_bytes": trace["zrd_bytes"],
        "detected_power_w": summary.detected_power_w,
        "reading": "rays_saved equal to rays_hitting_detector means the filter works as assumed",
    }


def probe_truncation(run: Run, work: Path) -> dict[str, Any]:
    """How many rays reach OpticStudio's cap on intersections per ray, in the hardest Z1 case.

    The deepest source (1000 um) at the shortest l_s (48.95 um) in both modes, 2000 rays. A bulk
    scatter counts as an intersection, so a ray that scatters more often than the cap is cut off.
    A path (the chain of a segment's parents) is compared with the cap, not the whole split tree.
    ``estimate`` is a random-walk estimate (not a measurement) to compare with.
    """
    found: dict[str, Any] = {"estimate": truncation_estimate(1000.0, 48.95, layout.ANISOTROPY_G)}
    for mode_name in layout.MODES:
        description, trace = small_trace(
            run,
            mode_name,
            work,
            rays=TRIAL_RAYS,
            scattering_length_um=layout.SCATTERING_LENGTHS_UM[0],
            depth_um=layout.DEPTHS_UM[-1],
            name=f"truncation_{mode_name}",
        )
        source = ZrdSource(run.oss, trace["zrd_path"])
        try:
            summary = read_zrd(source.open, SETUP, reader="auto")
        finally:
            source.close()
        found[mode_name] = {
            "cap": description["system"]["trace_cap"],
            "rays_truncated": summary.rays_truncated,
            "rays_read": summary.rays_read,
            "fraction_of_rays": summary.rays_truncated / max(summary.rays_read, 1),
            "power_fraction_of_emitted": summary.fate_power_w.get("truncated_at_segment_limit", 0.0)
            / layout.SOURCE_POWER_W,
            "segments_per_ray_percentiles": summary.segment_percentiles(),
            "seconds": trace["seconds"],
            "escape_fraction": summary.detected_power_w / layout.SOURCE_POWER_W,
            "budget": summary.budget(layout.SOURCE_POWER_W),
        }
    return found


def truncation_estimate(depth_um: float, scattering_length_um: float, g: float) -> dict[str, Any]:
    """Random-walk estimate of the share of photons that scatter more than the cap before leaving.

    After n scatterings the mean square displacement along one axis is
    ``n * l_s**2 * (1 + g) / (1 - g) / 3`` and the chance that a walk started ``depth_um`` below an
    absorbing surface has not yet reached it is about ``sqrt(2 / pi) * depth / sigma_n``. With the
    tissue's bottom 9 mm further down, most of those would still have left by the top. Rough
    (within a factor of two): it is a diffusion approximation.
    """
    cap = 4000
    sigma = scattering_length_um * math.sqrt(cap * (1 + g) / (1 - g) / 3)
    survive = min(1.0, math.sqrt(2 / math.pi) * depth_um / sigma)
    return {
        "cap": cap,
        "fraction_exceeding_cap_about": survive,
        "depth_um": depth_um,
        "scattering_length_um": scattering_length_um,
        "reading": "photons still wandering after the cap, by a diffusion estimate. It was far too "
        "high: Z0's fourth run measured 0 of 2000 rays at 1000 um, l_s 48.95 um in both modes "
        "(RayCrafter's mean is about 213 events per escaping photon at 1200 um, l_s 48.95 um)",
    }


def probe_scene_trial(run: Run, work: Path) -> dict[str, Any]:
    """Z1's scene in both modes, then the energy at each interface (scattering off)."""
    found: dict[str, Any] = {}
    for mode_name in layout.MODES:
        report: dict[str, Any] = {}
        description, trace = small_trace(run, mode_name, work, rays=TRIAL_RAYS)
        report["scene"] = description
        report["objects"] = scene.describe_scene(run.zos, run.oss)
        report["trace"] = {k: v for k, v in trace.items() if k != "zrd_path"}
        source = ZrdSource(run.oss, trace["zrd_path"])
        try:
            summary = read_zrd(source.open, SETUP, reader="auto")
        finally:
            source.close()
        report["zrd"] = summary.as_dict()
        report["hit_meaning"] = hit_meaning(summary, description)
        report["escape_fraction"] = summary.detected_power_w / layout.SOURCE_POWER_W
        report["detector_flux_w"] = detector_flux(run.oss, scene.DETECTOR)

        # the full format: the basic one may not record the face that was hit (every hit_face was 0)
        _, trace = small_trace(
            run,
            mode_name,
            work,
            rays=TRIAL_RAYS,
            scatter=False,
            name="interface",
            zrd_format="UncompressedFullData",
        )
        source = ZrdSource(run.oss, trace["zrd_path"])
        try:
            segments = read_all_segments(source.open())
        finally:
            source.close()
        interfaces = summarise_interfaces(
            segments,
            scene.OBJECT_LABELS,
            glass_z_range_mm=(0.0, layout.COVERSLIP_THICKNESS_MM),
            absorption_per_mm=layout.COVERSLIP_ABSORPTION_PER_MM,
            absorption_margin=layout.ABSORPTION_MARGIN,
        )
        report["interfaces_without_scattering"] = interfaces
        report["hit_faces_by_object"] = {
            str(number): dict(
                sorted(
                    Counter(s["hit_face"] for s in segments if s["hit_object"] == number).items()
                )
            )
            for number in sorted({s["hit_object"] for s in segments})
        }
        report["mapping_verdict"] = mapping_verdict(
            interfaces,
            layout.MODES[mode_name].split_rays,
            ignore_objects=(0, scene.DETECTOR),
            min_relative_intensity=scene.MINIMUM_RELATIVE_INTENSITY,
        )
        report["pass_if"] = (
            "fresnel: the children of every interface hit sum to the parent's power (1.000000), and "
            "some hits have two children, the reflected one about 0.0042 near normal incidence at "
            "tissue/N-BK7 and at N-BK7/water. no_fresnel: one child per hit with the full power "
            "(1.000000); 0.996 near normal would mean the transmitted ray keeps the weight T."
        )
        found[mode_name] = report
    return found


STEPS: dict[str, tuple[str, Callable[..., dict[str, Any]], bool]] = {
    # name: (what, function, needs a work folder)
    "application": ("licence edition, versions, CPUs", probe_application, False),
    "enums": ("members of the enumerations the scripts use", probe_enums, False),
    "batch_trace": (
        "sequential batch ray trace CreateDirectUnpol (for Z2)",
        probe_batch_trace,
        False,
    ),
    "nsc_objects": ("NSC object types and the scene's parameter headers", probe_nsc_objects, False),
    "volume_physics": (
        "bulk scatter models; Henyey-Greenstein DLL and its parameters",
        probe_volume_physics,
        False,
    ),
    "sources": ("source sampling (Sobol?) and bulk-scatter modes", probe_sources, False),
    "materials": ("model glass and reading an NSC index", probe_materials, False),
    "system_settings": ("NSC segment and ray-power limits", probe_system_settings, False),
    "index_by_snell": (
        "indices at 520 nm by Snell's law, against NCE.GetIndex",
        probe_index_by_snell,
        True,
    ),
    "tissue_faces": (
        "the tissue cube's faces and which is the top (the rest are made absorbing)",
        probe_tissue_faces,
        True,
    ),
    "nsc_trace": ("NSC ray-trace tool, ZRD formats and sizes", probe_nsc_trace, True),
    "zrd_reader": (
        "Tools.OpenRayDatabaseReader: readers, filter, meaning of a hit",
        probe_zrd_reader,
        True,
    ),
    "truncation": (
        "rays cut off by the 4000-intersection cap, deepest source at the shortest l_s",
        probe_truncation,
        True,
    ),
    "scene_trial": (
        "Z1's scene at 2000 rays, both modes, interface energy",
        probe_scene_trial,
        True,
    ),
}


def build_parser() -> argparse.ArgumentParser:
    """The command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="only connect and print the licence")
    parser.add_argument("--list", action="store_true", help="list the probes; no Zemax")
    parser.add_argument(
        "--only", help=f"comma-separated probes to run (default: all of {', '.join(STEPS)})"
    )
    return parser


def selected_steps(only: str | None) -> list[str]:
    """The probes to run, in order.

    Raises
    ------
    SystemExit
        If a name is not a probe.
    """
    if not only:
        return list(STEPS)
    names = [name.strip() for name in only.split(",") if name.strip()]
    unknown = [name for name in names if name not in STEPS]
    if unknown:
        raise SystemExit(f"unknown probe(s) {unknown}; choose from {list(STEPS)}")
    return [name for name in STEPS if name in names]


def summary_of(findings: dict[str, Any]) -> dict[str, Any]:
    """The answers to the questions of issue #31, from what the probes found."""

    def value(*keys: str) -> Any:
        found: Any = findings
        for key in keys:
            if not isinstance(found, dict) or key not in found:
                return None
            found = found[key]
        return found

    batch = value("batch_trace", "value")
    reader = value("zrd_reader", "value")
    return {
        "licence_edition": value("application", "value", "licence_edition"),
        "nsc_available": bool(value("nsc_objects", "ok")),
        "henyey_greenstein_dlls": value("volume_physics", "value", "henyey_greenstein_dlls"),
        "hg_parameter_names_by_base": value(
            "volume_physics", "value", "dll_defined", "chosen", "parameter_names_by_base"
        ),
        "hg_parameter_base_used": value(
            "volume_physics", "value", "z1_set_hg_scatter", "parameter_index_base"
        ),
        "hg_set_and_read_back": bool(value("volume_physics", "value", "z1_set_hg_scatter")),
        "sobol_accepted_on_volume_source": value(
            "sources", "value", "SourceVolumeRectangular", "sampling", "Sobol", "accepted"
        ),
        "batch_ray_trace_direct_unpol_ok": bool(batch and batch.get("x_agrees")),
        "zrd_reader_opened": bool(reader),
        "zrd_readers_agree": value("zrd_reader", "value", "readers_agree"),
        "zrd_reader_auto_used": value("zrd_reader", "value", "auto_reader_used"),
        "zrd_reader_used_by_snell_probe": value(
            "index_by_snell", "value", "N-BK7", "zrd_reader_used"
        ),
        "model_glass_index_read_back": value(
            "materials", "value", "model_glass_solve", "index_at_system_wavelength"
        ),
        "get_index_works": value("materials", "value", "get_index_after_model", "index")
        is not None,
        "n_bk7_by_snell": value("index_by_snell", "value", "N-BK7", "snell_index"),
        "model_glass_by_snell": value("index_by_snell", "value", "model_glass"),
        "trace_cap": value("system_settings", "value", "z1_set_system", "trace_cap"),
        "truncated_fraction_deepest_shortest": {
            mode: value("truncation", "value", mode, "fraction_of_rays")
            for mode in ("fresnel", "no_fresnel")
        },
        "truncation_estimate": value(
            "truncation", "value", "estimate", "fraction_exceeding_cap_about"
        ),
        "tissue_top_face": value("tissue_faces", "value", "search", "top_face"),
        "tissue_faces_error": value("tissue_faces", "value", "search_error"),
        "scene_trial_built": bool(value("scene_trial", "ok")),
        "mode_mapping_confirmed": {
            mode: value("scene_trial", "value", mode, "mapping_verdict", "ok")
            for mode in ("fresnel", "no_fresnel")
        },
        "mapping_problems": {
            mode: value("scene_trial", "value", mode, "mapping_verdict", "problems")
            for mode in ("fresnel", "no_fresnel")
        },
        "mapping_absorption_in_glass": {
            mode: {
                key: value("scene_trial", "value", mode, "mapping_verdict", key)
                for key in (
                    "events_short_in_glass",
                    "implied_absorption_per_mm_median",
                    "implied_absorption_per_mm_max",
                )
            }
            for mode in ("fresnel", "no_fresnel")
        },
        "scene_trial_budget_unaccounted": {
            mode: value(
                "scene_trial", "value", mode, "hit_meaning", "budget_fractions", "unaccounted"
            )
            for mode in ("fresnel", "no_fresnel")
        },
        "scene_trial_left_the_scene": {
            mode: value(
                "scene_trial",
                "value",
                mode,
                "hit_meaning",
                "budget_fractions",
                "fractions_of_emitted",
                "left_the_scene",
            )
            for mode in ("fresnel", "no_fresnel")
        },
        "hit_faces_by_object": value("scene_trial", "value", "no_fresnel", "hit_faces_by_object"),
        "detector_hits_downward": {
            mode: value("scene_trial", "value", mode, "hit_meaning", "detector_hits_downward")
            for mode in ("fresnel", "no_fresnel")
        },
        "rays_with_multiple_detector_hits": {
            mode: value(
                "scene_trial", "value", mode, "hit_meaning", "rays_with_multiple_detector_hits"
            )
            for mode in ("fresnel", "no_fresnel")
        },
        "failed_probes": [key for key, item in findings.items() if not item.get("ok")],
    }


def run_probes(zos: Any, oss: Any, names: list[str], output: Path) -> Run:
    """Run the probes in ``names`` in ``output`` and write ``probe.json`` and ``run.json``."""
    # a probe goes on where Z1 would stop (an index it cannot read back is a finding, not an error)
    settings = {
        "script": "z0_capability_check.py",
        "probes": names,
        "accept_unverified": True,
        "min_trace_cap": 0,  # Z0 measures the cap; Z1 refuses a low one
    }
    run = Run(zos, oss, output, settings)
    handler = add_file_log(output / "run.log")
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
            work = Path(temporary)
            for name in names:
                what, function, needs_work = STEPS[name]
                LOG.info("== %s: %s", name, what)
                run.probe(
                    name,
                    (lambda f=function, w=work: f(run, w))
                    if needs_work
                    else (lambda f=function: f(run)),
                )
        summary = summary_of(run.findings)
        run.write_json("probe.json", {"summary": summary, "probes": run.findings})
        run.write_json(
            "run.json",
            {
                "date": datetime.date.today().isoformat(),
                "versions": software_versions(zos),
                "settings": run.settings,
                "failed_steps": run.failed,
                "warnings": run.warnings,
            },
        )
        LOG.info("")
        LOG.info("Z0 summary")
        for key, item in summary.items():
            LOG.info("  %-36s %s", key, item)
        for step in run.failed:
            LOG.info("  FAILED: %s", step)
    finally:
        LOG.removeHandler(handler)
        handler.close()
    return run


def main(argv: list[str] | None = None) -> int:
    """Run the command line; return the exit status (1 if any probe failed)."""
    options = build_parser().parse_args(argv)
    start_logging()
    names = selected_steps(options.only)
    if options.list:
        for name in names:
            print(f"  {name:16s} {STEPS[name][0]}")
        return 0
    zos, oss = connect()
    if options.check:
        LOG.info(
            "Connected: %s. Licence: %s. Nothing was loaded or written.",
            software_versions(zos),
            zos.Application.LicenseStatus,
        )
        zos.disconnect()
        return 0
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    output = Path(tempfile.mkdtemp(prefix="z0_"))
    destination = layout.Z0_FOLDER / layout.OUTPUT_FOLDER / stamp
    try:
        run = run_probes(zos, oss, names, output)
    finally:
        try:
            zos.disconnect()
        except Exception as error:  # noqa: BLE001
            LOG.info("disconnect: %s", error)
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(p for p in output.rglob("*") if p.is_file()):
        target = destination / path.relative_to(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    LOG.info("Written to %s", destination)
    return 1 if run.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
