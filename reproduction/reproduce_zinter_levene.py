"""Reproduce Zinter & Levene (2011) Figs 5a, 6b, 6c and 7b (simulated) in RayCrafter (#29).

Runs RayCrafter's scattered collection (``core.scattered_collection``, Stage A Monte Carlo then
the sequential trace) on every named design of ``zinter_levene_2011.raycrafter``, writes the
results as JSON in ``results/``, draws the figures with the paper's **digitised** values in
``plots/``, and writes the WP5 acceptance table (``acceptance``) into ``README.md``.

- l_s 48.95, 73.43 and 97.90 um (the paper's "50, 75, 100"); depths 0-1200 um every 25 um
  (``--quick``: every 100 um and PHOTONS_QUICK photons); PHOTONS_FULL photons a depth in
  REPLICATES replicates (RayCrafter rounds each replicate up to a power of two).
- The Optimised design runs at all three l_s (Fig. 5a); every design runs at l_s 97.90 um.
- Fig. 5b: the Optimised design's rays leaving the OBA, carried straight to the dichroic's plane
  (OBA + 58.45 mm) by RayCrafter's ``scattered_rays_at`` (#19), the share inside each centred
  circle against the paper's theta_f, at FIG_5B_DEPTHS_UM, for the three l_s.

Usage::

    uv run python -m reproduction.reproduce_zinter_levene --quick
    uv run python -m reproduction.reproduce_zinter_levene            # full grid
    uv run python -m reproduction.reproduce_zinter_levene --report-only results/zinter_levene_quick.json
"""

from __future__ import annotations

import argparse
import json
import re
import time
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path

import numpy as np
from raycrafter import Bench
from raycrafter.core import scattered_collection as sc
from raycrafter.core.scattered_rays_at import scattered_rays_at
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom

from phantom_tools.paper import load_digitised, load_setup
from reproduction import acceptance
from reproduction import zinter_levene_design as design
from reproduction.objective_transmission import objective_transmission

RESULTS_DIRECTORY = design.REPRODUCTION_DIRECTORY / "results"
PLOTS_DIRECTORY = design.REPRODUCTION_DIRECTORY / "plots"
README = design.REPRODUCTION_DIRECTORY / "README.md"
PHOTONS_FULL = 500_000
PHOTONS_QUICK = 131_072
REPLICATES = 4
DEPTH_STEP_FULL_UM = 25.0
DEPTH_STEP_QUICK_UM = 100.0
DEPTH_MAX_UM = 1200.0
RAYCRAFTER_PIN_PATTERN = r"raycrafter\.git@([0-9a-f]{40})"

# Figure places, found by the start of RayCrafter's place name
PLACE_KEYS = (
    (sc.OFA, "OFA"),
    (sc.OBA, "OBA"),
    (design.DICHROIC_LABEL, "Dichroic"),
    (design.LENS_1_LABEL, "Lens 1"),
    (design.LENS_2_LABEL, "Lens 2"),
    (design.WINDOW_LABEL, "H7422 window"),
    (design.BORE_FRONT_LABEL, "Bore stop (window end)"),
    (design.BORE_BACK_LABEL, "Bore stop (PMT end)"),
    (sc.IMAGE_PLANE, "Image plane"),
    (sc.DETECTOR, "Detector"),
)
FOCUS_NOTE = (
    "The objective focuses on the emitter at each depth: it moves towards the sample by "
    "depth x n_water / n_tissue (assumed: the paper does not say; a microscope focuses on the "
    "plane it images)"
)
FIXED_FOCUS_NOTE = "Sensitivity: the objective stays focused on the tissue top at every depth"
FIG_5B_DEPTHS_UM = (0.0, 1000.0)
# Circles at the dichroic's plane: from the OBA's own diameter (theta_f 0) to theta_f about 18
# degrees, with the paper's Ø23 and Ø38
FIG_5B_DIAMETERS_MM = sorted({*np.round(np.arange(17.1, 55.6, 0.5), 2).tolist(), 23.0, 38.0})


def place_key(place: str) -> str:
    """The figure's name for a RayCrafter place."""
    return next(key for prefix, key in PLACE_KEYS if place.startswith(prefix))


def phantoms() -> list[TissuePhantom]:
    """The paper's three phantoms, from the set-up file."""
    carlo = load_setup()["monte_carlo"]
    return [
        TissuePhantom(
            f"Zinter 2011 l_s {length:g}",
            length,
            carlo["emission_anisotropy_g"]["value"],
            carlo["medium_index"]["value"],
            box_mm=tuple(carlo["scattering_volume_mm"]["value"]),
            wavelength_nm=carlo["wavelength_nm"]["value"],
        )
        for length in carlo["emission_scattering_length_um"]["value"]
    ]


def emitter() -> Emitter:
    """The paper's 100 x 100 x 1 um box source."""
    size = load_setup()["monte_carlo"]["emitter_size_um"]["value"]
    return Emitter("box", size_x_um=size[0], size_y_um=size[1], thickness_um=size[2])


def depth_grid(quick: bool) -> list[float]:
    """Emitter depths (um)."""
    step = DEPTH_STEP_QUICK_UM if quick else DEPTH_STEP_FULL_UM
    return [float(depth) for depth in np.arange(0.0, DEPTH_MAX_UM + step / 2, step)]


def designs_for(phantom: TissuePhantom) -> list[str]:
    """Every design at l_s 97.90 um (Figs 6 and 7); the Optimised one alone otherwise (5a)."""
    names = [configuration.name for configuration in design.CONFIGURATIONS]
    return names if phantom.scattering_length_um > 90 else names[:1]


def _empty_run(name: str, phantom: TissuePhantom) -> dict:
    configuration = next(c for c in design.CONFIGURATIONS if c.name == name)
    return {
        "design": name,
        "paper_curve": configuration.paper_curve,
        "l_s_um": phantom.scattering_length_um,
        "depths_um": [],
        "photons": [],
        "places": {},
        "escape": [],
        "notes": [],
    }


def _append(run: dict, depth: sc.DepthCollection) -> None:
    run["depths_um"].append(depth.depth_um)
    run["photons"].append(depth.photons)
    run["escape"].append(depth.escape)
    for arrival in depth.places:
        entry = run["places"].setdefault(
            place_key(arrival.place),
            {
                "raycrafter_place": arrival.place,
                "z_mm": arrival.z_mm,
                "fraction_of_emitted": [],
                "se_of_emitted": [],
                "fraction_of_oba": [],
                "se_of_oba": [],
            },
        )
        entry["fraction_of_emitted"].append(arrival.fraction_of_emitted)
        entry["se_of_emitted"].append(arrival.standard_error_of_emitted)
        entry["fraction_of_oba"].append(arrival.fraction_of_oba)
        entry["se_of_oba"].append(arrival.standard_error_of_oba)


def run_phantom(
    phantom: TissuePhantom, depths: list[float], photons: int, fixed_focus: bool = False
) -> dict:
    """Every design that needs ``phantom``, at every depth (one process; Stage A and the
    objective trace are shared by the designs through RayCrafter's cache). The objective
    focuses on the emitter at each depth (``design.focused_on``) unless ``fixed_focus``."""
    started = time.perf_counter()
    bench = Bench.from_project(design.PROJECT_FILE)
    states = {}
    for name in designs_for(phantom):
        bench.choose_design(name)
        states[name] = bench.state()
    runs = {name: _empty_run(name, phantom) for name in states}
    for depth in depths:
        for name, state in states.items():
            if not fixed_focus:
                state = design.focused_on(state, depth)
            result = sc.compute_scattered_collection(
                state, phantom, emitter(), depths_um=[depth], photons=photons, replicates=REPLICATES
            )
            if result.unavailable_reason:
                raise RuntimeError(f"{name}: {result.unavailable_reason}")
            _append(runs[name], result.depths[0])
            runs[name]["notes"] = result.notes
    optimised = states[acceptance.PRIMARY_DESIGN]
    fig_5b_curves = [
        fig_5b(
            optimised if fixed_focus else design.focused_on(optimised, depth),
            phantom,
            depth,
            photons,
        )
        for depth in FIG_5B_DEPTHS_UM
    ]
    return {
        "runs": list(runs.values()),
        "fig_5b": fig_5b_curves,
        "seconds": time.perf_counter() - started,
    }


def raycrafter_pin() -> str:
    """The RayCrafter commit this repository pins (pyproject.toml)."""
    text = (design.REPOSITORY / "pyproject.toml").read_text()
    return re.search(RAYCRAFTER_PIN_PATTERN, text).group(1)


def fig_5b(state, phantom: TissuePhantom, depth_um: float, photons: int) -> dict:
    """Fig. 5b at one depth: the share of the OBA's light inside each circle of
    FIG_5B_DIAMETERS_MM at the dichroic's plane (``state`` is the Optimised design, focused)."""
    dichroic = next(
        index
        for index, element in enumerate(state.elements)
        if element.label.startswith(design.DICHROIC_LABEL)
    )
    result = scattered_rays_at(
        state,
        phantom,
        emitter(),
        depth_um,
        element=dichroic,
        aperture_diameters_mm=FIG_5B_DIAMETERS_MM,
        photons=photons,
        replicates=REPLICATES,
    )
    if result.unavailable_reason:
        raise RuntimeError(f"Fig. 5b: {result.unavailable_reason}")
    return {
        "l_s_um": phantom.scattering_length_um,
        "depth_um": depth_um,
        "plane": result.plane,
        "distance_mm": result.distance_mm,
        "oba_radius_mm": result.oba_radius_mm,
        "diameters_mm": [each.diameter_mm for each in result.apertures],
        "theta_f_deg": [each.theta_f_deg for each in result.apertures],
        "fraction_of_oba": [each.fraction_of_oba for each in result.apertures],
        "se_of_oba": [each.standard_error for each in result.apertures],
        "notes": result.notes,
    }


def run_all(quick: bool, fixed_focus: bool = False) -> dict:
    """Run every phantom (in parallel processes) and return the results."""
    started = time.perf_counter()
    depths = depth_grid(quick)
    photons = PHOTONS_QUICK if quick else PHOTONS_FULL
    with ProcessPoolExecutor(max_workers=3) as pool:
        outputs = list(
            pool.map(run_phantom, phantoms(), [depths] * 3, [photons] * 3, [fixed_focus] * 3)
        )

    bench = Bench.from_project(design.PROJECT_FILE)
    bench.choose_design(design.CONFIGURATIONS[0].name)
    transmission = objective_transmission(bench.state())
    runs = [run for output in outputs for run in output["runs"]]
    for run in runs:
        run["objective_transmission_mgf2"] = transmission["mgf2_single_layer"]
    results = {
        "source": "reproduction/reproduce_zinter_levene.py",
        "mode": mode_name(quick, fixed_focus),
        "focus": FIXED_FOCUS_NOTE if fixed_focus else FOCUS_NOTE,
        "raycrafter_version": version("raycrafter"),
        "raycrafter_pin": raycrafter_pin(),
        "project_file": design.PROJECT_FILE.name,
        "photons_requested_per_depth": photons,
        "replicates": REPLICATES,
        "depths_um": depths,
        "seconds_per_phantom": {
            f"{phantom.scattering_length_um:g}": output["seconds"]
            for phantom, output in zip(phantoms(), outputs)
        },
        "wall_seconds": time.perf_counter() - started,
        "objective_transmission": transmission,
        "fig_5b": [curve for output in outputs for curve in output["fig_5b"]],
        "runs": runs,
    }
    return results


def mode_name(quick: bool, fixed_focus: bool) -> str:
    """ "quick" or "full", with "_fixed_focus" for the sensitivity run."""
    return ("quick" if quick else "full") + ("_fixed_focus" if fixed_focus else "")


def results_path(quick: bool, fixed_focus: bool = False) -> Path:
    """Where a run's JSON goes."""
    return RESULTS_DIRECTORY / f"zinter_levene_{mode_name(quick, fixed_focus)}.json"


def write_readme_tables(results: dict, results_file: Path) -> None:
    """Replace README.md's generated block for this mode (quick, full, ...) with the acceptance
    tables for ``results`` (appended if the README has none yet)."""
    digitised = load_digitised()
    rows = acceptance.acceptance_rows(results, digitised)
    failures = sum(not row["passed"] for row in rows)
    transmission = results["objective_transmission"]
    photons = results["runs"][0]["photons"][0]
    source = results_file.relative_to(design.REPRODUCTION_DIRECTORY)
    block = "\n\n".join(
        [
            f"Generated by `reproduce_zinter_levene.py` from `{source}` "
            f"({results['mode']} run: {photons} photons a depth in {results['replicates']} "
            f"replicates, depths every {results['depths_um'][1] - results['depths_um'][0]:g} um; "
            f"RayCrafter {results['raycrafter_pin'][:7]}). Paper values are **digitised** "
            f"(±1-2 points). {results['focus']}. **{failures} of {len(rows)} checks fail.**",
            acceptance.markdown_table(rows),
            "**Extra, not a verdict:** the OBA times the objective's estimated transmission "
            f"(single-layer MgF₂, normal incidence: T = {transmission['mgf2_single_layer']:.3f}; "
            f"uncoated {transmission['uncoated']:.3f}; #45), and every digitised Fig. 5b point "
            "(the 'at depth' column is theta_f in degrees for these).",
            acceptance.markdown_table(acceptance.extra_rows(results, digitised)),
            "**Sensitivity:** every design against its Fig. 6c curve (detector / OBA).",
            acceptance.sensitivity_table(acceptance.sensitivity_rows(results, digitised)),
        ]
    )
    text = README.read_text()
    start, end = (f"<!-- acceptance-{results['mode']}:{edge} -->" for edge in ("start", "end"))
    if start not in text:
        text += f"\n{start}\n{end}\n"
    before, rest = text.split(start)
    after = rest.split(end)[1]
    README.write_text(f"{before}{start}\n{block}\n{end}{after}")


def main() -> None:
    """Command line: see the module's description."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true", help="100 um steps, fewer photons")
    parser.add_argument("--report-only", type=Path, help="plots and README from this JSON")
    parser.add_argument(
        "--fixed-focus",
        action="store_true",
        help="sensitivity: keep the objective focused on the tissue top at every depth",
    )
    parser.add_argument("--no-build", action="store_true", help="do not rebuild the project file")
    arguments = parser.parse_args()

    from reproduction import plots  # matplotlib only when drawing

    if arguments.report_only:
        results_file = arguments.report_only.resolve()
        results = json.loads(results_file.read_text())
    else:
        if not arguments.no_build:
            design.write_project()
        results = run_all(arguments.quick, arguments.fixed_focus)
        results_file = results_path(arguments.quick, arguments.fixed_focus)
        RESULTS_DIRECTORY.mkdir(exist_ok=True)
        results_file.write_text(json.dumps(results, indent=1) + "\n")
        print(f"{results_file}: {results['wall_seconds']:.0f} s")
    PLOTS_DIRECTORY.mkdir(exist_ok=True)
    for path in plots.draw_all(results, load_digitised(), PLOTS_DIRECTORY):
        print(path)
    write_readme_tables(results, results_file)


if __name__ == "__main__":
    main()
