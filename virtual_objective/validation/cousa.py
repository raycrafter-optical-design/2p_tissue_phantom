"""A datasheet-only virtual objective against the Pacific Optica Cousa black box (#7, item 6).

The Cousa is a vendor's Zemax black box: no prescription, only what it does to rays. RayCrafter
traces it through a surrogate fitted to rays Zemax traced through the box
(``raycrafter.lenscatalog.whitebox``, from the evaluation repository's issues #26 to #34). The
virtual objective gets what the datasheet says and nothing else
(``objectives/pacific_optica_cousa/datasheet.json``): f = 20 mm, NA 0.5, air, working distance
20 mm.

The box is traced as Zemax is: a collimated beam of field angle alpha at the input plane (the
box's stop, 10 mm radius), through the box, 20.006 mm of air, the 0.17 mm coverslip (RayCrafter's
N-BK7) and water (RayCrafter's) to the file's image plane. The sampling is the virtual
objective's: a grid of object-space directions from the point ``Y = f tan(alpha)``, which the
virtual objective maps to a position in the plane of its back aperture; the box gets that beam,
and the rays that come out are compared with the object rays the virtual objective started from.
Planar interfaces keep ``n sin(theta)``, so the water-side rays are compared in air-equivalent
direction cosines.

* **Pupil mapping**: the box's ray direction against the virtual objective's, as a pupil-position
  error ``f |n sin(theta) - sine mapping|`` over ``f NA``.
* **Back aperture**: the sine mapping needs 2 f NA = 20 mm; the box has a 20 mm stop.
* **Spot and wavefront**: the box's RMS spot (geometric, about the chief ray) and RMS wavefront
  (the exit-pupil reference sphere of radius ``REFERENCE_SPHERE_MM`` about the chief ray's image
  point, piston and tilt removed), against the virtual objective's (spot 0; wavefront as the
  ``field_path`` gives). Zemax's own values for the box are listed beside them.
* **Acceptance**: reciprocity. The share of the NA cone's solid angle (each pupil ray weighted by
  ``1 / cos(theta)``) that the box passes at each field, against the virtual objective.

Run: ``uv run python -m virtual_objective.validation.cousa``.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from raycrafter.core.media import medium_index
from raycrafter.lenscatalog import whitebox

from virtual_objective import AplanaticObjective, FieldFalloff, FrontAperture, acceptance_share
from virtual_objective.validation import tolerances
from virtual_objective.validation.common import (
    directions_from_sines,
    pupil_grid,
    rms_waves_after_fit,
    write_result,
)

REPOSITORY = Path(__file__).resolve().parents[2]
COUSA_FOLDER = REPOSITORY / "objectives" / "pacific_optica_cousa"
PART_NUMBER = "Pacific Optica Cousa"
WAVELENGTH_UM = 0.92  # the file's primary wavelength (not the 0.52 of the other comparisons)
COVERSLIP_THICKNESS_MM = 0.17
WATER_THICKNESS_MM = 0.35  # the file's, behind the coverslip, to its image
# The file's own fields, and 5 degrees (the datasheet's usable scan angle); the surrogate's
# sampled domain ends at 7 degrees.
FIELD_ANGLES_DEG = (0.0, 1.0, 1.732050807569, 2.449489742783, 3.0, 4.0, 5.0)
# The reference sphere of the wavefront: about the chief ray's image point (mm, in water).
REFERENCE_SPHERE_MM = 100.0
GRID_RINGS = 30
ACCEPTANCE_FIELD_ANGLES_DEG = tuple(np.arange(0.0, 6.01, 1.0))
ACCEPTANCE_RINGS = 60


def datasheet() -> dict:
    """The Cousa's datasheet values (``datasheet.json``)."""
    return json.loads((COUSA_FOLDER / "datasheet.json").read_text())


def zemax_reference() -> dict:
    """Zemax's numbers for the box (``zemax_reference_values.json``, copied from the evaluation
    repository's reference output)."""
    return json.loads((COUSA_FOLDER / "zemax_reference_values.json").read_text())


class CousaBox:
    """The Cousa black box with its coverslip and water, traced forward (stop to image)."""

    def __init__(self) -> None:
        self.surrogate = whitebox.surrogate(PART_NUMBER)
        self.entry = self.surrogate.at(WAVELENGTH_UM)
        self.stop_radius_mm = float(self.surrogate.input_stop_radius_mm)
        self.output_plane_z_mm = self.surrogate.output_plane_z_mm
        self.coverslip_front_z_mm = self.surrogate.image_z_mm
        self.glass_index = medium_index("N-BK7", WAVELENGTH_UM * 1000.0)
        self.water_index = medium_index("WATER", WAVELENGTH_UM * 1000.0)
        paraxial = self.surrogate.paraxial(WAVELENGTH_UM)
        self.focal_length_mm = paraxial["effective_focal_length_mm"]
        # The focal point on the beam's side, where the virtual objective's back aperture is.
        self.front_focal_z_mm = paraxial["front_focal_point_z_mm"]

    def trace(self, x_mm: np.ndarray, y_mm: np.ndarray, tilt_sines: tuple[float, float]) -> dict:
        """Trace a beam: rays at the input plane at (x, y), all with direction cosines
        ``tilt_sines`` (l, m).

        Returns
        -------
        dict
            ``blocked`` (bool, N): outside the stop, outside the sampled domain, or blocked by the
            box; ``position`` (N, 2) at the image plane; ``direction`` (N, 2) direction cosines
            there, in water; ``path_mm`` (N,): optical path from the plane wave through the
            chief point (0, 0, 0) to the image plane.
        """
        count = len(x_mm)
        rays = np.column_stack(
            [x_mm, y_mm, np.full(count, tilt_sines[0]), np.full(count, tilt_sines[1])]
        )
        out, path = self.entry.transfer(rays)
        blocked = (
            self.entry.clipping.blocked(rays)
            | (np.hypot(x_mm, y_mm) > self.stop_radius_mm * (1.0 + 1e-9))
            | ~self.surrogate.domain.inside(rays)
            | ~np.isfinite(out).all(axis=1)
        )
        position, direction = out[:, :2], out[:, 2:4]
        total = path + (rays[:, 2] * x_mm + rays[:, 3] * y_mm)  # the way in from the plane wave
        for thickness_mm, index_before, index_after in (
            (self.coverslip_front_z_mm - self.output_plane_z_mm, 1.0, 1.0),
            (COVERSLIP_THICKNESS_MM, 1.0, self.glass_index),
            (WATER_THICKNESS_MM, self.glass_index, self.water_index),
        ):
            # Refract at the interface (direction cosines scale by the index ratio), then go on
            # a distance ``thickness_mm`` along z.
            direction = direction * (index_before / index_after)
            third = np.sqrt(np.maximum(1.0 - np.sum(direction**2, axis=1), 1e-12))
            position = position + direction / third[:, None] * thickness_mm
            total = total + index_after * thickness_mm / third
        return {"blocked": blocked, "position": position, "direction": direction, "path_mm": total}

    def reference_sphere_opd_mm(self, trace: dict, chief: dict) -> np.ndarray:
        """OPD (mm) of the rays at the image plane against the sphere of radius
        ``REFERENCE_SPHERE_MM`` about the chief ray's image point (in water): each ray is carried
        back along its line to that sphere and its path reduced by the way back; the chief ray's
        path to the sphere is subtracted."""
        centre = chief["position"][0]
        offset = trace["position"] - centre
        along = np.sum(offset * trace["direction"], axis=1)  # the z offset is 0: one plane
        back = along + np.sqrt(along**2 + REFERENCE_SPHERE_MM**2 - np.sum(offset**2, axis=1))
        reference = chief["path_mm"][0] - self.water_index * REFERENCE_SPHERE_MM
        return trace["path_mm"] - self.water_index * back - reference


def compare_field(box: CousaBox, sheet: dict, angle_deg: float) -> dict:
    """One field angle: ray mapping, spot and wavefront of the box against the virtual objective."""
    f = sheet["effective_focal_length_mm"]
    na = sheet["numerical_aperture"]
    n = sheet["object_index_for_virtual_objective"]
    height = f * np.tan(np.radians(angle_deg))
    sine_max = na / n
    sines = pupil_grid(sine_max, GRID_RINGS)
    directions = directions_from_sines(sines)
    starts = np.column_stack(
        [np.zeros(len(sines)), np.full(len(sines), height), np.zeros(len(sines))]
    )
    objectives = {
        path: AplanaticObjective(f, na, n, field_path=path) for path in ("sphere", "plane")
    }
    traced = {path: objective.trace(starts, directions) for path, objective in objectives.items()}
    pupil_xy = traced["plane"].pupil_positions_mm  # in the plane of F, where the virtual stop is
    tilt = (0.0, np.sin(np.radians(angle_deg)))
    cosine = np.cos(np.radians(angle_deg))
    # Back to the box's input plane (the stop), 1.5 mm behind F, along the beam.
    behind = -box.front_focal_z_mm
    input_x = pupil_xy[:, 0] + tilt[0] / cosine * behind
    input_y = pupil_xy[:, 1] + tilt[1] / cosine * behind
    trace = box.trace(input_x, input_y, tilt)
    chief = box.trace(np.zeros(1), np.zeros(1), tilt)
    accepted = ~trace["blocked"]
    # Mapping: the box's ray at the focus, in air-equivalent direction cosines, against the
    # virtual objective's object ray (reversed: the box's ray goes towards the focus).
    air_equivalent = box.water_index * trace["direction"]
    mapping_error = air_equivalent + sines  # zero when the box obeys the virtual mapping
    marginal = f * na
    error_mm = f * np.hypot(*mapping_error[accepted].T)
    centroid = trace["position"][accepted].mean(axis=0)
    spot = np.hypot(*(trace["position"][accepted] - centroid).T)
    opd = box.reference_sphere_opd_mm(trace, chief)
    wavelength = WAVELENGTH_UM
    coordinates = pupil_xy[accepted]
    entry = {
        "field_deg": angle_deg,
        "height_mm": float(height),
        "accepted_fraction_of_grid": float(accepted.mean()),
        "pupil_mapping": {
            "max_error_over_f_na": float(error_mm.max() / marginal),
            "rms_error_over_f_na": float(np.sqrt(np.mean(error_mm**2)) / marginal),
            "mean_shift_mm": f * mapping_error[accepted].mean(axis=0),
        },
        "chief_ray_direction_in_air_equivalent": float(box.water_index * chief["direction"][0, 1]),
        "rms_spot_um": {
            "box_about_centroid": 1e3 * float(np.sqrt(np.mean(spot**2))),
            "virtual": 0.0,
        },
        "rms_wavefront_waves": {
            "box": rms_waves_after_fit(opd[accepted], coordinates, wavelength),
            "box_best_focus": rms_waves_after_fit(opd[accepted], coordinates, wavelength, True),
        },
        "rms_difference_from_box_waves": {},
        "largest_sine_at_focus": float(np.max(np.hypot(*air_equivalent[accepted].T))),
    }
    for path, objective in objectives.items():
        virtual_opd = objective.opd_mm(traced[path])
        entry["rms_wavefront_waves"][path] = rms_waves_after_fit(
            virtual_opd[accepted], coordinates, wavelength
        )
        entry["rms_difference_from_box_waves"][path] = rms_waves_after_fit(
            (virtual_opd - opd)[accepted], coordinates, wavelength
        )
    return entry


def on_axis_fan(box: CousaBox, sheet: dict) -> dict:
    """The on-axis pupil mapping along a meridian: the box's ray direction at the focus against
    the sine mapping ``p / f`` and the tangent mapping, for pupil heights 0 to the stop radius."""
    f, na = sheet["effective_focal_length_mm"], sheet["numerical_aperture"]
    heights = np.linspace(0.0, box.stop_radius_mm, 21)
    trace = box.trace(np.zeros_like(heights), heights, (0.0, 0.0))
    accepted = ~trace["blocked"]
    sine_at_focus = -box.water_index * trace["direction"][:, 1]  # towards the axis: negative m
    # The beam's position at F (1.5 mm in front of the stop plane, parallel beam: the same height).
    marginal = f * na
    return {
        "pupil_height_over_f_na": heights / marginal,
        "box_sine_over_na": sine_at_focus / na,
        "sine_mapping_over_na": heights / f / na,
        "tangent_mapping_over_na": np.sin(np.arctan(heights / f)) / na,
        "accepted": accepted,
        "max_abs_residual_over_f_na": float(
            np.max(np.abs(sine_at_focus - heights / f)[accepted]) / na
        ),
        "largest_sine_at_stop_edge": float(sine_at_focus[accepted][-1]),
        "stop_diameter_mm": 2.0 * box.stop_radius_mm,
        "sine_mapping_diameter_mm": 2.0 * marginal,
    }


def acceptance(box: CousaBox, sheet: dict) -> dict:
    """Accepted share of the NA cone against object height: the box (by reciprocity) and the
    virtual objective three ways. The pupil rays are even in area across the stop; each is weighted
    by 1 / cos(theta) at the focus (``dOmega / dA`` of the sine mapping)."""
    f, na = sheet["effective_focal_length_mm"], sheet["numerical_aperture"]
    n = sheet["object_index_for_virtual_objective"]
    sines = pupil_grid(box.stop_radius_mm, ACCEPTANCE_RINGS)  # positions in mm at the stop
    weights_reference = None
    heights, shares = [], []
    for angle in ACCEPTANCE_FIELD_ANGLES_DEG:
        tilt = (0.0, float(np.sin(np.radians(angle))))
        trace = box.trace(sines[:, 0], sines[:, 1], tilt)
        sine_at_focus = np.hypot(*(box.water_index * trace["direction"]).T)
        weight = 1.0 / np.sqrt(np.maximum(1.0 - sine_at_focus**2, 1e-9))
        if weights_reference is None:
            weights_reference = weight.sum()  # the whole on-axis disc
        shares.append(float(weight[~trace["blocked"]].sum() / weights_reference))
        heights.append(float(f * np.tan(np.radians(angle))))
    heights, shares = np.array(heights), np.array(shares)
    shares = shares / shares[0]
    calibrated = FieldFalloff(tuple(heights), tuple(np.minimum.accumulate(np.minimum(shares, 1.0))))
    sine_max = na / n
    # The datasheet's working distance (20 mm) is beyond the virtual objective's principal-sphere
    # rim (n f cos(theta_max) = 17.3 mm): the model refuses it (a finding, written to the result).
    # The front aperture is therefore put at the rim, at the size of the NA cone there.
    rim_mm = n * f * np.sqrt(1 - sine_max**2)
    front_distance = 0.999 * rim_mm
    cone_radius = front_distance * sine_max / np.sqrt(1 - sine_max**2)
    try:
        AplanaticObjective(f, na, n, working_distance_mm=sheet["working_distance_in_air_mm"])
        working_distance_accepted = True
    except ValueError:
        working_distance_accepted = False
    objectives = {
        "virtual_no_field_limit": AplanaticObjective(f, na, n),
        "virtual_datasheet_front_aperture": AplanaticObjective(
            f,
            na,
            n,
            field_limit=FrontAperture(2.0 * cone_radius, front_distance),
        ),
        "virtual_calibrated_falloff": AplanaticObjective(f, na, n, field_limit=calibrated),
    }
    virtual = {name: acceptance_share(obj, heights) for name, obj in objectives.items()}
    worst = {name: float(np.max(np.abs(values - shares))) for name, values in virtual.items()}
    return {
        "field_deg": ACCEPTANCE_FIELD_ANGLES_DEG,
        "heights_mm": heights,
        "shares": {"box": shares, **virtual},
        "worst_absolute_difference": worst,
        "datasheet_front_aperture_diameter_mm": 2.0 * cone_radius,
        "datasheet_front_aperture_distance_mm": front_distance,
        "virtual_accepts_datasheet_working_distance": working_distance_accepted,
        "principal_sphere_rim_distance_mm": float(rim_mm),
        "tolerance": tolerances.ACCEPTED_SHARE_ABSOLUTE,
    }


def main() -> None:
    """Write ``results/cousa.json``."""
    sheet = datasheet()
    box = CousaBox()
    reference = zemax_reference()
    result = {
        "datasheet": {
            key: sheet[key]
            for key in (
                "effective_focal_length_mm",
                "numerical_aperture",
                "working_distance_in_air_mm",
                "entrance_pupil_diameter_mm",
                "immersion",
            )
        },
        "box": {
            "name": PART_NUMBER,
            "surrogate_focal_length_mm": box.focal_length_mm,
            "stop_radius_mm": box.stop_radius_mm,
            "front_focal_point_z_mm": box.front_focal_z_mm,
            "coverslip_thickness_mm": COVERSLIP_THICKNESS_MM,
            "water_thickness_mm": WATER_THICKNESS_MM,
            "glass_index": box.glass_index,
            "water_index": box.water_index,
            "wavelength_um": WAVELENGTH_UM,
        },
        "zemax_reference": reference,
        "tolerances": {
            "pupil_mapping_relative": tolerances.PUPIL_MAPPING_RELATIVE,
            "marechal_rms_waves": tolerances.MARECHAL_RMS_WAVES,
            "accepted_share_absolute": tolerances.ACCEPTED_SHARE_ABSOLUTE,
        },
        "on_axis": on_axis_fan(box, sheet),
        "fields": [compare_field(box, sheet, angle) for angle in FIELD_ANGLES_DEG],
        "acceptance": acceptance(box, sheet),
    }
    print(write_result("cousa", result))


if __name__ == "__main__":
    main()
