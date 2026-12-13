"""The Herschel caveat: the virtual objective against the patent objective through focus (#7, item 4).

An aplanat (the sine condition) cannot also satisfy the Herschel condition, which governs points
slightly off the focal plane, so the virtual objective is only paraxially right for a source off
the focal plane (the Herschel condition, see the page). For a two-photon collection path this matters
for scattered light: a photon that last scattered above or below the focal plane reaches the
objective as a ray from a source at some axial offset from it. Here the source of Zinter &
Levene's 20x/0.95W (US 6,501,603 Embodiment 4, the Gauss-stop variant with the stated NA 0.94) is
displaced along the axis, from 500 µm below the focal plane to 1000 µm above it (towards the
objective; an emitter 0 to 1000 µm deep, refocused as in the reproduction, has its scattered light
come from this range), at three heights from the axis, and the same rays are traced through the
real and the virtual objective.

Per source: the share of all emitted light each accepts (equal solid-angle launch cone), and, over
the rays both accept, the error of the virtual objective's pupil position (at F', as in
``patents.py``) and exit direction against the real objective's.

Run: ``uv run python -m objective_validation.through_focus``.
"""

from __future__ import annotations

import math

import numpy as np
from raycrafter.core.objective_field_limit import FieldFalloff

from objective_validation import tolerances
from objective_validation.common import directions_from_sines, write_result
from objective_validation.real_objective import RealObjective

OBJECTIVE = "olympus_xlumplfln20xw"
VARIANT = "gauss_stop_na_094"
AXIAL_OFFSETS_MM = (-0.5, -0.3, -0.1, 0.0, 0.1, 0.3, 0.5, 1.0)  # towards the objective: positive
HEIGHT_FRACTIONS = (0.0, 0.5, 1.0)  # of the field radius
CONE_RINGS = 100
CONE_AZIMUTHS = 72
LAUNCH_NUMERICAL_APERTURE = 1.1  # wide enough for any ray the real objective passes


def solid_angle_cone(sine_max: float) -> np.ndarray:
    """Direction components (N, 2) of rays even in solid angle inside the cone of ``sine_max``
    (each at the middle of its ring and azimuth cell)."""
    cosine_limit = math.sqrt(1.0 - sine_max**2)
    cosine = 1.0 - (1.0 - cosine_limit) * (np.arange(CONE_RINGS) + 0.5) / CONE_RINGS
    azimuth = (np.arange(CONE_AZIMUTHS) + 0.5) * 2.0 * np.pi / CONE_AZIMUTHS
    cosine_grid, azimuth_grid = (each.ravel() for each in np.meshgrid(cosine, azimuth))
    sine = np.sqrt(1.0 - cosine_grid**2)
    return np.column_stack([sine * np.cos(azimuth_grid), sine * np.sin(azimuth_grid)])


def compare_source(real: RealObjective, objectives: dict, height: float, offset: float) -> dict:
    """One source position: accepted shares and the virtual objective's ray errors."""
    index = real.object_index
    launch_sine = LAUNCH_NUMERICAL_APERTURE / index
    sines = solid_angle_cone(launch_sine)
    directions = directions_from_sines(sines)
    cone_share = (1.0 - math.sqrt(1.0 - launch_sine**2)) / 2.0  # of all light
    trace = real.trace(height, sines, source_z_offset_mm=offset)
    starts = np.column_stack(
        [np.zeros(len(sines)), np.full(len(sines), height), np.full(len(sines), offset)]
    )
    entry = {
        "height_mm": height,
        "axial_offset_mm": offset,
        "real_share_of_all_light": float(trace.accepted.mean() * cone_share),
    }
    mapped_real = real.at_back_focal_plane(trace)
    marginal = real.focal_length_mm * real.numerical_aperture
    for name, objective in objectives.items():
        traced = objective.trace(starts, directions)
        accepted = traced.accepted
        entry[f"virtual_{name}_share_of_all_light"] = float(accepted.mean() * cone_share)
        both = accepted & trace.accepted
        entry[f"rays_in_both_{name}"] = int(both.sum())
        if both.sum() == 0:
            continue
        position = np.hypot(*(mapped_real - traced.pupil_positions_mm)[both].T)
        direction = np.hypot(*(trace.directions[:, :2] - traced.directions[:, :2])[both].T)
        entry[f"position_error_rms_over_f_na_{name}"] = float(
            np.sqrt(np.mean(position**2)) / marginal
        )
        entry[f"position_error_max_over_f_na_{name}"] = float(position.max() / marginal)
        entry[f"direction_error_rms_mrad_{name}"] = float(1e3 * np.sqrt(np.mean(direction**2)))
    return entry


def main() -> None:
    """Write ``results/through_focus.json``."""
    real = RealObjective(OBJECTIVE, VARIANT)
    heights, real_share = real.collected_share_by_height()
    falloff = FieldFalloff(
        tuple(heights), tuple(np.minimum.accumulate(np.minimum(real_share, 1.0)))
    )
    objectives = {
        "no_limit": real.virtual(),
        "calibrated_falloff": real.virtual(field_limit=falloff),
    }
    sources = [
        compare_source(real, objectives, fraction * real.field_radius_mm, offset)
        for fraction in HEIGHT_FRACTIONS
        for offset in AXIAL_OFFSETS_MM
    ]
    # Shares as a fraction of the real objective's own on-axis, in-focus share (as the forward
    # checks list them).
    on_axis = next(s for s in sources if s["height_mm"] == 0.0 and s["axial_offset_mm"] == 0.0)[
        "real_share_of_all_light"
    ]
    for source in sources:
        for key in [k for k in source if k.endswith("share_of_all_light")]:
            source[key.replace("share_of_all_light", "relative_to_real_on_axis")] = (
                source[key] / on_axis
            )
    result = {
        "objective": real.label,
        "variant": real.variant,
        "values": {
            "focal_length_mm": real.focal_length_mm,
            "numerical_aperture": real.numerical_aperture,
            "object_index": real.object_index,
            "field_radius_mm": real.field_radius_mm,
        },
        "launch_numerical_aperture": LAUNCH_NUMERICAL_APERTURE,
        "note": (
            "calibrated_falloff is the virtual objective with the real objective's own in-focus "
            "acceptance curve (calibrated, not independent): the sweep shows what that curve gets "
            "wrong away from focus."
        ),
        "axial_offsets_mm": AXIAL_OFFSETS_MM,
        "height_fractions": HEIGHT_FRACTIONS,
        "tolerances": {
            "pupil_mapping_relative": tolerances.PUPIL_MAPPING_RELATIVE,
            "accepted_share_absolute": tolerances.ACCEPTED_SHARE_ABSOLUTE,
        },
        "sources": sources,
    }
    print(write_result("through_focus", result))


if __name__ == "__main__":
    main()
