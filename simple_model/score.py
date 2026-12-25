"""Score the collection paths with the simple model (issue #74), as the full model scored them.

Two sets, each as the full model ran it, so the two can be compared row by row:

- **WP7** (``user_designs.score_designs``): every scattering design of Rob's paraxial and Cousa
  projects, every detector variant, emitter discs of radius 2 mm and 0.25 mm (1 µm thick), the
  objective refocused on the emitter at each depth;
- **Fig. 6c** (``reproduction.reproduce_zinter_levene``): the paper's five layouts, its
  100 x 100 x 1 µm box emitter, in focus on the emitter at each depth.

Both at l_s 97.90 µm and depths 0 to 1000 µm by 200. It also checks the glow's size and angles
against the full model's scattered light leaving the tissue (``glow_check``). Writes
``simple_model/results/simple_<mode>.json``.

    uv run python -m simple_model.score [--quick] [--workers 6] [--depths 100]
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
from raycrafter import Bench
from raycrafter.core import scattered_collection as scattered
from raycrafter.core.state import OpticalState
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom, escaping_photons

from reproduction import reproduce_zinter_levene as wp5
from reproduction import zinter_levene_design as wp5_design
from simple_model import model
from user_designs import designs
from user_designs import score_designs as wp7

RESULTS_DIRECTORY = Path(__file__).resolve().parent / "results"
SCATTERING_LENGTH_UM = 97.90  # the phantom Z3 validated
DEPTHS_UM = [0.0, 200.0, 400.0, 600.0, 800.0, 1000.0]
FIG_6C_LAYOUTS = 5  # the first five of ``zinter_levene_design.CONFIGURATIONS``
PHOTONS_FULL = 2**20  # a depth, all replicates together (as WP7's full run)
PHOTONS_QUICK = 2**16
REPLICATES = 8
SEED = 1017  # not the full model's: the two draw nothing in common anyway
# The check of the glow's size and angles against the full model's scattered light: WP7's layers
# above the tissue (tissue, 0.17 mm N-BK7 coverslip at 520 nm, air) and photons per depth
CHECK_LAYERS = ((1.335, 0.0), (1.5201, 0.17), (1.0, 2.0))
CHECK_PHOTONS = 2**17


def phantom() -> TissuePhantom:
    """The paper's l_s 97.90 µm phantom."""
    return next(
        each
        for each in wp5.phantoms()
        if abs(each.scattering_length_um - SCATTERING_LENGTH_UM) < 0.01
    )


def arrival_record(depth: scattered.DepthCollection, glow: scattered.DepthCollection) -> dict:
    """One depth: the share at the OBA and the detector (of emitted, with its standard error),
    and the glow's part of the detector's share."""
    oba = depth.place(scattered.OBA)
    detector = depth.place(scattered.DETECTOR)
    return {
        "depth_um": depth.depth_um,
        "oba": oba.fraction_of_emitted,
        "oba_se": oba.standard_error_of_emitted,
        "detector": detector.fraction_of_emitted,
        "detector_se": detector.standard_error_of_emitted,
        "detector_of_oba": detector.fraction_of_oba,
        "detector_from_glow": glow.place(scattered.DETECTOR).fraction_of_emitted,
    }


def score_states(
    variants_of_depth: dict[str, callable],
    focus,
    emitter: Emitter,
    photons: int,
    depths_um: list[float],
) -> dict[str, list[dict]]:
    """Each row's record at each depth. ``variants_of_depth`` maps a row name to a function of
    the focused design giving that row's design; every row shares the objective trace."""
    rows: dict[str, list[dict]] = {name: [] for name in variants_of_depth}
    the_phantom = phantom()
    for depth_um in depths_um:
        focused = focus(depth_um)
        at_depth = replace(emitter, depth_um=depth_um)
        traces = model.objective_traces(focused, the_phantom, at_depth, photons, REPLICATES, SEED)
        for name, variant in variants_of_depth.items():
            state = variant(focused)
            rows[name].append(
                arrival_record(
                    model.depth_collection(state, depth_um, traces["all"]),
                    model.depth_collection(state, depth_um, traces["glow"]),
                )
            )
    return rows


def wp7_design_rows(
    name: str, state: OpticalState, radius_um: float, photons: int, depths_um: list[float]
) -> dict[str, list[dict]]:
    """One WP7 design's rows, one for each detector variant, for one emitter size."""
    tissue_index = phantom().refractive_index
    variants = [v for v in wp7.VARIANTS if v != wp7.H7422 or designs.has_h7422(state)]
    scored = score_states(
        {
            variant: (lambda focused, v=variant: wp7.variant_state(focused, v))
            for variant in variants
        },
        lambda depth_um: designs.focused_on(state, depth_um, tissue_index),
        wp7.emitter(radius_um),
        photons,
        depths_um,
    )
    return {f"{name} ({variant})": record for variant, record in scored.items()}


def wp7_set_name(radius_um: float) -> str:
    """The name of the WP7 set of one emitter size (it gives the disc's radius)."""
    return f"WP7, emitter radius {radius_um / 1000:g} mm"


def wp7_task(
    project: str, radius_um: float, photons: int, depths_um: list[float], folder: Path
) -> dict:
    """Every design and detector variant of one WP7 project, for one emitter size."""
    rows: dict[str, list[dict]] = {}
    for name, state in designs.scattering_states(project, folder).items():
        rows.update(wp7_design_rows(name, state, radius_um, photons, depths_um))
    return {"set": wp7_set_name(radius_um), "radius_um": radius_um, "rows": rows}


def fig_6c_task(photons: int, depths_um: list[float]) -> dict:
    """The paper's five Fig. 6c layouts with its box emitter."""
    bench = Bench.from_project(wp5_design.PROJECT_FILE)
    rows: dict[str, list[dict]] = {}
    for configuration in wp5_design.CONFIGURATIONS[:FIG_6C_LAYOUTS]:
        bench.choose_design(configuration.name)
        state = bench.state()
        scored = score_states(
            {configuration.name: lambda focused: focused},
            lambda depth_um, s=state: wp5.state_at(s, depth_um, "in_focus"),
            wp5.emitter(),
            photons,
            depths_um,
        )
        rows.update(scored)
    return {"set": "Fig. 6c layouts", "radius_um": None, "rows": rows}


def glow_check(radius_um: float, photons: int, depths_um: list[float]) -> list[dict]:
    """The full model's scattered light leaving the tissue (Stage A, ``escaping_photons``), set
    beside the simple model's glow: its median and 90 % radius on the tissue top, its mean
    cos theta in the air above (Lambertian: 2/3) and the glow radius the simple model uses."""
    the_phantom = phantom()
    records = []
    for depth_um in depths_um:
        emitter = replace(wp7.emitter(radius_um), depth_um=depth_um)
        escaped = escaping_photons(
            the_phantom, emitter, photons, layers_above=CHECK_LAYERS, seed=SEED
        )
        scattered_light = escaped.scatter_count > 0
        radius = 1000.0 * np.hypot(escaped.x_mm, escaped.y_mm)[scattered_light]
        sin_air = the_phantom.refractive_index * np.hypot(escaped.L, escaped.M)[scattered_light]
        records.append(
            {
                "depth_um": depth_um,
                "full_median_radius_um": float(np.median(radius)),
                "full_radius_90_um": float(np.quantile(radius, 0.9)),
                "full_mean_cos_in_air": float(np.mean(np.sqrt(np.clip(1 - sin_air**2, 0, 1)))),
                "simple_glow_radius_um": model.glow_radius_um(emitter),
                "simple_mean_cos_in_air": 2.0 / 3.0,
                "full_escaped_scattered": float(scattered_light.sum() / escaped.emitted),
                # At the emitter's middle depth (it is 1 µm thick)
                "simple_glow_share": 0.5
                - model.ballistic_share(
                    depth_um + emitter.thickness_um / 2, the_phantom.scattering_length_um
                ),
            }
        )
    return records


def _run(task: tuple) -> dict:
    kind, *arguments = task
    if kind == "check":
        return {"check": arguments[0], "records": glow_check(*arguments)}
    return wp7_task(*arguments) if kind == "wp7" else fig_6c_task(*arguments)


def run_all(
    quick: bool,
    workers: int,
    depths_um: list[float] | None = None,
    folder: Path = designs.CHALLENGE_FOLDER,
) -> dict:
    """Every set, in parallel processes. ``depths_um`` runs only those depths (an extra run, with
    the same photons, replicates and seed a depth, so a depth is the same in either run)."""
    started = time.perf_counter()
    depths_um = DEPTHS_UM if depths_um is None else depths_um
    photons = PHOTONS_QUICK if quick else PHOTONS_FULL
    tasks = [
        ("wp7", project, radius, photons, depths_um, folder)
        for radius in wp7.EMITTER_RADII_UM
        for project in ("paraxial", "cousa")
    ] + [("fig_6c", photons, depths_um)]
    tasks += [
        ("check", radius, CHECK_PHOTONS if not quick else photons, depths_um)
        for radius in wp7.EMITTER_RADII_UM
    ]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        outputs = list(pool.map(_run, tasks))
    sets: dict[str, dict] = {}
    checks = {
        f"{output['check'] / 1000:g} mm": output["records"]
        for output in outputs
        if "check" in output
    }
    for output in (each for each in outputs if "check" not in each):  # a size's projects: one set
        entry = sets.setdefault(output["set"], {"radius_um": output["radius_um"], "rows": {}})
        entry["rows"].update(output["rows"])
    return {
        "source": "simple_model/score.py",
        "mode": "quick" if quick else "full",
        "raycrafter_pin": wp7.raycrafter_pin(),
        "phantom": asdict(phantom()),
        "photons_per_depth": photons,
        "replicates": REPLICATES,
        "seed": SEED,
        "depths_um": depths_um,
        "sets": sets,
        "glow_check": checks,
        "seconds": time.perf_counter() - started,
    }


def results_path(quick: bool, depths_um: list[float] | None = None) -> Path:
    """Where a run's JSON goes (an extra-depths run has its own file, beside the full run's)."""
    extra = "" if depths_um is None else "_extra_" + "_".join(f"{d:g}um" for d in depths_um)
    return RESULTS_DIRECTORY / f"simple_{'quick' if quick else 'full'}{extra}.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true", help=f"{PHOTONS_QUICK} photons a depth")
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument(
        "--depths", type=float, nargs="+", help="run only these depths (µm), into a separate file"
    )
    parser.add_argument("--folder", type=Path, default=designs.CHALLENGE_FOLDER)
    options = parser.parse_args(argv)
    results = run_all(options.quick, options.workers, options.depths, options.folder)
    RESULTS_DIRECTORY.mkdir(exist_ok=True)
    path = results_path(options.quick, options.depths)
    path.write_text(json.dumps(results, indent=1, default=str) + "\n", encoding="utf-8")
    print(f"{path} ({results['seconds']:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
