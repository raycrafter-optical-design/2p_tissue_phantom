"""The Z3 end-to-end scene, grid and output layout: numbers and paths only (no Zemax, no RayCrafter).

Z3 (plan WP6, issue #34) is Zinter & Levene's whole system in OpticStudio's non-sequential mode: the
Z1 sample (scattering tissue, coverslip, water), the Olympus 20x objective, the dichroic's clear
aperture, Lens 1, Lens 2 and the H7422 recess, ending on the photocathode. Everything behind the
water comes from ``geometry.json``, which ``z3_geometry.py`` writes from RayCrafter's own WP5 designs
(``reproduction/``), so that both programs trace the same system. The frame is Z1's: millimetres,
z up from the tissue top (z = 0) towards the objective.

The places of Figs 6b and 6c are not detectors in the scene. A ray *reaches* a place when, from the
objective's front surface on, it meets every surface of the sequential design in order, each inside
its clear semi-diameter (``z3_sequence.py``): the same test as RayCrafter's sequential trace. Pure
apertures (the OBA, the dichroic, the bore stops) need no object: the ray's crossing of their plane
is found from its path. Only the photocathode is an object (an absorbing detector) so that the rays
end there.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from phantom_tools.zemax import scatter_layout as z1_layout

REPOSITORY_ROOT = z1_layout.REPOSITORY_ROOT
Z3_FOLDER = z1_layout.RUNS_FOLDER / "z3_end_to_end"
GEOMETRY_FILE = Z3_FOLDER / "geometry.json"
SQUARE_GEOMETRY_FILE = Z3_FOLDER / "geometry_square.json"  # the designs with the square cathode
RAYCRAFTER_RESULTS = REPOSITORY_ROOT / "reproduction" / "results" / "zinter_levene_full.json"
# The runs of the designs with the disc photocathode, but for HC125
RAYCRAFTER_DISC_RESULTS = RAYCRAFTER_RESULTS.with_name("sensitivity_fig6c_full.json")
# RayCrafter's WP5 set-up run in Zemax's mode (fresnel=False) by ``compare_z3`` at every point
RAYCRAFTER_NO_FRESNEL = Z3_FOLDER / "raycrafter_no_fresnel.json"
RAYCRAFTER_NO_FRESNEL_SQUARE = Z3_FOLDER / "raycrafter_no_fresnel_square.json"
OUTPUT_FOLDER = z1_layout.OUTPUT_FOLDER

# --- the grid (plan WP6 Z3) ----------------------------------------------------------------------
SCATTERING_LENGTH_UM = 97.90  # the paper's "100"; ``use_scattering_length`` changes it for a run
# The paper's three phantoms (Table 1): nominal l_s -> actual, in um. Only l_s differs between them.
SCATTERING_LENGTHS_UM = {50: 48.95, 75: 73.43, 100: 97.90}
DEFAULT_NOMINAL_L_S = 100
DEPTHS_UM = (0, 200, 400, 600, 800, 1000)
# Configuration key -> the WP5 design it reproduces (reproduction/zinter_levene_design.py): the ones
# with the Ø5 disc photocathode, as Zemax traced them. geometry.json and the reference output have
# their names from before the square one became primary (#110): "0 Optimised (paper)" and so on
CONFIGURATIONS = {
    "optimised": "13 Optimised, Ø5 disc cathode (sensitivity)",
    "lens_2_only": "14 Lens 2 only, Ø5 disc cathode (sensitivity)",
    "hc125": "2 HC125",
    "lens_1_only": "15 Lens 1 only, Ø5 disc cathode (sensitivity)",
    "no_lenses": "16 No lenses, Ø5 disc cathode (sensitivity)",
}
DEFAULT_CONFIGURATIONS = ("optimised", "lens_2_only")  # the plan's minimum
# The same layouts with the paper's 5 x 5 mm photocathode, the primary designs since #110
# (``--cathode square``). HC125 is not here: its module has its own round Ø21 photocathode
SQUARE_CONFIGURATIONS = {
    "optimised": "0 Optimised (paper)",
    "lens_2_only": "1 Lens 2 only",
    "lens_1_only": "3 Lens 1 only",
    "no_lenses": "4 No lenses",
}
CATHODES = ("round", "square")
DEFAULT_CATHODE = "round"  # what every set without "square" in its name was traced with
FULL_RAY_COUNT = z1_layout.FULL_RAY_COUNT
QUICK_RAY_COUNT = 50_000
QUICK_DEPTHS_UM = (0, 1000)
MODE = "no_fresnel"  # see log.md (2026-12-08, Z3): the objective is geometric in RayCrafter

# --- the scene ------------------------------------------------------------------------------------
# The absorbing plane at the image plane: wide enough to end every ray going forwards (at 207 mm
# behind the OBA it catches rays up to about 68 degrees off the axis), so no ray leaves the scene
PHOTOCATHODE_HALF_WIDTH_MM = 500.0
# With the square photocathode the detector on the image plane is the 5 x 5 mm square itself, and
# this plane lies behind it, clear of it so that the two are not coincident
BACKSTOP_GAP_MM = 1.0

# The places, in the order of the light, with the RayCrafter WP5 key of each (results JSON)
PLACES = (
    "OFA",
    "OBA",
    "Dichroic",
    "Lens 1",
    "Lens 2",
    "H7422 window",
    "Bore stop (window end)",
    "Bore stop (PMT end)",
    "Image plane",
    "Detector",
)
PAPER_PLACES = ("OFA", "OBA", "Dichroic", "Lens 1", "Lens 2", "Detector")  # Fig. 6b


@dataclass(frozen=True)
class GridPoint:
    """One run: a configuration and a source depth (l_s is 97.9 µm unless ``use_scattering_length`` changed it)."""

    configuration: str
    depth_um: int

    @property
    def folder(self) -> str:
        """The run's folder relative to its set, e.g. ``optimised/depth_0400um``."""
        return f"{self.configuration}/depth_{self.depth_um:04d}um"


def configurations_with(cathode: str) -> dict[str, str]:
    """The configurations that have this photocathode ("round" or "square"), with their designs."""
    return SQUARE_CONFIGURATIONS if cathode == "square" else CONFIGURATIONS


def default_configurations(cathode: str) -> tuple[str, ...]:
    """What is run when no configuration is named: the plan's minimum, or all four squares."""
    return tuple(SQUARE_CONFIGURATIONS) if cathode == "square" else DEFAULT_CONFIGURATIONS


def geometry_file(cathode: str) -> Path:
    """The scene's geometry for this photocathode."""
    return SQUARE_GEOMETRY_FILE if cathode == "square" else GEOMETRY_FILE


def raycrafter_file(cathode: str) -> Path:
    """RayCrafter's values in Zemax's mode for this photocathode."""
    return RAYCRAFTER_NO_FRESNEL_SQUARE if cathode == "square" else RAYCRAFTER_NO_FRESNEL


def grid_points(
    configurations=None, depths_um=DEPTHS_UM, cathode: str = DEFAULT_CATHODE
) -> list[GridPoint]:
    """Every run, configuration by configuration, shallow first (default: ``default_configurations``).

    Raises
    ------
    ValueError
        If a configuration is unknown or has no such photocathode, or a depth is negative.
    """
    if configurations is None:
        configurations = default_configurations(cathode)
    available = configurations_with(cathode)
    for name in configurations:
        if name in CONFIGURATIONS and name not in available:
            raise ValueError(
                f"{name} has no {cathode} photocathode (its module has its own round one, already "
                f"traced in the set 'full'); choose from {sorted(available)}"
            )
        if name not in available:
            raise ValueError(f"unknown configuration {name!r}; choose from {sorted(available)}")
    if any(depth < 0 for depth in depths_um):
        raise ValueError("depths must not be negative")
    return [GridPoint(name, int(depth)) for name in configurations for depth in depths_um]


def use_scattering_length(nominal_um: int) -> None:
    """Make every later run of this process use one of the paper's phantoms (50, 75 or 100).

    The scene and the run's records read ``SCATTERING_LENGTH_UM``, so it is set here once, before
    anything is planned or built (#111: Fig. 5b's tail at the other two scattering lengths)."""
    global SCATTERING_LENGTH_UM  # noqa: PLW0603
    SCATTERING_LENGTH_UM = SCATTERING_LENGTHS_UM[nominal_um]


def set_name(
    ray_count: int,
    quick: bool,
    nominal_l_s_um: int = DEFAULT_NOMINAL_L_S,
    cathode: str = DEFAULT_CATHODE,
) -> str:
    """``quick``, ``full`` (5e5 rays) or ``rays<N>``; with ``_square`` added for the square
    photocathode and ``_ls50`` or ``_ls75`` for another phantom than l_s 100, so that each has a
    set of its own."""
    name = z1_layout.set_name(ray_count, quick)
    if cathode != DEFAULT_CATHODE:
        name = f"{name}_{cathode}"
    return name if nominal_l_s_um == DEFAULT_NOMINAL_L_S else f"{name}_ls{nominal_l_s_um}"


def cathode_of_set(run_set: str) -> str:
    """The photocathode of a set, from its name (``set_name``)."""
    return "square" if "square" in run_set.split("_") else DEFAULT_CATHODE


def set_folder(run_set: str, root: Path = Z3_FOLDER) -> Path:
    """``<root>/Zemax_reference_output/<set>``."""
    return root / OUTPUT_FOLDER / run_set


def run_folder(point: GridPoint, run_set: str, root: Path = Z3_FOLDER) -> Path:
    """The folder of one run."""
    return set_folder(run_set, root) / point.folder


def is_done(point: GridPoint, run_set: str, root: Path = Z3_FOLDER) -> bool:
    """Whether the run's output exists (its ``run.json`` is written last)."""
    return (run_folder(point, run_set, root) / "run.json").exists()


def failed_folder(point: GridPoint, run_set: str, stamp: str, root: Path = Z3_FOLDER) -> Path:
    """Where a failed run is kept, outside the reference output."""
    return root / "failed_runs" / run_set / stamp / point.folder


def superseded_folder(run_set: str, stamp: str, root: Path = Z3_FOLDER) -> Path:
    """Where output replaced by ``--overwrite`` goes."""
    return root / "superseded" / run_set / stamp


def sessions_folder(root: Path = Z3_FOLDER) -> Path:
    """Where each session's log and summary go."""
    return root / "sessions"


# --- the geometry ----------------------------------------------------------------------------------


def load_geometry(path: Path = GEOMETRY_FILE) -> dict:
    """``geometry.json`` (written by ``z3_geometry.py``)."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sag_mm(radius_mm: float | None, r_mm):
    """The sag of a sphere (conic 0) at radius ``r_mm`` (array or float); 0 for a flat face.

    Positive radius: the centre of curvature is towards +z, so the surface bends towards +z away
    from its vertex (the sequential sign convention, which OpticStudio's Standard Lens shares).
    """
    if radius_mm is None or math.isinf(radius_mm) or radius_mm == 0:
        return 0.0 * r_mm
    curvature = 1.0 / radius_mm
    return curvature * r_mm**2 / (1.0 + (1.0 - (curvature * r_mm) ** 2) ** 0.5)


def objective_shift_mm(geometry: dict, depth_um: float) -> float:
    """How far the objective and everything behind it move towards the sample for a source at
    ``depth_um`` (RayCrafter's ``refocus_mm``: depth x n_water / n_tissue, from geometry.json)."""
    return depth_um / 1000.0 * geometry["refocus_mm_per_mm_depth"]


def at_depth(configuration: dict, shift_mm: float) -> dict:
    """A configuration's lenses, surfaces and photocathode moved ``shift_mm`` towards the sample."""
    moved = json.loads(json.dumps(configuration))
    for lens in moved["lenses"]:
        lens["front_z_mm"] -= shift_mm
    for surface in moved["surfaces"]:
        surface["z_mm"] -= shift_mm
    moved["photocathode"]["z_mm"] -= shift_mm
    if "water_gap_mm" in moved:  # the objective moves towards the coverslip
        moved["water_gap_mm"] -= shift_mm
    return moved
