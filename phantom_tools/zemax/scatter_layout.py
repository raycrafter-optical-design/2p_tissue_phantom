"""The Z1 scene, grid and output layout: numbers and paths only (no Zemax).

The scene is Zinter & Levene's Monte Carlo (plan WP6 Z1): an isotropic volume source inside a
10 mm cube of scattering "tissue" (index 1.335, Henyey-Greenstein, no absorption), under a 0.1 mm
N-BK7 coverslip and then water. Everything is in millimetres, with z up (towards the water).

::

    z = +2.10  ------------------------------  water (top)
    z = +0.12  - - - - detector (in the water, 0.02 mm above the coverslip) - - - -
    z = +0.10  ------------------------------  coverslip / water
    z =  0.00  ------------------------------  tissue / coverslip   (depth 0)
    z = -d     source slab (top face at depth d)
    z = -10    ------------------------------  tissue bottom

Where a source slab of 1 um thickness sits is a convention: its **top face** is at depth ``d``, so
the slab lies wholly inside the tissue even for ``d = 0`` (its centre is 0.5 um deeper than ``d``).

The cube's sides and bottom, and the detector, are absorbing (RayCrafter treats the sample's sides
and bottom as lost exits). Water is 1.33588 and N-BK7 1.52016 at 520 nm, RayCrafter's values.
Failed runs, superseded output and session logs are kept beside, not inside, the append-only
reference-output folder.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
RUNS_FOLDER = REPOSITORY_ROOT / "zemax_runs"
Z0_FOLDER = RUNS_FOLDER / "z0_capability_check"
Z1_FOLDER = RUNS_FOLDER / "z1_sample_only"
OUTPUT_FOLDER = "Zemax_reference_output"  # append-only (reference_guard.py)

# --- the paper's numbers (plan section 1.2) -------------------------------------------------------
SCATTERING_LENGTHS_UM = (48.95, 73.43, 97.90)  # called 50, 75 and 100 in the paper
DEPTHS_UM = (0, 100, 200, 400, 600, 800, 1000)
ANISOTROPY_G = 0.9254
WAVELENGTH_UM = 0.52
TISSUE_INDEX = 1.335
FULL_RAY_COUNT = 500_000
SOURCE_POWER_W = 1.0

# --- the scene (millimetres) ---------------------------------------------------------------------
TISSUE_SIZE_MM = 10.0  # a cube
SOURCE_FULL_WIDTH_MM = (0.1, 0.1, 0.001)  # the object's parameters are half-widths
COVERSLIP_THICKNESS_MM = 0.1
COVERSLIP_GLASS = "N-BK7"
WATER_THICKNESS_MM = 2.0
# RayCrafter's WATER (Optiland H2O, Daimon and Masumura 2007, 20 C) at 520 nm; 1.333403 at 587.56 nm
DEFAULT_WATER_INDEX = 1.33588
# N-BK7's internal transmittance, Schott's data sheet for N-BK7 (517642.251): 0.994 at 500 nm and
# 0.996 at 546 nm over 25 mm, so about 0.995 at 520 nm: an absorption of ln(1/0.995)/25 mm = 2.0e-4
# per mm. Z0's fifth run saw OpticStudio take about that in `fresnel` mode and none in `no_fresnel`.
COVERSLIP_ABSORPTION_PER_MM = 2.0e-4
ABSORPTION_MARGIN = 2.0  # the verdict allows this many times the expected absorption
COVERSLIP_INDEX = 1.52016  # N-BK7 at 520 nm, as RayCrafter has it (checked against OpticStudio's)
COVERSLIP_INDEX_TOLERANCE = 1e-4
DETECTOR_STANDOFF_MM = 0.02  # above the coverslip, inside the water

# --- the quick first run -------------------------------------------------------------------------
QUICK_RAY_COUNT = 50_000
QUICK_SCATTERING_LENGTHS_UM = (97.90,)
QUICK_DEPTHS_UM = (0, 400)


@dataclass(frozen=True)
class Mode:
    """One of the two ray-trace settings the plan compares, and the RayCrafter mode it matches.

    ``fresnel``: Split NSC Rays ON and Use Polarization ON. At each interface OpticStudio traces a
    reflected child ray as well as the transmitted one, so reflected light goes back into the
    tissue and keeps scattering. This is RayCrafter ``fresnel=True`` (analogue Fresnel at the
    tissue top: reflected photons go back into the tissue).

    ``no_fresnel``: Split NSC Rays OFF and Use Polarization OFF. No partial reflection (a ray
    transmits with full weight); total internal reflection still happens. This is RayCrafter
    ``fresnel=False``.

    Splitting OFF with polarisation ON is deliberately not offered: the transmitted ray keeps
    weight T and the reflection is discarded, which matches neither RayCrafter mode (coordinator,
    from the review of raycrafter PR #306).
    """

    name: str
    split_rays: bool
    use_polarization: bool
    raycrafter_fresnel: bool


MODES = {
    "fresnel": Mode("fresnel", split_rays=True, use_polarization=True, raycrafter_fresnel=True),
    "no_fresnel": Mode(
        "no_fresnel", split_rays=False, use_polarization=False, raycrafter_fresnel=False
    ),
}


@dataclass(frozen=True)
class GridPoint:
    """One run: a mode, a scattering length and a source depth."""

    mode: str
    scattering_length_um: float
    depth_um: int

    @property
    def folder(self) -> str:
        """The run's folder relative to its set, e.g. ``fresnel/ls_097.90um/depth_0400um``."""
        return f"{self.mode}/ls_{self.scattering_length_um:06.2f}um/depth_{self.depth_um:04d}um"


def depth_mm(depth_um: float) -> float:
    """A depth in micrometres as millimetres."""
    return depth_um / 1000.0


def grid_points(
    scattering_lengths_um=SCATTERING_LENGTHS_UM,
    depths_um=DEPTHS_UM,
    modes: tuple[str, ...] = tuple(MODES),
) -> list[GridPoint]:
    """Every run of the grid, in the order they are done (mode, then l_s, then depth).

    Raises
    ------
    ValueError
        If a mode is unknown, a scattering length is not positive or a depth is negative.
    """
    for name in modes:
        if name not in MODES:
            raise ValueError(f"unknown mode {name!r}; choose from {sorted(MODES)}")
    if any(length <= 0 for length in scattering_lengths_um):
        raise ValueError("scattering lengths must be positive")
    if any(depth < 0 for depth in depths_um):
        raise ValueError("depths must not be negative")
    return [
        GridPoint(mode, float(length), int(depth))
        for mode in modes
        for length in scattering_lengths_um
        for depth in depths_um
    ]


def set_name(ray_count: int, quick: bool) -> str:
    """The folder that keeps a set of runs apart: ``full`` (5e5 rays), ``quick`` or ``rays<N>``."""
    if quick:
        return "quick"
    return "full" if ray_count == FULL_RAY_COUNT else f"rays{ray_count}"


def set_folder(run_set: str, root: Path = Z1_FOLDER) -> Path:
    """Where a set's runs go: ``<root>/Zemax_reference_output/<set>``."""
    return root / OUTPUT_FOLDER / run_set


def run_folder(point: GridPoint, run_set: str, root: Path = Z1_FOLDER) -> Path:
    """The folder of one run (``rays.csv.gz``, ``meta.json``, ``run.json``, ``run.log``)."""
    return set_folder(run_set, root) / point.folder


def is_done(point: GridPoint, run_set: str, root: Path = Z1_FOLDER) -> bool:
    """Whether the run's output exists (its ``run.json`` is written last)."""
    return (run_folder(point, run_set, root) / "run.json").exists()


# Not reference output (so a glob over Zemax_reference_output never finds a failed or old run):
def failed_folder(point: GridPoint, run_set: str, stamp: str, root: Path = Z1_FOLDER) -> Path:
    """Where a run that failed is kept: ``<root>/failed_runs/<set>/<stamp>/<point>``."""
    return root / "failed_runs" / run_set / stamp / point.folder


def superseded_folder(run_set: str, stamp: str, root: Path = Z1_FOLDER) -> Path:
    """Where output replaced by ``--overwrite`` goes: ``<root>/superseded/<set>/<stamp>``."""
    return root / "superseded" / run_set / stamp


def sessions_folder(root: Path = Z1_FOLDER) -> Path:
    """Where each session's log and summary go: ``<root>/sessions``."""
    return root / "sessions"
