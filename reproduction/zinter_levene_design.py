"""Build ``zinter_levene_2011.raycrafter``: the paper's collection paths on the Olympus objective
(issue #28).

Every position comes from ``paper/zinter_levene_2011_setup.json`` (``collection_positions``) and,
for the H7422 recess, from the datasheet reading in #30 (``H7422_RECESS``). The design is built
headless with ``raycrafter.api.Bench``, so ``python -m reproduction.zinter_levene_design`` writes
the same file again.

Layout along the axis (mm, light left to right), the path unfolded as in the paper:

- the source plane (the tissue top) at z = SOURCE_Z_MM, in the tissue (model glass, n 1.335 at 520 nm);
- a 0.1 mm N-BK7 coverslip, its front COVERSLIP_GAP_MM behind the source plane (RayCrafter takes
  a window that close as the coverslip on the tissue);
- water to the objective's front vertex: the gap that puts the objective **in focus on the
  tissue top** (the direct light from it leaves the OBA collimated, ``in_focus_shift_mm``), about
  1.96 mm. The patent's working distance (2.05 mm, in water with no cover glass) placed behind
  the coverslip would focus about 85 µm above the tissue top: that is the variant
  ``patent_wd_baseline_mm``, applied when the designs are run;
- the Olympus part (PR #44: Ø17.1 back aperture at the rear vertex, the stop and the OBA);
- behind the OBA, per configuration (``CONFIGURATIONS``): the dichroic as a clear aperture
  (Ø38, or Ø23), Lens 1, Lens 2, the H7422 recess (window and bore stops) and the photocathode
  as a detector on the image plane: the paper's 5 x 5 mm square (Rob, 2026-12-24, #110), or in
  designs 13-16, 19 and 29-34 the datasheet's Ø5 disc; the HC125's is round.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from raycrafter import Bench
from raycrafter.core import user_parts
from raycrafter.core.media import medium_index
from raycrafter.core.scattered_collection import objective_trace
from raycrafter.core.state import OpticalState
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom

from phantom_tools.paper import load_setup
from reproduction.objective_transmission import stated_coatings

REPOSITORY = Path(__file__).resolve().parents[1]
REPRODUCTION_DIRECTORY = Path(__file__).resolve().parent
PROJECT_FILE = REPRODUCTION_DIRECTORY / "zinter_levene_2011.raycrafter"
PARTS_DIRECTORY = REPRODUCTION_DIRECTORY / "parts"
OBJECTIVE_DIRECTORY = REPOSITORY / "objectives" / "olympus_xlumplfln20xw"
OBJECTIVE_PART_NAME = "Olympus XLUMPLFLN20XW (US6501603)"
OBJECTIVE_PART_FILE = OBJECTIVE_DIRECTORY / "user_part" / f"{OBJECTIVE_PART_NAME}.raycrafter-part"
LENS_1_PART_NAME = "Zinter Levene Lens 1 (OptoSigma 011-2570-A55, derived)"
LENS_2_PART_NUMBER = "LA1805-A"

WAVELENGTH_NM = 520.0
# Tissue: a model glass of n_d 1.3325 and V_d 55.8 (water's dispersion) is n 1.335 at 520 nm.
TISSUE_INDEX_D = 1.3325
TISSUE_ABBE_D = 55.8
SOURCE_Z_MM = 10.0  # RayCrafter keeps elements at z >= 1 mm
COVERSLIP_GAP_MM = 0.005  # below RayCrafter's 0.01 mm limit for a coverslip on the tissue
COVERSLIP_DIAMETER_MM = 25.0  # wide enough that its rim stops nothing (raycrafter#310 demo)
COVERSLIP_MATERIAL = "N-BK7"
# The object point's NA in the tissue: only the ballistic analyses use it, not the phantom runs
FIELD_NUMERICAL_APERTURE = 0.95
# In focus (``in_focus_shift_mm``): the direct light from the tissue top leaves the OBA collimated
FOCUS_PHOTONS = 65_536
FOCUS_SEED = 3
FOCUS_FIRST_STEP_MM = 0.1
FOCUS_ITERATIONS = 3
FOCUS_TOLERANCE_PER_M = 1e-3  # a focus 1 km away

# Hamamatsu H7422 recess, read from the datasheet's dimensional outline (issue #30; the
# assignment of dimension lines to features is inferred there). Depths are from the module's
# front face. The window glass is not stated: fused silica (RayCrafter "SILICA") is our choice.
H7422_RECESS = {
    "front_to_photocathode_mm": 16.3,
    "window_front_depth_mm": 6.4,
    "window_thickness_mm": 1.0,
    "window_diameter_mm": 10.2,  # the window seat; read, assigned by inference
    "window_material": "SILICA",
    "bore_diameter_mm": 7.2,
    "bore_end_depth_mm": 14.8,  # the bore runs from the window's back face to here
}

# Element labels: the figure places are found by these (``reproduce_zinter_levene``)
DICHROIC_LABEL = "Dichroic 1 clear aperture"
LENS_1_LABEL = "Lens 1 (OptoSigma 011-2570-A55, derived)"
LENS_2_LABEL = "Lens 2 (LA1805-A)"
WINDOW_LABEL = "H7422 window (fused silica, assumed)"
BORE_FRONT_LABEL = "H7422 bore stop (window end)"
BORE_BACK_LABEL = "H7422 bore stop (PMT end)"
COVERSLIP_LABEL = "Coverslip (0.1 mm N-BK7)"
SECOND_APERTURE_LABEL = "Second aperture (Lens 2 position, assumed)"
CATHODE_APERTURE_LABEL = "Second aperture (at the photocathode, assumed)"

# The paper's H7422P-40mod photocathode is "(5 mm x 5 mm)" (section 2.2), the primary designs'
# (Rob, 2026-12-24); the datasheet's is Ø5, the disc of the sensitivity designs
PAPER_CATHODE_SIDE_MM = 5.0
DATASHEET_CATHODE_DIAMETER_MM = 5.0
# HC125 "using 23 mm clear apertures" (section 3.1): where the further ones sit is not stated
HC125_APERTURE_DIAMETER_MM = 23.0
CATHODE_APERTURE_GAP_MM = 1.0  # assumed: "just in front of" the photocathode
# Dichroic 2, "25.4 mm x 36 mm ... placed after Lens 1" (section 2.2). At 45 degrees it is 25.4 x
# 25.5 mm across the beam and reaches 12.7 mm along the axis on either side of its centre. Its clear
# aperture (about Ø23 in a 1-inch mount) and its place are not stated. The places run here are the
# two ends of where it fits between Lens 1's convex vertex (87.09) and Lens 2's (175.28), and the
# middle, rounded to 0.1 mm.
DICHROIC_2_LABEL = "Dichroic 2 clear aperture (Ø23, inferred)"
DICHROIC_2_DIAMETER_MM = 23.0
DICHROIC_2_PLACES_MM = (99.8, 131.2, 162.6)


@dataclass(frozen=True)
class Configuration:
    """One named design: what sits behind the OBA."""

    name: str
    paper_curve: str  # the Fig. 6c curve it reproduces ("" for none)
    aperture_diameter_mm: float  # the dichroic's clear aperture at OBA + 58.45 mm
    lens_1: bool
    # "" for none, or a key of LENS_2_PLACES: "optimised" (convex at 175.28), "alone" (convex
    # first, rear principal plane f = 30 mm in front of the cathode), "alone_plano_first" (plano
    # first, the same), "alone_f1" and "alone_f1_plano_first" (the same two with Lens 1's 80 mm)
    lens_2: str
    photocathode_diameter_mm: float  # a round photocathode's; 0 with a square one
    recess: bool  # the H7422 window and bore stops in front of the photocathode
    note: str
    photocathode_side_mm: float = 0.0  # a square photocathode's; 0 with a round one
    second_aperture: bool = False  # a further Ø23 aperture at the Optimised path's Lens 2 position
    cathode_aperture: bool = False  # a further Ø23 aperture just in front of the photocathode
    dichroic_2_mm: float = 0.0  # Dichroic 2's Ø23 clear aperture this far from the OBA; 0: none
    # Everything behind the dichroic moved towards the OBA until its first part is where the paper
    # has Lens 1's front (``positions_for``)
    closest_to_oba: bool = False


# Per ``Configuration.lens_2``: the ``collection_positions`` keys of its front and back vertices
LENS_2_PLACES = {
    "optimised": ("lens_2_convex", "lens_2_plano"),
    "alone": ("lens_2_alone_convex", "lens_2_alone_plano"),
    "alone_plano_first": ("lens_2_plano_first_front", "lens_2_plano_first_back"),
    "alone_f1": ("lens_2_f1_convex", "lens_2_f1_plano"),
    "alone_f1_plano_first": ("lens_2_f1_plano_first_front", "lens_2_f1_plano_first_back"),
}


CONFIGURATIONS = (
    # The primary designs, one per Fig. 6c curve: the H7422's photocathode is the paper's square
    Configuration(
        "0 Optimised (paper)", "Optimised", 38.0, True, "optimised", 0.0, True,
        "Lens 1 + Lens 2 + H7422 (recess modelled geometrically, #28/#30)",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "1 Lens 2 only", "Lens 2 only", 38.0, False, "alone", 0.0, True,
        "LA1805 with its rear principal plane 30 mm in front of the photocathode (assumed); "
        "Ø38 aperture (assumed)",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "2 HC125", "HC125", 23.0, False, "", 21.0, False,
        "HC125-02, Ø21 photocathode, no lenses, Ø23 aperture; no recess geometry is known for it",
    ),
    Configuration(
        "3 Lens 1 only", "Lens 1 only", 38.0, True, "", 0.0, True,
        "Lens 1 + H7422; Ø38 aperture (assumed)",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "4 No lenses", "No lenses", 38.0, False, "", 0.0, True,
        "H7422 alone; Ø38 aperture (assumed)",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "5 Lens 2 only, Ø23 aperture (sensitivity)", "Lens 2 only", 23.0, False, "alone", 0.0, True,
        "Aperture sensitivity: as 1 with the Ø23 aperture",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "6 Lens 1 only, Ø23 aperture (sensitivity)", "Lens 1 only", 23.0, True, "", 0.0, True,
        "Aperture sensitivity: as 3 with the Ø23 aperture",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "7 No lenses, Ø23 aperture (sensitivity)", "No lenses", 23.0, False, "", 0.0, True,
        "Aperture sensitivity: as 4 with the Ø23 aperture",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "8 Optimised, bare cathode (sensitivity)", "Optimised", 38.0, True, "optimised", 0.0,
        False, "Detector sensitivity: as 0 with no recess",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "9 Lens 2 only, bare cathode (sensitivity)", "Lens 2 only", 38.0, False, "alone", 0.0,
        False, "Detector sensitivity: as 1 with no recess",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "10 Lens 1 only, bare cathode (sensitivity)", "Lens 1 only", 38.0, True, "", 0.0,
        False, "Detector sensitivity: as 3 with no recess",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "11 No lenses, bare cathode (sensitivity)", "No lenses", 38.0, False, "", 0.0, False,
        "Detector sensitivity: as 4 with no recess",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "12 Lens 2 only, plano first (sensitivity)", "Lens 2 only", 38.0, False,
        "alone_plano_first", 0.0, True,
        "Orientation sensitivity: as 1 with the LA1805 plano face first, its rear principal plane "
        "(the convex vertex) 30 mm in front of the photocathode (the paper does not say)",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    # Sensitivity designs of issue #98 (``reproduction/sensitivity_fig6c.py``). 13-16 are the primary
    # designs with the datasheet's disc (they were primary until 2026-12-24, #110; the Zemax
    # comparisons Z2 and Z3 trace them)
    Configuration(
        "13 Optimised, Ø5 disc cathode (sensitivity)", "Optimised", 38.0, True, "optimised",
        DATASHEET_CATHODE_DIAMETER_MM, True, "H1 (#98): as 0 with the datasheet's round cathode",
    ),
    Configuration(
        "14 Lens 2 only, Ø5 disc cathode (sensitivity)", "Lens 2 only", 38.0, False, "alone",
        DATASHEET_CATHODE_DIAMETER_MM, True, "H1 (#98): as 1 with the datasheet's round cathode",
    ),
    Configuration(
        "15 Lens 1 only, Ø5 disc cathode (sensitivity)", "Lens 1 only", 38.0, True, "",
        DATASHEET_CATHODE_DIAMETER_MM, True, "H1 (#98): as 3 with the datasheet's round cathode",
    ),
    Configuration(
        "16 No lenses, Ø5 disc cathode (sensitivity)", "No lenses", 38.0, False, "",
        DATASHEET_CATHODE_DIAMETER_MM, True, "H1 (#98): as 4 with the datasheet's round cathode",
    ),
    Configuration(
        "17 Lens 2 only, 80 mm before the cathode (sensitivity)", "Lens 2 only", 38.0, False,
        "alone_f1", 0.0, True,
        "H2 (#98): as 1 with 'f1' read as Lens 1's focal length: the LA1805's rear principal plane "
        "80 mm in front of the photocathode",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "18 Lens 2 only, 80 mm, plano first (sensitivity)", "Lens 2 only", 38.0, False,
        "alone_f1_plano_first", 0.0, True, "H2 (#98): as 17 with the plano face first",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM,
    ),
    Configuration(
        "19 Lens 2 only, plano first, Ø5 disc cathode (sensitivity)", "Lens 2 only", 38.0, False,
        "alone_plano_first", DATASHEET_CATHODE_DIAMETER_MM, True,
        "H1 (#98): as 12 with the datasheet's round cathode",
    ),
    Configuration(
        "20 HC125, second Ø23 at the Lens 2 position (sensitivity)", "HC125", 23.0, False, "",
        21.0, False, "H3a (#98): as 2 with a second Ø23 aperture 175.28 mm from the OBA",
        second_aperture=True,
    ),
    Configuration(
        "21 HC125, second Ø23 at the cathode (sensitivity)", "HC125", 23.0, False, "", 21.0, False,
        "H3b (#98): as 2 with a second Ø23 aperture 1 mm in front of the photocathode",
        cathode_aperture=True,
    ),
    Configuration(
        "22 HC125, three Ø23 apertures (sensitivity)", "HC125", 23.0, False, "", 21.0, False,
        "H3a and H3b together (#98)", second_aperture=True, cathode_aperture=True,
    ),
    # H6 (#98): Dichroic 2 between Lens 1 and Lens 2, at each of DICHROIC_2_PLACES_MM
    *(
        Configuration(
            f"{first + offset} {curve}, Dichroic 2 at {place:g} mm{cathode} (sensitivity)",
            curve, 38.0, True, lens_2, diameter, True,
            f"H6 (#98): Dichroic 2 as a Ø23 clear aperture {place:g} mm from the OBA (inferred "
            "from the paper's Fig. 3b; its place is not stated)",
            photocathode_side_mm=side, dichroic_2_mm=place,
        )
        for first, curve, lens_2, cathode, diameter, side in (
            (23, "Optimised", "optimised", "", 0.0, PAPER_CATHODE_SIDE_MM),
            (26, "Lens 1 only", "", "", 0.0, PAPER_CATHODE_SIDE_MM),
            (29, "Optimised", "optimised", ", disc", DATASHEET_CATHODE_DIAMETER_MM, 0.0),
            (32, "Lens 1 only", "", ", disc", DATASHEET_CATHODE_DIAMETER_MM, 0.0),
        )
        for offset, place in enumerate(DICHROIC_2_PLACES_MM)
    ),
    Configuration(
        "35 HC125, as close to the OBA as fits (sensitivity)", "HC125", 23.0, False, "", 21.0,
        False, "H7 (#98): as 2 with the photocathode 79.96 mm from the OBA, where Lens 1 starts",
        closest_to_oba=True,
    ),
    Configuration(
        "36 Lens 2 only, as close to the OBA as fits (sensitivity)", "Lens 2 only", 38.0, False,
        "alone", 0.0, True, "H7 (#98): as 1 with the lens starting 79.96 mm from the OBA, where "
        "Lens 1 starts, and the H7422 the same distance behind it",
        photocathode_side_mm=PAPER_CATHODE_SIDE_MM, closest_to_oba=True,
    ),
)  # fmt: skip


def collection_positions(setup: dict | None = None) -> dict[str, float]:
    """Distances from the OBA (mm) of everything behind it, from the stated values.

    The chain is the paper's: Lens 1's plano face (stated), its centre thickness (derived),
    Lens 1 convex to Lens 2 convex (stated), Lens 2's centre thickness (catalogue), Lens 2 plano
    to the photocathode (stated). "Lens 2 only" puts Lens 2's rear principal plane f (30 mm) in
    front of the photocathode (the set-up file's assumption): convex face first, its plano vertex
    the back focal length in front; plano face first, its convex vertex (where the rear principal
    plane of a plano-convex lens then lies) f in front. The ``lens_2_f1_*`` positions are the
    same two with Lens 1's focal length (80 mm) for f (#98, H2).

    Parameters
    ----------
    setup : dict, optional
        ``phantom_tools.paper.load_setup()``; read if not given.

    Returns
    -------
    dict
        ``dichroic``, ``lens_1_plano``, ``lens_1_convex``, ``lens_2_convex``, ``lens_2_plano``,
        ``lens_2_alone_convex``, ``lens_2_alone_plano``, ``lens_2_plano_first_front``,
        ``lens_2_plano_first_back``, the same four as ``lens_2_f1_*`` and ``photocathode``, in mm
        from the OBA.
    """
    path = (setup or load_setup())["collection_path"]
    lens_1, lens_2 = path["lens_1"], path["lens_2"]
    lens_1_plano = lens_1["plano_from_oba_mm"]["value"]
    lens_1_convex = lens_1_plano + lens_1["centre_thickness_mm"]["value"]
    lens_2_convex = lens_1_convex + path["lens_1_convex_to_lens_2_convex_mm"]["value"]
    lens_2_thickness = lens_2["centre_thickness_mm"]["value"]
    lens_2_plano = lens_2_convex + lens_2_thickness
    photocathode = lens_2_plano + path["lens_2_plano_to_photocathode_mm"]["value"]
    alone_plano = photocathode - lens_2["back_focal_length_mm"]["value"]
    plano_first_back = photocathode - lens_2["focal_length_mm"]["value"]
    # "f1" read as Lens 1's focal length: the lens further from the cathode by f1 - f2
    f1_shift = lens_1["focal_length_mm"]["value"] - lens_2["focal_length_mm"]["value"]
    return {
        "dichroic": path["dichroic_1"]["centre_from_oba_mm"]["value"],
        "lens_1_plano": lens_1_plano,
        "lens_1_convex": lens_1_convex,
        "lens_2_convex": lens_2_convex,
        "lens_2_plano": lens_2_plano,
        "lens_2_alone_convex": alone_plano - lens_2_thickness,
        "lens_2_alone_plano": alone_plano,
        "lens_2_plano_first_front": plano_first_back - lens_2_thickness,
        "lens_2_plano_first_back": plano_first_back,
        "lens_2_f1_convex": alone_plano - lens_2_thickness - f1_shift,
        "lens_2_f1_plano": alone_plano - f1_shift,
        "lens_2_f1_plano_first_front": plano_first_back - lens_2_thickness - f1_shift,
        "lens_2_f1_plano_first_back": plano_first_back - f1_shift,
        "photocathode": photocathode,
    }


def positions_for(configuration: Configuration) -> dict[str, float]:
    """``collection_positions`` as this configuration has them.

    With ``closest_to_oba`` everything behind the dichroic moves towards the OBA together, until
    the first part (Lens 2, or the photocathode with no lens) is at Lens 1's front, 79.96 mm: the
    paper puts Lens 1 "as close as possible to the excitation/emission dichroic mirror" there, so
    it is the nearest place the paper shows to be free. "Placed as close as possible to the OBA"
    (section 3.1) is read so; it is one assumed distance, and leaves no room for the HC125's own
    housing in front of its photocathode (its dimensions were not found). The primary designs
    follow "the distance between the photocathodes and OBA was equal" instead.
    """
    positions = collection_positions()
    if not configuration.closest_to_oba:
        return positions
    if configuration.lens_1:
        raise ValueError("Lens 1 is already as close as possible")
    first = LENS_2_PLACES[configuration.lens_2][0] if configuration.lens_2 else "photocathode"
    shift = positions[first] - positions["lens_1_plano"]
    return {key: value if key == "dichroic" else value - shift for key, value in positions.items()}


def recess_positions(photocathode_mm: float) -> dict[str, float]:
    """Where the H7422 recess's faces are, for a photocathode at ``photocathode_mm``.

    Returns
    -------
    dict
        ``module_front``, ``window_front``, ``window_back``, ``bore_front`` (the stop at the
        window's back face) and ``bore_back`` (the end of the bore), in the same frame.
    """
    recess = H7422_RECESS
    front = photocathode_mm - recess["front_to_photocathode_mm"]
    window_front = front + recess["window_front_depth_mm"]
    window_back = window_front + recess["window_thickness_mm"]
    return {
        "module_front": front,
        "window_front": window_front,
        "window_back": window_back,
        "bore_front": window_back,
        "bore_back": front + recess["bore_end_depth_mm"],
    }


def recess_half_angle_deg() -> float:
    """The on-axis half-angle the bore lets reach the photocathode centre (#28: 22.0 degrees)."""
    recess = H7422_RECESS
    gap = recess["front_to_photocathode_mm"] - (
        recess["window_front_depth_mm"] + recess["window_thickness_mm"]
    )
    return math.degrees(math.atan(recess["bore_diameter_mm"] / 2 / gap))


def lens_2_clearance_mm(configuration: Configuration, positions: dict[str, float]) -> float:
    """Free space from Lens 2's back vertex to the module's front (inf without one of them)."""
    if not (configuration.lens_2 and configuration.recess):
        return float("inf")
    back = LENS_2_PLACES[configuration.lens_2][1]
    return recess_positions(positions["photocathode"])["module_front"] - positions[back]


def lens_1_part(setup: dict | None = None) -> dict:
    """Lens 1 as a RayCrafter user part (file contents): plano face first, N-BK7.

    R = f (n - 1) and t_c = (f - f_b) n are the set-up file's derived values.
    """
    lens_1 = (setup or load_setup())["collection_path"]["lens_1"]
    semi_aperture_mm = lens_1["diameter_mm"]["value"] / 2
    glass = lens_1["glass"]["value"]
    return {
        "format": user_parts.FORMAT_NAME,
        "format_version": user_parts.FORMAT_VERSION,
        "written_by": "reproduction/zinter_levene_design.py",
        "name": LENS_1_PART_NAME,
        "lenses": [
            {
                "type": "lens",
                "part": {
                    "vendor": "OptoSigma",
                    "part_number": "011-2570-A55 (derived)",
                    "mount_type": None,
                    "clear_diameter_mm": lens_1["diameter_mm"]["value"],
                },
                "front_z_mm": 0.0,
                "flipped": False,
                "surfaces": [
                    {
                        "radius_mm": None,  # plano, towards the OBA
                        "thickness_after_mm": lens_1["centre_thickness_mm"]["value"],
                        "material_after": glass,
                        "conic": 0.0,
                        "aspheric_coefficients": [],
                        "semi_aperture_mm": semi_aperture_mm,
                        "is_own_stop": False,
                    },
                    {
                        # convex rear face: centre of curvature in front of it
                        "radius_mm": -lens_1["radius_of_curvature_mm"]["value"],
                        "thickness_after_mm": 0.0,
                        "material_after": "air",
                        "conic": 0.0,
                        "aspheric_coefficients": [],
                        "semi_aperture_mm": semi_aperture_mm,
                        "is_own_stop": False,
                    },
                ],
                "medium_after": "air",
                "label": LENS_1_LABEL,
                "is_stop": False,
                "is_back_aperture": False,
            }
        ],
    }


def _coverslip_index(state: OpticalState) -> int:
    labels = [element.label for element in state.elements]
    if COVERSLIP_LABEL not in labels:
        raise ValueError("No coverslip in the design")
    return labels.index(COVERSLIP_LABEL)


def water_gap_mm(state: OpticalState) -> float:
    """The water between the coverslip's back face and the objective's front vertex (mm)."""
    coverslip = _coverslip_index(state)
    return state.elements[coverslip + 1].z - state.elements[coverslip].back_z


def objective_moved(state: OpticalState, towards_sample_mm: float) -> OpticalState:
    """The design with the objective and everything behind it moved towards the sample by
    ``towards_sample_mm`` (negative: away); the coverslip stays on the tissue."""
    coverslip = _coverslip_index(state)
    if towards_sample_mm >= water_gap_mm(state):
        raise ValueError(
            f"Moving the objective {towards_sample_mm:g} mm needs more than the "
            f"{water_gap_mm(state):g} mm of water"
        )
    elements = [
        element if index <= coverslip else replace(element, z=element.z - towards_sample_mm)
        for index, element in enumerate(state.elements)
    ]
    evaluation_z = None if state.evaluation_z is None else state.evaluation_z - towards_sample_mm
    return replace(
        state,
        elements=elements,
        image_z=state.image_z - towards_sample_mm,
        evaluation_z=evaluation_z,
    )


def refocus_mm(state: OpticalState, depth_um: float) -> float:
    """How far the objective moves to refocus ``depth_um`` deeper: depth x n_water / n_tissue
    (paraxial; the two indices differ by 0.001, so the refocus adds no aberration)."""
    water = medium_index("WATER", WAVELENGTH_NM)
    tissue = medium_index(state.source_medium, WAVELENGTH_NM)
    return depth_um / 1000.0 * water / tissue


def focused_on(state: OpticalState, depth_um: float, baseline_mm: float = 0.0) -> OpticalState:
    """The design in focus on an emitter ``depth_um`` below the tissue top (from a baseline).

    The project file's designs are in focus on the tissue top (``in_focus_shift_mm``); the
    objective then moves towards the sample by ``refocus_mm``. ``baseline_mm`` moves it further
    (negative: away), for a depth-0 setting other than in focus (``patent_wd_baseline_mm``).
    """
    return objective_moved(state, refocus_mm(state, depth_um) + baseline_mm)


def oba_vergence_per_m(state: OpticalState, photons: int = FOCUS_PHOTONS) -> float:
    """The vergence (1/m, positive converging) of the direct light from an on-axis point on the
    tissue top, leaving the OBA: the least-squares fit of each ray's radial slope against its
    height, slope = -height x vergence, over the rays the objective collects (weighted as they
    are emitted, uniformly in solid angle)."""
    clear = TissuePhantom(
        "Non-scattering", math.inf, 0.0, medium_index(state.source_medium, WAVELENGTH_NM)
    )
    point = Emitter("box", size_x_um=1e-3, size_y_um=1e-3, thickness_um=1e-3)
    trace = objective_trace(state, clear, point, photons, seed=FOCUS_SEED)
    collected = trace.collected
    x, y = (np.asarray(getattr(trace.rays, name), dtype=float)[collected] for name in "xy")
    L, M, N = (np.asarray(getattr(trace.rays, name), dtype=float)[collected] for name in "LMN")
    height = np.hypot(x, y)
    radial_slope = (x * L + y * M) / np.maximum(height, 1e-12) / N
    return float(-np.sum(height * radial_slope) / np.sum(height**2)) * 1000.0


def in_focus_shift_mm(state: OpticalState) -> float:
    """How far to move the objective towards the sample (from where ``state`` has it) for the
    light from the tissue top to leave the OBA collimated (``oba_vergence_per_m`` zero), by the
    secant method (the vergence is nearly linear in the shift)."""
    shifts = [0.0, FOCUS_FIRST_STEP_MM]
    vergences = [oba_vergence_per_m(objective_moved(state, shift)) for shift in shifts]
    for _ in range(FOCUS_ITERATIONS):
        slope = (vergences[-1] - vergences[-2]) / (shifts[-1] - shifts[-2])
        shifts.append(shifts[-1] - vergences[-1] / slope)
        vergences.append(oba_vergence_per_m(objective_moved(state, shifts[-1])))
    if abs(vergences[-1]) > FOCUS_TOLERANCE_PER_M:
        raise RuntimeError(f"No collimated focus found: vergence {vergences[-1]:g} /m")
    return shifts[-1]


def patent_wd_baseline_mm(state: OpticalState) -> float:
    """The objective move (negative: away) that puts the patent's working distance (2.05 mm of
    water) behind the coverslip, the variant "patent WD behind coverslip": its focus is then
    about 85 µm above the tissue top, as a model built from the patent WD would have it."""
    return water_gap_mm(state) - patent_working_distance_mm()


def patent_working_distance_mm() -> float:
    """The patent's working distance in water (embodiment 4)."""
    stated = json.loads((OBJECTIVE_DIRECTORY / "us6501603_stated_values.json").read_text())
    return stated["embodiments"]["4"]["working_distance_mm"]


def write_lens_1_part(folder: Path = PARTS_DIRECTORY) -> Path:
    """Write Lens 1's part file into ``folder``; return it."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{LENS_1_PART_NAME}{user_parts.PART_EXTENSION}"
    path.write_text(json.dumps(lens_1_part(), indent=2) + "\n", encoding="utf-8")
    user_parts.load_part(path)  # refuses a malformed part
    return path


# ---------------------------------------------------------------- the bench


def _check_z(bench: Bench, index: int, wanted_mm: float, what: str) -> None:
    """A placement lands where it was asked (RayCrafter moves an element that does not fit)."""
    got = bench.elements[index].front_z_mm
    if abs(got - wanted_mm) > 1e-6:
        raise RuntimeError(f"{what} went to z = {got:.6f} mm, not {wanted_mm:.6f} mm")


def _sample_and_objective(bench: Bench) -> int:
    """Coverslip, water and the objective; return the index of the OBA element."""
    working_distance_mm = patent_working_distance_mm()
    coverslip_mm = load_setup()["monte_carlo"]["coverslip_thickness_um"]["value"] / 1000.0

    objective_front_mm = SOURCE_Z_MM + COVERSLIP_GAP_MM + coverslip_mm + working_distance_mm
    bench.insert_user_part(OBJECTIVE_PART_NAME, objective_front_mm)
    _check_z(bench, 0, objective_front_mm, "The objective")
    window = bench.add_window(
        front_z_mm=SOURCE_Z_MM + COVERSLIP_GAP_MM,
        diameter_mm=COVERSLIP_DIAMETER_MM,
        thickness_mm=coverslip_mm,
        material=COVERSLIP_MATERIAL,
    )
    _check_z(bench, window.index, SOURCE_Z_MM + COVERSLIP_GAP_MM, "The coverslip")
    bench.set_label(window.index, COVERSLIP_LABEL)
    bench.set_gap_medium(window.index, "WATER")

    # The paper's MgF2 coatings (#99): they change the transmission, not where the rays go
    stated = stated_coatings()["objective"]
    bench.set_lens_coating(
        window.index + 1,
        stated["coating"],
        design_wavelength_nm=stated["design_wavelength_nm"],
        whole_assembly=True,
    )

    bench.set_finite_object(True)
    bench.set_source_z(SOURCE_Z_MM)
    bench.set_source_medium(refractive_index=TISSUE_INDEX_D, abbe_number=TISSUE_ABBE_D)
    bench.set_field(0, wavelength_nm=WAVELENGTH_NM, numerical_aperture=FIELD_NUMERICAL_APERTURE)
    bench.remove_fields(list(range(1, len(bench.fields))))
    if bench.source_z_mm != SOURCE_Z_MM:
        raise RuntimeError(f"The source plane is at {bench.source_z_mm} mm")

    # A part of format 12 or later hands on its back aperture mark; an older one does not.
    back = [element for element in bench.elements if element.label == "Olympus back aperture"]
    if len(back) != 1:
        raise RuntimeError("The objective part has no element labelled 'Olympus back aperture'")
    if not back[0].is_back_aperture:
        bench.set_back_aperture(back[0].index)
    if bench.stop_index != back[0].index:
        bench.set_stop(back[0].index)  # the default variant: the back aperture is the stop

    # Now move the objective (one assembly) so that it is in focus on the tissue top
    shift_mm = in_focus_shift_mm(bench.state())
    oba_z = back[0].front_z_mm
    bench.move_element(1, bench.elements[1].front_z_mm - shift_mm)
    _check_z(bench, back[0].index, oba_z - shift_mm, "The objective's back aperture")
    return back[0].index


def _clear_behind(bench: Bench, oba_index: int) -> None:
    """Remove everything behind the OBA."""
    while len(bench.elements) > oba_index + 1:
        bench.delete_element(len(bench.elements) - 1)


def _collection_path(
    bench: Bench, oba_index: int, configuration: Configuration, positions: dict[str, float]
) -> None:
    """Put one configuration's elements behind the OBA."""
    oba_z = bench.elements[oba_index].front_z_mm
    clearance = lens_2_clearance_mm(configuration, positions)
    if clearance <= 0:
        raise RuntimeError(f"{configuration.name}: Lens 2 runs into the H7422 ({clearance} mm)")
    photocathode_z = oba_z + positions["photocathode"]
    bench.set_image_z(photocathode_z)

    def placed(element, wanted_from_oba_mm: float, label: str) -> None:
        """Check where an element went and label it."""
        _check_z(bench, element.index, oba_z + wanted_from_oba_mm, label)
        bench.set_label(element.index, label)

    aperture = bench.add_aperture(
        front_z_mm=oba_z + positions["dichroic"], diameter_mm=configuration.aperture_diameter_mm
    )
    placed(
        aperture,
        positions["dichroic"],
        f"{DICHROIC_LABEL} (Ø{configuration.aperture_diameter_mm:g})",
    )
    if configuration.lens_1:
        bench.insert_user_part(LENS_1_PART_NAME, oba_z + positions["lens_1_plano"])
        lens = next(each for each in bench.elements if each.label == LENS_1_LABEL)
        placed(lens, positions["lens_1_plano"], LENS_1_LABEL)
        stated = stated_coatings()["lens_1"]
        bench.set_lens_coating(
            lens.index, stated["coating"], reflectance_percent=stated["reflectance_percent"]
        )
    if configuration.dichroic_2_mm:
        stop = bench.add_aperture(
            front_z_mm=oba_z + configuration.dichroic_2_mm, diameter_mm=DICHROIC_2_DIAMETER_MM
        )
        placed(stop, configuration.dichroic_2_mm, DICHROIC_2_LABEL)
    if configuration.lens_2:
        front = positions[LENS_2_PLACES[configuration.lens_2][0]]
        # The catalogue lens has its convex face first: towards Lens 1, as the paper has it
        lens = bench.add_lens(LENS_2_PART_NUMBER, front_z_mm=oba_z + front)
        if configuration.lens_2.endswith("plano_first"):
            lens = bench.flip_lens(lens.index)
        placed(lens, front, LENS_2_LABEL)
    if configuration.recess:
        recess = recess_positions(positions["photocathode"])
        window = bench.add_window(
            front_z_mm=oba_z + recess["window_front"],
            diameter_mm=H7422_RECESS["window_diameter_mm"],
            thickness_mm=H7422_RECESS["window_thickness_mm"],
            material=H7422_RECESS["window_material"],
        )
        placed(window, recess["window_front"], WINDOW_LABEL)
        for key, label in (("bore_front", BORE_FRONT_LABEL), ("bore_back", BORE_BACK_LABEL)):
            stop = bench.add_aperture(
                front_z_mm=oba_z + recess[key], diameter_mm=H7422_RECESS["bore_diameter_mm"]
            )
            placed(stop, recess[key], label)
    further_apertures = (
        (configuration.second_aperture, positions["lens_2_convex"], SECOND_APERTURE_LABEL),
        (
            configuration.cathode_aperture,
            positions["photocathode"] - CATHODE_APERTURE_GAP_MM,
            CATHODE_APERTURE_LABEL,
        ),
    )
    for wanted, position, label in further_apertures:
        if wanted:
            stop = bench.add_aperture(
                front_z_mm=oba_z + position, diameter_mm=HC125_APERTURE_DIAMETER_MM
            )
            placed(stop, position, label)
    bench.set_image_z(photocathode_z)
    side = configuration.photocathode_side_mm
    if side:
        bench.set_detector(shape="rectangle", width_mm=side, height_mm=side)
    else:
        bench.set_detector(shape="round", diameter_mm=configuration.photocathode_diameter_mm)


# The variables ``user_parts.default_parts_folder`` reads the user's data folder from
_DATA_FOLDER_VARIABLES = ("HOME", "XDG_DATA_HOME", "APPDATA")


def _bench_with_parts(folder: Path) -> Bench:
    """A headless bench whose user parts are the repository's two (the objective and Lens 1),
    not the user's own: the bench's parts folder is ``user_parts.default_parts_folder()``, which
    follows the home or data folder, so those are pointed at ``folder`` while it is made."""
    saved = {name: os.environ.get(name) for name in _DATA_FOLDER_VARIABLES}
    try:
        for name in _DATA_FOLDER_VARIABLES:
            os.environ[name] = str(folder)
        parts_folder = user_parts.default_parts_folder()
        parts_folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(OBJECTIVE_PART_FILE, parts_folder / OBJECTIVE_PART_FILE.name)
        lens_1_file = f"{LENS_1_PART_NAME}{user_parts.PART_EXTENSION}"
        shutil.copyfile(PARTS_DIRECTORY / lens_1_file, parts_folder / lens_1_file)
        bench = Bench(empty=True)
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    return bench


def build_bench(configurations=CONFIGURATIONS) -> Bench:
    """A headless bench holding every configuration as a named design (the last one chosen)."""
    write_lens_1_part()
    with tempfile.TemporaryDirectory() as folder:
        bench = _bench_with_parts(Path(folder))
        oba_index = _sample_and_objective(bench)
        for configuration in configurations:
            _clear_behind(bench, oba_index)
            _collection_path(bench, oba_index, configuration, positions_for(configuration))
            bench.save_design(configuration.name, note=configuration.note, overwrite=True)
    return bench


def write_project(path: Path = PROJECT_FILE) -> Path:
    """Build every configuration and save the project; return the file."""
    bench = build_bench()
    bench.choose_design(CONFIGURATIONS[0].name)
    return bench.save_project(path)


if __name__ == "__main__":
    print(write_project())
