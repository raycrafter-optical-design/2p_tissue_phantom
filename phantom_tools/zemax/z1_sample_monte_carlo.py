# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Z1: the sample-only non-sequential Monte Carlo, built and run entirely by script (issue #32).

Run by a person on the Windows PC that has OpticStudio (see ``RUN_ZEMAX_SCATTERING.md`` at the
repository root)::

    uv run --script phantom_tools\\zemax\\z1_sample_monte_carlo.py --check          # connect, stop
    uv run --script phantom_tools\\zemax\\z1_sample_monte_carlo.py --quick --list   # the plan, no Zemax
    uv run --script phantom_tools\\zemax\\z1_sample_monte_carlo.py --quick          # a short first run
    uv run --script phantom_tools\\zemax\\z1_sample_monte_carlo.py                  # the whole grid

The scene is Zinter & Levene's (``scatter_layout.py`` draws it): an isotropic 520 nm source
volume (0.1 x 0.1 x 0.001 mm) at depth d inside a 10 mm cube of index 1.335 with Henyey-Greenstein
bulk scatter (mean path l_s, g = 0.9254, no absorption), under a 0.1 mm N-BK7 coverslip and water,
with a Detector Rectangle in the water. The grid is l_s in {48.95, 73.43, 97.90} µm and depth in
{0, 100, 200, 400, 600, 800, 1000} µm, in two modes: ``fresnel`` (Split NSC Rays and Use
Polarization on, so reflected child rays go back into the tissue; RayCrafter ``fresnel=True``) and
``no_fresnel`` (both off: full-weight transmission, total internal reflection still happens;
RayCrafter ``fresnel=False``). Splitting off with polarization on is not offered: it matches neither.

The cube's sides and bottom are made **absorbing** (RayCrafter loses a photon that leaves by them);
the detector is made absorbing too (a detector with no material is transparent). The cube's top
is its Back Face (face 2 of three: sides, front = bottom, back = top), found by name and checked by
a trace first (``--tissue-top-face`` skips that); it stays open because it touches the coverslip.

Each run writes, in ``zemax_runs/z1_sample_only/Zemax_reference_output/<set>/<mode>/ls_<..>um/
depth_<..>um/``, ``rays.csv.gz`` (the rays that reached the detector in the water, and the
segments that entered the coverslip; the format is in ``ray_csv.py``), ``meta.json`` (with an energy
budget), ``scene.zmx``, ``run.json`` and ``run.log``. Each mode also gets an
``interface_probe/<mode>.json`` that records what OpticStudio does to the energy of a ray at each
interface, and checks that it is what the mode is assumed to mean. A run with a fatal problem (see
``Run.fatal``) goes to ``failed_runs/``, outside the reference output, with the reason in its
``run.json``. Old output replaced by ``--overwrite`` goes to ``superseded/``, and each session's log
to ``sessions/``. The ZRD is large and is deleted after reading unless ``--zrd-dir`` is given.

This script asks Zemax for numbers; it imports neither RayCrafter nor evaluation. Every step is
tried on its own: one that fails is logged and the run goes on. Where the ZOS-API name or
behaviour of something is uncertain, the module that uses it says so (ASSUMPTION); run
``z0_capability_check.py`` first and read its ``probe.json``.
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

# This is run as a script, so the repository is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from phantom_tools.zemax import scatter_layout as layout  # noqa: E402
from phantom_tools.zemax import scatter_scene as scene  # noqa: E402
from phantom_tools.zemax.ray_csv import SCHEMA_VERSION, write_rays  # noqa: E402
from phantom_tools.zemax.scatter_trace import (  # noqa: E402
    ZRD_FORMATS,
    ZrdSource,
    detector_flux,
    find_top_face,
    trace_scene,
)
from phantom_tools.zemax.snell_index import snell_overrides  # noqa: E402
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
from phantom_tools.zemax.zrd_reading import (  # noqa: E402
    READERS,
    ReadSetup,
    compare_summaries,
    mapping_verdict,
    read_all_segments,
    read_zrd,
    summarise_interfaces,
)

INTERFACE_RAYS = 20_000
INTERFACE_DEPTH_UM = 50
PROGRESS_EVERY = 25_000
# Limits for the checks that fail a run (fractions of the emitted power)
LOST_RAY_POWER_LIMIT = 1e-4  # ray errors plus rays cut at the segment limit
# Power that leaves into air although the cube's faces absorb. Z0's fifth run saw 0.0010 in
# no_fresnel (2 of 2000 rays leave sideways through the coverslip and water, past the detector's
# edge); a face setting that did not take would give about 0.25.
LEFT_SCENE_POWER_LIMIT = 1e-2
UNACCOUNTED_POWER_LIMIT = 1e-3  # emitted power not found at any ray's end
FLUX_AGREEMENT = 1e-3  # the detector's own flux against the ZRD's


def parse_numbers(text: str, kind: type) -> tuple:
    """``"0,100,200"`` as ``(0, 100, 200)``."""
    return tuple(kind(part) for part in text.split(",") if part.strip())


def parse_hg_parameters(text: str | None) -> dict[int, float] | None:
    """``"0=1.0,1=0.9254"`` as ``{0: 1.0, 1: 0.9254}`` (positions in the DLL's parameter list)."""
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
        help=f"a short first run: {layout.QUICK_RAY_COUNT} rays, l_s "
        f"{layout.QUICK_SCATTERING_LENGTHS_UM[0]} µm, depths {list(layout.QUICK_DEPTHS_UM)} µm; "
        "ends with the projected time and disk use of the full grid",
    )
    parser.add_argument(
        "--mode",
        choices=[*layout.MODES, "both"],
        default="both",
        help="ray-trace setting: fresnel (splitting and polarisation), no_fresnel, or both",
    )
    parser.add_argument("--ls", help="scattering lengths in um, e.g. 97.90,48.95 (default: all)")
    parser.add_argument("--depths", help="depths in um, e.g. 0,400 (default: all)")
    parser.add_argument("--rays", type=int, help=f"analysis rays (default {layout.FULL_RAY_COUNT})")
    parser.add_argument("--seed", type=int, default=1, help="random seed of the ray trace")
    parser.add_argument(
        "--cores", type=int, help="processor cores for the trace (default: Zemax's)"
    )
    parser.add_argument(
        "--water-index",
        type=float,
        default=layout.DEFAULT_WATER_INDEX,
        help="water at 520 nm (default: RayCrafter's WATER, 1.33588)",
    )
    parser.add_argument("--sampling", choices=["Sobol", "Random"], default="Sobol")
    parser.add_argument(
        "--max-segments",
        type=int,
        default=100_000,
        help="the NSC maximum segments and intersections per ray to ask for. OpticStudio caps "
        "the intersections at 4000 whatever is asked (Z0); the cap is read back and recorded",
    )
    parser.add_argument("--zrd-format", choices=ZRD_FORMATS, default="CompressedFullData")
    parser.add_argument(
        "--zrd-filter",
        default="none",
        help="'none' (save every ray), 'hits' (only rays that hit the detector) or a filter "
        "string with {detector} for the detector's object number (e.g. 'H{detector}'). In a "
        "medium with no absorption nearly every ray reaches the detector, so this saves little, "
        "and the energy budget is then not checked",
    )
    parser.add_argument(
        "--zrd-reader", choices=["auto", *READERS], default="auto", help="how the ZRD is read"
    )
    parser.add_argument(
        "--scatter-detail",
        action="store_true",
        help="also count bulk-scatter events on each kept ray's ancestry (slow)",
    )
    parser.add_argument(
        "--zrd-dir",
        type=Path,
        help="save the scene and keep the ZRD files in this folder, outside Dropbox (default: a "
        "temporary folder, deleted after reading; a full-grid ZRD can be gigabytes)",
    )
    parser.add_argument("--hg-dll", help="the Henyey-Greenstein DLL file name, if Z0 found another")
    parser.add_argument(
        "--hg-parameters",
        help="DLL parameter values by position, e.g. '0=1.0,1=0.9254', if Z0 showed that the "
        "names are not Transmission then g",
    )
    parser.add_argument(
        "--hg-parameter-base",
        type=int,
        choices=[0, 1],
        help="the first index of the DLL's parameters, if the names read under both",
    )
    parser.add_argument(
        "--tissue-top-face",
        type=int,
        help="the tissue cube's face that touches the coverslip (default: found by tracing)",
    )
    parser.add_argument(
        "--accept-unverified",
        action="store_true",
        help="go on (with a warning) where an index cannot be read back or a parameter header "
        "is not the expected one; by default these stop the scene",
    )
    parser.add_argument("--skip-interface-probe", action="store_true")
    parser.add_argument(
        "--compare-readers",
        action="store_true",
        help="read each ZRD again with the properties reader and check that the two agree "
        "(a test of the block reader; slow)",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="run points that already have output again; the old output is moved to superseded/",
    )
    return parser


def plan(options: argparse.Namespace) -> tuple[list[layout.GridPoint], str, int]:
    """The grid points, the set name and the ray count the options ask for."""
    lengths = (
        parse_numbers(options.ls, float)
        if options.ls
        else (layout.QUICK_SCATTERING_LENGTHS_UM if options.quick else layout.SCATTERING_LENGTHS_UM)
    )
    depths = (
        parse_numbers(options.depths, int)
        if options.depths
        else (layout.QUICK_DEPTHS_UM if options.quick else layout.DEPTHS_UM)
    )
    rays = options.rays or (layout.QUICK_RAY_COUNT if options.quick else layout.FULL_RAY_COUNT)
    modes = tuple(layout.MODES) if options.mode == "both" else (options.mode,)
    return (
        layout.grid_points(lengths, depths, modes),
        layout.set_name(rays, options.quick),
        rays,
    )


def zrd_filter_text(options: argparse.Namespace) -> str | None:
    """The ZRD save filter the options ask for (None to save every ray)."""
    text = options.zrd_filter
    if text == "none":
        return None
    if text == "hits":
        text = "H{detector}"
    return text.format(detector=scene.DETECTOR)


def list_plan(options: argparse.Namespace, root: Path = layout.Z1_FOLDER) -> int:
    """Print what would be run, and what is already done; return the number still to do."""
    points, run_set, rays = plan(options)
    print(f"Set '{run_set}': {rays} rays per run, {len(points)} runs, in")
    print(f"  {layout.set_folder(run_set, root)}")
    todo = 0
    for point in points:
        done = layout.is_done(point, run_set, root)
        state = "done (use --overwrite to redo)" if done else "to do"
        if done and options.overwrite:
            state = "done; will be moved to superseded/ and redone"
        todo += (not done) or options.overwrite
        print(
            f"  {point.mode:13s} l_s {point.scattering_length_um:6.2f} µm  "
            f"depth {point.depth_um:4d} µm   {state}"
        )
    print(f"ZRD save filter: {zrd_filter_text(options) or 'none (every ray is saved)'}")
    if not options.skip_interface_probe:
        print(f"Interface probe: {INTERFACE_RAYS} rays per mode (once per mode and set)")
    print(f"{todo} of {len(points)} runs to do.")
    return todo


def settings_of(options: argparse.Namespace, point: layout.GridPoint, rays: int) -> dict[str, Any]:
    """Every setting of one run, for ``run.json``."""
    mode = layout.MODES[point.mode]
    return {
        "script": "z1_sample_monte_carlo.py",
        "point": {
            "mode": point.mode,
            "scattering_length_um": point.scattering_length_um,
            "depth_um": point.depth_um,
        },
        "rays": rays,
        "seed": options.seed,
        "cores": options.cores,
        "water_index": options.water_index,
        "sampling": options.sampling,
        "max_segments": options.max_segments,
        "zrd_format": options.zrd_format,
        "zrd_filter": zrd_filter_text(options),
        "zrd_reader": options.zrd_reader,
        "scatter_detail": options.scatter_detail,
        "hg_dll": options.hg_dll,
        "hg_parameters": parse_hg_parameters(options.hg_parameters),
        "hg_parameter_base": options.hg_parameter_base,
        "tissue_top_face": options.tissue_top_face,
        "accept_unverified": options.accept_unverified,
        "index_overrides": getattr(options, "index_overrides", {}),
        "tissue_index": layout.TISSUE_INDEX,
        "anisotropy_g": layout.ANISOTROPY_G,
        "wavelength_um": layout.WAVELENGTH_UM,
        "nsc_requested": {
            "SplitNSCRays": mode.split_rays,
            "UsePolarization": mode.use_polarization,
            "ScatterNSCRays": True,
            "IgnoreErrors": True,
        },
        "raycrafter_equivalent": f"fresnel={mode.raycrafter_fresnel}",
        "source_top_face_at_depth": True,
        "source_centre_offset_below_depth_um": layout.SOURCE_FULL_WIDTH_MM[2] / 2.0 * 1000.0,
    }


def build_for(
    zos: Any, run: Run, options: argparse.Namespace, point: layout.GridPoint, rays: int
) -> dict[str, Any]:
    """Build the scene of ``point`` in ``run.oss``."""
    return scene.build_scene(
        zos,
        run,
        scattering_length_um=point.scattering_length_um,
        depth_um=point.depth_um,
        ray_count=rays,
        water_index=options.water_index,
        sampling=options.sampling,
        max_segments=options.max_segments,
        hg_dll=options.hg_dll,
        hg_parameter_values=parse_hg_parameters(options.hg_parameters),
        hg_index_base=options.hg_parameter_base,
        top_face=options.tissue_top_face,
    )


def check_run(
    run: Run,
    options: argparse.Namespace,
    meta: dict[str, Any],
    flux: dict[str, Any],
    trace: dict[str, Any],
    summary: Any,
    split_rays: bool,
) -> None:
    """Fail the run (``Run.fatal``) where the counts show that the numbers cannot be trusted.

    A run that fails is kept in ``failed_runs/`` with the reasons in its ``run.json``.
    """
    filtered = zrd_filter_text(options) is not None
    power = meta["source_power_w"]
    if not filtered and meta["rays_read"] != meta["rays_launched"]:
        run.fatal(
            f"the ZRD holds {meta['rays_read']} rays, but {meta['rays_launched']} were launched "
            "(and no save filter was set)"
        )
    total = trace.get("total_ray_energy_w")
    if isinstance(total, float) and abs(total - power) > 1e-6 * total:
        run.fatal(f"OpticStudio's total ray energy is {total} W, not the source's {power} W")
    detector = flux.get("pixel_0")
    if isinstance(detector, float):
        if abs(detector - meta["detected_power_w"]) > FLUX_AGREEMENT * max(detector, 1e-30):
            run.fatal(
                f"the detector counted {detector:.6g} W but the ZRD's detector segments sum to "
                f"{meta['detected_power_w']:.6g} W: the ZRD reader or the meaning of a segment "
                "is not as assumed"
            )
    else:
        run.fatal(
            f"the detector's own flux could not be read ({flux}): the ZRD is not cross-checked"
        )
    if meta["detector_segments"] == 0:
        run.fatal("no ray reached the detector")
    if summary.detector_hits_downward:
        run.fatal(
            f"{summary.detector_hits_downward} detector hits have N <= 0 (light coming back "
            "down through the detector: is it absorbing?)"
        )
    if summary.rays_with_multiple_detector_hits and not split_rays:
        run.fatal(
            f"{summary.rays_with_multiple_detector_hits} rays hit the detector more than once "
            "with ray splitting off"
        )
    if meta["escape_fraction"] > 1 + 1e-6:
        run.fatal(f"the escape fraction is {meta['escape_fraction']:.4f}, above 1")
    fractions = meta["energy_budget"]["fractions_of_emitted"]
    left = fractions.get("left_the_scene", 0.0)
    if options.tissue_top_face is not None and left > LEFT_SCENE_POWER_LIMIT:
        run.fatal(
            f"{left:.3f} of the power left the scene into air although the cube's sides and "
            "bottom are meant to absorb it: the Absorbing setting did not take effect"
        )
    if summary.rays_with_errors:
        error_power = fractions.get("ray_error", 0.0)
        message = f"{summary.rays_with_errors} rays had errors; their power is {error_power:.2e} of the emitted"
        (run.fatal if error_power > LOST_RAY_POWER_LIMIT else run.warn)(message)
    if summary.rays_truncated:
        # Not fatal: OpticStudio caps the intersections per ray (4000, a bulk scatter counts as
        # one), so deep points at a short l_s lose their longest paths whatever the settings. It is
        # recorded in meta.json["truncation"] so that the comparison can allow for it.
        run.warn(
            f"{summary.rays_truncated} of {summary.rays_read} rays "
            f"({meta['truncation']['fraction_of_rays']:.2%}) reached the cap of "
            f"{meta['truncation']['cap']} intersections per ray; their power is "
            f"{meta['truncation']['power_fraction_of_emitted']:.2%} of the emitted"
        )
    if not filtered and abs(meta["energy_budget"]["unaccounted"]) > UNACCOUNTED_POWER_LIMIT:
        run.fatal(
            f"the energy budget does not close: {meta['energy_budget']['unaccounted']:+.4f} of the "
            "emitted power is not at any ray's end"
        )


def compare_readers(
    run: Run,
    trace: dict[str, Any],
    description: dict[str, Any],
    summary: Any,
    seconds: float,
    scatter_detail: bool,
) -> dict[str, Any]:
    """Read the ZRD again with the properties reader; a disagreement fails the run.

    If the first reading was already the properties reader (the block reader fell back), there is
    nothing to compare and the run is failed instead of reading the ZRD a second time.
    """
    if summary.reader == "properties":
        run.fatal(
            "--compare-readers: the ZRD was read with the properties reader (no block reader)"
        )
        return {"reader": summary.reader, "agree": None, "differences": ["block reader not used"]}
    source = ZrdSource(run.oss, trace["zrd_path"])
    started = time.monotonic()
    try:
        reference = read_zrd(
            source.open,
            ReadSetup(scene.DETECTOR, scene.COVERSLIP, description["system"]["trace_cap"]),
            reader="properties",
            scatter_detail=scatter_detail,
        )
    finally:
        source.close()
    reference_seconds = round(time.monotonic() - started, 1)
    found = {
        "reader": summary.reader,
        "seconds": seconds,
        "properties_seconds": reference_seconds,
        "speed_up": round(reference_seconds / seconds, 1) if seconds else None,
        **compare_summaries(summary, reference),
    }
    LOG.info(
        "   readers: %s %s s, properties %s s (%sx); agree: %s",
        summary.reader,
        seconds,
        reference_seconds,
        found["speed_up"],
        found["agree"],
    )
    if not found["agree"]:
        run.fatal(
            f"the {summary.reader} and properties readers disagree: {found['differences'][:5]}"
        )
    return found


def trace_and_read(
    zos: Any, run: Run, options: argparse.Namespace, point: layout.GridPoint, rays: int, work: Path
) -> dict[str, Any]:
    """Save the scene, trace it, read the ZRD and write ``rays.csv.gz``; return ``meta``."""
    mode = layout.MODES[point.mode]
    description = build_for(zos, run, options, point, rays)
    description["objects_read_back"] = scene.describe_scene(zos, run.oss)

    # The scene is saved in the ZRD folder, and OpticStudio writes the ZRD beside it: never in the
    # output folder, which is copied into the repository.
    zrd_folder = options.zrd_dir or (work / "zrd")
    zrd_folder.mkdir(parents=True, exist_ok=True)
    stem = f"{point.mode}_ls{point.scattering_length_um:06.2f}_d{point.depth_um:04d}"
    scene.save_scene(run.oss, zrd_folder / f"{stem}.zmx")
    shutil.copyfile(zrd_folder / f"{stem}.zmx", run.path("scene.zmx"))
    trace = trace_scene(
        zos,
        run,
        mode,
        f"{stem}.ZRD",
        seed=options.seed,
        cores=options.cores,
        zrd_format=options.zrd_format,
        zrd_filter=zrd_filter_text(options),
    )
    run.settings["nsc_trace_settings_read_back"] = trace["tool_settings"]
    flux = detector_flux(run.oss, scene.DETECTOR)

    source = ZrdSource(run.oss, trace["zrd_path"])
    started = time.monotonic()
    try:
        summary = read_zrd(
            source.open,
            ReadSetup(scene.DETECTOR, scene.COVERSLIP, description["system"]["trace_cap"]),
            reader=options.zrd_reader,
            scatter_detail=options.scatter_detail,
            progress_every=PROGRESS_EVERY,
        )
    finally:
        source.close()
    read_seconds = round(time.monotonic() - started, 1)
    LOG.info("   ZRD read with the %s reader in %s s", summary.reader, read_seconds)
    comparison = None
    if getattr(options, "compare_readers", False):
        comparison = compare_readers(
            run, trace, description, summary, read_seconds, options.scatter_detail
        )
    rows = write_rays(run.path("rays.csv.gz"), summary.columns)

    power = layout.SOURCE_POWER_W
    meta = {
        "schema_version": SCHEMA_VERSION,
        "mode": point.mode,
        "mode_settings": {"split_rays": mode.split_rays, "use_polarization": mode.use_polarization},
        "raycrafter_equivalent": f"fresnel={mode.raycrafter_fresnel}",
        "mode_mapping_verified": getattr(options, "mapping_verdicts", {}).get(point.mode),
        "scattering_length_um": point.scattering_length_um,
        "depth_um": point.depth_um,
        "anisotropy_g": layout.ANISOTROPY_G,
        "wavelength_um": layout.WAVELENGTH_UM,
        "tissue_index": layout.TISSUE_INDEX,
        "water_index": options.water_index,
        "coverslip": {
            "glass": layout.COVERSLIP_GLASS,
            "thickness_mm": layout.COVERSLIP_THICKNESS_MM,
            "index": description["coverslip"]["index_at_system_wavelength"],
        },
        "object_numbers": {
            "tissue": scene.TISSUE,
            "coverslip": scene.COVERSLIP,
            "water": scene.WATER,
            "detector": scene.DETECTOR,
            "source": scene.SOURCE,
        },
        "detector_z_mm": description["detector"]["z_mm"],
        "rays_launched": rays,
        "source_power_w": power,
        "rays_read": summary.rays_read,
        "detector_segments": summary.detector_segments,
        "detected_power_w": summary.detected_power_w,
        "escape_fraction": summary.detected_power_w / power,
        "csv_rows": rows,
        "energy_budget": summary.budget(power),
        "truncation": {
            "cap": description["system"]["trace_cap"],
            "rays": summary.rays_truncated,
            "fraction_of_rays": summary.rays_truncated / max(summary.rays_read, 1),
            "power_fraction_of_emitted": summary.fate_power_w.get("truncated_at_segment_limit", 0.0)
            / power,
            "reading": "rays with a path (the chain of parent segments to one end) that reached OpticStudio's cap on "
            "intersections per ray; a bulk scatter counts as an intersection. Their later escape "
            "is missing, so the escape fraction is a lower bound by about this power fraction",
        },
        # the face numbers in the CSV: all 0 means the ZRD format does not record them (Z0: the
        # basic format does not; the full one does)
        "hit_faces_seen": sorted(set(summary.columns.get("hit_face", []))),
        "trace_limits": description["system"],
        "zrd": {
            **summary.as_dict(),
            "trace": {k: v for k, v in trace.items() if k != "zrd_path"},
            "read_seconds": read_seconds,
            "filter": zrd_filter_text(options),
            "reader_comparison": comparison,
        },
        "detector_flux_w": flux,
        "scene": description,
        "notes": [
            "source slab top face at the stated depth, as RayCrafter's emitter depth_um (so the "
            "centre is 0.5 µm deeper)",
            "rows with hit_object = detector are at z = detector_z_mm, in the water; rows with "
            "hit_object = coverslip entered the coverslip through its bottom face (z = 0)",
            "fresnel mode includes the reflections at the coverslip/water face and repeated "
            "reflections inside the coverslip (about 0.4 % each), as RayCrafter's Stage A does "
            "since raycrafter#317",
            "in fresnel mode each Zemax ray has a definite random polarisation; RayCrafter uses the "
            "s/p mean (equal in expectation)",
            "tissue sides and bottom are absorbing (matched exits), as in RayCrafter",
        ],
    }
    check_run(run, options, meta, flux, trace, summary, mode.split_rays)
    run.write_json("meta.json", meta)
    return meta


def copy_output(source: Path, destination: Path, names: set[str], attempts: int = 20) -> None:
    """Copy the files named in ``names`` (relative to ``source``) into the repository, waiting for
    any that Dropbox holds open. Nothing else in the folder is copied (never a ZRD). ``run.json``
    goes last: a folder without it is not done (``is_done``), so an interrupted copy is run again."""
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


def set_old_aside(
    folder: Path, point: layout.GridPoint, run_set: str, stamp: str, root: Path
) -> Path:
    """Move an existing run folder to ``superseded/<set>/<stamp>/<point>``; nothing is deleted."""
    destination = layout.superseded_folder(run_set, stamp, root) / point.folder
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(folder), str(destination))
    return destination


def run_point(
    zos: Any,
    oss: Any,
    options: argparse.Namespace,
    point: layout.GridPoint,
    run_set: str,
    rays: int,
    stamp: str,
    root: Path = layout.Z1_FOLDER,
) -> dict[str, Any] | None:
    """One grid point in a temporary folder, copied on; return its measurements, or None if failed.

    A run that failed goes to ``failed_runs/<set>/<stamp>/<point>/`` (its ``run.json`` and
    ``run.log`` say why), so that it neither passes for the real output nor blocks a rerun. A point
    that is already done returns ``{"skipped": True}``.
    """
    destination = layout.run_folder(point, run_set, root)
    if layout.is_done(point, run_set, root):
        if not options.overwrite:
            LOG.info("skip %s (done)", point.folder)
            return {"skipped": True}
        LOG.info(
            "%s: the earlier run is now in %s",
            point.folder,
            scrub(str(set_old_aside(destination, point, run_set, stamp, root))),
        )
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
                lambda: trace_and_read(zos, run, options, point, rays, work),
            )
            LOG.info(
                "   escape fraction %s, %s rays read, %s s",
                f"{meta['escape_fraction']:.5f}" if meta else "n/a",
                meta["rays_read"] if meta else "n/a",
                round(time.monotonic() - started),
            )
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
    trace = meta["zrd"]["trace"]
    return {
        "mode": point.mode,
        "scattering_length_um": point.scattering_length_um,
        "depth_um": point.depth_um,
        "rays": rays,
        "seconds": trace.get("seconds", 0.0) + meta["zrd"]["read_seconds"],
        "zrd_bytes": trace.get("zrd_bytes", 0),
        "segments_per_ray": meta["zrd"]["segments_per_ray_mean"],
        "escape_fraction": meta["escape_fraction"],
    }


def project_full_grid(measurements: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Time and disk for the full grid, scaled from the runs just made (None if there are none).

    Each full-grid point takes the per-ray time, ZRD size and segments of the measured run of the
    same mode with the nearest depth, scaled to 5e5 rays and by (measured l_s / l_s): the number of
    scatter events along a path grows as 1 / l_s. It is a rough guide: the deepest points may take
    more than the deepest measured one.
    """
    if not measurements:
        return None
    total_seconds = 0.0
    total_bytes = 0.0
    largest = 0.0
    for point in layout.grid_points():
        same_mode = [m for m in measurements if m["mode"] == point.mode]
        if not same_mode:
            continue
        nearest = min(same_mode, key=lambda m: abs(m["depth_um"] - point.depth_um))
        scale = layout.FULL_RAY_COUNT / nearest["rays"] * nearest["scattering_length_um"]
        scale /= point.scattering_length_um
        total_seconds += nearest["seconds"] * scale
        total_bytes += nearest["zrd_bytes"] * scale
        largest = max(largest, nearest["zrd_bytes"] * scale)
    return {
        "hours": total_seconds / 3600.0,
        "zrd_total_gb": total_bytes / 1e9,
        "zrd_largest_gb": largest / 1e9,
        "runs": len(layout.grid_points()),
        "based_on": [
            {k: m[k] for k in ("mode", "scattering_length_um", "depth_um", "seconds", "zrd_bytes")}
            | {"segments_per_ray": m["segments_per_ray"]}
            for m in measurements
        ],
        "reading": "rough: scaled from the quick runs by ray count and 1/l_s; the deepest points "
        "may take longer. The ZRDs are deleted after reading unless --zrd-dir is given, so the "
        "disk figure is what must be free at once (the largest), or in total with --zrd-dir.",
    }


def run_index_check(zos: Any, oss: Any, options: argparse.Namespace) -> dict[str, Any] | None:
    """The ``nd`` of the tissue's and the water's model glass for their index at 520 nm, by Snell's law.

    A model glass is defined at 587.6 nm, so the ``nd`` that gives 1.335 (or 1.33588) at 520 nm is
    not 1.335 (Z0: 1.3328 for 1.335). Snell's law (``snell_index``) gives it from a tilted ray; each
    run starts from that ``nd`` and refines it with ``NCE.GetIndex`` when that works (it did in Z0).
    If ``GetIndex`` does not work, the Snell index stands in for it, and the coverslip's index (it
    must be RayCrafter's) is taken from Snell's law too. Returns the overrides that go to every run
    (``index_overrides``), or None if the check failed.
    """
    from phantom_tools.zemax.snell_index import measure  # noqa: PLC0415

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        work = Path(temporary)
        run = Run(zos, oss, work, {"accept_unverified": options.accept_unverified})

        def check() -> dict[str, Any]:
            found = measure(
                zos,
                run,
                work,
                lambda row: setattr(row, "Material", layout.COVERSLIP_GLASS),
                layout.COVERSLIP_GLASS,
            )
            works = found["index_by_get_index"] is not None
            LOG.info(
                "   GetIndex %s (N-BK7: GetIndex %s, Snell %.6f)",
                "works" if works else f"cannot be used ({found['get_index_errors'][:1]})",
                found["index_by_get_index"],
                found["index"],
            )
            try:
                overrides = snell_overrides(
                    zos, run, work, [layout.TISSUE_INDEX, options.water_index]
                )
            except Exception as error:  # noqa: BLE001
                if not works:
                    raise
                LOG.warning(
                    "   Snell's law failed (%s); the nd is found with GetIndex alone", error
                )
                return {}
            if works:
                overrides.pop("coverslip", None)  # GetIndex reads it in the scene
            return overrides

        return run.attempt("index check", check)


def interface_probe(
    zos: Any, oss: Any, options: argparse.Namespace, mode_name: str, run_set: str, root: Path
) -> dict[str, Any] | None:
    """Record what OpticStudio does to the energy of a ray at each interface, in one mode.

    The scene is the sample's with scattering switched off in the ray trace, a source at 50 µm,
    and 20 000 rays, so that rays meet the tissue/coverslip and coverslip/water interfaces (up),
    and the detector. The whole record of every ray is read and summarised
    (``zrd_reading.summarise_interfaces``): for each interface the number of children a hit has and
    their power as a fraction of the parent's, by status flags. ``mapping_verdict`` then says
    whether that is what the mode is assumed to mean (fresnel: children sum to the parent's power;
    no_fresnel: one child with the full power). Written to ``<set>/interface_probe/<mode>.json``
    (once; later sessions leave it). Returns the verdict, or None if the probe failed.
    """
    target = layout.set_folder(run_set, root) / "interface_probe" / f"{mode_name}.json"
    if target.exists() and not options.overwrite:
        LOG.info("skip interface probe %s (done)", mode_name)
        return json.loads(target.read_text(encoding="utf-8"))["mapping_verdict"]
    point = layout.GridPoint(mode_name, layout.SCATTERING_LENGTHS_UM[-1], INTERFACE_DEPTH_UM)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        work = Path(temporary)
        run = Run(zos, oss, work, {"interface_probe": mode_name, "rays": INTERFACE_RAYS})
        run.settings["accept_unverified"] = options.accept_unverified
        run.settings["index_overrides"] = getattr(options, "index_overrides", {})
        LOG.info("== interface probe, %s", mode_name)

        def probe() -> dict[str, Any]:
            description = build_for(zos, run, options, point, INTERFACE_RAYS)
            scene.save_scene(oss, work / "probe.zmx")
            trace = trace_scene(
                zos,
                run,
                layout.MODES[mode_name],
                "probe.ZRD",
                seed=options.seed,
                cores=options.cores,
                zrd_format="UncompressedFullData",
                scatter=False,
            )
            source = ZrdSource(oss, trace["zrd_path"])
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
            verdict = mapping_verdict(
                interfaces,
                layout.MODES[mode_name].split_rays,
                ignore_objects=(0, scene.DETECTOR),
                min_relative_intensity=scene.MINIMUM_RELATIVE_INTENSITY,
            )
            return {
                "what": "energy at each interface, with bulk scattering off",
                "mode": mode_name,
                "rays": INTERFACE_RAYS,
                "segments": len(segments),
                "mapping_verdict": verdict,
                "interfaces": interfaces,
                "first_segments": segments[:60],
                "trace": {k: v for k, v in trace.items() if k != "zrd_path"},
                "scene": description,
            }

        report = run.attempt(f"interface probe {mode_name}", probe)
        if report is None:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(plain_deep(report), indent=1) + "\n", encoding="utf-8")
        verdict = report["mapping_verdict"]
        LOG.info(
            "   %d segments; mapping %s",
            report["segments"],
            "confirmed" if verdict["ok"] else f"NOT CONFIRMED: {verdict['problems']}",
        )
        return verdict


def main(argv: list[str] | None = None) -> int:
    """Run the command line; return the exit status (1 if any step failed)."""
    options = build_parser().parse_args(argv)
    options.mapping_verdicts = {}
    options.index_overrides = {}
    start_logging()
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

    points, run_set, rays = plan(options)
    todo = [p for p in points if options.overwrite or not layout.is_done(p, run_set)]
    probes_todo = [] if options.skip_interface_probe else sorted({p.mode for p in points})
    if not todo and not probes_todo:
        LOG.info("Everything in set '%s' has been run (use --overwrite to redo).", run_set)
        return 0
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
        if todo:
            LOG.info("== checking how the indices can be read back")
            overrides = run_index_check(zos, oss, options)
            if overrides is None:
                LOG.error("FAILED: the index check; nothing else was run")
                return 1
            options.index_overrides = overrides
            session["index_overrides"] = overrides
        if options.tissue_top_face is None and todo:
            LOG.info("== finding the tissue's top face")
            run = Run(
                zos,
                oss,
                Path(tempfile.gettempdir()),
                {
                    "accept_unverified": options.accept_unverified,
                    "index_overrides": options.index_overrides,
                },
            )
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
                found = run.attempt(
                    "find the tissue's top face",
                    lambda: find_top_face(
                        zos,
                        run,
                        Path(temporary),
                        water_index=options.water_index,
                        sampling=options.sampling,
                        max_segments=options.max_segments,
                        hg_dll=options.hg_dll,
                        hg_parameter_values=parse_hg_parameters(options.hg_parameters),
                        hg_index_base=options.hg_parameter_base,
                    ),
                )
            if found is None:
                LOG.error("FAILED: the top face; nothing else was run (see --tissue-top-face)")
                return 1
            options.tissue_top_face = found["top_face"]
            session["top_face_search"] = found
            LOG.info("   the top face is %d", options.tissue_top_face)
        for mode_name in probes_todo:
            verdict = interface_probe(zos, oss, options, mode_name, run_set, layout.Z1_FOLDER)
            options.mapping_verdicts[mode_name] = verdict
            if verdict is None or not verdict["ok"]:
                failures.append(f"interface probe {mode_name}")
        for point in points:
            measured = run_point(zos, oss, options, point, run_set, rays, stamp)
            if measured is None:
                failures.append(point.folder)
            elif not measured.get("skipped"):
                measurements.append(measured)
        LOG.info("Runs: %d. Failed: %d.", len(points), len(failures))
        for failure in failures:
            LOG.info("  FAILED: %s", failure)
        mean_segments = {
            m["mode"]: m["segments_per_ray"] for m in measurements if m["segments_per_ray"]
        }
        if mean_segments:
            LOG.info("Segments per ray (last run of each mode): %s", mean_segments)
        projection = (
            project_full_grid(measurements)
            if options.quick or rays != layout.FULL_RAY_COUNT
            else None
        )
        if projection:
            session["projection_full_grid"] = projection
            LOG.info(
                "Projected full grid (%d runs of %d rays): about %.1f hours; ZRD up to %.1f GB "
                "each, %.0f GB in all. %s",
                projection["runs"],
                layout.FULL_RAY_COUNT,
                projection["hours"],
                projection["zrd_largest_gb"],
                projection["zrd_total_gb"],
                projection["reading"],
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
