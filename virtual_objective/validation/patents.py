"""The virtual objective against the four patent objectives (issue #7, checklist item 2).

For each objective a virtual objective is built from its stated focal length, NA, object index and
working distance, and the same rays (same object point, same directions) are traced through both.

* Pupil mapping on the axis: the height at which a ray leaves, against the sine condition
  ``n f sin(theta)``, and the back aperture the marginal ray needs.
* Pupil mapping and ray direction against field: where the rays cross the back focal plane F'
  (where the virtual objective's back aperture is) and the direction they leave in, against the
  virtual objective's.
* Wavefront against field: RMS OPD of the real objective and of the virtual one with each
  ``field_path``, from the same rays, piston and tilt removed (and defocus too: best focus).
* Acceptance against field: the objective's own forward check (``forward_checks_results.json``)
  against the virtual objective with no field limit, with the one a datasheet gives (a front
  aperture the size of the NA cone at the working distance), and with the calibrated
  ``FieldFalloff`` (calibrated, not independent: it is the real curve fed back).

Run: ``uv run python -m virtual_objective.validation.patents``.
"""

from __future__ import annotations

import numpy as np

from virtual_objective import FieldFalloff, FrontAperture, acceptance_share
from virtual_objective.validation import tolerances
from virtual_objective.validation.common import (
    WAVELENGTH_UM,
    directions_from_sines,
    plane_opd_mm,
    pupil_grid,
    rms_waves_after_fit,
    write_result,
)
from virtual_objective.validation.dll import two_sphere_pupil_positions
from virtual_objective.validation.real_objective import OBJECTIVES, RealObjective

FIELD_FRACTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)
AXIS_FAN_POINTS = 21  # rays along the meridian, for the on-axis pupil mapping
GRID_RINGS = 30


def on_axis_mapping(real: RealObjective) -> dict:
    """Pupil mapping of the on-axis point along a meridian: real against sine and tangent."""
    sine_max = real.numerical_aperture / real.object_index
    sines_along = np.linspace(0.0, sine_max, AXIS_FAN_POINTS)
    sines = np.column_stack([np.zeros_like(sines_along), sines_along])
    trace = real.trace(0.0, sines)
    height = real.at_back_focal_plane(trace)[:, 1]
    marginal = real.focal_length_mm * real.numerical_aperture  # f NA
    sine_height = real.object_index * real.focal_length_mm * sines_along
    tangent_height = (
        real.object_index * real.focal_length_mm * sines_along / np.sqrt(1.0 - sines_along**2)
    )
    accepted = trace.accepted
    residual = (height - sine_height)[accepted] / marginal
    return {
        "sine_theta": sines_along,
        "real_height_over_f_na": height / marginal,
        "sine_height_over_f_na": sine_height / marginal,
        "tangent_height_over_f_na": tangent_height / marginal,
        "accepted": accepted,
        "max_abs_residual_over_f_na": float(np.max(np.abs(residual))),
        "marginal_height_real_mm": float(height[-1]) if accepted[-1] else None,
        "marginal_height_sine_mm": float(marginal),
        "marginal_height_tangent_mm": float(tangent_height[-1]),
        "back_aperture_diameter_model_mm": real.back_aperture_diameter_mm,
        "back_aperture_diameter_sine_mm": 2.0 * marginal,
    }


def field_comparison(real: RealObjective, fraction: float) -> dict:
    """Rays, pupil mapping and wavefront of one object height."""
    height = fraction * real.field_radius_mm
    sine_max = real.numerical_aperture / real.object_index
    sines = pupil_grid(sine_max, GRID_RINGS)
    directions = directions_from_sines(sines)
    starts = np.column_stack(
        [np.zeros(len(sines)), np.full(len(sines), height), np.zeros(len(sines))]
    )
    trace = real.trace(height, sines)
    accepted = trace.accepted
    virtual = {
        "sphere": real.virtual(field_path="sphere"),
        "plane": real.virtual(field_path="plane"),
    }
    traced = {name: objective.trace(starts, directions) for name, objective in virtual.items()}
    reference = traced["sphere"]  # rays (not paths) are the same for both field paths

    # Pupil mapping: where the rays cross the plane of F', against the virtual back aperture.
    mapped = real.at_back_focal_plane(trace)
    shift = (mapped - reference.pupil_positions_mm)[accepted]
    # The same against the literal two-sphere rule (what the Zemax DLL does), for the choice of
    # mapping: which of the two is nearer a real objective.
    two_sphere = two_sphere_pupil_positions(
        real.focal_length_mm, real.object_index, starts, directions
    )
    two_sphere_error = np.hypot(*(mapped - two_sphere)[accepted].T)
    marginal = real.focal_length_mm * real.numerical_aperture
    # Direction: the real exit direction against the virtual one, as a fraction of tan(alpha).
    tilt_expected = height / real.focal_length_mm
    direction_difference = (trace.directions[:, :2] - reference.directions[:, :2])[accepted]
    mean_direction = trace.directions[accepted, :2].mean(axis=0)
    spread = trace.directions[accepted, :2] - mean_direction
    angular_spread_rad = float(np.sqrt(np.mean(np.sum(spread**2, axis=1))))
    # RMS wavefront and its difference from the virtual one, over the rays the real one passes.
    reference_index = int(
        np.argmin(np.where(accepted, np.hypot(*reference.pupil_positions_mm.T), np.inf))
    )
    real_opd = plane_opd_mm(trace.path_mm, trace.positions_mm, trace.directions, reference_index)[
        accepted
    ]
    exit_xy = trace.positions_mm[accepted, :2]
    result = {
        "height_mm": height,
        "accepted_fraction_of_grid": float(accepted.mean()),
        "pupil_mapping": {
            "mean_shift_mm": shift.mean(axis=0),
            "rms_error_mm": float(np.sqrt(np.mean(np.sum(shift**2, axis=1)))),
            "max_error_mm": float(np.max(np.hypot(*shift.T))),
            "max_error_over_f_na": float(np.max(np.hypot(*shift.T)) / marginal),
            "rms_error_over_f_na": float(np.sqrt(np.mean(np.sum(shift**2, axis=1))) / marginal),
            "two_sphere_rule_max_error_over_f_na": float(two_sphere_error.max() / marginal),
            "two_sphere_rule_rms_error_over_f_na": float(
                np.sqrt(np.mean(two_sphere_error**2)) / marginal
            ),
        },
        "direction": {
            "mean_difference_over_tan_alpha": (
                float(np.hypot(*direction_difference.mean(axis=0)) / tilt_expected)
                if tilt_expected > 0
                else None
            ),
            "mean_difference_mrad": float(1e3 * np.hypot(*direction_difference.mean(axis=0))),
            "angular_spread_rms_mrad": 1e3 * angular_spread_rad,
            "equivalent_spot_rms_um": 1e3 * real.focal_length_mm * angular_spread_rad,
        },
        "rms_wavefront_waves": {
            "real": rms_waves_after_fit(real_opd, exit_xy, WAVELENGTH_UM),
            "real_best_focus": rms_waves_after_fit(real_opd, exit_xy, WAVELENGTH_UM, True),
        },
        "rms_difference_from_real_waves": {},
        "rms_difference_from_real_best_focus_waves": {},
    }
    full_xy = reference.positions_mm[:, :2]
    for name, objective in virtual.items():
        full_opd = objective.opd_mm(traced[name], reference_index)
        opd = full_opd[accepted]
        # The virtual objective over its whole pupil, and over the rays the real one passes (the
        # real objective's apertures cut part of the pupil of an off-axis point; the cut half
        # has the larger field term, so the two figures differ).
        result["rms_wavefront_waves"][f"{name}_whole_pupil"] = rms_waves_after_fit(
            full_opd, full_xy, WAVELENGTH_UM
        )
        result["rms_wavefront_waves"][name] = rms_waves_after_fit(opd, exit_xy, WAVELENGTH_UM)
        result["rms_wavefront_waves"][f"{name}_best_focus"] = rms_waves_after_fit(
            opd, exit_xy, WAVELENGTH_UM, True
        )
        result["rms_difference_from_real_waves"][name] = rms_waves_after_fit(
            opd - real_opd, exit_xy, WAVELENGTH_UM
        )
        result["rms_difference_from_real_best_focus_waves"][name] = rms_waves_after_fit(
            opd - real_opd, exit_xy, WAVELENGTH_UM, True
        )
    return result


def acceptance(real: RealObjective) -> dict:
    """Accepted share of the NA cone against object height: real, and virtual three ways."""
    heights, real_share = real.collected_share_by_height()
    # The forward check lists a share that may rise a little with height (a dry objective's
    # sampling); a field limit may not, so the calibrated curve is the running minimum.
    calibrated_share = np.minimum.accumulate(np.minimum(real_share, 1.0))
    sine_max = real.numerical_aperture / real.object_index
    cone_radius_at_wd = real.working_distance_mm * sine_max / np.sqrt(1.0 - sine_max**2)
    no_limit = real.virtual()
    datasheet_front_aperture = real.virtual(
        field_limit=FrontAperture(
            diameter_mm=2.0 * cone_radius_at_wd, distance_mm=real.working_distance_mm
        )
    )
    # The calibrated list ends where the real one does: nothing is accepted beyond it.
    falloff = real.virtual(field_limit=FieldFalloff(tuple(heights), tuple(calibrated_share)))
    shares = {
        "real": real_share,
        "virtual_no_field_limit": acceptance_share(no_limit, heights),
        "virtual_datasheet_front_aperture": acceptance_share(datasheet_front_aperture, heights),
        "virtual_calibrated_falloff": acceptance_share(falloff, heights),
    }
    worst = {
        name: float(np.max(np.abs(values - real_share)))
        for name, values in shares.items()
        if name != "real"
    }
    within = np.asarray(heights) <= real.field_radius_mm + 1e-9
    worst_within_field = {
        name: float(np.max(np.abs(values - real_share)[within]))
        for name, values in shares.items()
        if name != "real"
    }
    return {
        "heights_mm": heights,
        "shares": shares,
        "worst_absolute_difference": worst,
        "worst_absolute_difference_within_field_radius": worst_within_field,
        "datasheet_front_aperture_diameter_mm": 2.0 * cone_radius_at_wd,
        "tolerance": tolerances.ACCEPTED_SHARE_ABSOLUTE,
    }


def compare_objective(folder: str) -> dict:
    """Every patent comparison for one objective."""
    real = RealObjective(folder, OBJECTIVES[folder]["variant"])
    axis = on_axis_mapping(real)
    fields = [field_comparison(real, fraction) for fraction in FIELD_FRACTIONS]
    return {
        "label": real.label,
        "variant": real.variant,
        "values": {
            "focal_length_mm": real.focal_length_mm,
            "numerical_aperture": real.numerical_aperture,
            "object_index": real.object_index,
            "working_distance_mm": real.working_distance_mm,
            "field_radius_mm": real.field_radius_mm,
            "back_focal_point_z_mm": real.back_focal_z_mm,
            "wavelength_um": WAVELENGTH_UM,
        },
        "on_axis": axis,
        "fields": fields,
        "acceptance": acceptance(real),
    }


def main() -> None:
    """Write ``results/patents.json``."""
    result = {
        "tolerances": {
            "pupil_mapping_relative": tolerances.PUPIL_MAPPING_RELATIVE,
            "direction_relative": tolerances.DIRECTION_RELATIVE,
            "marechal_rms_waves": tolerances.MARECHAL_RMS_WAVES,
            "accepted_share_absolute": tolerances.ACCEPTED_SHARE_ABSOLUTE,
        },
        "objectives": {folder: compare_objective(folder) for folder in OBJECTIVES},
    }
    print(write_result("patents", result))


if __name__ == "__main__":
    main()
