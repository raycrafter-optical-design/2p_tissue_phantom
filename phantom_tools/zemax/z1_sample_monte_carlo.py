# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["zospy==2.2.0", "numpy"]
# ///
"""Z1: the sample-only non-sequential Monte Carlo, built and run entirely by script (issue #32).

Run by a person on the Windows PC that has OpticStudio (see ``RUN_ZEMAX_SCATTERING.md`` at the
repository root)::

    uv run phantom_tools\\zemax\\z1_sample_monte_carlo.py --check          # connect, stop
    uv run phantom_tools\\zemax\\z1_sample_monte_carlo.py --quick --list   # the plan, no Zemax
    uv run phantom_tools\\zemax\\z1_sample_monte_carlo.py --quick          # a short first run
    uv run phantom_tools\\zemax\\z1_sample_monte_carlo.py                  # the whole grid

The scene is Zinter & Levene's (``scatter_layout.py`` draws it): an isotropic 520 nm source
volume (0.1 x 0.1 x 0.001 mm) at depth d inside a 10 mm cube of index 1.335 with Henyey-Greenstein
bulk scatter (mean path l_s, g = 0.9254, no absorption), under a 0.1 mm N-BK7 coverslip and water,
with a Detector Rectangle in the water. The grid is l_s in {48.95, 73.43, 97.90} um and depth in
{0, 100, 200, 400, 600, 800, 1000} um, in two modes: ``fresnel`` (Split NSC Rays and Use
Polarization on, so reflected child rays go back into the tissue; RayCrafter ``fresnel=True``) and
``no_fresnel`` (both off: full-weight transmission, total internal reflection still happens;
RayCrafter ``fresnel=False``). Splitting off with polarization on is not offered: it matches neither.

Each run writes, in ``zemax_runs/z1_sample_only/Zemax_reference_output/<set>/<mode>/ls_<..>um/
depth_<..>um/``, ``rays.csv.gz`` (the rays that reached the detector in the water; the format is
in ``ray_csv.py``), ``meta.json``, ``scene.zmx``, ``run.json`` and ``run.log``. Each mode also gets
an ``interface_probe/<mode>.json`` that records what OpticStudio does to the energy of a ray at each
interface. The ZRD itself is large and is deleted after reading unless ``--zrd-dir`` is given.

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
    trace_scene,
)
from phantom_tools.zemax.zemax_session import (  # noqa: E402
    LOG,
    Run,
    add_file_log,
    connect,
    plain_deep,
    software_versions,
    start_logging,
)
from phantom_tools.zemax.zrd_reading import (  # noqa: E402
    READERS,
    read_all_segments,
    read_zrd,
    summarise_interfaces,
)

INTERFACE_RAYS = 20_000
INTERFACE_DEPTH_UM = 50
PROGRESS_EVERY = 25_000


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
        f"{layout.QUICK_SCATTERING_LENGTHS_UM[0]} um, depths {list(layout.QUICK_DEPTHS_UM)} um",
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
    parser.add_argument("--water-index", type=float, default=layout.DEFAULT_WATER_INDEX)
    parser.add_argument("--sampling", choices=["Sobol", "Random"], default="Sobol")
    parser.add_argument(
        "--max-segments",
        type=int,
        default=100_000,
        help="NSC maximum segments and intersections per ray (Zemax's default of 100 would cut "
        "scattered rays short)",
    )
    parser.add_argument("--zrd-format", choices=ZRD_FORMATS, default="CompressedBasicData")
    parser.add_argument(
        "--zrd-filter",
        default="none",
        help="'none' (save every ray), 'hits' (only rays that hit the detector: smaller, but "
        "check the detector's flux agrees; the plan's full grid needs this) or a filter string "
        "with {detector} for the detector's object number (e.g. 'H{detector}')",
    )
    parser.add_argument(
        "--zrd-reader", choices=["auto", *READERS], default="auto", help="how the ZRD is read"
    )
    parser.add_argument(
        "--scatter-detail",
        action="store_true",
        help="also count bulk-scatter events on each escaping ray's ancestry (slow)",
    )
    parser.add_argument(
        "--zrd-dir",
        type=Path,
        help="keep the ZRD files in this folder, outside Dropbox (default: a temporary folder, "
        "deleted after reading; a full-grid ZRD can be gigabytes)",
    )
    parser.add_argument("--hg-dll", help="the Henyey-Greenstein DLL file name, if Z0 found another")
    parser.add_argument(
        "--hg-parameters",
        help="DLL parameter values by position, e.g. '0=1.0,1=0.9254', if Z0 showed that the "
        "names are not Transmission then g",
    )
    parser.add_argument("--skip-interface-probe", action="store_true")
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
            f"  {point.mode:13s} l_s {point.scattering_length_um:6.2f} um  "
            f"depth {point.depth_um:4d} um   {state}"
        )
    print(f"ZRD save filter: {zrd_filter_text(options) or 'none (every ray is saved)'}")
    if not options.skip_interface_probe:
        print(f"Interface probe: {INTERFACE_RAYS} rays per mode (once per mode and set)")
    print(f"{todo} of {len(points)} runs to do.")
    return todo


def settings_of(options: argparse.Namespace, point: layout.GridPoint, rays: int) -> dict[str, Any]:
    """Every setting of one run, for ``run.json``."""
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
        "tissue_index": layout.TISSUE_INDEX,
        "anisotropy_g": layout.ANISOTROPY_G,
        "wavelength_um": layout.WAVELENGTH_UM,
        "nsc_requested": {
            "SplitNSCRays": layout.MODES[point.mode].split_rays,
            "UsePolarization": layout.MODES[point.mode].use_polarization,
            "ScatterNSCRays": True,
            "IgnoreErrors": True,
        },
        "raycrafter_equivalent": f"fresnel={layout.MODES[point.mode].raycrafter_fresnel}",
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
    )


def trace_and_read(
    zos: Any, run: Run, options: argparse.Namespace, point: layout.GridPoint, rays: int, work: Path
) -> dict[str, Any]:
    """Save the scene, trace it, read the ZRD and write ``rays.csv.gz``; return ``meta``."""
    mode = layout.MODES[point.mode]
    description = build_for(zos, run, options, point, rays)
    scene.save_scene(run.oss, run.path("scene.zmx"))
    description["objects_read_back"] = scene.describe_scene(zos, run.oss)

    zrd_folder = options.zrd_dir or work
    zrd_folder.mkdir(parents=True, exist_ok=True)
    zrd_path = (
        zrd_folder / f"{point.mode}_ls{point.scattering_length_um:06.2f}_d{point.depth_um:04d}.ZRD"
    )
    trace = trace_scene(
        zos,
        run,
        mode,
        zrd_path,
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
            scene.DETECTOR,
            reader=options.zrd_reader,
            scatter_detail=options.scatter_detail,
            progress_every=PROGRESS_EVERY,
        )
    finally:
        source.close()
    read_seconds = round(time.monotonic() - started, 1)
    rows = write_rays(run.path("rays.csv.gz"), summary.columns)

    power = layout.SOURCE_POWER_W
    meta = {
        "schema_version": SCHEMA_VERSION,
        "mode": point.mode,
        "mode_settings": {"split_rays": mode.split_rays, "use_polarization": mode.use_polarization},
        "raycrafter_equivalent": f"fresnel={mode.raycrafter_fresnel}",
        "scattering_length_um": point.scattering_length_um,
        "depth_um": point.depth_um,
        "anisotropy_g": layout.ANISOTROPY_G,
        "wavelength_um": layout.WAVELENGTH_UM,
        "tissue_index": layout.TISSUE_INDEX,
        "water_index": options.water_index,
        "coverslip": {
            "glass": layout.COVERSLIP_GLASS,
            "thickness_mm": layout.COVERSLIP_THICKNESS_MM,
        },
        "detector_z_mm": description["detector"]["z_mm"],
        "rays_launched": rays,
        "source_power_w": power,
        "rays_read": summary.rays_read,
        "detector_segments": summary.detector_segments,
        "detected_power_w": summary.detected_power_w,
        "escape_fraction": summary.detected_power_w / power,
        "csv_rows": rows,
        "zrd": {
            **summary.as_dict(),
            "trace": {k: v for k, v in trace.items() if k != "zrd_path"},
            "read_seconds": read_seconds,
            "filter": zrd_filter_text(options),
        },
        "detector_flux_w": flux,
        "scene": description,
        "set_up_assumptions": [
            "source slab top face at the stated depth, as RayCrafter's emitter depth_um (so the "
            "centre is 0.5 um deeper)",
            "detector direction and position are as ZRD records them at the hit (assumed "
            "incoming direction, power as detected)",
            "tissue index at 520 nm: see scene.tissue.model_glass.index_at_system_wavelength "
            "(None means not verified)",
        ],
    }
    check_counts(run, options, meta, flux, trace)
    run.write_json("meta.json", meta)
    return meta


def check_counts(
    run: Run, options: argparse.Namespace, meta: dict[str, Any], flux: dict[str, Any], trace: dict
) -> None:
    """Warn where the counts do not agree with each other (never stop: it is a result)."""
    if meta["rays_read"] != meta["rays_launched"] and not zrd_filter_text(options):
        run.warn(
            f"the ZRD holds {meta['rays_read']} rays, but {meta['rays_launched']} were launched "
            "(and no filter was set)"
        )
    total = trace.get("total_ray_energy_w")
    if isinstance(total, float) and abs(total - meta["source_power_w"]) > 1e-6 * total:
        run.warn(
            f"Zemax's total ray energy is {total} W, not the source's {meta['source_power_w']} W"
        )
    detector = flux.get("pixel_0")
    if isinstance(detector, float):
        if abs(detector - meta["detected_power_w"]) > 1e-3 * max(detector, 1e-30):
            run.warn(
                f"the detector counted {detector:.6g} W but the ZRD's detector segments sum to "
                f"{meta['detected_power_w']:.6g} W: check the ZRD reader and the segment meaning"
            )
    else:
        run.warn(
            f"the detector's own flux could not be read ({flux}); the ZRD is not cross-checked"
        )
    if meta["detector_segments"] == 0:
        run.warn("no ray reached the detector")


def copy_output(source: Path, destination: Path, attempts: int = 20) -> None:
    """Copy a finished run into the repository, waiting for any file that is held open."""
    for path in sorted(p for p in source.rglob("*") if p.is_file()):
        target = destination / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(1, attempts + 1):
            try:
                shutil.copyfile(path, target)
                break
            except OSError:
                if attempt == attempts:
                    raise
                time.sleep(0.5)


def set_old_aside(folder: Path, run_set: str, stamp: str, root: Path) -> Path:
    """Move an existing run folder to ``<set>/superseded/<stamp>/...``; nothing is deleted."""
    relative = folder.relative_to(layout.set_folder(run_set, root))
    destination = layout.set_folder(run_set, root) / "superseded" / stamp / relative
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
) -> bool:
    """One grid point in a temporary folder, copied on; return True if no step failed.

    A run that failed goes to ``<set>/_failed/<stamp>/<point>/`` (its ``run.json`` and ``run.log``
    say why), so that it neither passes for the real output nor blocks a rerun.
    """
    destination = layout.run_folder(point, run_set, root)
    if layout.is_done(point, run_set, root):
        if not options.overwrite:
            LOG.info("skip %s (done)", point.folder)
            return True
        LOG.info(
            "%s: the earlier run is now in %s",
            point.folder,
            set_old_aside(destination, run_set, stamp, root),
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
            destination
            if not run.failed
            else (layout.set_folder(run_set, root) / "_failed" / stamp / point.folder)
        )
        copy_output(output, target)
        if run.failed:
            LOG.error("   FAILED: %s (kept in %s)", run.failed, target)
    return not run.failed


def interface_probe(
    zos: Any, oss: Any, options: argparse.Namespace, mode_name: str, run_set: str, root: Path
) -> bool:
    """Record what OpticStudio does to the energy of a ray at each interface, in one mode.

    The scene is the sample's with scattering switched off in the ray trace, a source at 50 um,
    and 20 000 rays, so that rays meet the tissue/coverslip and coverslip/water interfaces (up),
    the tissue's other faces (down and sideways) and the detector. The whole record of every ray is
    read and summarised (``zrd_reading.summarise_interfaces``): for each interface the number of
    children a hit has and their power as a fraction of the parent's, by status flags. Written to
    ``<set>/interface_probe/<mode>.json`` (once; later sessions leave it).
    """
    target = layout.set_folder(run_set, root) / "interface_probe" / f"{mode_name}.json"
    if target.exists() and not options.overwrite:
        LOG.info("skip interface probe %s (done)", mode_name)
        return True
    point = layout.GridPoint(mode_name, layout.SCATTERING_LENGTHS_UM[-1], INTERFACE_DEPTH_UM)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        work = Path(temporary)
        run = Run(zos, oss, work, {"interface_probe": mode_name, "rays": INTERFACE_RAYS})
        LOG.info("== interface probe, %s", mode_name)

        def probe() -> dict[str, Any]:
            description = build_for(zos, run, options, point, INTERFACE_RAYS)
            scene.save_scene(oss, work / "scene.zmx")
            trace = trace_scene(
                zos,
                run,
                layout.MODES[mode_name],
                work / "probe.ZRD",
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
            return {
                "what": "energy at each interface, with bulk scattering off",
                "mode": mode_name,
                "rays": INTERFACE_RAYS,
                "segments": len(segments),
                "interfaces": summarise_interfaces(segments, scene.OBJECT_LABELS),
                "first_segments": segments[:60],
                "trace": {k: v for k, v in trace.items() if k != "zrd_path"},
                "scene": description,
            }

        report = run.attempt(f"interface probe {mode_name}", probe)
        if report is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(plain_deep(report), indent=1) + "\n", encoding="utf-8")
            LOG.info("   %d segments; written %s", report["segments"], target.name)
        return not run.failed


def main(argv: list[str] | None = None) -> int:
    """Run the command line; return the exit status (1 if any step failed)."""
    options = build_parser().parse_args(argv)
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
    session_log = layout.set_folder(run_set) / f"session_{stamp}.log"
    session_log.parent.mkdir(parents=True, exist_ok=True)
    handler = add_file_log(session_log)
    failures = []
    try:
        LOG.info("%s; set '%s', %d runs", software_versions(zos), run_set, len(todo))
        for mode_name in probes_todo:
            if not interface_probe(zos, oss, options, mode_name, run_set, layout.Z1_FOLDER):
                failures.append(f"interface probe {mode_name}")
        for point in points:
            if not run_point(zos, oss, options, point, run_set, rays, stamp):
                failures.append(point.folder)
        LOG.info("Runs: %d. Failed: %d.", len(points), len(failures))
        for failure in failures:
            LOG.info("  FAILED: %s", failure)
    finally:
        LOG.removeHandler(handler)
        handler.close()
        try:
            zos.disconnect()
        except Exception as error:  # noqa: BLE001
            LOG.info("disconnect: %s", error)
    (layout.set_folder(run_set) / f"session_{stamp}.json").write_text(
        json.dumps({"options": plain_deep(vars(options)), "failed": failures}, indent=1) + "\n",
        encoding="utf-8",
    )
    return 1 if failures else 0


if __name__ == "__main__":
    logging.getLogger().setLevel(logging.WARNING)
    raise SystemExit(main())
