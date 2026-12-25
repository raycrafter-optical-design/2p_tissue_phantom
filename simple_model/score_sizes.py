"""Score the WP7 designs at the emitter sizes in use, Ø1.0 and Ø1.5 mm, with both models (#127).

The committed runs (``user_designs.score_designs`` for the full model, ``simple_model.score`` for
the simple one) have emitter discs of radius 2 mm and 0.25 mm. This adds radius 0.5 mm and 0.75 mm
in files of their own, so neither the committed results nor the user-design verdicts change
(``score_designs.EMITTER_RADII_UM`` stays as it is). The rows are scored by the same functions with
the same settings: l_s 97.90 µm, photons per depth, replicates, seeds and project files. The depths
are the committed ones, 0 to 1000 µm by 200, and the 100 µm of the extra runs.

Each design of each size is saved as soon as it is done (``simple_model/cache/``, not committed), and
an interrupted run carries on from there. A saved design made with other settings, project files or
another RayCrafter commit is not used. When every size is done it writes
``user_designs/results/wp7_<mode>_typical_sizes.json`` (full model) and
``simple_model/results/simple_<mode>_typical_sizes.json`` (simple model).

    uv run python -m simple_model.score_sizes [--quick] [--workers 4] [--radii 500]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from datetime import date
from pathlib import Path

from simple_model import score
from user_designs import designs
from user_designs import score_designs as wp7

TYPICAL_RADII_UM = [500.0, 750.0]  # Ø1.0 and Ø1.5 mm (Rob, 2026-12-25)
DEPTHS_UM = sorted([*score.DEPTHS_UM, 100.0])
PROJECTS = ("paraxial", "cousa")
CACHE = Path(__file__).resolve().parent / "cache" / "typical_sizes"


def as_json(value: object) -> object:
    """The value as it reads back from a results file."""
    return json.loads(json.dumps(value, default=str))


def settings(quick: bool, folder: Path) -> dict:
    """Everything a design's result depends on besides the design and the emitter size."""
    photons = wp7.PHOTONS_QUICK if quick else wp7.PHOTONS_FULL
    simple_photons = score.PHOTONS_QUICK if quick else score.PHOTONS_FULL
    if (photons, wp7.REPLICATES) != (simple_photons, score.REPLICATES):
        raise ValueError("the two models' committed runs no longer have the same sampling")
    return as_json(
        {
            "mode": "quick" if quick else "full",
            "raycrafter_pin": wp7.raycrafter_pin(),
            "phantom": asdict(score.phantom()),
            "photons_per_depth": photons,
            "replicates": wp7.REPLICATES,
            "full_seed": wp7.SEED,
            "simple_seed": score.SEED,
            "depths_um": DEPTHS_UM,
            "emitter_thickness_um": wp7.EMITTER_THICKNESS_UM,
            "project_files_sha256": {
                project: hashlib.sha256(
                    designs.scattering_path(project, folder).read_bytes()
                ).hexdigest()
                for project in PROJECTS
            },
        }
    )


def checkpoint_path(cache: Path, mode: str, radius_um: float, name: str) -> Path:
    """Where one design (or the glow check) of one emitter size is kept until the run is done."""
    key = hashlib.sha256(name.encode()).hexdigest()[:12]
    return cache / mode / f"radius_{radius_um:g}um_{key}.json"


def saved(path: Path, wanted: dict) -> dict | None:
    """The saved result, or None if there is none or it was made with other settings."""
    if not path.exists():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    return record["result"] if record["settings"] == wanted else None


def save(path: Path, wanted: dict, result: dict) -> None:
    """Keep one result with its settings (renamed into place, so a file is never half written)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps({"settings": wanted, "result": result}), encoding="utf-8")
    partial.replace(path)


def score_design(project: str, name: str, radius_um: float, photons: int, folder: Path) -> dict:
    """One design at one emitter size, every depth and detector variant, with both models."""
    started = time.perf_counter()
    state = designs.scattering_states(project, folder)[name]
    full = wp7.run_design(state, score.phantom(), radius_um, DEPTHS_UM, photons)
    full["clearances"] = wp7.clearances(state)
    simple = score.wp7_design_rows(name, state, radius_um, photons, DEPTHS_UM)
    return as_json({"full": full, "simple": simple, "seconds": time.perf_counter() - started})


def score_glow(radius_um: float, photons: int) -> dict:
    """The check of the glow's size and angles for one emitter size (``score.glow_check``)."""
    return as_json({"records": score.glow_check(radius_um, photons, DEPTHS_UM)})


def assemble(
    results: dict, names: dict[str, list[str]], radii_um: list[float], made: dict
) -> tuple:
    """The full and the simple model's results, laid out as their committed files.

    Parameters
    ----------
    results
        By (radius in µm, design name), and (radius, "glow") for the glow check.
    names
        The design names of each project.
    radii_um
        The emitter sizes.
    made
        ``settings`` of the run.
    """
    shared = {
        "source": "simple_model/score_sizes.py",
        **{key: value for key, value in made.items() if not key.endswith("_seed")},
        "run_date": date.today().isoformat(),
        "emitter_radii_um": radii_um,
    }
    full = {
        **shared,
        "seed": made["full_seed"],
        "runs": [
            {
                "project": project,
                "phantom": made["phantom"],
                "emitter_radius_um": radius,
                "designs": {name: results[radius, name]["full"] for name in names[project]},
            }
            for radius in radii_um
            for project in names
        ],
    }
    sets = {}
    for radius in radii_um:
        rows: dict[str, list[dict]] = {}
        for project in names:
            for name in names[project]:
                rows.update(results[radius, name]["simple"])
        sets[score.wp7_set_name(radius)] = {"radius_um": radius, "rows": rows}
    simple = {
        **shared,
        "seed": made["simple_seed"],
        "sets": sets,
        "glow_check": {
            f"{radius / 1000:g} mm": results[radius, "glow"]["records"] for radius in radii_um
        },
    }
    return full, simple


def results_paths(quick: bool) -> tuple[Path, Path]:
    """Where the full and the simple model's results go."""
    mode = "quick" if quick else "full"
    return (
        wp7.RESULTS_DIRECTORY / f"wp7_{mode}_typical_sizes.json",
        score.RESULTS_DIRECTORY / f"simple_{mode}_typical_sizes.json",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true", help=f"{wp7.PHOTONS_QUICK} photons a depth")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--folder", type=Path, default=designs.CHALLENGE_FOLDER)
    parser.add_argument(
        "--radii",
        type=float,
        nargs="+",
        choices=TYPICAL_RADII_UM,
        default=TYPICAL_RADII_UM,
        help="run only these emitter radii (µm); the results are written once every size is done",
    )
    options = parser.parse_args(argv)
    made = settings(options.quick, options.folder)
    photons = made["photons_per_depth"]
    names = {
        project: list(designs.scattering_states(project, options.folder)) for project in PROJECTS
    }

    def path_of(radius_um: float, name: str) -> Path:
        return checkpoint_path(CACHE, made["mode"], radius_um, name)

    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=options.workers) as pool:
        running = {}
        for radius in options.radii:
            for project in PROJECTS:
                for name in names[project]:
                    if saved(path_of(radius, name), made) is None:
                        task = pool.submit(
                            score_design, project, name, radius, photons, options.folder
                        )
                        running[task] = (radius, name)
            if saved(path_of(radius, "glow"), made) is None:
                check_photons = photons if options.quick else score.CHECK_PHOTONS
                running[pool.submit(score_glow, radius, check_photons)] = (radius, "glow")
        print(f"{len(running)} to run", flush=True)
        for number, task in enumerate(as_completed(running), start=1):
            radius, name = running[task]
            save(path_of(radius, name), made, task.result())
            elapsed = time.perf_counter() - started
            print(f"{number}/{len(running)} {radius:g} µm {name} ({elapsed:.0f} s)", flush=True)

    wanted = [
        (radius, name)
        for radius in TYPICAL_RADII_UM
        for name in [*names["paraxial"], *names["cousa"], "glow"]
    ]
    results = {(radius, name): saved(path_of(radius, name), made) for radius, name in wanted}
    missing = sum(result is None for result in results.values())
    if missing:
        print(f"{missing} still to run: no results written")
        return 0
    for path, content in zip(
        results_paths(options.quick), assemble(results, names, TYPICAL_RADII_UM, made)
    ):
        path.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
