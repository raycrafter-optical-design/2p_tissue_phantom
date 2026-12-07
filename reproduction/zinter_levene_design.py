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
- water to the objective's front vertex, the patent's working distance (2.05 mm, measured here
  from the coverslip's back face);
- the Olympus part (PR #44: Ø17.1 back aperture at the rear vertex, the stop and the OBA);
- behind the OBA, per configuration (``CONFIGURATIONS``): the dichroic as a clear aperture
  (Ø38, or Ø23), Lens 1, Lens 2, the H7422 recess (window and bore stops) and the photocathode
  as a round detector on the image plane.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from raycrafter import Bench
from raycrafter.core import user_parts
from raycrafter.core.media import medium_index
from raycrafter.core.state import OpticalState

from phantom_tools.paper import load_setup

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


@dataclass(frozen=True)
class Configuration:
    """One named design: what sits behind the OBA."""

    name: str
    paper_curve: str  # the Fig. 6c curve it reproduces ("" for none)
    aperture_diameter_mm: float  # the dichroic's clear aperture at OBA + 58.45 mm
    lens_1: bool
    lens_2: str  # "optimised" (convex at 175.28), "alone" (f in front of the cathode) or ""
    photocathode_diameter_mm: float
    recess: bool  # the H7422 window and bore stops in front of the photocathode
    note: str


CONFIGURATIONS = (
    Configuration(
        "0 Optimised (paper)", "Optimised", 38.0, True, "optimised", 5.0, True,
        "Lens 1 + Lens 2 + H7422 (recess modelled geometrically, #28/#30)",
    ),
    Configuration(
        "1 Lens 2 only", "Lens 2 only", 38.0, False, "alone", 5.0, True,
        "LA1805 with its rear principal plane 30 mm in front of the photocathode (assumed); "
        "Ø38 aperture (assumed)",
    ),
    Configuration(
        "2 HC125", "HC125", 23.0, False, "", 21.0, False,
        "HC125-02, Ø21 photocathode, no lenses, Ø23 aperture; no recess geometry is known for it",
    ),
    Configuration(
        "3 Lens 1 only", "Lens 1 only", 38.0, True, "", 5.0, True,
        "Lens 1 + H7422; Ø38 aperture (assumed)",
    ),
    Configuration(
        "4 No lenses", "No lenses", 38.0, False, "", 5.0, True, "H7422 alone; Ø38 aperture (assumed)"
    ),
    Configuration(
        "5 Lens 2 only, Ø23 aperture (sensitivity)", "Lens 2 only", 23.0, False, "alone", 5.0, True,
        "Aperture sensitivity: as 1 with the Ø23 aperture",
    ),
    Configuration(
        "6 Lens 1 only, Ø23 aperture (sensitivity)", "Lens 1 only", 23.0, True, "", 5.0, True,
        "Aperture sensitivity: as 3 with the Ø23 aperture",
    ),
    Configuration(
        "7 No lenses, Ø23 aperture (sensitivity)", "No lenses", 23.0, False, "", 5.0, True,
        "Aperture sensitivity: as 4 with the Ø23 aperture",
    ),
    Configuration(
        "8 Optimised, bare Ø5 cathode (sensitivity)", "Optimised", 38.0, True, "optimised", 5.0,
        False, "Detector sensitivity: as 0 with no recess",
    ),
    Configuration(
        "9 Lens 2 only, bare Ø5 cathode (sensitivity)", "Lens 2 only", 38.0, False, "alone", 5.0,
        False, "Detector sensitivity: as 1 with no recess",
    ),
    Configuration(
        "10 Lens 1 only, bare Ø5 cathode (sensitivity)", "Lens 1 only", 38.0, True, "", 5.0,
        False, "Detector sensitivity: as 3 with no recess",
    ),
    Configuration(
        "11 No lenses, bare Ø5 cathode (sensitivity)", "No lenses", 38.0, False, "", 5.0, False,
        "Detector sensitivity: as 4 with no recess",
    ),
)  # fmt: skip


def collection_positions(setup: dict | None = None) -> dict[str, float]:
    """Distances from the OBA (mm) of everything behind it, from the stated values.

    The chain is the paper's: Lens 1's plano face (stated), its centre thickness (derived),
    Lens 1 convex to Lens 2 convex (stated), Lens 2's centre thickness (catalogue), Lens 2 plano
    to the photocathode (stated). "Lens 2 only" puts Lens 2's plano vertex the back focal length
    in front of the photocathode (the set-up file's assumption: 30 mm from the rear principal
    plane).

    Parameters
    ----------
    setup : dict, optional
        ``phantom_tools.paper.load_setup()``; read if not given.

    Returns
    -------
    dict
        ``dichroic``, ``lens_1_plano``, ``lens_1_convex``, ``lens_2_convex``, ``lens_2_plano``,
        ``lens_2_alone_convex``, ``lens_2_alone_plano`` and ``photocathode``, in mm from the OBA.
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
    return {
        "dichroic": path["dichroic_1"]["centre_from_oba_mm"]["value"],
        "lens_1_plano": lens_1_plano,
        "lens_1_convex": lens_1_convex,
        "lens_2_convex": lens_2_convex,
        "lens_2_plano": lens_2_plano,
        "lens_2_alone_convex": alone_plano - lens_2_thickness,
        "lens_2_alone_plano": alone_plano,
        "photocathode": photocathode,
    }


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
    import math

    recess = H7422_RECESS
    gap = recess["front_to_photocathode_mm"] - (
        recess["window_front_depth_mm"] + recess["window_thickness_mm"]
    )
    return math.degrees(math.atan(recess["bore_diameter_mm"] / 2 / gap))


def lens_2_clearance_mm(configuration: Configuration, positions: dict[str, float]) -> float:
    """Free space from Lens 2's plano face to the module's front (inf without one of them)."""
    if not (configuration.lens_2 and configuration.recess):
        return float("inf")
    plano = positions[
        "lens_2_plano" if configuration.lens_2 == "optimised" else "lens_2_alone_plano"
    ]
    return recess_positions(positions["photocathode"])["module_front"] - plano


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


def focused_on(state: OpticalState, depth_um: float) -> OpticalState:
    """The design with the objective (and everything behind it) moved towards the sample so
    that it focuses on an emitter ``depth_um`` below the tissue top, as the microscope would.

    The coverslip stays on the tissue; the water gap shrinks by the paraxial refocus distance,
    depth x n_water / n_tissue (the two indices differ by 0.001, so the focus is not aberrated).
    The project file's designs focus on the tissue top (depth 0).
    """
    water = medium_index("WATER", WAVELENGTH_NM)
    tissue = medium_index(state.source_medium, WAVELENGTH_NM)
    shift_mm = depth_um / 1000.0 * water / tissue
    labels = [element.label for element in state.elements]
    if COVERSLIP_LABEL not in labels:
        raise ValueError("No coverslip in the design")
    coverslip = labels.index(COVERSLIP_LABEL)
    gap_mm = state.elements[coverslip + 1].z - state.elements[coverslip].back_z
    if shift_mm >= gap_mm:
        raise ValueError(
            f"Focusing {depth_um:g} um deep needs more than the {gap_mm:g} mm of water"
        )
    elements = [
        element if index <= coverslip else replace(element, z=element.z - shift_mm)
        for index, element in enumerate(state.elements)
    ]
    evaluation_z = None if state.evaluation_z is None else state.evaluation_z - shift_mm
    return replace(
        state, elements=elements, image_z=state.image_z - shift_mm, evaluation_z=evaluation_z
    )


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
    stated = json.loads((OBJECTIVE_DIRECTORY / "us6501603_stated_values.json").read_text())
    working_distance_mm = stated["embodiments"]["4"]["working_distance_mm"]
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
    if configuration.lens_2:
        convex = positions[
            "lens_2_convex" if configuration.lens_2 == "optimised" else "lens_2_alone_convex"
        ]
        # The catalogue lens has its convex face first: towards Lens 1, as the paper has it
        placed(bench.add_lens(LENS_2_PART_NUMBER, front_z_mm=oba_z + convex), convex, LENS_2_LABEL)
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
    bench.set_image_z(photocathode_z)
    bench.set_detector(shape="round", diameter_mm=configuration.photocathode_diameter_mm)


def build_bench(configurations=CONFIGURATIONS) -> Bench:
    """A headless bench holding every configuration as a named design (the last one chosen)."""
    positions = collection_positions()
    write_lens_1_part()
    with tempfile.TemporaryDirectory() as folder:
        parts_folder = Path(folder)
        shutil.copyfile(OBJECTIVE_PART_FILE, parts_folder / OBJECTIVE_PART_FILE.name)
        lens_1_file = f"{LENS_1_PART_NAME}{user_parts.PART_EXTENSION}"
        shutil.copyfile(PARTS_DIRECTORY / lens_1_file, parts_folder / lens_1_file)

        bench = Bench(empty=True)
        # Bench has no public setting for the parts folder: use these two, not the user's own
        bench._tools.model.parts_folder = parts_folder
        oba_index = _sample_and_objective(bench)
        for configuration in configurations:
            _clear_behind(bench, oba_index)
            _collection_path(bench, oba_index, configuration, positions)
            bench.save_design(configuration.name, note=configuration.note, overwrite=True)
    return bench


def write_project(path: Path = PROJECT_FILE) -> Path:
    """Build every configuration and save the project; return the file."""
    bench = build_bench()
    bench.choose_design(CONFIGURATIONS[0].name)
    return bench.save_project(path)


if __name__ == "__main__":
    print(write_project())
