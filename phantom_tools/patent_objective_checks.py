"""Checks of a patent objective's .zmx and RayCrafter user part (issue #21; generalised in #53).

Everything here runs the part as RayCrafter sees it: the committed user part inserted into a
design (``OpticalModel`` with its parts folder set to this repository's ``user_part`` folder, so
the user's own folder is never touched), the object put in water in front, the back
aperture marked, and RayCrafter's own tools (``collection``, ``analysis.system_summary``,
``build_optic``) used for the numbers. Where RayCrafter has no tool for a number (the on-axis
wavefront of an objective that images to infinity), the rays are traced through RayCrafter's own
Optiland system and the wavefront is taken from their optical path.

``python -m phantom_tools.patent_objective_checks <folder>`` prints the report and writes
``forward_checks_output.txt`` (text) and ``forward_checks_results.json`` (the numbers, from which
the README's collection table is built and checked by a unit test) in the objective folder.
"""

import dataclasses
import io
import json
import math
import warnings
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from optiland.rays import RealRays
from raycrafter.control.tools import DesignTools
from raycrafter.core import analysis, collection
from raycrafter.core.model import OpticalModel
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import local_z
from raycrafter.core.state import OpticalState
from scipy.optimize import minimize_scalar

from phantom_tools import patent_objective as patent
from phantom_tools import patent_objective_forward as forward
from phantom_tools import patent_objective_user_part as user_part
from phantom_tools.patent_objective import Objective

OUTPUT_FILE_NAME = "forward_checks_output.txt"
RESULTS_FILE_NAME = "forward_checks_results.json"
PAPER_WAVELENGTH_NM = 520.0
D_LINE_NM = 587.56
FIRST_VERTEX_Z_MM = 100.0
COVER_GLASS_DIAMETER_MM = 25.0  # a coverslip's size; far wider than any beam
COVER_GLASS_SOURCE_GAP_MM = 1e-6
# Pupil sampling for the wavefront: rings of equal area in the pupil, which on axis is
# equal steps of sin(theta)^2 for an objective that obeys the sine condition.
WAVEFRONT_RINGS = 60
WAVEFRONT_AZIMUTHS = 48
DIFFRACTION_LIMIT_RMS_WAVES = patent.DIFFRACTION_LIMIT_RMS_WAVES


def output_file(objective: Objective) -> Path:
    """The text report written next to the objective's files."""
    return objective.directory / OUTPUT_FILE_NAME


def results_file(objective: Objective) -> Path:
    """The JSON of the numbers the README's collection tables are copied from."""
    return objective.directory / RESULTS_FILE_NAME


def design_with_part(
    objective: Objective,
    wavelength_nm: float = PAPER_WAVELENGTH_NM,
    object_height_mm: float = 0.0,
    raycrafter_water: bool = False,
) -> OpticalState:
    """A RayCrafter design holding the user part, the object in water at the patent's WD.

    The part is inserted from this repository's ``user_part`` folder. The source plane is put
    ``working_distance_mm`` in front of the first vertex, in the patent's water, the field is one
    object point of the patent's NA, and the last element (the aperture at the rear vertex) is
    marked as the back aperture in the part itself (RayCrafter stores that since #308). With
    ``raycrafter_water`` the medium is RayCrafter's own water instead of the patent's model liquid.
    A dry objective's object is in air; if it has a cover glass that is a window, with the source
    on its front face (working distance = the air gap to the first vertex).
    """
    stated = patent.stated_design(objective)
    model = OpticalModel(empty=True)
    model.parts_folder = user_part.user_part_folder(objective)
    tools = DesignTools(model)
    tools.insert_user_part(user_part.user_part_name(objective), FIRST_VERTEX_Z_MM)
    if raycrafter_water:
        tools.set_source_medium("water")
    elif stated["immersion_n_d"] != 1.0:
        tools.set_source_medium(
            refractive_index=stated["immersion_n_d"], abbe_number=stated["immersion_abbe_v_d"]
        )
    model.set_source_gap_locked(False)
    cover = patent.cover_glass(stated)
    if cover:
        # A dry objective's cover glass is a window (a custom glass with the patent's n_d and
        # v_d), the working distance in front of the first vertex, with the source on its front
        # face: the object is at the glass's back face, in air. The source goes first, so that
        # the window fits between it and the part.
        window_front_mm = FIRST_VERTEX_Z_MM - stated["working_distance_mm"] - cover["thickness_mm"]
        model.set_source_z(window_front_mm - COVER_GLASS_SOURCE_GAP_MM)
        window = tools.add_window(
            front_z_mm=window_front_mm,
            diameter_mm=COVER_GLASS_DIAMETER_MM,
            thickness_mm=cover["thickness_mm"],
            refractive_index=cover["n_d"],
            abbe_number=cover["abbe_v_d"],
        )
        placed_front_mm = model.state.elements[window["new_element_index"]].z
        if abs(placed_front_mm - window_front_mm) > 1e-9:
            raise ValueError(
                f"The cover glass was placed at z = {placed_front_mm}, not where asked"
            )
        # RayCrafter's collection wants the object strictly in front of the first element:
        # a gap of a nanometre is as good as none.
        source_z_mm = window_front_mm - COVER_GLASS_SOURCE_GAP_MM
    else:
        source_z_mm = FIRST_VERTEX_Z_MM - stated["working_distance_mm"]
        model.set_source_z(source_z_mm)
    model.set_finite_object(True)
    model.set_source_z(source_z_mm)  # a finite object puts the source back at its default gap
    tools.set_field(
        0,
        height_y_mm=object_height_mm,
        numerical_aperture=stated["numerical_aperture"],
        wavelength_nm=wavelength_nm,
    )
    return model.state


def marked_import(objective: Objective, path) -> OpticalState:
    """The design RayCrafter makes from a .zmx of this objective, with its last element (the
    back aperture) marked as such, and only the on-axis field, its NA set to the patent's.

    An imported file has neither right: it does not mark the back aperture, and the object's NA
    is read back as 0.73 to 0.77 (raycrafter#311). The collection is averaged over the fields.
    """
    state = user_part.import_zmx(path).state
    state.fields = [
        dataclasses.replace(
            state.fields[0],
            numerical_aperture=patent.stated_design(objective)["numerical_aperture"],
        )
    ]
    for element in state.elements:
        element.is_back_aperture = False
    state.elements[-1].is_back_aperture = True
    return state


def effective_focal_length_mm(state: OpticalState) -> float:
    """RayCrafter's effective focal length (in air) at the selected field's wavelength."""
    summary = analysis.system_summary(state, build_optic(state))
    return float(summary.effective_focal_length)


def collected_share_of_all(state: OpticalState) -> float:
    """Share of all the light an isotropic emitter radiates that the objective collects."""
    result = collection.compute_collection(state)
    return float(result.wavelengths[0].collected_of_all)


def numerical_aperture_from_share(share_of_all: float, immersion_index: float) -> float:
    """The n sin(theta) of the cone that holds ``share_of_all`` of an isotropic emitter's light.

    A cone of half-angle theta holds (1 - cos(theta)) / 2 of the light.
    """
    return immersion_index * math.sqrt(1.0 - (1.0 - 2.0 * share_of_all) ** 2)


def on_axis_rms_wavefront_waves(
    objective: Objective, state: OpticalState, numerical_aperture: float | None = None
) -> float:
    """RMS wavefront error of the on-axis cone through the objective, in waves, tilt-free.

    Rays are launched from the on-axis object point in equal-area rings of the pupil up to
    ``numerical_aperture`` (the patent's if None), traced through RayCrafter's Optiland
    system to the back aperture plane, and their optical path lengths compared there (the output
    is collimated: a perfect objective gives a plane wave, so equal path lengths). Piston is
    removed. Rays RayCrafter's apertures stop are left out.
    """
    stated = patent.stated_design(objective)
    wavelength_nm = state.selected_field.wavelength_nm
    optic = build_optic(state)
    na = numerical_aperture or stated["numerical_aperture"]
    sine_limit = na / stated["immersion_n_d"]
    sine = np.sqrt((np.arange(WAVEFRONT_RINGS) + 0.5) / WAVEFRONT_RINGS) * sine_limit
    azimuth = np.linspace(0.0, 2 * np.pi, WAVEFRONT_AZIMUTHS, endpoint=False)
    sine_grid, azimuth_grid = (each.ravel() for each in np.meshgrid(sine, azimuth))
    rays = RealRays(
        x=np.zeros(sine_grid.size),
        y=np.zeros(sine_grid.size),
        z=np.full(sine_grid.size, local_z(state, optic, state.source_z)),
        L=sine_grid * np.cos(azimuth_grid),
        M=sine_grid * np.sin(azimuth_grid),
        N=np.sqrt(1.0 - sine_grid**2),
        intensity=np.ones(sine_grid.size),
        wavelength=np.full(sine_grid.size, wavelength_nm * 1e-3),
    )
    last_surface = collection.objective_last_surface(state)
    for surface in optic.surfaces.surfaces[1 : last_surface + 1]:
        surface.trace(rays, record=False)
    going = (np.asarray(rays.i) > 0) & np.isfinite(np.asarray(rays.x))
    optical_path_waves = np.asarray(rays.opd)[going] / (wavelength_nm * 1e-6)
    return float(np.std(optical_path_waves))


def best_focus_wavefront(
    objective: Objective, state: OpticalState, numerical_aperture: float | None = None
) -> tuple[float, float]:
    """Source distance change in mm that minimises the on-axis RMS wavefront error, and the RMS.

    Returns
    -------
    tuple of float
        (shift of the source plane from the patent's working distance in mm, RMS in waves).
    """

    def rms_at(shift_mm: float) -> float:
        return on_axis_rms_wavefront_waves(
            objective,
            dataclasses.replace(state, source_z=state.source_z + shift_mm),
            numerical_aperture,
        )

    result = minimize_scalar(
        rms_at, bounds=(-0.03, 0.03), method="bounded", options={"xatol": 1e-6}
    )
    return float(result.x), float(result.fun)


def back_focal_point(objective: Objective) -> dict:
    """The paraxial back focal point: where a ray parallel to the axis in the water crosses the
    axis after the whole objective, from the rear vertex (negative: inside the objective) and as
    the patent surface it falls behind and the distance past it."""
    stated = patent.stated_design(objective)
    surfaces = patent.load_patent_table(objective)
    whole = patent.paraxial_system_matrix(surfaces, stated["immersion_n_d"])
    focal_point_from_rear_vertex = float(-whole[0, 0] / whole[1, 0])
    rear_vertex_z = sum(surface["spacing_mm"] or 0.0 for surface in surfaces[:-1])
    focal_point_z = rear_vertex_z + focal_point_from_rear_vertex
    surface_z = np.cumsum([0.0] + [surface["spacing_mm"] or 0.0 for surface in surfaces[:-1]])
    after_surface = int(np.searchsorted(surface_z, focal_point_z, side="right"))
    return {
        "back focal point, from the rear vertex (mm; negative = inside)": focal_point_from_rear_vertex,
        "back focal point, past patent surface": after_surface,
        "back focal point, mm after that surface": float(
            focal_point_z - surface_z[after_surface - 1]
        ),
    }


def pupils(objective: Objective) -> dict:
    """Paraxial pupils and focal point of the model, with the Gauss stop, distances in mm.

    The chief ray goes through the middle of the Gauss stop (``apertures.json``). Entrance pupil
    distances are from the first vertex (negative: in front of it, in the water); the exit pupil is
    from the rear vertex (negative: in front of it, inside the objective). The back focal point is
    where a ray parallel to the axis in the object space (in the water) crosses the axis.
    """
    stated = patent.stated_design(objective)
    stop = forward.load_aperture_settings(objective)["gauss_stop"]
    surfaces = patent.load_patent_table(objective)
    water = stated["immersion_n_d"]
    first_part = patent.paraxial_system_matrix(surfaces[: stop["after_surface"]], water)
    to_stop = np.array([[1.0, stop["distance_mm"]], [0.0, 1.0]]) @ first_part
    # A ray with unit n*u in the water that reaches the axis at the stop.
    height_at_first = -to_stop[0, 1] / to_stop[0, 0]
    stop_angle_index = to_stop[1, 0] * height_at_first + to_stop[1, 1]
    entrance_pupil_mm = water * to_stop[0, 1] / to_stop[0, 0]

    remaining_gap = surfaces[stop["after_surface"] - 1]["spacing_mm"] - stop["distance_mm"]
    rear_part = patent.paraxial_system_matrix(surfaces[stop["after_surface"] :], 1.0)
    height_at_next, angle_index = np.array([[1.0, remaining_gap], [0.0, 1.0]]) @ [
        0.0,
        stop_angle_index,
    ]
    height_out, angle_out = rear_part @ [height_at_next, angle_index]
    exit_pupil_mm = -height_out / angle_out
    # The chief ray from an object point at height y goes through the middle of the stop with
    # slope u in the water: T00 (y + WD u) + T01 n u = 0.
    working_distance = patent.effective_working_distance_mm(stated)
    chief_slope_per_mm = -to_stop[0, 0] / (to_stop[0, 0] * working_distance + to_stop[0, 1] * water)
    field_edge_mm = forward.load_aperture_settings(objective)["field_radius_mm"]
    return {
        "entrance pupil, from the first vertex (mm)": float(entrance_pupil_mm),
        "exit pupil, from the rear vertex (mm; negative = inside)": float(exit_pupil_mm),
        f"chief ray angle in {patent.front_medium_name(stated)} at the field edge (deg)": float(
            math.degrees(math.atan(chief_slope_per_mm * field_edge_mm))
        ),
        **back_focal_point(objective),
    }


def pupils_stop_at_rear_vertex(objective: Objective) -> dict:
    """Entrance pupil and chief ray angle of the default model, whose stop is the back aperture at
    the rear vertex (so the exit pupil is there). Same conventions as ``pupils``."""
    stated = patent.stated_design(objective)
    surfaces = patent.load_patent_table(objective)
    water = stated["immersion_n_d"]
    whole = patent.paraxial_system_matrix(surfaces, water)
    working_distance = patent.effective_working_distance_mm(stated)
    chief_slope_per_mm = -whole[0, 0] / (whole[0, 0] * working_distance + whole[0, 1] * water)
    field_edge_mm = forward.load_aperture_settings(objective)["field_radius_mm"]
    return {
        "entrance pupil, from the first vertex (mm)": float(water * whole[0, 1] / whole[0, 0]),
        f"chief ray angle in {patent.front_medium_name(stated)} at the field edge (deg)": float(
            math.degrees(math.atan(chief_slope_per_mm * field_edge_mm))
        ),
    }


def rear_beam(objective: Objective) -> dict:
    """Radius of the widest ray at the rear vertex plane, for emitters on axis and at the field edge.

    With a Gauss stop: the patent-NA cone through the stop only (no lens apertures). Without one:
    the patent-NA cone with no aperture at all. Either way it shows how the beam of one object
    point moves across the rear lens.
    """
    stated = patent.stated_design(objective)
    has_stop = "gauss_stop" in forward.load_aperture_settings(objective)
    optic = forward.build_forward_objective(objective, gauss_stop=has_stop)
    labels = forward.surface_labels(objective, None, has_stop)
    found = {}
    for field_radius in (0.0, forward.load_aperture_settings(objective)["field_radius_mm"]):
        rays = forward.object_cone(
            optic, field_radius, stated["numerical_aperture"], stated["immersion_n_d"]
        )
        radii = forward.ray_radii_at_surfaces(optic, rays)
        if has_stop:
            stop_only = {forward.STOP_LABEL: forward.stop_radius_mm(objective)}
            up_to_stop = labels.index(forward.STOP_LABEL) + 1
            through = forward.passing(radii[:up_to_stop], stop_only, labels[:up_to_stop])
        else:
            through = np.isfinite(radii).all(axis=0)
        found[field_radius] = float(radii[labels.index(forward.OBA_LABEL)][through].max())
    return found


def collection_variants(objective: Objective) -> dict[str, tuple[dict, bool]]:
    """The apertures compared in the collection table: label to (semi-diameters, has Gauss stop)."""
    settings = forward.load_aperture_settings(objective)
    variants = {}
    for name, chosen in settings["variants"].items():
        variants[chosen["label"]] = (
            forward.semi_diameters_for_variant(objective, name),
            chosen["gauss_stop"],
        )
    default = forward.semi_diameters_for_variant(objective)
    rule = f"{settings['min_edge_thickness_mm']:g} / {settings['min_edge_gap_mm']:g} mm edge rule"
    for label, lens_edges in (
        (
            "Default OBA, wanted radii with zero edge thickness (the geometric limit)",
            forward.edge_limited_semi_diameters(
                objective, min_edge_thickness_mm=0.0, min_edge_gap_mm=0.0
            ),
        ),
        (
            f"Default OBA, every lens as wide as the {rule} allows",
            forward.edge_limited_semi_diameters(objective, as_wide_as_allowed=True),
        ),
    ):
        variants[label] = ({**default, **lens_edges}, False)
    return variants


COLLECTION_FIELD_RADII_MM = (0.0, 0.1, 0.33, 0.66, 1.0, 1.5)  # the default
CONVERGENCE_RINGS = (50, 100, 200, 400)


def collection_field_radii_mm(objective: Objective) -> tuple[float, ...]:
    """Emitter distances from the axis of the collection table (``collection_radii_mm`` in
    ``apertures.json``; the default is ``COLLECTION_FIELD_RADII_MM``)."""
    settings = forward.load_aperture_settings(objective)
    return tuple(settings.get("collection_radii_mm", COLLECTION_FIELD_RADII_MM))


def run_checks(objective: Objective) -> dict:
    """Run every check and return the numbers (``report`` formats them)."""
    stated = patent.stated_design(objective)
    settings = forward.load_aperture_settings(objective)
    water_index = stated["immersion_n_d"]
    patent_na = stated["numerical_aperture"]
    has_stop = "gauss_stop" in settings
    results: dict = {}

    results["import_notes"] = {
        path.name: user_part.import_zmx(path).notes
        for path in (user_part.zmx_path(objective, role) for role in objective.spec["zmx"])
    }

    state_520 = design_with_part(objective, PAPER_WAVELENGTH_NM)
    state_d = design_with_part(objective, D_LINE_NM)
    model_glass_state = user_part.import_zmx(user_part.zmx_path(objective, "model_glass")).state
    model_glass_state.fields[0] = dataclasses.replace(
        model_glass_state.fields[0], wavelength_nm=D_LINE_NM
    )
    results["efl_mm"] = {
        "part, catalogue glass, 520 nm": effective_focal_length_mm(state_520),
        "part, catalogue glass, d line": effective_focal_length_mm(state_d),
        "model-glass .zmx, d line": effective_focal_length_mm(model_glass_state),
    }

    default_oba_mm = settings["variants"][settings["default_variant"]]["oba_diameter_mm"]
    shares = {f"default (OBA O{default_oba_mm:g} is the stop)": collected_share_of_all(state_520)}
    if has_stop:
        gauss_state = marked_import(objective, user_part.zmx_path(objective, "gauss_stop"))
        shares[f"Gauss-stop .zmx (patent NA {patent_na:g})"] = collected_share_of_all(gauss_state)
    results["numerical_aperture"] = {
        name: {
            "collected share of all light": share,
            "n sin(theta) from the share": numerical_aperture_from_share(share, water_index),
        }
        for name, share in shares.items()
    }
    results["numerical_aperture"][f"ideal NA {patent_na:g} cone"] = {
        "collected share of all light": (1 - math.sqrt(1 - (patent_na / water_index) ** 2)) / 2,
        "n sin(theta) from the share": patent_na,
    }

    results["wavefront_520nm"] = {}
    pupil_cases = [(f"NA {patent_na:g} (patent) pupil", patent_na)]
    if "accepted_numerical_aperture" in settings:
        accepted = settings["accepted_numerical_aperture"]
        pupil_cases.append((f"NA {accepted:g} (whole accepted pupil)", accepted))
    for label, na in pupil_cases:
        shift_mm, best_rms = best_focus_wavefront(objective, state_520, na)
        results["wavefront_520nm"][label] = {
            "rms at the patent's WD (waves)": on_axis_rms_wavefront_waves(objective, state_520, na),
            "best-focus shift of the object (µm)": shift_mm * 1000.0,
            "rms at best focus (waves)": best_rms,
        }
    if water_index != 1.0:  # RayCrafter's own Water instead of the patent's liquid
        water_state = design_with_part(objective, PAPER_WAVELENGTH_NM, raycrafter_water=True)
        shift_mm, best_rms = best_focus_wavefront(objective, water_state)
        results["raycrafter_water"] = {
            "collected share of all light": collected_share_of_all(water_state),
            "best-focus shift of the object (µm)": shift_mm * 1000.0,
            "rms at best focus (waves)": best_rms,
        }

    part = user_part.make_user_part(objective)
    results["back_aperture"] = {
        "elements in the part": len(part.elements),
        "part stores is_back_aperture": any(e.is_back_aperture for e in part.elements),
        "inserted part: objective element index": collection.objective_element_index(state_520),
        "inserted part: objective last surface": collection.objective_last_surface(state_520),
        "marked: elements in objective_only": len(collection.objective_only(state_520).elements),
        "elements on the bench": len(state_520.elements),
    }

    results["collected_share"] = {
        label: {
            str(radius): share
            for radius, share in forward.collected_share_by_field(
                objective,
                diameters,
                list(collection_field_radii_mm(objective)),
                gauss_stop=gauss_stop,
            ).items()
        }
        for label, (diameters, gauss_stop) in collection_variants(objective).items()
    }
    default_diameters = forward.semi_diameters_for_variant(objective)
    edge_radius_mm = settings["field_radius_mm"]
    results[f"convergence_default_at_{edge_radius_mm:g}_mm".replace(".", "_")] = {
        str(rings): forward.collected_share_by_field(
            objective, default_diameters, [edge_radius_mm], rings=rings
        )[edge_radius_mm]
        for rings in CONVERGENCE_RINGS
    }

    results["collection_vs_forward"] = {}
    for radius in settings.get("cross_check_radii_mm", (0.0, 0.33, 0.66)):
        state = design_with_part(objective, PAPER_WAVELENGTH_NM, radius)
        results["collection_vs_forward"][str(radius)] = {
            "RayCrafter compute_collection": collected_share_of_all(state),
            "forward trace, averaged over the field disc": forward.disc_averaged_share(
                objective, default_diameters, radius
            ),
        }

    results["edge_thickness"] = forward.layer_edge_thicknesses(
        objective, forward.load_derived_semi_diameters(objective)
    )
    if has_stop:
        results["pupils"] = pupils(objective)
    else:
        results["back_focal_point"] = back_focal_point(objective)
    results["pupils_default_stop_at_rear_vertex"] = pupils_stop_at_rear_vertex(objective)
    results["rear_beam_widest_ray_radius_mm"] = {
        str(radius): value for radius, value in rear_beam(objective).items()
    }
    return results


def collection_tables_markdown(results: dict) -> str:
    """The collection tables of the README, built from ``results["collected_share"]``.

    The first table is the share of all the light an isotropic emitter radiates that is collected,
    in per cent, by distance from the axis; the second is that share over the same row's on-axis
    share.
    """
    radii = list(next(iter(results["collected_share"].values())))
    header = (
        "| Emitter distance from the axis (mm) | "
        + " | ".join(f"{float(r):g}" for r in radii)
        + " |"
    )
    rule = "|---|" + "---|" * len(radii)
    absolute, relative = [header, rule], [header, rule]
    for label, by_radius in results["collected_share"].items():
        on_axis = by_radius[radii[0]]
        absolute.append(
            f"| {label} | " + " | ".join(f"{100 * by_radius[r]:.2f}" for r in radii) + " |"
        )
        relative.append(
            f"| {label} | " + " | ".join(f"{by_radius[r] / on_axis:.3f}" for r in radii) + " |"
        )
    return (
        "Collected share of all the light an isotropic emitter radiates (%):\n\n"
        + "\n".join(absolute)
        + "\n\nThe same over the row's own on-axis share:\n\n"
        + "\n".join(relative)
    )


def report(objective: Objective, results: dict) -> str:
    """The results as text."""
    stated = patent.stated_design(objective)
    paraxial_efl_mm = patent.paraxial_focal_length_mm(
        patent.load_patent_table(objective), stated["immersion_n_d"]
    )
    edge_radius_mm = forward.load_aperture_settings(objective)["field_radius_mm"]
    out = io.StringIO()
    with redirect_stdout(out):
        print(f"{objective.spec['report_title']}: RayCrafter checks")
        print("=" * 70)
        print("\nImport notes (RayCrafter load_zmx), by file")
        for name, notes in results["import_notes"].items():
            unknown = [n for n in notes if "not found" in n.lower() or "unknown" in n.lower()]
            print(f"  {name}: {len(notes)} notes, {len(unknown)} about unknown glass")

        print(
            f"\nEffective focal length in air (patent F {stated['focal_length_mm']:g} printed; "
            f"paraxial {paraxial_efl_mm:.4f} at d, model glass)"
        )
        for name, value in results["efl_mm"].items():
            print(f"  {name:34s} {value:.4f} mm")

        print(
            f"\nNA in {patent.front_medium_name(stated)} at the WD "
            "(on-axis emitter, share of all light collected)"
        )
        for name, values in results["numerical_aperture"].items():
            print(
                f"  {name:36s} share {values['collected share of all light']:.5f}"
                f"  n sin(theta) {values['n sin(theta) from the share']:.4f}"
            )

        print("\nOn-axis wavefront at 520 nm (catalogue glass; limit 1/14 = 0.0714 waves)")
        for label, values in results["wavefront_520nm"].items():
            print(f"  {label}")
            for name, value in values.items():
                print(f"    {name:38s} {value:.4f}")
        if "raycrafter_water" in results:
            print("  With RayCrafter's own WATER instead of the patent's liquid")
            for name, value in results["raycrafter_water"].items():
                print(f"    {name:38s} {value:.4f}")

        print("\nBack aperture helpers of collection.py")
        for name, value in results["back_aperture"].items():
            print(f"  {name:38s} {value}")

        print("\n" + collection_tables_markdown(results))
        print(
            f"\nConvergence of the default row at {edge_radius_mm:g} mm with the number of "
            "solid-angle rings"
        )
        convergence = results[f"convergence_default_at_{edge_radius_mm:g}_mm".replace(".", "_")]
        for rings, value in convergence.items():
            print(f"  {rings:>4s} rings: {100 * value:.3f} %")

        print(
            "\nCross-check: RayCrafter compute_collection against the forward trace (default apertures)"
        )
        for radius, values in results["collection_vs_forward"].items():
            line = "  ".join(f"{100 * value:.3f} %" for value in values.values())
            print(
                f"  emitters over a disc of radius {float(radius):4.2f} mm: RayCrafter, forward = {line}"
            )

        print("\nEdge thickness of each glass piece and air gap at its clear semi-diameter")
        print("  (surfaces, glass or air, centre mm, edge mm, measured at semi-diameter mm)")
        for layer in results["edge_thickness"]:
            kind = "glass" if layer["is_glass"] else "air  "
            print(
                f"  {layer['first']:>3s}-{layer['second']:<3s} {kind} {layer['centre_mm']:7.3f}"
                f" {layer['edge_mm']:7.3f} {layer['measured_at_mm']:7.3f}"
            )

        if "pupils" in results:
            print(
                "\nPupils (paraxial; the Gauss stop variant for the pupils, the whole objective "
                "for the focal point)"
            )
            for name, value in results["pupils"].items():
                print(f"  {name:62s} {value:9.3f}")
        else:
            print("\nBack focal point (paraxial, the whole objective)")
            for name, value in results["back_focal_point"].items():
                print(f"  {name:62s} {value:9.3f}")

        print(
            "\nPupils of the default model (stop = back aperture at the rear vertex; exit pupil there)"
        )
        for name, value in results["pupils_default_stop_at_rear_vertex"].items():
            print(f"  {name:62s} {value:9.3f}")

        print(
            "\nWidest ray at the rear vertex plane "
            + (
                "through the Gauss stop (no lens apertures)"
                if "pupils" in results
                else "(no apertures at all)"
            )
        )
        for radius, value in results["rear_beam_widest_ray_radius_mm"].items():
            print(f"  object height {float(radius):4.2f} mm: {value:.3f} mm")
    return out.getvalue()


if __name__ == "__main__":
    import sys

    target = patent.load_objective(sys.argv[1])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        checked = run_checks(target)
        text = report(target, checked)
    print(text)
    output_file(target).write_text(text, encoding="utf-8")
    results_file(target).write_text(json.dumps(checked, indent=1) + "\n", encoding="utf-8")
