"""Score Rob's collection-path designs under tissue scattering (WP7, issue #35).

Runs RayCrafter's ``compute_scattered_collection`` on every scattering design of
``designs.scattering_states`` (the ``*_scattering.raycrafter`` copies), for:

- the paper's three phantoms (l_s 48.95, 73.43, 97.90 µm; g 0.9254; n 1.335; 520 nm) and a
  non-scattering one at depth 0 (the ballistic reference, with the same machinery);
- emitters: discs of radius 2 mm (the design's field) and 0.25 mm, 1 µm thick;
- depths 0 to 1000 µm by 200, the objective refocused on the emitter at each depth;
- each design as built (with the H7422 bore in front of the 3.5 x 3.5 mm detector) and with the
  bare detector (``designs.without_h7422``), as in Rob's ballistic analysis.

It also gives the Fig. 5b-style cumulative curves at the cube entrance (``cumulative_at``): the
share of the light leaving the objective that reaches the cube's entrance plane (through the Ø52
opening and L1) inside a port of diameter D, for D from 10 to 80 mm.

Writes ``user_designs/results/wp7_<mode>.json``. ``--quick`` uses fewer photons.

    uv run python -m user_designs.score_designs [--quick] [--workers 6] [--depths 100]
"""

from __future__ import annotations

import argparse
import json
import math
import re
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from functools import cache
from importlib import metadata
from pathlib import Path

import numpy as np
from optiland.rays import RealRays
from raycrafter import Bench
from raycrafter.core import collection
from raycrafter.core import scattered_collection as scattered
from raycrafter.core.detector import changed_detector
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import local_z
from raycrafter.core.state import OpticalState, PlacedAperture, PlacedLens
from raycrafter.core.tissue_scattering import NON_SCATTERING, Emitter, TissuePhantom

from reproduction.reproduce_zinter_levene import phantoms
from user_designs import designs

RESULTS_DIRECTORY = Path(__file__).resolve().parent / "results"
REPOSITORY = Path(__file__).resolve().parents[1]
PIN_PATTERN = r"raycrafter\.git@([0-9a-f]{40})"

DEPTHS_UM = [0.0, 200.0, 400.0, 600.0, 800.0, 1000.0]
EMITTER_RADII_UM = [2000.0, 250.0]
EMITTER_THICKNESS_UM = 1.0
PHOTONS_FULL = 2**20  # a depth, all replicates together
PHOTONS_QUICK = 2**16
REPLICATES = 8
SEED = scattered.SEED
# Fig. 5b-style curves at the cube entrance
CUMULATIVE_DIAMETERS_MM = [float(d) for d in np.arange(10.0, 80.5, 1.0)]
CUMULATIVE_DEPTHS_UM = [0.0, 1000.0]
# One design per distinct path up to the cube entrance (the others share it)
CUMULATIVE_DESIGNS = (
    "S1 DFM2/M, BA Ø20",
    "S1 DFM2/M, BA Ø12",
    "C1 Cousa, DFM2/M",
    "C4 Cousa, DFM32R1/M + AC508-075-A",
    "F3 DFM2/M, AC508-075 L1 (paraxial)",
)
CUBE_PORTS_MM = {"DFM1": 22.9, "DFM32R1/M": 29.2, "DFM2/M": 48.3}
# The detector variants. "bare detector" is Rob's 3.5 x 3.5 mm square as designed (the reference).
# "PDA45" is the Thorlabs PDA45 SiPM he means, from its STEP file (TTN305143-E0W): a 3.0 x 3.0 mm
# active area, its tightest opening Ø9.9 mm 2.1 mm in front of it; no window was found, none is
# assumed. "3.0 mm square, no opening" checks how much the opening costs. The H7422 has its Ø5
# cathode behind its window and Ø7.2 bore.
H7422, BARE, PDA45, PDA45_OPEN = (
    "H7422 bore",
    "bare detector",
    "PDA45",
    "3.0 mm square, no opening",
)
VARIANTS = (H7422, BARE, PDA45, PDA45_OPEN)
PDA45_ACTIVE_MM = 3.0
PDA45_OPENING_MM = 9.9  # the tightest bore of the SM1 boss (STEP)
PDA45_OPENING_TO_ACTIVE_MM = 2.1
PDA45_BOSS_FRONT_MM = 3.3  # the SM1 boss's front (Ø26.3) in front of the active surface
PDA45_FACE_MM = 1.14  # the housing face (52.9 x 59.2 mm) in front of the active surface
PDA45_OPENING_LABEL = "PDA45 opening (Ø9.9, STEP)"
H7422_FRONT_TO_CATHODE_MM = 16.3
# The cube port, opened to find where the rays cross its plane (an open aperture has no surface)
OPENED_PORT_MM = 1000.0


def emitter(radius_um: float) -> Emitter:
    """A disc emitter of the given radius, 1 µm thick, on the axis."""
    return Emitter("disc", radius_um=radius_um, thickness_um=EMITTER_THICKNESS_UM)


@cache
def _aperture_template() -> PlacedAperture:
    bench = Bench(empty=True)
    bench.add_aperture(front_z_mm=50.0, diameter_mm=PDA45_OPENING_MM)
    return bench.state().elements[0]


def bare(state: OpticalState) -> OpticalState:
    """Rob's design as drawn: no H7422 recess, his 3.5 x 3.5 mm square detector."""
    return designs.without_h7422(state) if designs.has_h7422(state) else designs.rob_detector(state)


def pda45(state: OpticalState, opening: bool) -> OpticalState:
    """The PDA45: its 3.0 x 3.0 mm active area on the image plane, with (or without) its Ø9.9
    opening PDA45_OPENING_TO_ACTIVE_MM in front of it."""
    drawn = bare(state)
    drawn = replace(
        drawn,
        detector=changed_detector(
            drawn.detector, "rectangle", width_mm=PDA45_ACTIVE_MM, height_mm=PDA45_ACTIVE_MM
        ),
    )
    if not opening:
        return drawn
    face_z = drawn.image_z - PDA45_OPENING_TO_ACTIVE_MM
    if drawn.elements[-1].back_z >= face_z:
        raise ValueError("the last element is inside the PDA45 housing")
    stop = replace(
        _aperture_template(), z=face_z, diameter_mm=PDA45_OPENING_MM, label=PDA45_OPENING_LABEL
    )
    return replace(drawn, elements=[*drawn.elements, stop])


def variant_state(state: OpticalState, variant: str) -> OpticalState:
    """The design with one detector variant (see VARIANTS)."""
    if variant == H7422:
        return state
    if variant == BARE:
        return bare(state)
    return pda45(state, opening=variant == PDA45)


def clearances(state: OpticalState) -> dict:
    """Free space from the last lens's back vertex to each detector's front (mm; negative: they
    collide): the PDA45's SM1 boss front and housing face, and the H7422 module's front face."""
    drawn = bare(state)
    lenses = [e for e in drawn.elements if isinstance(e, PlacedLens) and e.window is None]
    gap = drawn.image_z - lenses[-1].back_z
    return {
        "last_lens": lenses[-1].label or lenses[-1].part_number,
        "lens_to_detector_mm": gap,
        "pda45_boss_clearance_mm": gap - PDA45_BOSS_FRONT_MM,
        "pda45_face_clearance_mm": gap - PDA45_FACE_MM,
        "h7422_front_clearance_mm": gap - H7422_FRONT_TO_CATHODE_MM,
    }


def depth_record(depth: scattered.DepthCollection) -> dict:
    """One depth's result as plain data."""
    return {
        "depth_um": depth.depth_um,
        "photons": depth.photons,
        "places": [asdict(place) for place in depth.places],
        "losses": depth.losses,
        "escape": depth.escape,
        "outside_fit": depth.outside_fit,
    }


def run_design(
    state: OpticalState,
    phantom: TissuePhantom,
    radius_um: float,
    depths_um: list[float],
    photons: int,
) -> dict:
    """Every depth and both detector variants of one design (refocused at each depth)."""
    variants = [v for v in VARIANTS if v != H7422 or designs.has_h7422(state)]
    record: dict = {variant: [] for variant in variants}
    notes: list[str] = []
    for depth_um in depths_um:
        focused = designs.focused_on(state, depth_um, phantom.refractive_index)
        for variant in variants:
            result = scattered.compute_scattered_collection(
                variant_state(focused, variant),
                phantom,
                emitter(radius_um),
                depths_um=[depth_um],
                photons=photons,
                replicates=REPLICATES,
                seed=SEED,
            )
            if result.unavailable_reason:
                raise RuntimeError(result.unavailable_reason)
            record[variant].append(depth_record(result.depths[0]))
            notes = result.notes
    record["notes"] = notes
    return record


def cumulative_at(
    state: OpticalState,
    phantom: TissuePhantom,
    radius_um: float,
    depth_um: float,
    plane_label: str,
    diameters_mm: list[float],
    photons: int,
) -> dict:
    """The share of the light leaving the objective that reaches the plane of the element
    labelled ``plane_label`` (traced through everything in front of it, that element opened)
    inside a circle of each diameter, with its standard error over the replicates."""
    state = designs.focused_on(state, depth_um, phantom.refractive_index)
    index = designs.element_index(state, plane_label)
    opened = replace(
        state,
        elements=[
            replace(element, diameter_mm=OPENED_PORT_MM) if number == index else element
            for number, element in enumerate(state.elements)
        ],
    )
    traced = scattered.phantom_objective_rays(
        opened, phantom, replace(emitter(radius_um), depth_um=depth_um), photons, REPLICATES, SEED
    )
    optic = build_optic(opened)
    surfaces = optic.surfaces.surfaces
    plane_surface = opened.surface_range(index)[0]
    shift_mm = local_z(opened, optic, 0.0)
    shares = []
    for each in traced:
        values = dict(each.leaving.rays, z=each.leaving.rays["z"] + shift_mm)
        rays = RealRays(
            x=values["x"], y=values["y"], z=values["z"], L=values["L"], M=values["M"],
            N=values["N"], intensity=values["i"], wavelength=values["w"],
        )  # fmt: skip
        going = each.leaving.collected.copy()
        for number in range(collection.objective_last_surface(opened) + 1, plane_surface + 1):
            surfaces[number].trace(rays, record=False)
            going &= collection._going(rays)
        radius = np.hypot(np.asarray(rays.x, dtype=float), np.asarray(rays.y, dtype=float))
        inside = [
            float(np.count_nonzero(going & (radius <= diameter / 2.0)) / max(each.at_back, 1))
            for diameter in diameters_mm
        ]
        shares.append(inside)
    shares_array = np.array(shares)
    return {
        "depth_um": depth_um,
        "plane": plane_label,
        "plane_z_mm": float(opened.elements[index].z),
        "diameters_mm": list(diameters_mm),
        "fraction_of_oba": shares_array.mean(axis=0).tolist(),
        "se_of_oba": (shares_array.std(axis=0, ddof=1) / math.sqrt(len(shares))).tolist(),
    }


def _task(
    project: str,
    phantom: TissuePhantom,
    radius_um: float,
    photons: int,
    folder: Path,
    depths_um: list[float] | None = None,
) -> dict:
    """One project's designs, one phantom and emitter, every depth (one process).

    ``depths_um`` runs only those depths (an extra run, without the cumulative curves)."""
    states = designs.scattering_states(project, folder)
    if depths_um is not None:
        depths = depths_um
    else:
        depths = [0.0] if math.isinf(phantom.scattering_length_um) else DEPTHS_UM
    output = {
        "project": project,
        "phantom": asdict(phantom),
        "emitter_radius_um": radius_um,
        "designs": {},
        "cumulative": {},
    }
    for name, state in states.items():
        output["designs"][name] = run_design(state, phantom, radius_um, depths, photons)
        output["designs"][name]["clearances"] = clearances(state)
        wanted = (
            depths_um is None
            and name in CUMULATIVE_DESIGNS
            and abs(phantom.scattering_length_um - 97.90) < 0.01
        )
        if wanted:
            plane = designs.cube_entrance(name)
            output["cumulative"][name] = [
                cumulative_at(
                    state, phantom, radius_um, depth, plane, CUMULATIVE_DIAMETERS_MM, photons
                )
                for depth in CUMULATIVE_DEPTHS_UM
            ]
    return output


def raycrafter_pin() -> str:
    """The RayCrafter commit this run uses: the installed one if pip recorded it, else the one
    ``pyproject.toml`` pins (they differ when an extra run reuses an older commit, #74)."""
    try:
        direct_url = json.loads(metadata.distribution("raycrafter").read_text("direct_url.json"))
        commit = direct_url["vcs_info"]["commit_id"]
        if re.fullmatch("[0-9a-f]{40}", commit):
            return commit
    except (metadata.PackageNotFoundError, TypeError, KeyError, ValueError):
        pass
    found = re.search(PIN_PATTERN, (REPOSITORY / "pyproject.toml").read_text())
    return found.group(1) if found else "unknown"


def run_all(
    quick: bool,
    workers: int,
    folder: Path = designs.CHALLENGE_FOLDER,
    depths_um: list[float] | None = None,
) -> dict:
    """Every task, in parallel processes.

    With ``depths_um`` only those depths run, for the l_s 97.90 µm phantom alone (the one the
    simple model's comparison reads), with the same photons, replicates and seed as the full run."""
    started = time.perf_counter()
    photons = PHOTONS_QUICK if quick else PHOTONS_FULL
    reference = replace(NON_SCATTERING, wavelength_nm=designs.WAVELENGTH_NM)
    if depths_um is None:
        the_phantoms = [*phantoms(), reference]
    else:
        the_phantoms = [p for p in phantoms() if abs(p.scattering_length_um - 97.90) < 0.01]
    tasks = [
        (project, phantom, radius, photons, folder, depths_um)
        for phantom in the_phantoms
        for project in ("paraxial", "cousa")
        for radius in EMITTER_RADII_UM
    ]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        outputs = list(pool.map(_task, *zip(*tasks)))
    return {
        "mode": "quick" if quick else "full",
        "folder": str(folder),
        "raycrafter_pin": raycrafter_pin(),
        "photons_per_depth": photons,
        "replicates": REPLICATES,
        "seed": SEED,
        "depths_um": DEPTHS_UM if depths_um is None else depths_um,
        "emitter_radii_um": EMITTER_RADII_UM,
        "emitter_thickness_um": EMITTER_THICKNESS_UM,
        "cube_ports_mm": CUBE_PORTS_MM,
        "designs": [asdict(design) for design in designs.DESIGNS],
        "runs": outputs,
        "seconds": time.perf_counter() - started,
    }


def results_path(quick: bool, depths_um: list[float] | None = None) -> Path:
    """Where a run's JSON goes (an extra-depths run has its own file, beside the full run's)."""
    extra = "" if depths_um is None else "_extra_" + "_".join(f"{d:g}um" for d in depths_um)
    return RESULTS_DIRECTORY / f"wp7_{'quick' if quick else 'full'}{extra}.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true", help=f"{PHOTONS_QUICK} photons a depth")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--folder", type=Path, default=designs.CHALLENGE_FOLDER)
    parser.add_argument(
        "--depths",
        type=float,
        nargs="+",
        help="run only these depths (µm), l_s 97.90 µm only, into a separate file",
    )
    options = parser.parse_args(argv)
    results = run_all(options.quick, options.workers, options.folder, options.depths)
    RESULTS_DIRECTORY.mkdir(exist_ok=True)
    path = results_path(options.quick, options.depths)
    path.write_text(json.dumps(results, indent=1, default=str) + "\n", encoding="utf-8")
    print(f"{path} ({results['seconds']:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
