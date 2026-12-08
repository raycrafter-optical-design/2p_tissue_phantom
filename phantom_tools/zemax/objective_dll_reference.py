# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Zemax reference for a virtual objective: the MRC-LMB immersion-objective DLL (issue #5).

Run by a person on the Windows PC that has OpticStudio (see ``RUN_ZEMAX_SCATTERING.md``)::

    run_zemax.ps1 objective-dll --check    # connect, find the DLL, read its parameter names, stop
    run_zemax.ps1 objective-dll --list     # what it would do (no Zemax needed)
    run_zemax.ps1 objective-dll            # the run

For each objective (``objective_dll_plan.all_objectives``) and each image-space medium it builds a
sequential system: object at infinity, the stop (the back aperture, ``2 f NA`` across) ``f`` in front
of the DLL's surface, the surface (radius ``n f``, Par 1 = ``f``, Par 2 = ``n``) and the image ``n f``
behind it, as in the DLL author's sample file. Then it

1. confirms the DLL loaded (surface type, file name and parameter names read back);
2. checks, with single real rays: ``h = f n sin(theta)`` on the axis (a consistency check of the
   set-up only: it holds by geometry for any ray that reaches the focus), where the rays cross the
   axis, near-axis coma (the test of aplanatism, with Zemax's OSCD beside it), and whether the rays
   change when Par n or Par f is changed (whether the DLL reads each parameter);
3. writes the reference set: prescription, system numbers (operands), single-ray fans at every
   field, footprints at the stop and the DLL surface, spot diagram, wavefront map, Zernike
   coefficients, OPD fan and Huygens PSF at every field, RMS spot, RMS wavefront and Strehl against
   field (maps and PSFs also as grids), and the system as ``system.zmx``; if the real rays do not
   focus at ``n f``, the wave-optics analyses again at Zemax's best focus, in ``at_best_focus_not_n_f``.

Everything goes to ``zemax_runs/objective_dll/Zemax_reference_output/<date_time>/`` with ``run.json``,
``run.log`` and ``summary.json``, so nothing later needs Zemax. A step that fails is logged and the
others still run, as does every other system if one fails. A run with anything failed goes to
``failed_runs/`` instead, and the exit status is 1. If the DLL cannot be found or loaded at the start
the run stops at once and says what to check.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import math
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Any

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from phantom_tools.zemax import objective_dll_plan as plan  # noqa: E402
from phantom_tools.zemax.scatter_scene import apply_model_glass  # noqa: E402
from phantom_tools.zemax.zemax_session import (  # noqa: E402
    LOG,
    Run,
    add_file_log,
    anonymise_path,
    connect,
    plain,
    software_versions,
    start_logging,
)

DLL_SURFACE = 2  # object 0, stop 1, DLL 2, image 3
STOP_SURFACE = 1
IMMERSION_ABBE = 55.8  # model glass; at the d line only n_d matters
RAY_COLUMNS = ["X", "Y", "Z", "L", "M", "N", "opd", "ErrorCode", "vignetteCode"]
FIRST_ORDER_OPERANDS = [
    ("effective_focal_length_mm", "EFFL"),
    ("image_space_f_number", "ISFN"),
    ("working_f_number", "WFNO"),
    ("image_space_na", "ISNA"),
    ("entrance_pupil_diameter_mm", "EPDI"),
    ("entrance_pupil_position_mm", "ENPP"),
    ("exit_pupil_diameter_mm", "EXPD"),
    ("exit_pupil_position_mm", "EXPP"),
]
BEAM_OPERANDS = [  # by Gaussian quadrature: (rings, wave, Hx, Hy)
    ("rms_spot_centroid_mm", "RSCE"),
    ("rms_wavefront_centroid_waves", "RWCE"),
]
QUADRATURE_RINGS = 6
RMS = {"Wavelength": 1, "RayDensity": "RayDens_12", "Method": "GaussQuad", "ReferTo": "Centroid"}
SWEEP = {**RMS, "FieldDensity": "FieldDens_20", "Orientation": "Plus_Y"}


# --------------------------------------------------------------------------------------------
# Small Zemax helpers
# --------------------------------------------------------------------------------------------


def api(run: Run, path: str) -> Any:
    """``zos.ZOSAPI.<path>``."""
    found = run.zos.ZOSAPI
    for part in path.split("."):
        found = getattr(found, part)
    return found


def operand(run: Run, name: str, int1: int = 0, int2: int = 0, *data: float) -> float | None:
    """The value of one merit function operand, without adding it to the merit function."""
    kind = getattr(api(run, "Editors.MFE.MeritOperandType"), name)
    padded = [*data, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0][:6]
    return plain(float(run.oss.MFE.GetOperandValue(kind, int1, int2, *padded)))


def write_csv(run: Run, relative: str, rows: list[dict[str, Any]]) -> None:
    """Write rows (dictionaries with the same keys) as CSV."""
    if not rows:
        return
    with run.path(relative).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def trace(
    run: Run,
    hx: list[float],
    hy: list[float],
    px: list[float],
    py: list[float],
    surface: Any,
    rays_type: str = "Real",
) -> list[dict[str, Any]]:
    """Rays (normalised field and pupil) traced to ``surface`` (a number or ``"Image"``)."""
    from zospy.tools.batch_raytrace import BatchRayTraceNormUnpol

    result = BatchRayTraceNormUnpol(
        hx=hx,
        hy=hy,
        px=px,
        py=py,
        wavelength=1,
        surface=surface,
        rays_type=rays_type,
        opd_mode="CurrentAndChief" if surface == "Image" and rays_type == "Real" else "None",
    ).run(run.oss)
    table = result.data
    rows = []
    for i in range(len(px)):
        row: dict[str, Any] = {"hx": hx[i], "hy": hy[i], "px": px[i], "py": py[i]}
        for column in RAY_COLUMNS:
            value = table[column].iloc[i]
            row[column] = plain(value.item() if hasattr(value, "item") else value)
        rows.append(row)
    return rows


def set_setting(settings: Any, name: str, value: Any) -> None:
    """Set one analysis setting (as evaluation's ``zemax_windows.set_setting``)."""
    if not hasattr(settings, name):
        raise AttributeError(f"the analysis has no setting {name!r}")
    current = getattr(settings, name)
    if name == "Field":
        current.UseAllFields() if value == "all" else current.SetFieldNumber(value)
    elif name == "Wavelength":
        current.UseAllWavelengths() if value == "all" else current.SetWavelengthNumber(value)
    elif isinstance(value, str):
        setattr(settings, name, getattr(type(current), value))
    else:
        setattr(settings, name, value)


def run_analysis(run: Run, relative: str, analysis_name: str, values: dict[str, Any]) -> None:
    """Run one analysis window; write its text (``.txt``) and its curves (``_curves.csv``)."""
    kind = getattr(api(run, "Analysis.AnalysisIDM"), analysis_name)
    analysis = run.oss.Analyses.New_Analysis_SettingsFirst(kind)
    try:
        settings = analysis.GetSettings()
        for name, value in values.items():
            set_setting(settings, name, value)
        analysis.ApplyAndWaitForCompletion()
        results = analysis.GetResults()
        for i in range(results.NumberOfMessages):
            run.warn(f"{relative}: Zemax says {results.GetMessageAt(i).Text!r}")
        path = run.path(f"{relative}.txt")
        if not results.GetTextFile(str(path.resolve())):
            run.warn(f"{relative}: Zemax reports that the text was not written")
        else:
            raw = path.read_bytes()
            text = (
                raw.decode("utf-16")
                if raw.startswith((b"\xff\xfe", b"\xfe\xff"))
                else (raw.decode("utf-8-sig", errors="replace"))
            )
            path.write_text(anonymise_path(text.replace("\r\n", "\n")), encoding="utf-8")
        write_curves(run, relative, results)
        write_grid(run, relative, results)
    finally:
        analysis.Close()


def write_curves(run: Run, relative: str, results: Any) -> None:
    """Every curve of a plot, one point per row."""
    rows = []
    for index in range(results.NumberOfDataSeries):
        series = results.GetDataSeries(index)
        x = list(series.XData.Data)
        y = list(series.YData.Data)
        columns = int(series.YData.Cols)
        for column, label in enumerate(series.SeriesLabels):
            for point, x_value in enumerate(x):
                rows.append(
                    {
                        "plot": index,
                        "description": str(series.Description),
                        "curve": str(label),
                        "x_label": str(series.XLabel),
                        "x": plain(float(x_value)),
                        "y": plain(float(y[point * columns + column])),
                    }
                )
    write_csv(run, f"{relative}_curves.csv", rows)


def write_grid(run: Run, relative: str, results: Any) -> None:
    """The first data grid of a map or PSF (``_grid.csv``): ``#`` lines give its axes, then rows.

    As evaluation's ``zemax_windows.write_grid``.
    """
    if results.NumberOfDataGrids == 0:
        return
    grid = results.GetDataGrid(0)
    header = {
        "description": grid.Description,
        "x_label": grid.XLabel,
        "y_label": grid.YLabel,
        "value_label": grid.ValueLabel,
        "min_x": grid.MinX,
        "min_y": grid.MinY,
        "dx": grid.Dx,
        "dy": grid.Dy,
        "nx": grid.Nx,
        "ny": grid.Ny,
    }
    import numpy as np

    values = np.array(grid.Values, dtype=float)  # as evaluation reads it
    with run.path(f"{relative}_grid.csv").open("w", newline="\n", encoding="utf-8") as stream:
        for key, value in header.items():
            stream.write(f"# {key}: {value}\n")
        for row in values:
            stream.write(",".join(f"{value:.12g}" for value in row) + "\n")


# --------------------------------------------------------------------------------------------
# Finding and loading the DLL
# --------------------------------------------------------------------------------------------


class DllNotLoaded(RuntimeError):
    """The DLL is missing or does not load (``find_dll`` or ``--check`` only): the run stops."""


class SystemFailed(RuntimeError):
    """This system cannot be checked or exported (e.g. every ray fails at the DLL surface).

    Recorded as that system's failure; the other systems still run.
    """


def available_dlls(run: Run) -> list[str]:
    """The user-defined-surface DLLs OpticStudio lists (from ``DLL\\Surfaces``)."""
    surface = run.oss.LDE.GetSurfaceAt(DLL_SURFACE)
    settings = surface.GetSurfaceTypeSettings(api(run, "Editors.LDE.SurfaceType").UserDefined)
    return [str(name) for name in settings.GetFileNames()]


def data_folder(run: Run) -> str | None:
    """OpticStudio's data folder (``Documents\\Zemax``), or None."""
    try:
        return str(run.zos.Application.ZemaxDataDir)
    except Exception:  # noqa: BLE001
        return None


def surfaces_folder_listing(run: Run) -> list[str]:
    """The ``.dll`` files in ``<data folder>\\DLL\\Surfaces`` as the file system sees them."""
    folder = data_folder(run)
    if not folder:
        return []
    path = Path(folder) / "DLL" / "Surfaces"
    return sorted(p.name for p in path.glob("*.dll")) if path.is_dir() else []


def empty_system(run: Run) -> None:
    """A new sequential system with four surfaces: object, stop, DLL (still standard), image."""
    run.oss.new(saveifneeded=False)
    run.oss.make_sequential()
    lde = run.oss.LDE
    while lde.NumberOfSurfaces < 4:
        lde.InsertNewSurfaceAt(2)


def load_dll(run: Run, dll_name: str) -> dict[str, Any]:
    """Make surface 2 the DLL's user-defined surface; read back its type, file and parameters.

    Raises
    ------
    DllNotLoaded
        If OpticStudio refuses the change or the surface is not the DLL afterwards.
    """
    surface = run.oss.LDE.GetSurfaceAt(DLL_SURFACE)
    settings = surface.GetSurfaceTypeSettings(api(run, "Editors.LDE.SurfaceType").UserDefined)
    settings.Filename = dll_name
    if not surface.ChangeType(settings):
        raise DllNotLoaded(f"OpticStudio refused to make surface {DLL_SURFACE} {dll_name!r}")
    type_name = str(surface.TypeName)
    file_name = str(surface.CurrentTypeSettings.Filename)
    if "user" not in type_name.lower() or not plan.same_dll(file_name, dll_name):
        raise DllNotLoaded(
            f"surface {DLL_SURFACE} is {type_name!r} with file {file_name!r}, not {dll_name!r}"
        )
    headers = {}
    columns = api(run, "Editors.LDE.SurfaceColumn")
    for number in range(1, 9):
        try:
            cell = surface.GetSurfaceCell(getattr(columns, f"Par{number}"))
            headers[number] = str(cell.Header)
        except Exception:  # noqa: BLE001  (fewer columns)
            break
    mapping, how = plan.parameter_columns(headers)
    return {
        "type_name": type_name,
        "file_name": file_name,
        "parameter_headers": headers,
        "parameter_columns": mapping,
        "parameter_columns_found": how,
    }


def find_dll(run: Run, wanted: str | None) -> tuple[str, dict[str, Any]]:
    """The DLL's name and what loading it showed; raises ``DllNotLoaded`` with what to check."""
    empty_system(run)
    available = available_dlls(run)
    chosen = plan.choose_dll(available, wanted)
    if chosen is None:
        message = plan.dll_problem(available, data_folder(run), wanted)
        on_disk = surfaces_folder_listing(run)
        message += f"\nFiles in the Surfaces folder: {on_disk}"
        raise DllNotLoaded(message)
    loaded = load_dll(run, chosen)
    loaded["available_matching"] = [n for n in available if "immers" in n.lower()]
    return chosen, loaded


# --------------------------------------------------------------------------------------------
# One system
# --------------------------------------------------------------------------------------------


def build_system(run: Run, spec: plan.ObjectiveSpec, medium: str, dll_name: str) -> dict[str, Any]:
    """Set up the system for one objective and image-space medium; return what was read back."""
    empty_system(run)
    data = run.oss.SystemData
    data.Aperture.ApertureType = api(run, "SystemData.ZemaxApertureType").EntrancePupilDiameter
    data.Aperture.ApertureValue = spec.back_aperture_diameter_mm
    data.Wavelengths.GetWavelength(1).Wavelength = plan.WAVELENGTH_UM
    data.Wavelengths.GetWavelength(1).Weight = 1.0
    fields = data.Fields
    fields.SetFieldType(api(run, "SystemData.FieldType").Angle)
    fields.GetField(1).Y = 0.0
    for angle in spec.field_angles_deg[1:]:
        fields.AddField(0.0, float(angle), 1.0)

    lde = run.oss.LDE
    stop = lde.GetSurfaceAt(STOP_SURFACE)
    stop.IsStop = True
    stop.Thickness = spec.focal_length_mm  # the back aperture at the front focal plane
    stop.Comment = "back aperture (stop)"
    try:
        loaded = load_dll(run, dll_name)
    except DllNotLoaded as error:  # it loaded in find_dll: this system fails, the run goes on
        raise SystemFailed(str(error)) from error
    surface = lde.GetSurfaceAt(DLL_SURFACE)
    surface.Comment = dll_name
    surface.Radius = spec.surface_radius_mm
    surface.Thickness = spec.surface_radius_mm
    columns = api(run, "Editors.LDE.SurfaceColumn")
    cells = {
        key: surface.GetSurfaceCell(getattr(columns, f"Par{column}"))
        for key, column in loaded["parameter_columns"].items()
    }
    cells["focal_length"].DoubleValue = spec.focal_length_mm
    cells["index"].DoubleValue = spec.immersion_index
    image = lde.GetSurfaceAt(DLL_SURFACE + 1)
    if medium == "immersion":
        apply_model_glass(run.zos, surface, spec.immersion_index, IMMERSION_ABBE, 0.0)
        # Without glass on the image surface Zemax refracts the rays into air at the image plane
        # (run 20261208_150126): the image is in the sample, so it gets the sample's index too.
        apply_model_glass(run.zos, image, spec.immersion_index, IMMERSION_ABBE, 0.0)
    image.Comment = "focus (in the sample)"

    readback = {
        "dll": loaded,
        "parameter_values": {key: plain(cell.DoubleValue) for key, cell in cells.items()},
        "stop_thickness_mm": plain(stop.Thickness),
        "surface_radius_mm": plain(surface.Radius),
        "surface_thickness_mm": plain(surface.Thickness),
        "surface_material": str(surface.Material),
        "image_surface_material": str(image.Material),
        "aperture_value_mm": plain(data.Aperture.ApertureValue),
        "wavelength_um": plain(data.Wavelengths.GetWavelength(1).Wavelength),
        "field_angles_deg": [
            plain(fields.GetField(i).Y) for i in range(1, fields.NumberOfFields + 1)
        ],
        "image_space_index": run.attempt(
            f"{spec.key}/{medium}/image_space_index (INDX)",
            lambda: operand(run, "INDX", DLL_SURFACE, 1),
        ),
        "image_surface_index": run.attempt(
            f"{spec.key}/{medium}/image_surface_index (INDX)",
            lambda: operand(run, "INDX", DLL_SURFACE + 1, 1),
        ),
    }
    if loaded["parameter_columns_found"] != "by name":
        run.warn(
            f"{spec.key}/{medium}: the DLL's parameter headers {loaded['parameter_headers']} do not "
            "name f and n; the sample file's order (Par 1 = f, Par 2 = n) was used"
        )
    if medium == "immersion":
        found = readback["image_space_index"]
        if found is None or abs(found - spec.immersion_index) > 1e-5:
            run.fatal(f"{spec.key}/{medium}: image-space index {found}, not {spec.immersion_index}")
        at_image = readback["image_surface_index"]
        if at_image is None or abs(at_image - spec.immersion_index) > 1e-5:
            run.warn(
                f"{spec.key}/{medium}: the image surface's index reads {at_image}, not "
                f"{spec.immersion_index}; directions at the image are then refracted into it"
            )
    return readback


def sine_condition(
    run: Run, spec: plan.ObjectiveSpec, folder: str
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Single real rays on the axis at ``PUPIL_HEIGHTS``: ``h`` against ``f n sin(theta)``.

    A consistency check of the set-up, not a validation (see ``objective_dll_plan``). Returns the
    verdict and the rays at the image. Raises ``SystemFailed`` if every ray fails.
    """
    heights = list(plan.PUPIL_HEIGHTS)
    zeros = [0.0] * len(heights)
    at_image = trace(run, zeros, zeros, zeros, heights, "Image")
    at_stop = trace(run, zeros, zeros, zeros, heights, STOP_SURFACE)
    write_csv(run, f"{folder}/sine_condition_rays_image.csv", at_image)
    write_csv(run, f"{folder}/sine_condition_rays_stop.csv", at_stop)
    if plan.all_rays_failed(at_image):
        raise SystemFailed(
            f"every ray fails at the DLL surface (error codes {[r['ErrorCode'] for r in at_image]})"
        )
    rows = plan.sine_condition_rows(spec, at_image, at_stop)
    write_csv(run, f"{folder}/sine_condition.csv", rows)
    return plan.sine_condition_verdict(rows), at_image


def focus(run: Run, folder: str, real_rays: list[dict[str, Any]]) -> dict[str, Any]:
    """Where the real on-axis rays and the paraxial marginal ray cross the axis."""
    rows = plan.axis_crossings(real_rays, "real")
    paraxial = run.attempt(
        f"{folder}/paraxial_marginal_ray",
        lambda: trace(run, [0.0], [0.0], [0.0], [1.0], "Image", rays_type="Paraxial"),
    )
    if paraxial:
        rows += plan.axis_crossings(paraxial, "paraxial")
    write_csv(run, f"{folder}/axis_crossings.csv", rows)
    return plan.focus_verdict(rows)


def coma(run: Run, spec: plan.ObjectiveSpec, folder: str) -> dict[str, Any]:
    """Near-axis coma from single rays, and Zemax's OSCD operand."""
    hx, hy, px, py = [], [], [], []
    for field in plan.NEAR_AXIS_FIELDS:
        for pupil in (-1.0, 0.0, 1.0):
            hx.append(0.0)
            hy.append(field)
            px.append(0.0)
            py.append(pupil)
    rays = trace(run, hx, hy, px, py, "Image")
    write_csv(run, f"{folder}/near_axis_coma_rays.csv", rays)
    rows = plan.near_axis_coma(rays)
    write_csv(run, f"{folder}/near_axis_coma.csv", rows)
    verdict = plan.coma_verdict(rows)
    verdict["rows"] = rows
    # OSCD's arguments were not checked against the manual: both layouts are recorded.
    verdict["zemax_oscd"] = {
        "int1_wave_1": run.attempt(f"{folder}/OSCD", lambda: operand(run, "OSCD", 1, 0)),
        "int2_wave_1": run.attempt(f"{folder}/OSCD", lambda: operand(run, "OSCD", 0, 1)),
    }
    return verdict


def probe_rays(run: Run) -> list[dict[str, Any]]:
    """Rays for the parameter-response probe: on axis and at the rated field edge."""
    hy = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
    py = [0.5, 0.9, 1.0, -1.0, 0.0, 1.0]
    return trace(run, [0.0] * 6, hy, [0.0] * 6, py, "Image")


def parameter_probe(run: Run, spec: plan.ObjectiveSpec, folder: str) -> dict[str, Any]:
    """Change Par n, then Par f (radius fixed), and see whether the rays change."""
    surface = run.oss.LDE.GetSurfaceAt(DLL_SURFACE)
    columns = api(run, "Editors.LDE.SurfaceColumn")
    mapping = plan.parameter_columns(
        {n: str(surface.GetSurfaceCell(getattr(columns, f"Par{n}")).Header) for n in (1, 2)}
    )[0]
    base = probe_rays(run)
    found: dict[str, Any] = {}
    rows = [{"changed": "none", **ray} for ray in base]
    for key in ("index", "focal_length"):
        cell = surface.GetSurfaceCell(getattr(columns, f"Par{mapping[key]}"))
        original = float(cell.DoubleValue)
        try:
            cell.DoubleValue = original * plan.PARAMETER_PROBE_SCALE
            changed = probe_rays(run)
        finally:
            cell.DoubleValue = original
        rows += [{"changed": key, **ray} for ray in changed]
        found[key] = plan.parameter_response(base, changed)
        if not found[key]["reads_parameter"]:
            run.warn(f"{folder}: the rays did not change with Par {key}: the DLL may ignore it")
    write_csv(run, f"{folder}/parameter_probe_rays.csv", rows)
    found["scale"] = plan.PARAMETER_PROBE_SCALE
    return found


def best_focus(run: Run, spec: plan.ObjectiveSpec, folder: str) -> dict[str, Any]:
    """Zemax's Quick Focus (RMS wavefront); the wave-optics analyses there; focus restored."""
    from zospy.tools.quick_focus import QuickFocus

    surface = run.oss.LDE.GetSurfaceAt(DLL_SURFACE)
    nominal = float(surface.Thickness)
    try:
        QuickFocus(criterion="RMSWavefront", use_centroid=True).run(run.oss)
        moved = float(surface.Thickness)
        LOG.info("   best focus %.6g mm from n f; analyses repeated there", moved - nominal)
        window_analyses(run, spec, f"{folder}/at_best_focus_not_n_f", prescription=False)
        found = {"thickness_mm": moved, "shift_from_n_f_mm": moved - nominal}
        found["first_order"] = run.attempt(
            f"{folder}/at_best_focus_not_n_f/first_order", lambda: first_order(run, spec)
        )
    finally:
        surface.Thickness = nominal
    return found


def first_order(run: Run, spec: plan.ObjectiveSpec) -> dict[str, Any]:
    """System numbers from Zemax's operands, and per field the chief ray and the beam."""
    found: dict[str, Any] = {name: operand(run, code) for name, code in FIRST_ORDER_OPERANDS}
    per_field = []
    angles = spec.field_angles_deg
    for number, angle in enumerate(angles, start=1):
        hy = angle / angles[-1] if angles[-1] else 0.0
        row: dict[str, Any] = {"field": number, "angle_deg": angle, "hy": hy}
        for name, code in BEAM_OPERANDS:
            row[name] = operand(run, code, QUADRATURE_RINGS, 1, 0.0, hy)
        row["chief_image_y_mm"] = operand(run, "REAY", 3, 1, 0.0, hy, 0.0, 0.0)
        row["f_tan_alpha_mm"] = spec.focal_length_mm * math.tan(math.radians(angle))
        row["f_sin_alpha_mm"] = spec.focal_length_mm * math.sin(math.radians(angle))
        per_field.append(row)
    found["fields"] = per_field
    return found


def ray_fans(run: Run, spec: plan.ObjectiveSpec, folder: str) -> None:
    """Single real rays (``FAN_PUPIL``) at every field, at the stop, the DLL surface and image."""
    angles = spec.field_angles_deg
    hx, hy, px, py = [], [], [], []
    for angle in angles:
        for pupil_x, pupil_y in plan.FAN_PUPIL:
            hx.append(0.0)
            hy.append(angle / angles[-1] if angles[-1] else 0.0)
            px.append(pupil_x)
            py.append(pupil_y)
    for surface, name in ((STOP_SURFACE, "stop"), (DLL_SURFACE, "dll_surface"), ("Image", "image")):
        write_csv(run, f"{folder}/single_rays_{name}.csv", trace(run, hx, hy, px, py, surface))


def footprints(run: Run, spec: plan.ObjectiveSpec, folder: str) -> dict[str, Any]:
    """A hexapolar grid of each field at the stop and at the DLL surface; their extents."""
    px, py = plan.hexapolar_pupil(plan.FOOTPRINT_RINGS)
    angles = spec.field_angles_deg
    extents: dict[str, Any] = {}
    for surface, name in ((STOP_SURFACE, "stop"), (DLL_SURFACE, "dll_surface")):
        rows = []
        for number, angle in enumerate(angles, start=1):
            hy = angle / angles[-1] if angles[-1] else 0.0
            traced = trace(run, [0.0] * len(px), [hy] * len(px), px, py, surface)
            for row in traced:
                row["field"] = number
            rows.extend(traced)
            extents[f"{name}_field_{number}"] = plan.footprint_extent(traced)
        write_csv(run, f"{folder}/footprint_{name}.csv", rows)
    return extents


def window_analyses(
    run: Run, spec: plan.ObjectiveSpec, folder: str, prescription: bool = True
) -> None:
    """Zemax's own analysis windows: text, curves and grids."""
    if prescription:
        run.attempt(
            f"{folder}/prescription",
            lambda: run_analysis(run, f"{folder}/prescription", "PrescriptionDataSettings", {}),
        )
    sweeps = [
        ("rms_spot_vs_field", {**SWEEP, "Data": "SpotRadius"}),
        ("rms_wavefront_vs_field", {**SWEEP, "Data": "Wavefront"}),
        ("strehl_vs_field", {**SWEEP, "Data": "StrehlRation"}),  # Zemax's spelling
    ]
    for name, values in sweeps:
        run.attempt(
            f"{folder}/{name}",
            lambda n=name, v=values: run_analysis(run, f"{folder}/{n}", "RMSField", v),
        )
    for number in range(1, len(spec.field_angles_deg) + 1):
        one = {"Field": number, "Wavelength": 1}
        per_field = [
            ("spot", "StandardSpot", {**one, "Pattern": "Hexapolar", "ReferTo": "Centroid"}),
            ("opd_fan", "OpticalPathFan", {**one, "NumberOfRays": 50}),
            ("wavefront_map", "WavefrontMap", one),
            ("zernike_standard", "ZernikeStandardCoefficients", one),
            ("huygens_psf", "HuygensPsf", one),
        ]
        for name, zemax_name, values in per_field:
            relative = f"{folder}/field_{number}/{name}"
            run.attempt(
                relative,
                lambda r=relative, z=zemax_name, v=values: run_analysis(run, r, z, v),
            )


SYSTEM_NOTES = [
    "Image space is telecentric: the stop is at the DLL surface's front focal plane (f before it).",
    "In sample_air the image space has index 1, so Zemax's ISNA reads about NA / n, not the NA.",
    "The on-axis h = f n sin(theta) check holds by geometry for any ray reaching the focus of a "
    "surface of radius n f: it checks the set-up, not the DLL. The near-axis coma and the "
    "parameter response are what test the DLL.",
    "The OPD Zemax reports equals the DLL surface's sag / lambda (n f (1 - cos theta) at the pupil "
    "edge, ~1700 waves RMS on the axis) in both media in run 20261208_150126: the DLL appears to "
    "add no path term, so Zemax's wavefront, Zernike, PSF and Strehl exports are not the "
    "objective's wavefront. The geometric rays are what the DLL gives.",
]


def one_system(
    run: Run, spec: plan.ObjectiveSpec, medium: str, dll_name: str, work: Path
) -> dict[str, Any]:
    """Build, check and export one objective in one medium; return its summary.

    Raises ``SystemFailed`` (recorded by the caller, which goes on) if nothing can be traced.
    """
    folder = f"{spec.key}/{medium}"
    LOG.info("== %s", folder)
    summary: dict[str, Any] = {"objective": spec.as_dict(), "medium": medium}
    summary["notes"] = SYSTEM_NOTES
    try:
        summary["readback"] = build_system(run, spec, medium, dll_name)
        summary["sine_condition"], on_axis_rays = sine_condition(run, spec, folder)
    except Exception:
        run.write_json(f"{folder}/summary.json", summary)
        raise
    LOG.info(
        "   consistency (h = f n sin theta, not validation): %s (max relative %s, edge NA %s)",
        "ok" if summary["sine_condition"]["ok"] else "FAIL",
        summary["sine_condition"]["max_relative_residual"],
        summary["sine_condition"]["edge_ray_na"],
    )
    if not summary["sine_condition"]["ok"]:
        run.fatal(f"{folder}: consistency check {summary['sine_condition']['problems']}")
    summary["focus"] = run.attempt(f"{folder}/focus", lambda: focus(run, folder, on_axis_rays))
    summary["near_axis_coma"] = run.attempt(
        f"{folder}/near_axis_coma", lambda: coma(run, spec, folder)
    )
    if summary["near_axis_coma"] is not None:
        LOG.info(
            "   near-axis coma: %s (OSC %s at hy %s; ratio at double field %s)",
            "pass" if summary["near_axis_coma"]["ok"] else "FAIL",
            summary["near_axis_coma"]["osc_at_criterion_field"],
            plan.COMA_CRITERION_FIELD,
            summary["near_axis_coma"]["osc_ratio_double_field"],
        )
        if not summary["near_axis_coma"]["ok"]:
            run.fatal(f"{folder}: near-axis coma {summary['near_axis_coma']['problems']}")
    summary["parameter_response"] = run.attempt(
        f"{folder}/parameter_probe", lambda: parameter_probe(run, spec, folder)
    )
    summary["first_order"] = run.attempt(f"{folder}/first_order", lambda: first_order(run, spec))
    run.attempt(f"{folder}/single_rays", lambda: ray_fans(run, spec, folder))
    summary["footprints"] = run.attempt(
        f"{folder}/footprints", lambda: footprints(run, spec, folder)
    )
    window_analyses(run, spec, folder)
    if summary["focus"] is not None and not summary["focus"]["at_image_plane"]:
        summary["best_focus"] = run.attempt(
            f"{folder}/best_focus", lambda: best_focus(run, spec, folder)
        )

    def save() -> None:
        path = work / f"{spec.key}_{medium}.zmx"
        run.oss.save_as(str(path))
        run.path(f"{folder}/system.zmx").write_bytes(path.read_bytes())

    run.attempt(f"{folder}/system.zmx", save)
    run.write_json(f"{folder}/summary.json", summary)
    return summary


# --------------------------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """The command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="connect, find the DLL, stop")
    parser.add_argument("--list", action="store_true", help="what the run does; no Zemax")
    parser.add_argument("--objectives", help="comma-separated keys (default: all)")
    parser.add_argument(
        "--media", help=f"comma-separated image-space media from {list(plan.MEDIA)} (default: all)"
    )
    parser.add_argument("--dll", help=f"the DLL's file name if it is not {plan.DLL_NAME}")
    return parser


def check(run: Run, wanted: str | None) -> int:
    """``--check``: licence, versions, the DLL and its parameter names."""
    LOG.info(
        "Connected: %s. Licence: %s.", software_versions(run.zos), run.zos.Application.LicenseStatus
    )
    try:
        chosen, loaded = find_dll(run, wanted)
    except DllNotLoaded as error:
        LOG.error("DLL NOT FOUND OR NOT LOADED:\n%s", error)
        return 1
    LOG.info("DLL %s loaded: surface type %s.", chosen, loaded["type_name"])
    LOG.info("  parameter headers: %s", loaded["parameter_headers"])
    LOG.info(
        "  f in Par %s, n in Par %s (%s).",
        loaded["parameter_columns"]["focal_length"],
        loaded["parameter_columns"]["index"],
        loaded["parameter_columns_found"],
    )
    spec = plan.all_objectives()[0]
    try:
        build_system(run, spec, "sample_air", chosen)
        ray = trace(run, [0.0], [0.0], [0.0], [0.5], "Image")[0]
    except Exception as error:  # noqa: BLE001
        LOG.error(
            "DLL LOADED BUT THE TEST SYSTEM COULD NOT BE TRACED: %s: %s",
            type(error).__name__,
            error,
        )
        return 1
    if ray["ErrorCode"]:
        LOG.error(
            "DLL LOADED BUT A RAY FAILS AT ITS SURFACE (error code %s). %s",
            ray["ErrorCode"],
            plan.DLL_RUN_HINT,
        )
        return 1
    LOG.info(
        "  one ray (%s, py 0.5) traced: image y %.3g mm, direction (%.6f, %.6f, %.6f).",
        spec.key,
        ray["Y"],
        ray["L"],
        ray["M"],
        ray["N"],
    )
    LOG.info("Nothing was written.")
    return 0


def run_all(run: Run, options: argparse.Namespace) -> dict[str, Any]:
    """Every objective and medium; the session summary."""
    specs = plan.select_objectives(options.objectives)
    media = plan.select_media(options.media)
    chosen, loaded = find_dll(run, options.dll)
    run.settings["dll"] = {"name": chosen, **loaded}
    LOG.info("DLL %s: parameters %s", chosen, loaded["parameter_headers"])
    results: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        for spec in specs:
            for medium in media:
                key = f"{spec.key}/{medium}"
                try:
                    results[key] = one_system(run, spec, medium, chosen, Path(temporary))
                except Exception as error:  # noqa: BLE001  (this system fails; the rest go on)
                    LOG.error("FAILED %s: %s: %s", key, type(error).__name__, error)
                    LOG.debug("%s", traceback.format_exc())
                    if isinstance(error, SystemFailed):
                        LOG.error("  %s", plan.DLL_RUN_HINT)
                    run.failed.append(f"{key}: {type(error).__name__}: {error}")
    for key, item in results.items():
        on_axis = plan.on_axis_rms_wavefront((item.get("first_order") or {}).get("fields", []))
        if on_axis is not None and on_axis > plan.ON_AXIS_WAVEFRONT_WARNING_WAVES:
            run.warn(
                f"{key}: on-axis RMS wavefront {on_axis:.3g} waves at the n f plane; an aplanatic "
                "surface focused there should be near 0, so the wave-optics exports are suspect"
            )
    return {
        key: {
            "consistency_ok": item["sine_condition"]["ok"],
            "near_axis_coma_ok": (item.get("near_axis_coma") or {}).get("ok"),
            "near_axis_osc": (item.get("near_axis_coma") or {}).get("osc_at_criterion_field"),
            "reads_n": ((item.get("parameter_response") or {}).get("index") or {}).get(
                "reads_parameter"
            ),
            "reads_f": ((item.get("parameter_response") or {}).get("focal_length") or {}).get(
                "reads_parameter"
            ),
            "focus_at_n_f": (item.get("focus") or {}).get("at_image_plane"),
            "real_marginal_crossing_mm": (item.get("focus") or {}).get(
                "real_marginal_crossing_from_image_mm"
            ),
            "edge_ray_na": item["sine_condition"]["edge_ray_na"],
            "effective_focal_length_mm": (item.get("first_order") or {}).get(
                "effective_focal_length_mm"
            ),
            "rms_wavefront_waves_by_field": [
                row.get("rms_wavefront_centroid_waves")
                for row in (item.get("first_order") or {}).get("fields", [])
            ],
        }
        for key, item in results.items()
    }


def main(argv: list[str] | None = None) -> int:
    """Run the command line; return the exit status (1 if anything failed)."""
    options = build_parser().parse_args(argv)
    start_logging()
    if options.list:
        specs = plan.select_objectives(options.objectives)
        print(plan.plan_text(specs, plan.select_media(options.media)))
        return 0
    zos, oss = connect()
    output = Path(tempfile.mkdtemp(prefix="objective_dll_"))
    settings = {
        "script": "objective_dll_reference.py",
        "issue": 5,
        "wavelength_um": plan.WAVELENGTH_UM,
        "pupil_heights": list(plan.PUPIL_HEIGHTS),
        "field_fractions": list(plan.FIELD_FRACTIONS),
        "options": vars(options),
    }
    run = Run(zos, oss, output, settings)
    try:
        if options.check:
            return check(run, options.dll)
        handler = add_file_log(output / "run.log")
        summary: dict[str, Any] = {}
        try:
            summary = run_all(run, options)
        except DllNotLoaded as error:
            run.fatal(f"DLL NOT FOUND OR NOT LOADED:\n{error}")
        finally:
            run.write_json("summary.json", {"notes": SYSTEM_NOTES, "systems": summary})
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
            LOG.info(
                "Summary (pass: consistency_ok and near_axis_coma_ok True, no FAILED lines; "
                "reads_n / reads_f say whether the DLL reads each parameter)"
            )
            for note in SYSTEM_NOTES:
                LOG.info("  note: %s", note)
            for key, item in summary.items():
                LOG.info("  %-50s %s", key, item)
            for step in run.failed:
                LOG.info("  FAILED: %s", step)
            LOG.removeHandler(handler)
            handler.close()
    finally:
        try:
            zos.disconnect()
        except Exception as error:  # noqa: BLE001
            LOG.info("disconnect: %s", error)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    # Zemax_reference_output is append-only ground truth: only a run with nothing failed goes there.
    destination = (
        plan.RUN_FOLDER / (plan.FAILED_FOLDER if run.failed else plan.OUTPUT_FOLDER) / stamp
    )
    for path in sorted(p for p in output.rglob("*") if p.is_file()):
        target = destination / path.relative_to(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    LOG.info("Written to %s", destination)
    return 1 if run.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
