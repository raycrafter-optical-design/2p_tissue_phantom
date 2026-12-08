"""Design follow-ups for WP7 (issue #36): new named designs tried because deep delivery fell.

The plan (WP7) says: if delivery falls more than 10 % (relative) from 0 to 1000 um, try a shorter
L1-to-cube gap, a faster L1 (AC508-075), a larger L2 (a Ø2" condenser), and the detector at the
image of the back aperture. Each try starts from a scattering design (``designs``) and changes the
back end only; the objective, the cube opening, L1 and the cube stay where Rob put them unless the
try is about them. Positions are found by a grid search (``best_back_end``) that maximises the
light on the detector per light emitted, averaged over the emitter at 0 and 1000 um (l_s 97.9 um,
2 mm disc, ``SEARCH_PHOTONS`` photons). The tries:

- **F1 detector placed**: Rob's L2, the detector moved to where the scattered light is best
  caught (the image of the back aperture); bare detector;
- **F2 Ø2" condenser**: L2 replaced by the best of the Ø45-50 mm aspheric condensers in
  ``LARGE_CONDENSERS``, L2 and detector positions searched; bare detector;
- **F3 AC508-075 L1** (paraxial only; the Cousa has it as C4): the faster L1 with the DFM2/M,
  L2 chosen from Rob's and the large condensers; bare detector;
- **F4 H7422 fits**: an L2 that leaves room for the H7422 module (its front face, 16.3 mm in
  front of the cathode, behind L2's back vertex), chosen from ``H7422_CANDIDATES``, scored with
  the bore. The other designs put L2 inside the module.

The shorter L1-to-cube gap is not tried: Rob's gaps are already 2 mm (opening to L1) and 3 mm
(L1 to cube), the least compact SM2 mounting allows.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import cache

import numpy as np
from raycrafter import Bench
from raycrafter.core import scattered_collection as scattered
from raycrafter.core.state import OpticalState, PlacedLens
from raycrafter.core.tissue_scattering import Emitter

from reproduction import zinter_levene_design as wp5
from reproduction.reproduce_zinter_levene import phantoms
from user_designs import designs

SEARCH_DEPTHS_UM = (0.0, 1000.0)
SEARCH_PHOTONS = 2**18
SEARCH_REPLICATES = 4
SEARCH_RADIUS_UM = 2000.0
CUBE_TO_L2_MM = 4.0  # Rob's gap from the cube's exit port to L2
L1_GAP_MM = 2.0  # Rob's gap from the Ø52 opening to L1
L1_TO_CUBE_MM = 3.0  # Rob's gap from L1 to the cube
DETECTOR_CLEARANCE_MM = 1.0  # least gap from L2's back vertex to a bare detector
MODULE_CLEARANCE_MM = 0.5  # least gap from L2's back vertex to the H7422's front face
L2_STEPS_MM = (5.0, 1.0)  # L2 search: coarse step, then fine around the best
DETECTOR_STEPS_MM = (2.0, 0.5)
DETECTOR_RANGE_MM = 40.0  # the detector is searched up to this far behind L2's back vertex
L2_RANGE_MM = 50.0  # L2 is searched up to this far behind its first possible place
LARGE_CONDENSERS = ("ACL50832U-A", "ACL5040U-A", "ACL4532U-A")
H7422_CANDIDATES = ("ACL2520U-A", "ACL25416U-A", "ACL3026U-A", "LA1805-A", "ACL50832U-A")


@dataclass(frozen=True)
class FollowUp:
    """A follow-up design: what it starts from and what it changes."""

    name: str
    project: str
    base: str  # the scattering design it starts from
    l2_candidates: tuple[str, ...]
    move_l2: bool  # search L2's position (else keep Rob's)
    h7422: bool  # keep the H7422 recess and score with it (else the bare detector)
    l1: str = ""  # a replacement L1 ("" keeps Rob's)
    note: str = ""


FOLLOW_UPS = (
    FollowUp("F1 DFM2/M, detector placed (paraxial)", "paraxial", "S1 DFM2/M, BA Ø20",
             ("ACL2520U-A",), False, False),
    FollowUp("F2 DFM2/M, Ø2\" condenser (paraxial)", "paraxial", "S1 DFM2/M, BA Ø20",
             LARGE_CONDENSERS, True, False),
    FollowUp("F3 DFM2/M, AC508-075 L1 (paraxial)", "paraxial", "S1 DFM2/M, BA Ø20",
             ("ACL2520U-A", *LARGE_CONDENSERS), True, False, l1="AC508-075-A"),
    FollowUp("F4 DFM2/M, H7422 fits (paraxial)", "paraxial", "S1 DFM2/M, BA Ø20",
             H7422_CANDIDATES, True, True),
    FollowUp("F1 Cousa DFM2/M, detector placed", "cousa", "C1 Cousa, DFM2/M",
             ("ACL2520U-A",), False, False),
    FollowUp("F2 Cousa DFM2/M, Ø2\" condenser", "cousa", "C1 Cousa, DFM2/M",
             LARGE_CONDENSERS, True, False),
    FollowUp("F4 Cousa DFM2/M, H7422 fits", "cousa", "C1 Cousa, DFM2/M",
             H7422_CANDIDATES, True, True),
)  # fmt: skip


@cache
def lens_template(part_number: str) -> PlacedLens:
    """A catalogue lens as RayCrafter places it (catalogue orientation)."""
    bench = Bench(empty=True)
    bench.add_lens(part_number, front_z_mm=100.0)
    return bench.state().elements[0]


def l2_index(state: OpticalState) -> int:
    """The index of L2: the last lens in front of the detector."""
    lenses = [
        index
        for index, element in enumerate(state.elements)
        if isinstance(element, PlacedLens) and element.window is None
    ]
    return lenses[-1]


def back_end(
    base: OpticalState, part_number: str, l2_front_mm: float, detector_mm: float, h7422: bool
) -> OpticalState:
    """``base`` with L2 replaced by ``part_number`` at ``l2_front_mm`` and the detector (the
    image plane) at ``detector_mm``; the H7422 recess kept in place in front of it, or removed."""
    state = designs.without_h7422(base) if designs.has_h7422(base) else base
    index = l2_index(state)
    new = replace(lens_template(part_number), z=l2_front_mm, label=f"L2 {part_number}")
    elements = list(state.elements)
    elements[index] = new
    if h7422:
        recess_state = designs.element_index(base, wp5.WINDOW_LABEL)
        shift = detector_mm - base.image_z
        recess = [replace(e, z=e.z + shift) for e in base.elements[recess_state : recess_state + 3]]
        elements = elements[: index + 1] + recess + elements[index + 1 :]
        return designs.h7422_cathode(replace(state, elements=elements, image_z=detector_mm))
    return replace(state, elements=elements, image_z=detector_mm)


def with_l1(base: OpticalState, part_number: str) -> OpticalState:
    """``base`` with L1 replaced, L1 L1_GAP_MM after the Ø52 opening and the cube (its two
    ports, which keep their spacing) L1_TO_CUBE_MM after it; everything behind moves with it."""
    opening = designs.element_index(base, "Back of collection cube")
    l1 = opening + 1
    template = lens_template(part_number)
    front = base.elements[opening].z + L1_GAP_MM
    new = replace(template, z=front, label=f'L1 {part_number} (2")')
    shift = (new.back_z + L1_TO_CUBE_MM) - base.elements[l1 + 1].z
    elements = list(base.elements)
    elements[l1] = new
    for index in range(l1 + 1, len(elements)):
        elements[index] = replace(elements[index], z=elements[index].z + shift)
    return replace(base, elements=elements, image_z=base.image_z + shift)


def score(state: OpticalState, emitter_radius_um: float = SEARCH_RADIUS_UM) -> float:
    """Light on the detector per light emitted, averaged over SEARCH_DEPTHS_UM (l_s 97.9 um)."""
    phantom = phantoms()[-1]
    values = []
    for depth in SEARCH_DEPTHS_UM:
        result = scattered.compute_scattered_collection(
            designs.focused_on(state, depth, phantom.refractive_index),
            phantom,
            Emitter("disc", radius_um=emitter_radius_um, thickness_um=1.0),
            depths_um=[depth],
            photons=SEARCH_PHOTONS,
            replicates=SEARCH_REPLICATES,
        )
        values.append(result.depths[0].place(scattered.DETECTOR).fraction_of_emitted)
    return float(np.mean(values))


def _first_l2_front(state: OpticalState) -> float:
    exit_port = max(i for i, e in enumerate(state.elements) if "exit port" in e.label)
    return state.elements[exit_port].z + CUBE_TO_L2_MM


def _detector_range(l2_back: float, h7422: bool) -> tuple[float, float]:
    least = l2_back + (
        wp5.H7422_RECESS["front_to_photocathode_mm"] + MODULE_CLEARANCE_MM
        if h7422
        else DETECTOR_CLEARANCE_MM
    )
    return least, least + DETECTOR_RANGE_MM


def _best_detector(base, part, l2_front, h7422) -> tuple[float, float]:
    l2_back = l2_front + lens_template(part).thickness
    low, high = _detector_range(l2_back, h7422)
    best = (-1.0, low)
    for step in DETECTOR_STEPS_MM:
        centre = best[1]
        grid = (
            np.arange(low, high + 1e-9, step)
            if step == DETECTOR_STEPS_MM[0]
            else np.arange(
                max(low, centre - 2 * DETECTOR_STEPS_MM[0]),
                centre + 2 * DETECTOR_STEPS_MM[0] + 1e-9,
                step,
            )
        )
        for detector in grid:
            value = score(back_end(base, part, l2_front, float(detector), h7422))
            if value > best[0]:
                best = (value, float(detector))
    return best


def best_back_end(follow_up: FollowUp, base: OpticalState) -> dict:
    """The best L2 (of the candidates), L2 position and detector position, and the search."""
    original_l2 = base.elements[
        l2_index(designs.without_h7422(base) if designs.has_h7422(base) else base)
    ]
    tried = []
    best: dict = {"score": -1.0}
    for part in follow_up.l2_candidates:
        first = _first_l2_front(base)
        if follow_up.move_l2:
            fronts = np.arange(first, first + L2_RANGE_MM + 1e-9, L2_STEPS_MM[0])
        else:
            fronts = np.array([original_l2.z])
        part_best = {"score": -1.0}
        for front in fronts:
            value, detector = _best_detector(base, part, float(front), follow_up.h7422)
            if value > part_best["score"]:
                part_best = {"score": value, "l2_front_mm": float(front), "detector_mm": detector}
        if follow_up.move_l2:
            centre = part_best["l2_front_mm"]
            for front in np.arange(
                max(first, centre - L2_STEPS_MM[0]), centre + L2_STEPS_MM[0] + 1e-9, L2_STEPS_MM[1]
            ):
                value, detector = _best_detector(base, part, float(front), follow_up.h7422)
                if value > part_best["score"]:
                    part_best = {
                        "score": value,
                        "l2_front_mm": float(front),
                        "detector_mm": detector,
                    }
        part_best["part"] = part
        tried.append(part_best)
        if part_best["score"] > best["score"]:
            best = part_best
    return {**best, "tried": tried}


def built_from_record(
    follow_up: FollowUp, states: dict[str, OpticalState], search: dict
) -> tuple[OpticalState, dict]:
    """The follow-up design from an earlier search's record (no new search)."""
    base = states[follow_up.base]
    if follow_up.l1:
        base = with_l1(base, follow_up.l1)
    state = back_end(
        base, search["part"], search["l2_front_mm"], search["detector_mm"], follow_up.h7422
    )
    return state, search


def built_follow_up(
    follow_up: FollowUp, states: dict[str, OpticalState]
) -> tuple[OpticalState, dict]:
    """The follow-up design (in focus on the tissue top) and its search record."""
    base = states[follow_up.base]
    if follow_up.l1:
        base = with_l1(base, follow_up.l1)
    search = best_back_end(follow_up, base)
    state = back_end(
        base, search["part"], search["l2_front_mm"], search["detector_mm"], follow_up.h7422
    )
    return state, search


def design_note(follow_up: FollowUp, search: dict) -> str:
    """The note kept with a follow-up design."""
    tried = "; ".join(
        f"{each['part']}: {100 * each['score']:.2f}% (L2 front {each['l2_front_mm']:.1f}, "
        f"detector {each['detector_mm']:.2f})"
        for each in search["tried"]
    )
    detector = (
        "the H7422 recess and its Ø5 photocathode as the detector, the module's front face clear of L2"
        if (follow_up.h7422)
        else "bare 3.5 x 3.5 mm detector (no H7422 recess)"
    )
    return (
        f"WP7 follow-up (issue #36) from '{follow_up.base}'"
        + (f", L1 {follow_up.l1}" if follow_up.l1 else "")
        + f"; {detector}. L2 {search['part']} front at z = {search['l2_front_mm']:.2f}, detector "
        f"at z = {search['detector_mm']:.2f} (searched: delivered/emitted averaged over 0 and "
        f"1000 um, l_s 97.9 um, 2 mm disc). Tried: {tried}."
    )
