# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Z2: RayCrafter's scattered rays traced one by one through each design in Zemax (issue #33).

Run by a person on the Windows PC that has OpticStudio (see ``RUN_ZEMAX_SCATTERING.md``)::

    uv run --script phantom_tools\\zemax\\z2_sequential_trace.py --list      # the plan, no Zemax
    uv run --script phantom_tools\\zemax\\z2_sequential_trace.py --check     # connect, check one design
    uv run --script phantom_tools\\zemax\\z2_sequential_trace.py --quick     # 2000 rays a design
    uv run --script phantom_tools\\zemax\\z2_sequential_trace.py             # every ray

For each design in ``zemax_runs/z2_sequential/inputs/`` (written on the Mac by
``z2_make_inputs.py``) it loads ``design.zmx``, turns ray aiming off (it plays no part in a
direct trace, and aiming at NA 0.95 could fail), reads back every surface (type, radius,
thickness, material, semi-diameter, aperture, and its index at the wavelength by the ``INDX``
operand), and traces every ray of ``rays.npz`` with the batch ray trace ``CreateDirectUnpol``:

- **Direct, real coordinates**: each ray is given as x, y, z (mm) and direction cosines L, M, N
  (not the normalised Hx, Hy, Px, Py of ``CreateNormUnpol``);
- **from surface 0**, the object surface, which ``design.zmx`` puts on RayCrafter's source plane,
  in the source gap's medium (the tissue for the Zinter designs, air for the paraxial one). The
  ray's coordinates are in that surface's frame, and Zemax carries it through the object gap to
  surface 1. A check traces two rays to surface 1 first and stops the design if they do not land
  where a straight run through the object gap puts them (``start_surface_check``);
- to the image surface. Each ray's ``ReadNextResult`` is kept as it is: error code (the kind of
  error, not its surface: 2 the ray missed a surface, 3 total internal reflection, as Z2's own
  output shows, see ``compare_sequential``), vignetting code (the first surface whose aperture
  stopped it; 0 for none; Zemax traces on past it) and x, y, z, L, M, N at the image surface (at
  the failing surface for a ray with an error), with the surface normal and the last value Zemax
  gives (intensity).

Glass: Zemax uses the glasses the file names. If it has no index for one (an old Ohara name, say),
that surface gets a model glass whose index at the wavelength is RayCrafter's (``manifest.json``),
with a warning; ``--glass model`` does that for every surface. Every index read back is written to
``system.json`` beside RayCrafter's.

Output, per design: ``zemax_runs/z2_sequential/Zemax_reference_output/<set>/<design>/`` with
``traced_rays.csv.gz`` (every ray, raw), ``system.json``, ``run.json`` and ``run.log``. A design
that fails goes to ``failed_runs/`` and the others still run; a design already done is skipped
(``--overwrite`` moves it to ``superseded/`` first). This script imports neither RayCrafter nor
evaluation.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import gzip
import hashlib
import json
import logging
import math
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any

import numpy as np

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from phantom_tools.zemax import z2_layout as layout  # noqa: E402
from phantom_tools.zemax.compare_sequential import (  # noqa: E402
    MISSED_SURFACE_CODE,
    TIR_CODE,
    error_surfaces,
    first_stopping_surface,
)
from phantom_tools.zemax.zemax_session import (  # noqa: E402
    LOG,
    Run,
    add_file_log,
    connect,
    plain_deep,
    scrub,
    software_versions,
    start_logging,
)

PER_SURFACE_NAME = layout.PER_SURFACE_NAME  # --quick: every ray at every surface
CHUNK_RAYS = 10_000  # rays per batch ray trace
WAVE_NUMBER = 1  # the .zmx has one wavelength
START_CHECK_TOLERANCE_MM = 1e-6
GLASS_MISSING_BELOW = 1.05  # an index read back below this (or none) means Zemax lacks the glass
INDEX_WARNING = 1e-5  # an index differing from RayCrafter's by more is a warning
# ReadNextResult of a direct unpolarised trace, as Z0's batch_trace probe read it (14 values)
RESULT_COLUMNS = (
    "ok",
    "ray_number",
    "error_code",
    "vignette_code",
    "x",
    "y",
    "z",
    "L",
    "M",
    "N",
    "normal_l",
    "normal_m",
    "normal_n",
    "intensity",
)
CSV_COLUMNS = ("ray_id", *RESULT_COLUMNS)


# --------------------------------------------------------------------------------------------
# Plan
# --------------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """The command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="connect, check one design, stop")
    parser.add_argument("--list", action="store_true", help="show what would be done; no Zemax")
    parser.add_argument(
        "--quick",
        action="store_true",
        help=f"{layout.QUICK_RAY_COUNT} rays of each, spread through its file",
    )
    parser.add_argument("--rays", type=int, help="N rays of each design, spread through its file")
    parser.add_argument("--designs", help=f"comma-separated, of {', '.join(layout.DESIGN_KEYS)}")
    parser.add_argument(
        "--glass",
        choices=("file", "model"),
        default="file",
        help="file: the file's glasses (a model glass only where Zemax lacks one); model: a "
        "model glass with RayCrafter's index on every surface",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="redo done designs (old output to superseded/)"
    )
    return parser


def plan(options: argparse.Namespace) -> tuple[list[str], str, int | None]:
    """(design keys, set name, ray limit or None for all)."""
    keys = options.designs.split(",") if options.designs else list(layout.DESIGN_KEYS)
    for key in keys:
        layout.design_by_key(key)
    if options.quick:
        limit: int | None = layout.QUICK_RAY_COUNT
        run_set = "quick"
    elif options.rays:
        limit, run_set = options.rays, f"rays{options.rays}"
    else:
        limit, run_set = None, "full"
    if options.glass == "model":
        run_set += "_model_glass"
    return keys, run_set, limit


def load_inputs(key: str, root: Path = layout.Z2_FOLDER) -> tuple[dict[str, Any], dict[str, Any]]:
    """A design's manifest and rays (checked against the manifest's hashes)."""
    folder = layout.inputs_folder(key, root)
    manifest = json.loads((folder / layout.MANIFEST_NAME).read_text(encoding="utf-8"))
    for name in (layout.ZMX_NAME, layout.RAYS_NAME):
        found = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        if found != manifest["sha256"][name]:
            raise ValueError(f"{key}/{name} is not the file the manifest was written with")
    with np.load(folder / layout.RAYS_NAME, allow_pickle=False) as data:
        rays = {name: np.asarray(data[name]) for name in ("ray_id", "x", "y", "z", "L", "M", "N")}
    return manifest, rays


def first_rays(rays: dict[str, np.ndarray], limit: int | None) -> dict[str, np.ndarray]:
    """The rays a run with this limit traces (``z2_layout.selected_rays``; all if None)."""
    chosen = layout.selected_rays(len(rays["ray_id"]), limit)
    return {name: values[chosen] for name, values in rays.items()}


def list_plan(options: argparse.Namespace, root: Path = layout.Z2_FOLDER) -> int:
    """Print what would be run; return the number of designs still to do."""
    keys, run_set, limit = plan(options)
    print(f"Set '{run_set}': {len(keys)} designs, {'all' if limit is None else limit} rays each")
    todo = 0
    for key in keys:
        try:
            manifest, rays = load_inputs(key, root)
            count = len(first_rays(rays, limit)["ray_id"])
            what = f"{count} rays, {manifest['design_name']!r}"
        except Exception as error:  # noqa: BLE001
            what = f"inputs unreadable: {error}"
        done = layout.is_done(key, run_set, root)
        state = ("done; will be redone" if options.overwrite else "done") if done else "to do"
        todo += (not done) or options.overwrite
        print(f"  {key}: {what}: {state}")
    print(f"{todo} of {len(keys)} designs to do")
    return todo


# --------------------------------------------------------------------------------------------
# Zemax
# --------------------------------------------------------------------------------------------


def operand(run: Run, name: str, int1: int = 0, int2: int = 0) -> float:
    """One merit-function operand's value, without adding it to the merit function."""
    kind = getattr(run.zos.ZOSAPI.Editors.MFE.MeritOperandType, name)
    return float(run.oss.MFE.GetOperandValue(kind, int1, int2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0))


def read_cell(getter: Any) -> Any:
    """A value of the editor, or why it could not be read."""
    try:
        value = getter()
        return value if isinstance(value, int | float | bool) else str(value)
    except Exception as error:  # noqa: BLE001
        return f"unreadable: {error}"


def read_surfaces(run: Run) -> list[dict[str, Any]]:
    """Every row of the Lens Data Editor, with its index at the wavelength (``INDX``)."""
    rows = []
    for number in range(int(run.oss.LDE.NumberOfSurfaces)):
        surface = run.oss.LDE.GetSurfaceAt(number)
        row: dict[str, Any] = {"surface": number}
        for key, attribute in (
            ("type", "TypeName"),
            ("comment", "Comment"),
            ("radius_mm", "Radius"),
            ("thickness_mm", "Thickness"),
            ("material", "Material"),
            ("semi_diameter_mm", "SemiDiameter"),
        ):
            row[key] = read_cell(lambda attribute=attribute: getattr(surface, attribute))
        row["aperture_type"] = read_cell(lambda: surface.ApertureData.CurrentType)
        row["index"] = read_cell(lambda number=number: operand(run, "INDX", number, WAVE_NUMBER))
        rows.append(row)
    return rows


def index_lacking(row: dict[str, Any]) -> bool:
    """Whether Zemax has no index for a surface's glass."""
    index = row["index"]
    return not isinstance(index, float) or not math.isfinite(index) or index < GLASS_MISSING_BELOW


def apply_model_glass(run: Run, number: int, glass: dict[str, float]) -> None:
    """Give surface ``number`` a model glass (a Material Model solve), as Z1's scene does."""
    cell = run.oss.LDE.GetSurfaceAt(number).MaterialCell
    solve = cell.CreateSolveType(run.zos.ZOSAPI.Editors.SolveType.MaterialModel)
    model = solve._S_MaterialModel  # noqa: SLF001  (the ZOS-API's name for the solve's data)
    model.IndexNd, model.AbbeVd, model.dPgF = glass["nd"], glass["vd"], glass["dpgf"]
    cell.SetSolveData(solve)


def set_glasses(run: Run, manifest: dict[str, Any], mode: str) -> list[dict[str, Any]]:
    """Give model glasses where needed (``--glass``); return what was changed."""
    changed = []
    rows = read_surfaces(run)
    for row, ours in zip(rows, manifest["surfaces"]):
        glass = ours.get("model_glass_fallback")
        if glass is None:
            continue
        if mode == "model" or (row["surface"] != 0 and index_lacking(row)):
            apply_model_glass(run, row["surface"], glass)
            changed.append(
                {"surface": row["surface"], "material_in_file": row["material"], **glass}
            )
    if changed and mode == "file":
        run.warn(
            "Zemax had no index for the glass of surfaces "
            f"{[item['surface'] for item in changed]}: a model glass with RayCrafter's index "
            "stands in"
        )
    return changed


def check_system(run: Run, manifest: dict[str, Any], rows: list[dict[str, Any]]) -> dict:
    """Compare what Zemax read with the manifest; fatal if the system is not the one meant."""
    if len(rows) != len(manifest["surfaces"]):
        run.fatal(f"Zemax has {len(rows)} surfaces, the manifest {len(manifest['surfaces'])}")
        return {}
    wavelength = read_cell(
        lambda: float(run.oss.SystemData.Wavelengths.GetWavelength(WAVE_NUMBER).Wavelength)
    )
    if not isinstance(wavelength, float) or abs(wavelength - manifest["wavelength_um"]) > 1e-9:
        run.fatal(f"wavelength {wavelength} um, the manifest {manifest['wavelength_um']} um")
    differences = []
    for row, ours in zip(rows, manifest["surfaces"]):
        if row["surface"] == 0 and index_lacking(row):
            # INDX may not report the object space; the object glass is then taken as written
            run.warn(
                f"INDX gave {row['index']!r} for the object surface: RayCrafter's index "
                f"{ours['index_after']} is assumed for it"
            )
            row["index_assumed_from_raycrafter"] = True
            row["index"] = ours["index_after"]
        if ours.get("model_glass_fallback") is not None and index_lacking(row):
            run.fatal(f"surface {row['surface']}: no index for {row['material']!r}")
            continue
        if not isinstance(row["index"], float):
            continue
        difference = row["index"] - ours["index_after"]
        row["raycrafter_index"] = ours["index_after"]
        row["index_difference"] = difference
        if abs(difference) > INDEX_WARNING:
            differences.append(row["surface"])
    if differences:
        run.warn(f"indices differ from RayCrafter's by over {INDEX_WARNING} at {differences}")
    return {"wavelength_um": wavelength, "index_differs_at": differences}


def set_ray_aiming_off(run: Run) -> dict[str, str]:
    """Ray aiming off (a direct trace does not use it, so a failure here is only a warning);
    before and after."""
    try:
        aiming = run.oss.SystemData.RayAiming
        before = str(aiming.RayAiming)
        aiming.RayAiming = run.zos.ZOSAPI.SystemData.RayAimingMethod.Off
        return {"before": before, "after": str(aiming.RayAiming)}
    except Exception as error:  # noqa: BLE001
        run.warn(f"ray aiming could not be turned off: {error}")
        return {"error": str(error)}


def trace_direct(
    run: Run, rays: dict[str, np.ndarray], to_surface: int, start_surface: int = 0
) -> list[tuple]:
    """``CreateDirectUnpol`` from ``start_surface`` to ``to_surface``, in chunks; each ray's
    ``ReadNextResult`` as it is (14 values)."""
    kind = run.zos.ZOSAPI.Tools.RayTrace.RaysType.Real
    results: list[tuple] = []
    count = len(rays["x"])
    for first in range(0, count, CHUNK_RAYS):
        last = min(first + CHUNK_RAYS, count)
        tool = run.oss.Tools.OpenBatchRayTrace()
        try:
            batch = tool.CreateDirectUnpol(last - first, kind, start_surface, to_surface)
            for number in range(first, last):
                added = batch.AddRay(
                    WAVE_NUMBER,
                    float(rays["x"][number]),
                    float(rays["y"][number]),
                    float(rays["z"][number]),
                    float(rays["L"][number]),
                    float(rays["M"][number]),
                    float(rays["N"][number]),
                )
                if added is False:
                    raise RuntimeError(f"AddRay refused ray {number}")
            if tool.RunAndWaitForCompletion() is False:
                raise RuntimeError(f"rays {first} to {last}: the batch ray trace did not complete")
            batch.StartReadingResults()
            chunk = []
            for _ in range(first, last):
                reply = tuple(batch.ReadNextResult())
                if len(reply) != len(RESULT_COLUMNS):
                    raise RuntimeError(f"ReadNextResult gave {len(reply)} values: {reply}")
                # ``ok`` is ReadNextResult's own return: a result was read (Z0's probe: True, with
                # the error and vignetting codes given separately), not "traced without error"
                if not reply[0]:
                    raise RuntimeError(
                        f"ReadNextResult read no result for ray {first + len(chunk)}"
                    )
                chunk.append(reply)
            # Zemax numbers the rays of each batch in the order they were added
            numbers = np.array([reply[1] for reply in chunk])
            if numbers.size and not np.all(np.diff(numbers) == 1):
                raise RuntimeError(f"rays {first} to {last}: results not one per ray, in order")
            results += chunk
        finally:
            tool.Close()
    return results


def start_surface_check(run: Run, manifest: dict[str, Any]) -> dict[str, Any]:
    """Two rays from surface 0 to surface 1 must land where a straight run through the object gap
    puts them: that the rays start on surface 0, in its frame, and cross its gap. Surface 1 is
    flat in Z2's designs (the coverslip's front, or a paraxial lens)."""
    gap_mm = manifest["object_gap_mm"]
    rays = {
        "x": np.array([0.0, 0.1]),
        "y": np.array([0.0, -0.05]),
        "z": np.zeros(2),
        "L": np.array([0.0, 0.3]),
        "M": np.array([0.0, 0.2]),
    }
    rays["N"] = np.sqrt(1.0 - rays["L"] ** 2 - rays["M"] ** 2)
    replies = trace_direct(run, rays, to_surface=1)
    found = []
    for number, reply in enumerate(replies):
        row = dict(zip(RESULT_COLUMNS, reply))
        expected_x = rays["x"][number] + gap_mm * rays["L"][number] / rays["N"][number]
        expected_y = rays["y"][number] + gap_mm * rays["M"][number] / rays["N"][number]
        error = max(abs(row["x"] - expected_x), abs(row["y"] - expected_y))
        found.append({**row, "expected_x": expected_x, "expected_y": expected_y, "miss_mm": error})
        if row["error_code"] != 0 or error > START_CHECK_TOLERANCE_MM:
            run.fatal(
                f"start-surface check: ray {number} landed at ({row['x']}, {row['y']}) with "
                f"error {row['error_code']}, expected ({expected_x}, {expected_y})"
            )
    return {"object_gap_mm": gap_mm, "rays": found}


def open_design(run: Run, manifest: dict[str, Any], zmx: Path) -> dict[str, Any]:
    """Load the design, set it up and check it; return what was read."""
    run.oss.load(str(zmx))
    if int(run.oss.LDE.NumberOfSurfaces) < 3:
        raise RuntimeError(f"Zemax did not load {zmx.name}: it has no surfaces")
    system: dict[str, Any] = {"ray_aiming": set_ray_aiming_off(run)}
    system["glasses_replaced"] = set_glasses(run, manifest, run.settings["glass"])
    run.oss.update_status()
    system["surfaces"] = read_surfaces(run)
    system["checks"] = check_system(run, manifest, system["surfaces"])
    system["start_surface_check"] = start_surface_check(run, manifest)
    return system


def write_traced(path: Path, ray_ids: np.ndarray, replies: list[tuple]) -> None:
    """Every ray's raw result as compressed CSV (``CSV_COLUMNS``; floats as Python writes them)."""
    with gzip.open(path, "wt", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(CSV_COLUMNS)
        for ray_id, reply in zip(ray_ids, replies):
            writer.writerow([int(ray_id), *(csv_text(value) for value in reply)])


def csv_text(value: Any) -> str:
    """A result value as CSV text: True/False, an integer, or a float as Python writes it."""
    if isinstance(value, bool | np.bool_):
        return str(bool(value))
    if isinstance(value, int | np.integer):
        return str(int(value))
    return repr(float(value))


def summary_of(replies: list[tuple]) -> dict[str, Any]:
    """Counts of errors and vignetting, for the log and ``run.json``."""
    rows = np.array([reply[1:4] for reply in replies], dtype=float).reshape(-1, 3)
    ok = np.array([bool(reply[0]) for reply in replies])
    errors = rows[:, 1]
    vignetted = rows[:, 2]
    return {
        "rays": len(replies),
        "not_ok": int((~ok).sum()),
        "error_missed": int((errors == MISSED_SURFACE_CODE).sum()),
        "error_tir": int((errors == TIR_CODE).sum()),
        "vignetted": int((vignetted > 0).sum()),
        "clear": int(((errors == 0) & (vignetted == 0)).sum()),
    }


def trace_design(run: Run, key: str, limit: int | None, work: Path) -> dict[str, Any]:
    """Load, check and trace one design; write its files into ``run.output``."""
    manifest, rays = load_inputs(key)
    rays = first_rays(rays, limit)
    zmx = work / layout.ZMX_NAME  # a copy outside Dropbox, which may hold the original open
    shutil.copyfile(layout.inputs_folder(key) / layout.ZMX_NAME, zmx)
    started = time.monotonic()
    system = open_design(run, manifest, zmx)
    run.write_json(layout.SYSTEM_NAME, system)
    if run.failed:
        return {}
    image = manifest["image_surface"]
    if int(run.oss.LDE.NumberOfSurfaces) - 1 != image:
        run.fatal(f"the image is surface {int(run.oss.LDE.NumberOfSurfaces) - 1}, not {image}")
        return {}
    LOG.info("   tracing %d rays from surface 0 to %d", len(rays["x"]), image)
    traced_at = time.monotonic()
    replies = trace_direct(run, rays, to_surface=image, start_surface=manifest["start_surface"])
    trace_seconds = time.monotonic() - traced_at
    write_traced(run.path(layout.TRACED_NAME), rays["ray_id"], replies)
    summary = {**summary_of(replies), "trace_seconds": round(trace_seconds, 2)}
    if summary["rays"] != len(rays["x"]):
        run.fatal(f"read {summary['rays']} results for {len(rays['x'])} rays")
    quick = limit is not None and limit <= layout.QUICK_RAY_COUNT
    chosen = rays_to_trace_each_surface(rays, replies, quick)
    if chosen["x"].size:
        LOG.info(
            "   tracing %s (%d rays) to each of surfaces 1 to %d",
            "the same rays" if quick else "the rays with an error and no vignetting",
            chosen["x"].size,
            image,
        )
        try:
            trace_every_surface(run, chosen, image, manifest["start_surface"])
        except Exception as error:  # noqa: BLE001  (extra data; the main result is kept)
            run.warn(f"the per-surface trace failed: {type(error).__name__}: {error}")
    # After the per-surface trace, so that rays stopped by an error are placed as compare does.
    try:
        summary["surface_agreement"] = surface_agreement(
            key, rays["ray_id"], replies, run.output / PER_SURFACE_NAME
        )
        agreement = summary["surface_agreement"]
        LOG.info(
            "   first stopping surface as RayCrafter's: %.4f%% (%d rays differ) %s",
            100 * agreement["fraction"],
            agreement["differing"],
            agreement["most_common"] or "",
        )
    except Exception as error:  # noqa: BLE001  (a check only; the comparison does it again)
        run.warn(f"the surface check could not be made: {error}")
    LOG.info(
        "   %d rays: %d clear, %d vignetted, %d missed a surface, %d TIR (%.1f s)",
        summary["rays"],
        summary["clear"],
        summary["vignetted"],
        summary["error_missed"],
        summary["error_tir"],
        time.monotonic() - started,
    )
    return {"manifest_sha256": manifest["sha256"], **summary}


def rays_to_trace_each_surface(
    rays: dict[str, np.ndarray], replies: list[tuple], quick: bool
) -> dict[str, np.ndarray]:
    """The rays to trace to each surface: all of a quick set's; otherwise those with an error and
    no vignetting, the only ones whose stopping surface the trace to the image does not give
    (the error code is the kind of error, not its surface: ``compare_sequential``)."""
    if quick:
        return rays
    codes = np.array([reply[2:4] for reply in replies], dtype=int).reshape(-1, 2)
    unplaced = (codes[:, 0] != 0) & (codes[:, 1] == 0)
    return {name: values[unplaced] for name, values in rays.items()}


def surface_agreement(
    key: str, ray_ids: np.ndarray, replies: list[tuple], per_surface: Path | None = None
) -> dict[str, Any]:
    """How often Zemax's first stopping surface is RayCrafter's ``first_lost_surface``
    (``raycrafter_fates.npz``), with the most common differences: a first look on the Zemax PC."""
    with np.load(layout.inputs_folder(key) / layout.RAYCRAFTER_NAME, allow_pickle=False) as data:
        ours = np.asarray(data["first_lost_surface"])[ray_ids]
    codes = np.array([reply[2:4] for reply in replies], dtype=int).reshape(-1, 2)
    errors = (
        error_surfaces(per_surface, np.asarray(ray_ids), codes[:, 0])
        if per_surface is not None
        else None
    )
    theirs, _ = first_stopping_surface(codes[:, 0], codes[:, 1], errors)
    differ = ours != theirs
    pairs: dict[str, int] = {}
    for raycrafter, zemax in zip(ours[differ].tolist(), theirs[differ].tolist()):
        name = f"RayCrafter {raycrafter} / Zemax {zemax}"
        pairs[name] = pairs.get(name, 0) + 1
    common = sorted(pairs.items(), key=lambda item: -item[1])[:5]
    return {
        "fraction": float(1.0 - differ.mean()) if differ.size else float("nan"),
        "differing": int(differ.sum()),
        "most_common": dict(common),
    }


def trace_every_surface(run: Run, rays: dict[str, np.ndarray], image: int, start: int) -> None:
    """Trace the rays to each surface in turn and keep x, y, z, L, M, N and the codes there
    (``per_surface.npz``, arrays of surfaces x rays; surface 0 is the start), so that a
    disagreement can be followed surface by surface after the licence ends."""
    surfaces = list(range(start + 1, image + 1))
    columns = {name: [] for name in ("error_code", "vignette_code", "x", "y", "z", "L", "M", "N")}
    for surface in surfaces:
        replies = trace_direct(run, rays, to_surface=surface, start_surface=start)
        rows = {
            name: [dict(zip(RESULT_COLUMNS, reply))[name] for reply in replies] for name in columns
        }
        for name in columns:
            columns[name].append(rows[name])
    np.savez_compressed(
        run.path(PER_SURFACE_NAME),
        ray_id=rays["ray_id"],
        surface=np.array(surfaces),
        **{name: np.array(values) for name, values in columns.items()},
    )


def copy_output(source: Path, destination: Path, names: set[str], attempts: int = 20) -> None:
    """Copy the files named into the repository, waiting for any that Dropbox holds open.
    ``run.json`` goes last: a folder without it is not done (``z2_layout.is_done``)."""
    for name in sorted(names, key=lambda name: (name == "run.json", name)):
        path = source / name
        if not path.is_file():
            continue
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(1, attempts + 1):
            try:
                shutil.copyfile(path, target)
                break
            except OSError:
                if attempt == attempts:
                    raise
                time.sleep(0.5)


def run_design(
    zos: Any, oss: Any, options: argparse.Namespace, key: str, run_set: str, limit, stamp: str
) -> dict[str, Any] | None:
    """One design in a temporary folder, copied on; its summary, or None if it failed."""
    destination = layout.output_folder(key, run_set)
    if layout.is_done(key, run_set):
        if not options.overwrite:
            LOG.info("skip %s (done)", key)
            return {"skipped": True}
        aside = layout.superseded_folder(key, run_set, stamp)
        aside.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(destination), str(aside))
        LOG.info("%s: the earlier run is now in %s", key, scrub(str(aside)))
    settings = {"design": key, "set": run_set, "ray_limit": limit, "glass": options.glass}
    # Not a TemporaryDirectory: if copying into Dropbox fails, the output is kept and named
    work = Path(tempfile.mkdtemp(prefix=f"z2_{key}_"))
    output = work / "output"
    output.mkdir()
    handler = add_file_log(output / "run.log")
    run = Run(zos, oss, output, settings)
    started = time.monotonic()
    LOG.info("== %s", key)
    try:
        summary = run.attempt("load, check and trace", lambda: trace_design(run, key, limit, work))
        run.write_json(
            "run.json",
            {
                "date": datetime.date.today().isoformat(),
                "seconds": round(time.monotonic() - started, 1),
                "versions": software_versions(zos),
                "settings": settings,
                "summary": summary,
                "failed_steps": run.failed,
                "warnings": run.warnings,
                "complete": not run.failed,
                "written": run.written,
            },
        )
    finally:
        LOG.removeHandler(handler)
        handler.close()
    target = destination if not run.failed else layout.failed_folder(key, run_set, stamp)
    try:
        copy_output(output, target, set(run.written) | {"run.log"})
    except Exception as error:  # noqa: BLE001  (a Dropbox lock must not lose the data)
        LOG.error(
            "   FAILED to copy the output to %s: %s. It is kept in %s",
            scrub(str(target)),
            error,
            work / "output",
        )
        return None
    shutil.rmtree(work, ignore_errors=True)
    if run.failed:
        LOG.error("   FAILED: %s (kept in %s)", run.failed, scrub(str(target)))
        return None
    return summary


def check_only(options: argparse.Namespace) -> int:
    """Connect, load the first design, run its start-surface check; write nothing."""
    keys, _, _ = plan(options)
    zos, oss = connect()
    status = 0
    sessions = layout.sessions_folder()
    sessions.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_path = sessions / f"check_{stamp}.log"
    handler = add_file_log(log_path)
    try:
        LOG.info(
            "Connected: %s. Licence: %s.", software_versions(zos), zos.Application.LicenseStatus
        )
        manifest, _ = load_inputs(keys[0])
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
            run = Run(zos, oss, Path(temporary), {"glass": options.glass})
            zmx = Path(temporary) / layout.ZMX_NAME
            shutil.copyfile(layout.inputs_folder(keys[0]) / layout.ZMX_NAME, zmx)
            system = run.attempt("open and check", lambda: open_design(run, manifest, zmx))
        if run.failed or system is None:
            LOG.error("%s: FAILED %s", keys[0], run.failed)
            status = 1
        else:
            LOG.info(
                "%s: %d surfaces, ray aiming %s, start-surface check ok, warnings %s. "
                "Nothing but the log was written.",
                keys[0],
                len(system["surfaces"]),
                system["ray_aiming"],
                run.warnings or "none",
            )
    finally:
        LOG.info("The check's log (with any traceback) is %s", scrub(str(log_path)))
        LOG.removeHandler(handler)
        handler.close()
        zos.disconnect()
    return status


def main(argv: list[str] | None = None) -> int:
    """Run the command line; return 1 if any design failed."""
    options = build_parser().parse_args(argv)
    start_logging()
    if options.list:
        list_plan(options)
        return 0
    if options.check:
        return check_only(options)
    keys, run_set, limit = plan(options)
    todo = [key for key in keys if options.overwrite or not layout.is_done(key, run_set)]
    if not todo:
        LOG.info("Everything in set '%s' has been run (use --overwrite to redo).", run_set)
        return 0
    zos, oss = connect()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    sessions = layout.sessions_folder()
    sessions.mkdir(parents=True, exist_ok=True)
    handler = add_file_log(sessions / f"{run_set}_{stamp}.log")
    failures: list[str] = []
    session: dict[str, Any] = {"options": plain_deep(vars(options)), "designs": {}}
    started = time.monotonic()
    try:
        LOG.info("%s; set '%s', %d designs", software_versions(zos), run_set, len(todo))
        for key in keys:
            try:
                summary = run_design(zos, oss, options, key, run_set, limit, stamp)
            except Exception as error:  # noqa: BLE001  (one design must not end the session)
                LOG.error("FAILED %s: %s: %s", key, type(error).__name__, error)
                LOG.debug("%s", traceback.format_exc())
                summary = None
            session["designs"][key] = summary
            if summary is None:
                failures.append(key)
        LOG.info(
            "Designs: %d. Failed: %d. %.0f s in all.",
            len(keys),
            len(failures),
            time.monotonic() - started,
        )
        for failure in failures:
            LOG.info("  FAILED: %s", failure)
    finally:
        LOG.removeHandler(handler)
        handler.close()
        try:
            zos.disconnect()
        except Exception as error:  # noqa: BLE001
            LOG.info("disconnect: %s", error)
    session["failed"] = failures
    (sessions / f"{run_set}_{stamp}.json").write_text(
        json.dumps(plain_deep(session), indent=1) + "\n", encoding="utf-8"
    )
    return 1 if failures else 0


if __name__ == "__main__":
    logging.getLogger().setLevel(logging.WARNING)
    raise SystemExit(main())
