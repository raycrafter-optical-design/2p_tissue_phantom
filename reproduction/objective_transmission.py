"""What the surfaces and glass of the paper's set-up pass, up to each place (#45, #99).

RayCrafter's shares are geometric: no coating or Fresnel loss behind the tissue. The paper's model
had its coatings in (``coatings_stated.json`` has each one, with its source), so the rows "as the
paper states (coated)" multiply each place's light by the transmission up to that place.

Every number is RayCrafter's (``core.transmission.compute_transmission``), on designs that carry
the coatings (``zinter_levene_design``):

- **the objective**: one quarter-wave MgF2 layer on each air-glass face; cemented faces and the
  front face in water bare; glass absorption included;
- **Lens 1** (OptoSigma A55) and **Lens 2** (Thorlabs -A): the vendors' limits;
- **the dichroic**: no loss (not stated).

What the paper does not state is left out. The window in front of the photocathode is one such: its
loss (bare fused silica, our assumption) is a sensitivity case (``coating_effects``).

It is the central ray's transmission, every face at normal incidence: per-ray loss at the real
angle is raycrafter#540 (open). ``coating_angle_error`` says how large that error is. Light
reflected twice counts as lost. The coverslip, in front of the OFA, is left out.

A place's light includes the loss of the element it is named after, as RayCrafter counts a
place's rays behind the element.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
from raycrafter.core.lens_coating import make_coating
from raycrafter.core.scattered_collection import objective_front_element
from raycrafter.core.state import OpticalState
from raycrafter.core.transmission import COATED, compute_transmission
from raycrafter.core.windows import is_window

COATINGS_FILE = Path(__file__).with_name("coatings_stated.json")


def stated_coatings() -> dict:
    """Each coating as the paper and the vendors state it, with its source."""
    return json.loads(COATINGS_FILE.read_text(encoding="utf-8"))


def element_transmissions(state: OpticalState) -> dict[int, float]:
    """RayCrafter's transmission (surfaces and glass) of each lens and window, by element index."""
    result = compute_transmission(state, 0)
    if result.unavailable_reason:
        raise RuntimeError(result.unavailable_reason)
    return {lens.element_index: lens.total for lens in result.lenses}


def pmt_windows(state: OpticalState) -> list[int]:
    """The windows behind the objective (the H7422's), by element index. The coverslip, in front of
    it, is not one of them."""
    behind = objective_elements(state)[-1]
    return [
        index
        for index, element in enumerate(state.elements)
        if index > behind and is_window(element)
    ]


def transmission_up_to(state: OpticalState, with_pmt_window: bool = False) -> list[float]:
    """The share passed from the objective's front face to behind each element, by its index (1 for
    an element in front of the objective).

    ``with_pmt_window`` also takes the loss at the window in front of the photocathode, which the
    paper does not mention: our assumption, for the sensitivity case only.
    """
    each = element_transmissions(state)
    if not with_pmt_window:
        for index in pmt_windows(state):
            each[index] = 1.0
    front = objective_front_element(state)
    passed, shares = 1.0, []
    for index in range(len(state.elements)):
        if index >= front:
            passed *= each.get(index, 1.0)  # an aperture passes everything inside it
        shares.append(passed)
    return shares


def with_coating(state: OpticalState, element_index: int, coating) -> OpticalState:
    """A copy of the design with one lens's coating changed (None: taken as uncoated)."""
    elements = list(state.elements)
    elements[element_index] = replace(elements[element_index], coating=coating)
    return replace(state, elements=elements)


def objective_elements(state: OpticalState) -> list[int]:
    """The objective's elements, from its front lens to its back aperture."""
    back = next(i for i, element in enumerate(state.elements) if element.is_back_aperture)
    return list(range(objective_front_element(state), back + 1))


def objective_transmission(state: OpticalState) -> dict:
    """The objective's transmission as coated in ``state``, and uncoated, with its parts."""
    elements = objective_elements(state)
    bare = state
    for index in elements[:-1]:  # the last is the back aperture
        bare = with_coating(bare, index, None)
    result = compute_transmission(state, 0)
    lenses = [lens for lens in result.lenses if lens.element_index in elements]
    stated = stated_coatings()["objective"]
    return {
        "coated": transmission_up_to(state)[elements[-1]],
        "uncoated": transmission_up_to(bare)[elements[-1]],
        "glass": float(np.prod([lens.glass for lens in lenses])),
        "coated_faces": sum(
            surface.kind == COATED and surface.element_index in elements
            for surface in result.surfaces
        ),
        "wavelength_nm": result.wavelength_nm,
        "design_wavelength_nm": stated["design_wavelength_nm"],
    }


def with_lens_1_curve(state: OpticalState, lens_1_index: int) -> OpticalState:
    """The sensitivity case: Lens 1's faces at the vendor's theoretical curve, not its limit."""
    percent = stated_coatings()["lens_1"]["reflectance_percent_curve"]
    return with_coating(
        state, lens_1_index, make_coating("Fixed reflectance", reflectance_percent=percent)
    )


def with_objective_coating(state: OpticalState, design_wavelength_nm: float) -> OpticalState:
    """The sensitivity case: the objective's MgF2 layer a quarter wave thick at another
    wavelength."""
    for index in objective_elements(state)[:-1]:
        state = with_coating(state, index, make_coating("MgF2", design_wavelength_nm))
    return state


def outer_faces_only(state: OpticalState) -> float:
    """The sensitivity case: the objective's transmission with MgF2 on its outer faces only.

    The front face is in water, where the coating does nothing (RayCrafter takes it as bare), so
    this is the uncoated objective with its last face coated.
    """
    elements = objective_elements(state)
    bare = state
    for index in elements[:-1]:
        bare = with_coating(bare, index, None)

    def last_face_passes(design: OpticalState) -> float:
        faces = [
            surface
            for surface in compute_transmission(design, 0).surfaces
            if surface.element_index in elements
        ]
        return 1.0 - max(faces, key=lambda face: face.surface_number).reflectance

    uncoated = transmission_up_to(bare)[elements[-1]]
    return uncoated * last_face_passes(state) / last_face_passes(bare)
