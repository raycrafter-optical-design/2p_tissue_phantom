"""Z2: the designs, the places a ray can end, and where the files go (no Zemax, no RayCrafter).

Z2 (issue #33) traces RayCrafter's scattered rays one by one through each design in Zemax's
sequential mode and compares each ray's fate with RayCrafter's. Three scripts share this module:

- ``z2_make_inputs.py`` (Mac, RayCrafter): the rays, the design's ``.zmx`` and RayCrafter's fate
  of every ray, in ``zemax_runs/z2_sequential/inputs/<design>/``;
- ``z2_sequential_trace.py`` (Zemax PC): every ray through the ``.zmx`` with the batch ray trace,
  raw results in ``zemax_runs/z2_sequential/Zemax_reference_output/<set>/<design>/``;
- ``compare_sequential.py`` (Mac): ray by ray, report in ``zemax_runs/z2_sequential/comparison/``.

**Places.** A ray's fate is the place it ends, the same set on both sides:

- ``TIR_IN_FRONT``: totally reflected between the tissue and the objective's front surface;
- ``WINDOW_RIM``: stopped by a window's rim in front of the objective (the coverslip);
- ``OBJECTIVE_FRONT``: stopped at the objective's front surface (it never reaches the OFA);
- ``INSIDE_OBJECTIVE``: past the front surface, lost before the OBA (the objective's elements
  are one place, as RayCrafter's ``scattered_collection`` has them);
- ``element <i>: <name>``: lost at an element behind the objective (``element_place``);
- ``IMAGE_PLANE``: missed the image surface or landed outside its clear opening (RayCrafter
  calls these two ``MISSED_IMAGE`` and ``OUTSIDE_IMAGE_OPENING``; Zemax tells them apart only by
  error against vignetting, so they are one place here);
- ``BESIDE_DETECTOR`` and ``DETECTOR``: on the image plane, beside or on the detector;
- ``ERROR_SURFACE_UNKNOWN`` (Zemax only): stopped by a ray error (a missed surface or total
  internal reflection) at a surface Zemax's output does not give: the batch trace's error code is
  the kind of error, not the surface, and only ``per_surface.npz`` locates it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
Z2_FOLDER = REPOSITORY_ROOT / "zemax_runs" / "z2_sequential"
INPUTS_FOLDER = Z2_FOLDER / "inputs"
OUTPUT_FOLDER = "Zemax_reference_output"  # append-only (reference_guard.py)

# The input files of one design
ZMX_NAME = "design.zmx"
RAYS_NAME = "rays.npz"  # what Zemax traces: ray_id, x, y, z, L, M, N (float64)
RAYCRAFTER_NAME = "raycrafter_fates.npz"  # RayCrafter's place and image position for each ray
MANIFEST_NAME = "manifest.json"
# The output of one design in Zemax
TRACED_NAME = "traced_rays.csv.gz"
SYSTEM_NAME = "system.json"
PER_SURFACE_NAME = "per_surface.npz"  # every ray (or some) traced to each surface in turn

QUICK_RAY_COUNT = 2000  # rays of each design in ``--quick`` (``selected_rays``)

TIR_IN_FRONT = "totally reflected in front of the objective"
WINDOW_RIM = "window rim in front of the objective"
OBJECTIVE_FRONT = "objective front surface (not at the OFA)"
INSIDE_OBJECTIVE = "inside the objective (past its front, lost before the OBA)"
IMAGE_PLANE = "image plane (missed, or outside its opening)"
BESIDE_DETECTOR = "beside the detector"
DETECTOR = "detector"
ERROR_SURFACE_UNKNOWN = "stopped by a ray error at a surface Zemax's output does not give"


def element_place(index: int, name: str) -> str:
    """The place of an element behind the objective."""
    return f"element {index}: {name}"


@dataclass(frozen=True)
class Z2Design:
    """One design to trace.

    ``project`` is a path relative to the repository, or ``None`` for a project outside it
    (given to ``z2_make_inputs.py`` with ``--project <key>=<path>``).
    """

    key: str  # folder name
    project: str | None
    design_name: str
    emitter_shape: str  # "box" (the paper's 100 x 100 x 1 µm) or "disc" (the design's field)
    real_lenses: bool  # in the 99.5 % verdict (Cousa, a surrogate, would not be)


# The paper's designs as Zemax traced them, with the Ø5 disc photocathode: named "0 Optimised (paper)"
# and "1 Lens 2 only" in the inputs' manifests, before the square one became primary (#110)
DESIGNS = (
    Z2Design("zinter_optimised", "reproduction/zinter_levene_2011.raycrafter",
             "13 Optimised, Ø5 disc cathode (sensitivity)", "box", True),
    Z2Design("zinter_lens2_only", "reproduction/zinter_levene_2011.raycrafter",
             "14 Lens 2 only, Ø5 disc cathode (sensitivity)", "box", True),
    Z2Design("paraxial_design1", None, "1 DFM2/M + AC508-100-A + ACL2520U-A", "disc", True),
)  # fmt: skip
DESIGN_KEYS = tuple(design.key for design in DESIGNS)


def design_by_key(key: str) -> Z2Design:
    """The design of this key."""
    for design in DESIGNS:
        if design.key == key:
            return design
    raise KeyError(f"unknown Z2 design {key!r}; known: {', '.join(DESIGN_KEYS)}")


def inputs_folder(key: str, root: Path = Z2_FOLDER) -> Path:
    """The input files of a design."""
    return root / "inputs" / key


def output_folder(key: str, run_set: str, root: Path = Z2_FOLDER) -> Path:
    """Zemax's output of a design in a set (``quick`` or ``full``)."""
    return root / OUTPUT_FOLDER / run_set / key


def failed_folder(key: str, run_set: str, stamp: str, root: Path = Z2_FOLDER) -> Path:
    """Where a failed run is kept, outside the reference output."""
    return root / "failed_runs" / run_set / stamp / key


def superseded_folder(key: str, run_set: str, stamp: str, root: Path = Z2_FOLDER) -> Path:
    """Where ``--overwrite`` moves an earlier run (nothing is deleted)."""
    return root / "superseded" / run_set / stamp / key


def sessions_folder(root: Path = Z2_FOLDER) -> Path:
    """Each session's log and summary."""
    return root / "sessions"


def comparison_folder(run_set: str, root: Path = Z2_FOLDER) -> Path:
    """The comparison report of a set."""
    return root / "comparison" / run_set


def is_done(key: str, run_set: str, root: Path = Z2_FOLDER) -> bool:
    """Whether a design has complete output in a set (its ``run.json`` is written last)."""
    folder = output_folder(key, run_set, root)
    return (folder / "run.json").is_file() and (folder / TRACED_NAME).is_file()


def selected_rays(count: int, limit: int | None) -> np.ndarray:
    """Which of a design's ``count`` input rays a run with a ray limit traces: ``limit`` spread
    evenly through the file (Stage A writes the photons that escape early, mostly unscattered,
    first, so the first ones would not be typical); all of them if ``limit`` is None."""
    if limit is None or limit >= count:
        return np.arange(count)
    return np.unique(np.round(np.linspace(0, count - 1, limit)).astype(int))
