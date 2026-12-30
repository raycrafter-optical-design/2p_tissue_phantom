"""The paper's Optimised collection path with its objective swapped for a stand-in.

The reproduction (``reproduction/``) traces Zinter and Levene's Olympus 20x/0.95W (a patent
prescription, RayCrafter part ``OBJECTIVE_PART_NAME``) in a path of dichroic aperture, Lens 1,
Lens 2 and the H7422 photocathode, and scores the light a tissue phantom delivers to each place.
Here the same path is built with the objective replaced by what a datasheet gives:

* ``aplanatic``: RayCrafter's datasheet objective (``Bench.add_objective``) with the 20x's f and
  NA 0.95, with no field limit, with RayCrafter's automatic one (the default of a new
  objective), or with one given;
* ``ideal_same_aperture``: an ideal (paraxial) lens of the same f, with the back aperture of the
  aplanatic one (2 f NA across), so it collects a smaller cone;
* ``ideal_same_cone``: an ideal lens of the same f wide enough to collect the same NA cone
  (2 n f tan(theta_max) across);
* ``patent``: the reproduction's own design, unchanged.

**Where the stand-in goes.** What the path behind the objective sees is a collimated beam for each
object point, tilted by the point's height over f and crossing the axis at the objective's back
focal plane F' (the chief ray of a telecentric objective). The stand-in is therefore put with its
back focal plane where the patent objective's is (``patent_back_focal_z_mm``), its principal plane
f in front of it, and the sample (source plane and coverslip) n f in front of that: the whole
front end is moved, nothing behind the objective is touched. (The two differ in where the front
focus sits, about 4 mm, because the real objective's two principal planes are apart; the beams
behind are the same.) The objective is then brought into focus on the tissue top as the reproduction
does (``in_focus_shift_mm``) and refocused for each depth (``focused_on``).

**Index.** The stand-in's object index is water's at the phantom's wavelength, so the gap in front
of it is the immersion medium (RayCrafter warns otherwise); the datasheet's f and WD are the
Olympus patent's, the NA the 0.95 the paper and Olympus quote.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass

import numpy as np
from raycrafter import Bench
from raycrafter.core.collection import objective_only
from raycrafter.core.media import medium_index
from raycrafter.core.objective_field_limit import FieldFalloff, FrontAperture
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.state import OpticalState
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom

from objective_validation.real_objective import RealObjective
from reproduction import zinter_levene_design as design
from reproduction.reproduce_zinter_levene import emitter as paper_emitter
from reproduction.reproduce_zinter_levene import phantoms

DESIGN_NAME = "0 Optimised (paper)"
OLYMPUS_FOLDER = "olympus_xlumplfln20xw"
OLYMPUS_VARIANT = "gauss_stop_na_094"
STAND_IN_LABEL = "Stand-in objective"
KINDS = (
    "patent",
    "aplanatic",
    "aplanatic_automatic_limit",
    "aplanatic_datasheet_front_aperture",
    "aplanatic_calibrated_falloff",
    "ideal_same_aperture",
    "ideal_same_cone",
)


@dataclass(frozen=True)
class StandIn:
    """Datasheet values of the objective a stand-in copies."""

    focal_length_mm: float
    numerical_aperture: float
    working_distance_mm: float
    object_index: float


# What the datasheets give for the paper's objective: f and WD from the patent (Embodiment 4);
# the NA is the 0.95 Olympus and Zinter & Levene quote (the patent's own is 0.94, and the model
# the reproduction uses, with its O17.1 back aperture, collects 0.948).
DATASHEET_NUMERICAL_APERTURE = 0.95


def datasheet_values() -> StandIn:
    """The 20x's f and WD (the patent's), the NA the paper quotes, and water's index at the
    phantom's wavelength."""
    real = RealObjective(OLYMPUS_FOLDER, OLYMPUS_VARIANT)
    return StandIn(
        real.focal_length_mm,
        DATASHEET_NUMERICAL_APERTURE,
        real.working_distance_mm,
        float(medium_index("WATER", design.WAVELENGTH_NM)),
    )


def paper_phantom() -> TissuePhantom:
    """The paper's main phantom, l_s = 97.9 µm."""
    return next(phantom for phantom in phantoms() if phantom.scattering_length_um > 90)


def clear_phantom(state: OpticalState) -> TissuePhantom:
    """A phantom with no scattering and no absorption, of the index of the design's source
    medium (the tissue model glass)."""
    return TissuePhantom(
        "Non-scattering", math.inf, 0.0, medium_index(state.source_medium, design.WAVELENGTH_NM)
    )


def point_emitter() -> Emitter:
    """A point source (1 nm box)."""
    return Emitter("box", size_x_um=1e-3, size_y_um=1e-3, thickness_um=1e-3)


def reproduction_emitter() -> Emitter:
    """The paper's 100 x 100 x 1 µm box."""
    return paper_emitter()


def patent_back_focal_z_mm(state: OpticalState) -> float:
    """z of the patent objective's back focal point F' on the bench, for ``state`` in focus."""
    optic = build_optic(objective_only(state))
    last = float(optic.surfaces.surfaces[-1].geometry.cs.z)
    # The optic's frame has its origin on the source plane's first surface; ``source_z`` is the
    # bench z of the source plane, and the coverslip front 5 µm behind it is the optic's z = 0.
    return last + float(optic.paraxial.F2()) + state.source_z + design.COVERSLIP_GAP_MM


def patent_state() -> OpticalState:
    """The reproduction's Optimised design as it is (in focus on the tissue top)."""
    bench = Bench.from_project(design.PROJECT_FILE)
    bench.choose_design(DESIGN_NAME)
    return bench.state()


def falloff_from_patent() -> FieldFalloff:
    """The reproduction's objective model's acceptance table (``forward_checks_results.json``,
    its default variant) as a ``FieldFalloff``: calibrated, not independent."""
    real = RealObjective(OLYMPUS_FOLDER, OLYMPUS_VARIANT)
    table = json.loads((real.objective.directory / "forward_checks_results.json").read_text())
    shares = table["collected_share"]
    key = next(name for name in shares if name.startswith("Default: back aperture"))
    pairs = sorted((float(height), float(share)) for height, share in shares[key].items())
    heights = np.array([height for height, _ in pairs])
    values = np.array([share for _, share in pairs]) / pairs[0][1]
    return FieldFalloff(tuple(heights), tuple(np.minimum.accumulate(np.minimum(values, 1.0))))


def datasheet_front_aperture(values: StandIn) -> FrontAperture:
    """The front aperture a datasheet gives: the NA cone's footprint at the working distance."""
    sine_max = values.numerical_aperture / values.object_index
    radius = values.working_distance_mm * sine_max / math.sqrt(1.0 - sine_max**2)
    return FrontAperture(2.0 * radius, values.working_distance_mm)


def stand_in_state(kind: str) -> OpticalState:
    """The Optimised design with the stand-in ``kind`` for the objective, in focus on the tissue
    top (as the project file's designs are)."""
    if kind == "patent":
        return patent_state()
    values = datasheet_values()
    patent = patent_state()
    back_focal_z = patent_back_focal_z_mm(patent)
    principal_z = back_focal_z - values.focal_length_mm
    bench = Bench.from_project(design.PROJECT_FILE)
    bench.choose_design(DESIGN_NAME)
    # Take the patent objective out (its lenses and its back-aperture marker).
    objective_name = design.OBJECTIVE_PART_NAME
    for element in reversed(list(bench.elements)):
        if element.assembly_name == objective_name:
            bench.delete_element(element.index)
    sphere_mm = values.object_index * values.focal_length_mm
    if kind.startswith("aplanatic"):
        # Always explicit: RayCrafter gives an objective with none stated its automatic limit.
        field_limit = {"type": "none"}
        working_distance_mm = None
        if kind == "aplanatic_automatic_limit":
            field_limit = {"type": "Automatic"}
            # The automatic aperture goes at the working distance.
            working_distance_mm = values.working_distance_mm
        elif kind == "aplanatic_calibrated_falloff":
            falloff = falloff_from_patent()
            field_limit = {
                "type": "FieldFalloff",
                "heights_mm": list(falloff.heights_mm),
                "shares": list(falloff.shares),
            }
        elif kind == "aplanatic_datasheet_front_aperture":
            aperture = datasheet_front_aperture(values)
            field_limit = {
                "type": "FrontAperture",
                "diameter_mm": aperture.diameter_mm,
                "distance_mm": aperture.distance_mm,
            }
        element = bench.add_objective(
            values.focal_length_mm,
            values.numerical_aperture,
            values.object_index,
            working_distance_mm=working_distance_mm,
            field_limit=field_limit,
            front_z_mm=principal_z,
            label=STAND_IN_LABEL,
        )
    else:
        sine_max = values.numerical_aperture / values.object_index
        if kind == "ideal_same_aperture":
            diameter = 2.0 * values.focal_length_mm * values.numerical_aperture
        elif kind == "ideal_same_cone":
            diameter = 2.0 * sphere_mm * sine_max / math.sqrt(1.0 - sine_max**2)
        else:
            raise ValueError(f"Unknown stand-in {kind!r}")
        element = bench.add_paraxial_lens(
            values.focal_length_mm, front_z_mm=principal_z, diameter_mm=diameter
        )
        bench.set_label(element.index, STAND_IN_LABEL)
    bench.set_back_aperture(element.index)
    if not kind.startswith("aplanatic"):  # an objective is never the stop
        bench.set_stop(element.index)
    # Move the sample (coverslip and source plane) to n f in front of the principal plane.
    coverslip_back = principal_z - sphere_mm - 0.02  # in focus is set below
    thickness_mm = bench.elements[0].back_z_mm - bench.elements[0].front_z_mm
    bench.move_element(0, coverslip_back - thickness_mm)
    bench.set_source_z(bench.elements[0].front_z_mm - design.COVERSLIP_GAP_MM)
    state = bench.state()
    shift = design.in_focus_shift_mm(state)
    return design.objective_moved(state, shift)
