# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Z3: Zinter & Levene's whole system in OpticStudio's non-sequential mode, by script (issue #34).

Run by a person on the Windows PC that has OpticStudio (``RUN_ZEMAX_SCATTERING.md``)::

    uv run --script phantom_tools\\zemax\\z3_end_to_end.py --check          # connect, stop
    uv run --script phantom_tools\\zemax\\z3_end_to_end.py --quick --list   # the plan, no Zemax
    uv run --script phantom_tools\\zemax\\z3_end_to_end.py --quick          # a few minutes
    uv run --script phantom_tools\\zemax\\z3_end_to_end.py                  # the grid
    uv run --script phantom_tools\\zemax\\z3_end_to_end.py --cathode square # the 5 x 5 mm cathode

The scene (``z3_scene.py``) is Z1's sample (l_s 97.9 µm, or the paper's 48.95 or 73.43 with
``--scattering-length``; g 0.9254, n 1.335, 0.1 mm N-BK7 coverslip,
water) with, behind the water, the Olympus 20x objective, the dichroic's clear aperture, Lens 1,
Lens 2, the H7422 recess and the photocathode, all from ``zemax_runs/z3_end_to_end/geometry.json``
(written from RayCrafter's WP5 designs by ``z3_geometry.py``). The objective is in focus on the
emitter at each depth, as in WP5. The trace is ``no_fresnel`` (Split NSC Rays and Use Polarization
off): RayCrafter's objective and collection path are geometric, with no surface loss.

Which places a ray reaches (OFA, OBA, dichroic, Lens 1, Lens 2, the recess, the photocathode) is
decided from its path by the sequential test of ``z3_sequence.py``. Each run writes, in
``zemax_runs/z3_end_to_end/Zemax_reference_output/<set>/<configuration>/depth_<d>um/``:

- ``meta.json``: the share of the emitted power at each place with its standard error, the losses
  by surface, the geometry and every setting as read back;
- ``rays.npz``: each saved ray's number, how far it got, its power and its crossings of the OFA,
  the OBA and the dichroic plane (x, y, L, M, N);
- ``segments.npz``: every saved ray's segments from the water on (the raw data: the places can be
  recomputed from it without Zemax);
- ``scene.zmx``, ``run.json`` and ``run.log``.

The ZRD (saved with a filter: only rays that enter the objective) is deleted after reading unless
``--zrd-dir`` is given. A failed run goes to ``failed_runs/`` and the others go on; a run already
done is skipped. This script imports neither RayCrafter nor evaluation.
"""

from __future__ import annotations

import argparse
import datetime
import json
import logging
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from phantom_tools.zemax import scatter_layout as z1_layout  # noqa: E402
from phantom_tools.zemax import scatter_scene as scene  # noqa: E402
from phantom_tools.zemax import z3_layout as layout  # noqa: E402
from phantom_tools.zemax import z3_scene, z3_sequence, z3_zrd  # noqa: E402
from phantom_tools.zemax.scatter_trace import (  # noqa: E402
    ZRD_FORMATS,
    ZrdSource,
    detector_flux,
    trace_scene,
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

OBA_MISSING_LIMIT = 1e-3  # an OBA share below this means the scene is broken (it is 0.1 to 0.2)
UNACCOUNTED_POWER_LIMIT = 1e-3  # with no ZRD filter: emitted power not at any ray's end
ERROR_POWER_LIMIT = 1e-3  # rays with errors, as a share of the emitted power
# Rays on which Zemax's square detector and the test on the paths may disagree, as a share of those
# in the square: only rays within rounding of its edge can (the ZRD may hold single precision)
SQUARE_DISAGREEMENT_LIMIT = 1e-3
SQUARE_FLUX_NOTE = (
    "photocathode_detector_flux_w counts every ray landing in the square, including rays that did "
    "not pass every surface in order (up to about 0.5 points of the emitted light, Optimised at "
    "1000 um), so it reads above the Detector share and is a lower-bound check only"
)
PRINTED_PLACES = ("OFA", "OBA", "Dichroic", "Lens 1", "Lens 2", "Detector")


def parse_numbers(text: str, kind: type) -> tuple:
    """``"0,200"`` (or ``"0 200"``, as PowerShell passes an unquoted list) as ``(0, 200)``."""
    return tuple(kind(part) for part in text.replace(",", " ").split())


def parse_hg_parameters(text: str | None) -> dict[int, float] | None:
    """``"0=1.0,1=0.9254"`` as ``{0: 1.0, 1: 0.9254}``."""
    if not text:
        return None
    pairs = (part.split("=") for part in text.split(",") if part.strip())
    return {int(position): float(value) for position, value in pairs}


def build_parser() -> argparse.ArgumentParser:
    """The command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="only connect and print versions")
    parser.add_argument("--list", action="store_true", help="show what would be done; no Zemax")
    parser.add_argument(
        "--quick",
        action="store_true",
        help=f"a short first run: {layout.QUICK_RAY_COUNT} rays, depths "
        f"{list(layout.QUICK_DEPTHS_UM)} µm; ends with the projected time of the full grid",
    )
    parser.add_argument(
        "--configs",
        help="configurations, e.g. optimised,lens_2_only (the default), or 'all' for the five "
        f"of Fig. 6c ({', '.join(layout.CONFIGURATIONS)})",
    )
    parser.add_argument(
        "--cathode",
        choices=layout.CATHODES,
        default=layout.DEFAULT_CATHODE,
        help="the photocathode: round (default; Ø5, and Ø21 for HC125) or square, the paper's 5 x 5 "
        "mm, for the four layouts with the H7422 (all four unless --configs names some), in sets "
        "of their own (e.g. full_square)",
    )
    parser.add_argument("--depths", help="depths in um, e.g. 0,400 (default: 0 to 1000 by 200)")
    parser.add_argument(
        "--scattering-length",
        type=int,
        choices=sorted(layout.SCATTERING_LENGTHS_UM),
        default=layout.DEFAULT_NOMINAL_L_S,
        help="the paper's phantom, by its nominal l_s in um (default 100, which is 97.9); 50 and "
        "75 write to sets of their own (e.g. full_ls50) and print no RayCrafter values",
    )
    parser.add_argument("--rays", type=int, help=f"analysis rays (default {layout.FULL_RAY_COUNT})")
    parser.add_argument("--seed", type=int, default=1, help="random seed of the ray trace")
    parser.add_argument("--cores", type=int, help="processor cores (default: Zemax's)")
    parser.add_argument("--sampling", choices=["Sobol", "Random"], default="Sobol")
    parser.add_argument("--max-segments", type=int, default=100_000)
    parser.add_argument("--zrd-format", choices=ZRD_FORMATS, default="CompressedFullData")
    parser.add_argument(
        "--zrd-filter",
        default="auto",
        help="'auto' (save only rays that hit the objective's first two pieces of glass), 'none', "
        "or a filter string",
    )
    parser.add_argument(
        "--zrd-reader",
        choices=["auto", "block", "properties"],
        default="auto",
        help="auto: the compiled reader, and the Python one (properties) if that fails while "
        "compiling or reading; properties: Python only (slower; the manual fallback)",
    )
    parser.add_argument(
        "--zrd-dir",
        type=Path,
        help="keep the scenes and ZRD files in this folder, outside Dropbox (default: a temporary "
        "folder, deleted after reading)",
    )
    parser.add_argument("--no-segments", action="store_true", help="do not write segments.npz")
    parser.add_argument(
        "--water-top",
        choices=["absorbing", "open"],
        default="absorbing",
        help="the water's top and sides beyond the objective's front face (default absorbing, as "
        "RayCrafter loses that light)",
    )
    parser.add_argument("--tissue-top-face", type=int, default=2, help="(Z0: 2, the Back Face)")
    parser.add_argument("--hg-dll")
    parser.add_argument("--hg-parameters")
    parser.add_argument("--hg-parameter-base", type=int, choices=[0, 1])
    parser.add_argument("--accept-unverified", action="store_true")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="run points that already have output again (the old output goes to superseded/)",
    )
    parser.add_argument(
        "--geometry", type=Path, help="default: geometry.json, or geometry_square.json"
    )
    return parser


def plan(options: argparse.Namespace) -> tuple[list[layout.GridPoint], str, int]:
    """The grid points, the set name and the ray count the options ask for."""
    if options.configs == "all":
        configurations = tuple(layout.configurations_with(options.cathode))
    elif options.configs:
        # commas or spaces: PowerShell passes an unquoted a,b,c as "a b c"
        configurations = tuple(options.configs.replace(",", " ").split())
    else:
        configurations = layout.default_configurations(options.cathode)
    depths = (
        parse_numbers(options.depths, int)
        if options.depths
        else (layout.QUICK_DEPTHS_UM if options.quick else layout.DEPTHS_UM)
    )
    rays = options.rays or (layout.QUICK_RAY_COUNT if options.quick else layout.FULL_RAY_COUNT)
    run_set = layout.set_name(rays, options.quick, options.scattering_length, options.cathode)
    return layout.grid_points(configurations, depths, options.cathode), run_set, rays


def zrd_filter_text(options: argparse.Namespace, configuration: dict) -> str | None:
    """The ZRD save filter (None: every ray)."""
    if options.zrd_filter == "none":
        return None
    if options.zrd_filter == "auto":
        return "|".join(f"H{number}" for number in z3_scene.zrd_filter_objects(configuration))
    return options.zrd_filter


def list_plan(options: argparse.Namespace, root: Path = layout.Z3_FOLDER) -> int:
    """Print what would be run and what is already done; return the number still to do."""
    points, run_set, rays = plan(options)
    print(f"Set '{run_set}': {rays} rays per run, {len(points)} runs, l_s "
          f"{layout.SCATTERING_LENGTH_UM} µm, mode {layout.MODE}, in")  # fmt: skip
    print(f"  {layout.set_folder(run_set, root)}")
    if options.cathode == "square":
        print("  Photocathode: the 5 x 5 mm square (HC125 has its own round one: not in this set)")
    todo = 0
    for point in points:
        done = layout.is_done(point, run_set, root)
        state = "done (use --overwrite to redo)" if done else "to do"
        if done and options.overwrite:
            state = "done; will be moved to superseded/ and redone"
        todo += (not done) or options.overwrite
        print(f"  {point.configuration:12s} depth {point.depth_um:4d} µm   {state}")
    print(f"{todo} of {len(points)} runs to do.")
    return todo


def settings_of(options: argparse.Namespace, point: layout.GridPoint, rays: int) -> dict[str, Any]:
    """Every setting of one run, for ``run.json``."""
    return {
        "script": "z3_end_to_end.py",
        "point": {
            "configuration": point.configuration,
            "design": layout.configurations_with(options.cathode)[point.configuration],
            "depth_um": point.depth_um,
            "scattering_length_um": layout.SCATTERING_LENGTH_UM,
        },
        "rays": rays,
        "mode": layout.MODE,
        "nsc_requested": {"SplitNSCRays": False, "UsePolarization": False, "ScatterNSCRays": True},
        "raycrafter_equivalent": "fresnel=False in the sample; geometric objective and path",
        **{
            key: value
            for key, value in vars(options).items()
            if key not in ("check", "list", "index_overrides")
        },
        "hg_parameters": parse_hg_parameters(options.hg_parameters),
        "index_overrides": getattr(options, "index_overrides", {}),
    }


def read_rays(
    source_open: Any, first_object: int, reader: str, surfaces: list, record: tuple[int, ...]
) -> dict[str, Any]:
    """Read the ZRD and follow every saved ray (``z3_sequence``); return arrays and counts.

    ``auto`` reads with the compiled reader and, if anything fails (compiling, the first block or a
    later one), reads the whole ZRD again with the Python one, with a warning.
    """
    order = z3_zrd.READERS if reader == "auto" else (reader,)
    for number, name in enumerate(order):
        try:
            return _read_rays_with(name, source_open, first_object, surfaces, record)
        except Exception as error:  # noqa: BLE001  (pythonnet raises many kinds)
            if number == len(order) - 1:
                raise
            LOG.warning(
                "   the %s ZRD reader failed (%s); reading again with the next", name, error
            )
    raise AssertionError("unreachable")


def _read_rays_with(
    reader_used: str, source_open: Any, first_object: int, surfaces: list, record: tuple[int, ...]
) -> dict[str, Any]:
    """``read_rays`` with one reader."""
    iterator = z3_zrd.blocks(source_open, first_object, reader_used)
    rays: dict[str, list] = {"ray_number": [], "progress": [], "power": []}
    crossings: dict[int, list] = {number: [] for number in record}
    raw: dict[str, list] = {name: [] for name in ("ray_number", *z3_zrd.PER_KEPT_INT[1:],
                                                  *z3_zrd.PER_KEPT_FLOAT)}  # fmt: skip
    counts = {"rays_read": 0, "segments_read": 0, "max_segments_in_ray": 0, "kept_segments": 0,
              "segments_with_errors": 0, "power_of_rays_with_errors_w": 0.0,
              "power_at_start_w": 0.0, "power_at_end_w": 0.0}  # fmt: skip
    ray_counts: list[np.ndarray] = []
    for block in iterator:
        counts["rays_read"] += int(block.ray_number.size)
        counts["segments_read"] += int(block.ray_read.sum())
        counts["max_segments_in_ray"] = max(
            counts["max_segments_in_ray"], int(block.ray_count.max())
        )
        counts["kept_segments"] += int(block.kept_ray.size)
        counts["power_at_start_w"] += float(block.ray_start_w.sum())
        counts["power_at_end_w"] += float(block.ray_end_w.sum())
        ray_counts.append(block.ray_count)
        columns = {name: getattr(block, name) for name in z3_zrd.PER_KEPT_FLOAT}
        columns["hit_object"] = block.hit_object
        found = z3_sequence.follow_all(block.kept_ray, columns, surfaces, record)
        rays["ray_number"].append(block.ray_number[found.ray_index])
        rays["progress"].append(found.progress)
        rays["power"].append(found.power)
        for number in record:
            crossings[number].append(found.crossings[number])
        error = (block.flags & z3_zrd.ERROR_BIT) != 0
        counts["segments_with_errors"] += int(error.sum())
        if error.any():
            erring = np.unique(block.kept_ray[error])
            first_power = {row: block.intensity[block.kept_ray == row][0] for row in erring}
            counts["power_of_rays_with_errors_w"] += float(sum(first_power.values()))
        raw["ray_number"].append(block.ray_number[block.kept_ray])
        for name in (*z3_zrd.PER_KEPT_INT[1:], *z3_zrd.PER_KEPT_FLOAT):
            raw[name].append(getattr(block, name))

    def joined(parts: list, dtype: Any, width: int = 0) -> np.ndarray:
        if parts:
            return np.concatenate(parts).astype(dtype)
        return np.zeros((0, width) if width else 0, dtype=dtype)

    return {
        "reader": reader_used,
        "counts": counts,
        "ray_counts": joined(ray_counts, np.int64),
        "rays": {
            "ray_number": joined(rays["ray_number"], np.int64),
            "progress": joined(rays["progress"], np.int32),
            "power_w": joined(rays["power"], np.float64),
            **{f"crossing_{number}": joined(crossings[number], np.float64, 5) for number in record},
        },
        "segments": {
            name: joined(
                parts,
                np.float32
                if name in ("L", "M", "N")
                else (np.float64 if name in z3_zrd.PER_KEPT_FLOAT else np.int32),
            )
            for name, parts in raw.items()
        },  # fmt: skip
    }


def raycrafter_reference(
    configuration: str, depth_um: float, cathode: str = layout.DEFAULT_CATHODE
) -> dict[str, float]:
    """RayCrafter's share of the emitted light at each place, in Zemax's mode (WP5 set-up with
    fresnel=False, ``z3_layout.raycrafter_file``), or {} if it has no such point. The file is
    for l_s 97.9 µm only."""
    if layout.SCATTERING_LENGTH_UM != layout.SCATTERING_LENGTHS_UM[layout.DEFAULT_NOMINAL_L_S]:
        return {}
    try:
        results = json.loads(layout.raycrafter_file(cathode).read_text(encoding="utf-8"))["results"]
        places = results[f"{configuration}/{int(depth_um)}"]["places"]
        return {key: value["fraction_of_emitted"] for key, value in places.items()}
    except Exception as error:  # noqa: BLE001
        LOG.debug("no RayCrafter values: %s", error)
        return {}


def trace_and_read(
    zos: Any,
    run: Run,
    options: argparse.Namespace,
    point: layout.GridPoint,
    rays: int,
    geometry: dict,
    work: Path,
) -> dict[str, Any]:
    """Build, save, trace and read one point; write its files; return ``meta``."""
    shift = layout.objective_shift_mm(geometry, point.depth_um)
    configuration = layout.at_depth(geometry["configurations"][point.configuration], shift)
    description = z3_scene.build_scene(
        zos,
        run,
        geometry=geometry,
        configuration=configuration,
        depth_um=point.depth_um,
        ray_count=rays,
        sampling=options.sampling,
        max_segments=options.max_segments,
        top_face=options.tissue_top_face,
        hg_dll=options.hg_dll,
        hg_parameter_values=parse_hg_parameters(options.hg_parameters),
        hg_index_base=options.hg_parameter_base,
        absorb_water=options.water_top == "absorbing",
    )
    description["objects_read_back"] = scene.describe_scene(zos, run.oss)

    zrd_folder = options.zrd_dir or (work / "zrd")
    zrd_folder.mkdir(parents=True, exist_ok=True)
    stem = f"z3_{point.configuration}_d{point.depth_um:04d}"
    scene.save_scene(run.oss, zrd_folder / f"{stem}.zmx")
    shutil.copyfile(zrd_folder / f"{stem}.zmx", run.path("scene.zmx"))

    surfaces = z3_sequence.surfaces_from(configuration)
    places = configuration["places"]
    record = tuple(sorted({0, places["OBA"], places["Dichroic"]}))
    photocathode = z3_scene.photocathode_object(configuration)
    mode = z1_layout.MODES[layout.MODE]
    filter_text = zrd_filter_text(options, configuration)

    def traced_and_read(filter_used: str | None) -> tuple[dict, dict, dict, float]:
        trace = trace_scene(
            zos, run, mode, f"{stem}.ZRD", seed=options.seed, cores=options.cores,
            zrd_format=options.zrd_format, zrd_filter=filter_used,
        )  # fmt: skip
        flux = detector_flux(run.oss, photocathode)
        source = ZrdSource(run.oss, trace["zrd_path"])
        started = time.monotonic()
        try:
            found = read_rays(source.open, z3_scene.WATER, options.zrd_reader, surfaces, record)
        finally:
            source.close()
        seconds = round(time.monotonic() - started, 1)
        if options.zrd_dir is None:
            try:  # free the disk now; the temporary folder goes at the end of the point anyway
                Path(trace["zrd_path"]).unlink(missing_ok=True)
            except OSError as error:
                LOG.debug("could not delete the ZRD yet: %s", error)
        return trace, flux, found, seconds

    trace, flux, found, read_seconds = traced_and_read(filter_text)
    if filter_text and found["counts"]["rays_read"] == 0:
        run.fatal(
            f"the ZRD filter {filter_text!r} saved no ray: no light reached the objective's back "
            "aperture, so the scene is broken. If the water's absorbing top took the objective's "
            "front face, run again with --water-top open and send run.log"
        )
    run.settings["nsc_trace_settings_read_back"] = trace["tool_settings"]
    run.settings["zrd_filter_used"] = filter_text
    LOG.info(
        "   trace %s s, read %s s (%s reader): %d rays, %d segments",
        trace.get("seconds"), read_seconds, found["reader"],
        found["counts"]["rays_read"], found["counts"]["segments_read"],
    )  # fmt: skip

    square_check = None
    if z3_scene.has_square_photocathode(configuration):
        square_check = z3_sequence.square_detector_check(
            found["segments"]["ray_number"],
            found["segments"]["hit_object"],
            found["rays"]["progress"],
            len(surfaces),
            photocathode,
        )

    power = z1_layout.SOURCE_POWER_W
    progress, ray_power = found["rays"]["progress"], found["rays"]["power_w"]
    fractions = z3_sequence.place_fractions(progress, ray_power, places, rays, power)
    cap = description["system"]["trace_cap"]
    at_cap = int((found["ray_counts"] >= cap).sum())

    np.savez_compressed(run.path("rays.npz"), **found["rays"])
    if not options.no_segments:
        np.savez_compressed(run.path("segments.npz"), **found["segments"])

    reference = raycrafter_reference(point.configuration, point.depth_um, options.cathode)
    meta = {
        "schema": "z3 meta 1",
        "configuration": point.configuration,
        "design": configuration["design"],
        "paper_curve": configuration.get("paper_curve"),
        "depth_um": point.depth_um,
        "scattering_length_um": layout.SCATTERING_LENGTH_UM,
        "anisotropy_g": z1_layout.ANISOTROPY_G,
        "mode": layout.MODE,
        "rays_launched": rays,
        "source_power_w": power,
        "objective_shift_mm": shift,
        "water_gap_mm": description["water"]["gap_mm"],
        "water_top": options.water_top,
        "places": fractions,
        "fraction_of_oba": {
            place: value["fraction_of_emitted"] / fractions["OBA"]["fraction_of_emitted"]
            if fractions["OBA"]["fraction_of_emitted"] > 0
            else None
            for place, value in fractions.items()
        },
        "losses_w": z3_sequence.losses(progress, ray_power, surfaces),
        "raycrafter_no_fresnel_fraction_of_emitted": reference,
        "photocathode": options.cathode,
        "photocathode_detector_flux_w": flux,
        "square_detector_check": square_check,
        "zrd": {
            "reader": found["reader"],
            **found["counts"],
            "filter": filter_text,
            "read_seconds": read_seconds,
            "rays_at_intersection_cap": at_cap,
            "trace": {key: value for key, value in trace.items() if key != "zrd_path"},
        },
        "rays_npz": {
            "crossing_surfaces": {str(n): surfaces[n].element for n in record},
            "crossing_columns": ["x_mm", "y_mm", "L", "M", "N"],
        },  # fmt: skip
        "configuration_at_depth": configuration,
        "geometry_source": {key: geometry[key] for key in geometry if key != "configurations"},
        "scene": description,
        "notes": [
            "no_fresnel: no partial reflection anywhere, total internal reflection kept; "
            "RayCrafter WP5 has Fresnel reflection at the coverslip (Stage A) and a geometric "
            "objective",
            "a place is reached if the ray met every surface before it in order, inside its "
            "clear semi-diameter (z3_sequence.py); the scene itself has no stops",
            "the water's sides and top are absorbing beyond the objective's front face"
            if options.water_top == "absorbing"
            else "the water's top and sides are open (light can be reflected back)",
            *([SQUARE_FLUX_NOTE] if square_check else []),
        ],
    }
    check_run(run, meta)
    run.write_json("meta.json", meta)
    return meta


def check_run(run: Run, meta: dict[str, Any]) -> None:
    """Fail the run where the counts show that the numbers cannot be trusted."""
    oba = meta["places"]["OBA"]["fraction_of_emitted"]
    if oba < OBA_MISSING_LIMIT:
        # the OBA, not the OFA: a ray counts as reaching the OFA by geometry even if the water's
        # absorbing top took it there, but it reaches the OBA only if the objective transmitted it
        run.fatal(
            f"only {oba:.2e} of the light got through the objective (about 0.1 to 0.2 expected): "
            "the scene is broken. If the water's absorbing top took the objective's front face, "
            "run again with --water-top open and send run.log"
        )
    zrd = meta["zrd"]
    if zrd["filter"] is None:
        launched = meta["rays_launched"]
        if zrd["rays_read"] != launched:
            run.fatal(f"the ZRD holds {zrd['rays_read']} rays, but {launched} were launched")
        unaccounted = (zrd["power_at_start_w"] - zrd["power_at_end_w"]
                       - zrd["power_of_rays_with_errors_w"]) / meta["source_power_w"]  # fmt: skip
        launched_share = zrd["power_at_start_w"] / meta["source_power_w"]
        if (
            abs(unaccounted) > UNACCOUNTED_POWER_LIMIT
            or abs(launched_share - 1) > UNACCOUNTED_POWER_LIMIT
        ):
            run.fatal(
                f"the energy budget does not close: the rays start with {launched_share:.4f} of "
                f"the source power and {unaccounted:+.4f} of it is not at any ray's end"
            )
    error_share = zrd["power_of_rays_with_errors_w"] / meta["source_power_w"]
    if zrd["segments_with_errors"]:
        message = f"{zrd['segments_with_errors']} saved segments have ray errors ({error_share:.2e} of the power)"
        (run.fatal if error_share > ERROR_POWER_LIMIT else run.warn)(message)
    if zrd["rays_at_intersection_cap"]:
        run.warn(f"{zrd['rays_at_intersection_cap']} saved rays reached the intersection cap")
    square = meta.get("square_detector_check")
    if square:
        differing = (
            square["in_the_square_but_not_on_the_detector_object"]
            + square["on_the_detector_object_but_not_in_the_square"]
        )
        if differing:
            message = (
                f"Zemax's square detector and the test on the paths disagree for {differing} rays "
                f"({square['rays_in_the_square']} in the square)"
            )
            allowed = SQUARE_DISAGREEMENT_LIMIT * square["rays_in_the_square"]
            (run.fatal if differing > max(allowed, 1) else run.warn)(message)
    flux = meta["photocathode_detector_flux_w"].get("pixel_0")
    # what the detector object must have counted at least: it is the whole image plane, or the square
    reached = "Detector" if square else "Image plane"
    image = meta["places"][reached]["fraction_of_emitted"] * meta["source_power_w"]
    rounding = SQUARE_DISAGREEMENT_LIMIT if square else 1e-6  # rays at the square's edge
    if isinstance(flux, float) and flux < image * (1 - rounding) - 1e-12:
        run.fatal(
            f"the photocathode counted {flux:.6g} W, less than the {image:.6g} W of the rays that "
            "reached it in sequence: the ZRD reading is not as assumed"
        )


def print_point(meta: dict[str, Any]) -> None:
    """One line per figure place: Zemax and RayCrafter (fresnel=False), in percent of emitted."""
    reference = meta["raycrafter_no_fresnel_fraction_of_emitted"]
    parts = []
    for place in PRINTED_PLACES:
        if place not in meta["places"]:
            continue
        zemax = 100 * meta["places"][place]["fraction_of_emitted"]
        error = 100 * meta["places"][place]["standard_error"]
        text = f"{place} {zemax:.2f}±{error:.2f}"
        if place in reference:
            text += f" (RC {100 * reference[place]:.2f})"
        parts.append(text)
    LOG.info("   %% of emitted: %s", "; ".join(parts))


def run_point(
    zos: Any,
    oss: Any,
    options: argparse.Namespace,
    point: layout.GridPoint,
    run_set: str,
    rays: int,
    geometry: dict,
    stamp: str,
    root: Path = layout.Z3_FOLDER,
) -> dict[str, Any] | None:
    """One point in a temporary folder, copied on; its measurements, or None if it failed."""
    from phantom_tools.zemax.z1_sample_monte_carlo import copy_output  # noqa: PLC0415

    destination = layout.run_folder(point, run_set, root)
    if layout.is_done(point, run_set, root):
        if not options.overwrite:
            LOG.info("skip %s (done)", point.folder)
            return {"skipped": True}
        moved = layout.superseded_folder(run_set, stamp, root) / point.folder
        moved.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(destination), str(moved))
        LOG.info("%s: the earlier run is now in %s", point.folder, scrub(str(moved)))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        work = Path(temporary)
        output = work / "output"
        output.mkdir()
        handler = add_file_log(output / "run.log")
        run = Run(zos, oss, output, settings_of(options, point, rays))
        started = time.monotonic()
        LOG.info("== %s: %d rays", point.folder, rays)
        try:
            meta = run.attempt(
                "scene, trace and read",
                lambda: trace_and_read(zos, run, options, point, rays, geometry, work),
            )
            if meta:
                print_point(meta)
            run.write_json(
                "run.json",
                {
                    "date": datetime.date.today().isoformat(),
                    "seconds": round(time.monotonic() - started, 1),
                    "versions": software_versions(zos),
                    "settings": run.settings,
                    "failed_steps": run.failed,
                    "warnings": run.warnings,
                    "complete": not run.failed,
                    "written": run.written,
                },
            )
        finally:
            LOG.removeHandler(handler)
            handler.close()
        target = (
            destination if not run.failed else layout.failed_folder(point, run_set, stamp, root)
        )
        copy_output(output, target, set(run.written) | {"run.log"})
        if run.failed:
            LOG.error("   FAILED: %s (kept in %s)", run.failed, scrub(str(target)))
            return None
    return {
        "configuration": point.configuration,
        "depth_um": point.depth_um,
        "rays": rays,
        "seconds": round(time.monotonic() - started, 1),
        "places": {key: value["fraction_of_emitted"] for key, value in meta["places"].items()},
    }


def full_grid_runs(points: list[layout.GridPoint]) -> int:
    """The runs of the full grid for the configurations chosen (``--configs``): every depth."""
    return len(layout.DEPTHS_UM) * len(dict.fromkeys(point.configuration for point in points))


def projected_hours(measurements: list[dict[str, Any]], runs: int) -> float | None:
    """Hours for ``runs`` points of 5e5 rays, scaled from the slowest measured second per ray."""
    rates = [m["seconds"] / m["rays"] for m in measurements if m.get("rays")]
    if not rates:
        return None
    return max(rates) * layout.FULL_RAY_COUNT * runs / 3600.0


def main(argv: list[str] | None = None) -> int:
    """Run the command line; return the exit status (1 if any run failed)."""
    parser = build_parser()
    options = parser.parse_args(argv)
    options.index_overrides = {}
    options.geometry = options.geometry or layout.geometry_file(options.cathode)
    layout.use_scattering_length(options.scattering_length)
    start_logging()
    try:
        points, run_set, rays = plan(options)
    except ValueError as error:
        parser.error(str(error))
    if options.list:
        list_plan(options)
        return 0
    if options.check:
        zos, oss = connect()
        oss.make_nonsequential()
        LOG.info(
            "Connected: %s. Licence: %s. Non-sequential mode: ok. Nothing was written.",
            software_versions(zos),
            zos.Application.LicenseStatus,
        )
        zos.disconnect()
        return 0

    geometry = layout.load_geometry(options.geometry)
    for name in dict.fromkeys(point.configuration for point in points):
        square = z3_scene.has_square_photocathode(geometry["configurations"][name])
        if square != (options.cathode == "square"):
            parser.error(f"{options.geometry} does not have the {options.cathode} photocathode")
    todo = [p for p in points if options.overwrite or not layout.is_done(p, run_set)]
    if not todo:
        LOG.info("Everything in set '%s' has been run (use --overwrite to redo).", run_set)
        return 0
    from phantom_tools.zemax.z1_sample_monte_carlo import run_index_check  # noqa: PLC0415

    zos, oss = connect()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    sessions = layout.sessions_folder()
    sessions.mkdir(parents=True, exist_ok=True)
    handler = add_file_log(sessions / f"{run_set}_{stamp}.log")
    failures: list[str] = []
    measurements: list[dict[str, Any]] = []
    session: dict[str, Any] = {"options": plain_deep(vars(options))}
    try:
        LOG.info("%s; set '%s', %d runs", software_versions(zos), run_set, len(todo))
        LOG.info("== checking how the indices can be read back")
        options.water_index = geometry["water_index"]
        overrides = run_index_check(zos, oss, options)
        if overrides is None:
            LOG.error("FAILED: the index check; nothing else was run")
            return 1
        options.index_overrides = overrides
        session["index_overrides"] = overrides
        for point in points:
            measured = run_point(zos, oss, options, point, run_set, rays, geometry, stamp)
            if measured is None:
                failures.append(point.folder)
            elif not measured.get("skipped"):
                measurements.append(measured)
        LOG.info("Runs: %d. Failed: %d.", len(points), len(failures))
        for failure in failures:
            LOG.info("  FAILED: %s", failure)
        session["measurements"] = measurements
        if options.quick or rays != layout.FULL_RAY_COUNT:
            full_runs = full_grid_runs(points)
            hours = projected_hours(measurements, full_runs)
            if hours is not None:
                session["projected_full_grid_hours"] = hours
                LOG.info(
                    "Projected full grid (%d runs of %d rays): about %.1f hours (the deepest "
                    "points may take longer).",
                    full_runs,
                    layout.FULL_RAY_COUNT,
                    hours,
                )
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
