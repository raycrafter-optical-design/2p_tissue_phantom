"""Checks of RayCrafter's aplanatic objective against what its derivation says (section 4 of the page).

These test the implementation (``raycrafter.core.objective``), not the model's fit to any real
objective (that is ``patents.py``, ``cousa.py``, ``dll.py``):

* **The sine mapping** is exact: a ray from the on-axis focus at angle theta crosses the back
  aperture at ``n f sin(theta)``, for the datasheet values of every reference objective and for
  air, water and oil. The tangent mapping of an ideal lens is shown beside it.
* **The back aperture** is 2 f NA whatever the immersion (the index sits inside the NA).
* **OPD on axis** is zero: a stigmatic focus at any NA, not only paraxially.
* **Off axis** the plane path gives a plane wavefront (piston and tilt only). The prototype's
  other path, two reference spheres, is computed here too (the path to the object sphere, with no
  Debye correction), to show why it was rejected: it leaves ``(Y.u)^2 / (2 f)``.
* **No linear coma**, with the ideal lens (Optiland's own path) as the control that shows the test
  can see coma.
* **The prototype** (``prototype_reference.json``: rays frozen from 2p_tissue_phantom's
  ``virtual_objective`` before it was deleted) is reproduced.
* **The field limit** calibration is reproduced: ``FieldFalloff`` fed the Olympus 20x's table
  returns the table; a front aperture cannot follow it.
* **The Optiland surface** (what a bench traces) gives the same rays and path as the function.

Run: ``uv run python -m objective_validation.model_checks``.
"""

from __future__ import annotations

import dataclasses
import json
import math
import warnings
from pathlib import Path

import numpy as np
from optiland.rays import RealRays
from raycrafter import Bench
from raycrafter.core.media import medium_index
from raycrafter.core.objective import AplanaticObjective, acceptance_share
from raycrafter.core.objective_field_limit import FieldFalloff, calibrate_front_aperture
from raycrafter.core.optic_builder import build_optic

from objective_validation import tolerances
from objective_validation.common import (
    WAVELENGTH_UM,
    directions_from_sines,
    pupil_grid,
    rms_waves_after_fit,
    write_result,
)
from objective_validation.ideal_lens import coma_comparison, ideal_lens_rays
from objective_validation.real_objective import OBJECTIVES, RealObjective

PROTOTYPE_FILE = Path(__file__).with_name("prototype_reference.json")
COUSA_DATASHEET = (
    Path(__file__).resolve().parents[1] / "objectives/pacific_optica_cousa/datasheet.json"
)
# Datasheet values that the checks run on besides the four patent objectives: an oil objective
# (n = 1.515) and a dry high-NA one.
EXTRA_CASES = {
    "oil_1.4": {"label": "Oil 60x-like, f 3 mm, NA 1.4", "f": 3.0, "na": 1.4, "n": 1.515},
    "dry_0.95": {"label": "Dry 40x-like, f 4.5 mm, NA 0.95", "f": 4.5, "na": 0.95, "n": 1.0},
}
ANGLE_POINTS = 41
OPD_FIELDS_MM = (0.1, 0.33, 0.66, 1.0)
OPD_RINGS = 30


def reference_cases() -> dict[str, dict]:
    """f, NA and n of every case the model is checked on."""
    cases = {}
    for folder, setting in OBJECTIVES.items():
        real = RealObjective(folder, setting["variant"])
        cases[folder] = {
            "label": real.label,
            "f": real.focal_length_mm,
            "na": real.numerical_aperture,
            "n": real.object_index,
        }
    cousa = json.loads((COUSA_DATASHEET).read_text())
    cases["cousa"] = {
        "label": "Pacific Optica Cousa (datasheet only)",
        "f": cousa["effective_focal_length_mm"],
        "na": cousa["numerical_aperture"],
        "n": cousa["object_index_for_virtual_objective"],
    }
    cases.update(EXTRA_CASES)
    return cases


def sine_mapping(case: dict) -> dict:
    """On-axis pupil mapping of one case: the objective's height at the back aperture against
    ``n f sin(theta)`` and against the tangent mapping ``n f tan(theta)``."""
    f, na, n = case["f"], case["na"], case["n"]
    objective = AplanaticObjective(f, na, n)
    sine_max = na / n
    sines_along = np.linspace(0.0, sine_max, ANGLE_POINTS)
    directions = directions_from_sines(np.column_stack([sines_along, np.zeros(ANGLE_POINTS)]))
    traced = objective.trace(np.zeros((ANGLE_POINTS, 3)), directions)
    height = traced.pupil_positions_mm[:, 0]
    sine_height = n * f * sines_along
    tangent_height = n * f * sines_along / np.sqrt(1.0 - sines_along**2)
    marginal = f * na
    return {
        "all_accepted": bool(traced.accepted.all()),
        "max_abs_residual_mm": float(np.max(np.abs(height - sine_height))),
        "max_abs_residual_over_f_na": float(np.max(np.abs(height - sine_height)) / marginal),
        "marginal_height_mm": float(height[-1]),
        "marginal_height_f_na_mm": float(marginal),
        "tangent_marginal_height_mm": float(tangent_height[-1]),
        "tangent_over_sine_at_marginal": float(tangent_height[-1] / height[-1]),
    }


def back_aperture(case: dict) -> dict:
    """The default back aperture against 2 f NA and against the marginal ray's height."""
    objective = AplanaticObjective(case["f"], case["na"], case["n"])
    sine_max = case["na"] / case["n"]
    direction = directions_from_sines(np.array([[sine_max * (1 - 1e-12), 0.0]]))
    height = float(objective.trace(np.zeros((1, 3)), direction).pupil_positions_mm[0, 0])
    return {
        "diameter_mm": objective.back_aperture_diameter_mm,
        "two_f_na_mm": 2.0 * case["f"] * case["na"],
        "marginal_ray_diameter_mm": 2.0 * height,
        "marginal_ray_accepted": bool(objective.trace(np.zeros((1, 3)), direction).accepted[0]),
    }


def on_axis_opd(case: dict) -> dict:
    """OPD of an on-axis fan (waves at 520 nm): zero for a stigmatic focus."""
    f, na, n = case["f"], case["na"], case["n"]
    objective = AplanaticObjective(f, na, n)
    sines = pupil_grid(na / n, OPD_RINGS)
    directions = directions_from_sines(sines)
    traced = objective.trace(np.zeros((len(sines), 3)), directions)
    opd = objective.opd_mm(traced)
    return {
        "max_abs_opd_waves": float(np.nanmax(np.abs(opd)) / (WAVELENGTH_UM * 1e-3)),
        "rays": int(len(sines)),
    }


def field_wavefront(case: dict, field_mm: float) -> dict:
    """RMS wavefront (waves, piston and tilt removed) of an off-axis point: the plane path
    (RayCrafter's) and the two-reference-sphere path (the prototype's rejected one, and the DLL's
    rule), which is the path to the object sphere alone."""
    f, na, n = case["f"], case["na"], case["n"]
    objective = AplanaticObjective(f, na, n)
    sines = pupil_grid(na / n, OPD_RINGS)
    directions = directions_from_sines(sines)
    starts = np.column_stack(
        [np.zeros(len(sines)), np.full(len(sines), field_mm), np.zeros(len(sines))]
    )
    traced = objective.trace(starts, directions)
    # The path to the object sphere only: what the plane path starts from. A ray from the point
    # (0, Y, 0) travels n t to the sphere of radius n f, t = -Y.u + sqrt((Y.u)^2 + f^2 - Y^2).
    along = np.sum(starts * directions, axis=1)
    distance = -along + np.sqrt(along**2 - (np.sum(starts**2, axis=1) - (n * f) ** 2))
    sphere_traced = dataclasses.replace(traced, optical_path_mm=n * distance)
    exit_xy = traced.positions_mm[:, :2]
    wavelength_mm = WAVELENGTH_UM * 1e-3
    result = {"field_mm": field_mm}
    for name, rays in (("plane", traced), ("two_sphere", sphere_traced)):
        opd = objective.opd_mm(rays, reference_index=0)
        result[f"rms_waves_{name}"] = rms_waves_after_fit(opd, exit_xy, WAVELENGTH_UM)
        # Peak to valley after piston and tilt are fitted out.
        design = np.column_stack([np.ones(len(opd)), exit_xy])
        coefficients, *_ = np.linalg.lstsq(design, opd, rcond=None)
        residual = opd - design @ coefficients
        result[f"peak_to_valley_waves_{name}"] = float(np.ptp(residual) / wavelength_mm)
    # The predicted size of the second-order field term, (Y.u)^2 / (2 f), peak to valley.
    predicted = (starts[:, 1] * directions[:, 1]) ** 2 / (2.0 * f)
    result["predicted_second_order_peak_to_valley_waves"] = float(np.ptp(predicted) / wavelength_mm)
    return result


def prototype_agreement() -> dict:
    """The frozen prototype rays against RayCrafter's: the largest differences."""
    reference = json.loads(PROTOTYPE_FILE.read_text())
    cases = []
    for case in reference["cases"]:
        objective = AplanaticObjective(
            case["focal_length_mm"], case["numerical_aperture"], case["object_index"]
        )
        starts, directions = np.array(case["starts_mm"]), np.array(case["directions"])
        traced = objective.trace(starts, directions)
        cases.append(
            {
                "name": case["name"],
                "rays": int(len(starts)),
                "all_accepted": bool(traced.accepted.all()),
                "max_position_difference_mm": float(
                    np.max(np.abs(traced.positions_mm - np.array(case["exit_positions_mm"])))
                ),
                "max_direction_difference": float(
                    np.max(np.abs(traced.directions - np.array(case["exit_directions"])))
                ),
                "max_path_difference_mm": float(
                    np.max(np.abs(traced.optical_path_mm - np.array(case["optical_path_mm"])))
                ),
                "max_pupil_position_difference_mm": float(
                    np.max(np.abs(traced.pupil_positions_mm - np.array(case["pupil_positions_mm"])))
                ),
            }
        )
    return {"source": reference["source"], "cases": cases}


def field_limit_calibration() -> dict:
    """``FieldFalloff`` fed the Olympus 20x's acceptance table returns it; a front aperture
    cannot follow it (calibrated, not independent)."""
    reference = json.loads(PROTOTYPE_FILE.read_text())["falloff"]
    heights = np.array(reference["heights_mm"])
    table = np.array(reference["table_shares"])
    objective = AplanaticObjective(
        9.005, 0.94, 1.333, field_limit=FieldFalloff(tuple(heights), tuple(table))
    )
    measured = acceptance_share(objective, heights)
    fine = np.linspace(0.0, 1.5, 31)
    # A front aperture at the working distance, and the best one anywhere (Olympus: 2.05 mm).
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        at_working_distance, residual_at_working_distance = calibrate_front_aperture(
            heights, table, numerical_aperture=0.94, object_index=1.333, distance_mm=2.05
        )
        best, residual_best = calibrate_front_aperture(
            heights,
            table,
            numerical_aperture=0.94,
            object_index=1.333,
            distance_range_mm=(0.3, 2.5),
        )
    return {
        "heights_mm": heights,
        "table_shares": table,
        "measured_shares": measured,
        "max_abs_difference_from_table": float(np.max(np.abs(measured - table))),
        "prototype_measured_shares": reference["prototype_measured_shares"],
        "max_abs_difference_from_prototype": float(
            np.max(np.abs(measured - np.array(reference["prototype_measured_shares"])))
        ),
        "front_aperture_at_working_distance": {
            "diameter_mm": at_working_distance.diameter_mm,
            "distance_mm": at_working_distance.distance_mm,
            "rms_share_error": residual_at_working_distance,
            "shares": acceptance_share(
                AplanaticObjective(9.005, 0.94, 1.333, field_limit=at_working_distance), fine
            ),
        },
        "front_aperture_best": {
            "diameter_mm": best.diameter_mm,
            "distance_mm": best.distance_mm,
            "rms_share_error": residual_best,
            "shares": acceptance_share(
                AplanaticObjective(9.005, 0.94, 1.333, field_limit=best), fine
            ),
        },
        "fine_heights_mm": fine,
        "falloff_shares_on_fine_heights": acceptance_share(
            AplanaticObjective(
                9.005, 0.94, 1.333, field_limit=FieldFalloff(tuple(heights), tuple(table))
            ),
            fine,
        ),
        "table_source": reference["table_key"],
    }


def optiland_surface() -> dict:
    """The Optiland surface of a bench's objective against ``AplanaticObjective.trace``: the
    rays a bench traces are the function's, with the path included."""
    water_index = float(medium_index("WATER", 550.0))
    bench = Bench(empty=True)
    element = bench.add_objective(
        9.005, 0.94, water_index, working_distance_mm=2.0, field_limit={"type": "none"}
    )
    bench.set_finite_object(True)
    bench.set_source_z(10.0)
    bench.set_source_medium("WATER")
    objective = AplanaticObjective.from_dict(element.objective)
    optic = build_optic(bench.state())
    rng = np.random.default_rng(1)
    count = 2000
    radius = 0.9 * (0.94 / water_index) * np.sqrt(rng.random(count))
    azimuth = 2 * np.pi * rng.random(count)
    sines = np.column_stack([radius * np.cos(azimuth), radius * np.sin(azimuth)])
    directions = directions_from_sines(sines)
    field = rng.uniform(-0.3, 0.3, (count, 2))
    sphere = objective.object_sphere_radius_mm
    rays = RealRays(
        field[:, 0],
        field[:, 1],
        np.full(count, -sphere),
        directions[:, 0],
        directions[:, 1],
        directions[:, 2],
        np.ones(count),
        np.full(count, 0.55),
    )
    optic.surfaces.trace(rays)
    surface = optic.surfaces.surfaces[1]
    traced = objective.trace(np.column_stack([field, np.zeros(count)]), directions)
    keep = traced.accepted

    def column(names: str, source):
        return np.column_stack([np.asarray(getattr(source, name)) for name in names])

    return {
        "rays": int(keep.sum()),
        "max_position_difference_mm": float(
            np.max(np.abs(column("xy", surface)[keep] - traced.positions_mm[keep, :2]))
        ),
        "max_direction_difference": float(
            np.max(np.abs(column("LMN", surface)[keep] - traced.directions[keep]))
        ),
        "max_path_difference_mm": float(
            np.max(np.abs(np.asarray(surface.opd)[keep] - traced.optical_path_mm[keep]))
        ),
    }


def diagram() -> dict:
    """Rays of the Olympus 20x from its focus to the back aperture, for the first figure: where
    each is refracted and the height it reaches in the sine mapping (RayCrafter's objective) and
    in the tangent mapping (the ideal lens)."""
    f, na, n = 9.005, 0.94, 1.333
    objective = AplanaticObjective(f, na, n)
    sphere = objective.object_sphere_radius_mm
    sine_max = na / n
    angles = np.radians([10.0, 20.0, 30.0, 40.0])
    sines = np.append(np.sin(angles), sine_max * (1.0 - 1e-12))
    directions = directions_from_sines(np.column_stack([np.zeros(len(sines)), sines]))
    traced = objective.trace(np.zeros((len(sines), 3)), directions)
    ideal = ideal_lens_rays(f, n, 0.0, np.column_stack([np.zeros(len(sines)), sines]))
    theta = np.linspace(0.0, math.radians(75.0), 151)
    return {
        "focal_length_mm": f,
        "numerical_aperture": na,
        "object_index": n,
        "sphere_radius_mm": sphere,
        "angles_deg": np.degrees(np.arcsin(sines)),
        "sphere_hit_yz_mm": np.column_stack([directions[:, 1], directions[:, 2]]) * sphere,
        "aplanatic_height_mm": traced.pupil_positions_mm[:, 1],
        "ideal_height_mm": ideal["positions"][:, 1],
        "curve_angle_deg": np.degrees(theta),
        "curve_sine": np.sin(theta),
        "curve_tangent": np.tan(theta),
        "marginal_angle_deg": math.degrees(math.asin(sine_max)),
    }


def main() -> None:
    """Write ``results/model_checks.json``."""
    cases = reference_cases()
    twenty_x = cases["olympus_xlumplfln20xw"]
    result = {
        "wavelength_um": WAVELENGTH_UM,
        "tolerances": {
            "exact_mm": tolerances.EXACT_MM,
            "exact_waves": tolerances.EXACT_WAVES,
            "prototype_agreement_mm": tolerances.PROTOTYPE_AGREEMENT_MM,
            "coma_waves_per_mm": tolerances.COMA_WAVES_PER_MM,
            "field_limit_table_share": tolerances.FIELD_LIMIT_TABLE_SHARE,
        },
        "cases": {
            key: {
                **case,
                "sine_mapping": sine_mapping(case),
                "back_aperture": back_aperture(case),
                "on_axis_opd": on_axis_opd(case),
                "coma": coma_comparison(case["f"], case["na"], case["n"]),
            }
            for key, case in cases.items()
        },
        "field_wavefront_olympus_20x": [
            field_wavefront(twenty_x, field) for field in OPD_FIELDS_MM
        ],
        "prototype": prototype_agreement(),
        "field_limit_calibration": field_limit_calibration(),
        "optiland_surface": optiland_surface(),
        "diagram": diagram(),
    }
    print(write_result("model_checks", result))


if __name__ == "__main__":
    main()
