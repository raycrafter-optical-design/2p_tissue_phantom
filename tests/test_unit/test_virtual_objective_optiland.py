"""The aplanatic interaction model in Optiland (issue #6): the same rays as ``trace``."""

from __future__ import annotations

import numpy as np
import pytest
from optiland.interactions.base import BaseInteractionModel
from optiland.rays import RealRays

from virtual_objective import AplanaticObjective, FieldFalloff
from virtual_objective.optiland_model import AplanaticInteractionModel, make_optic


@pytest.mark.parametrize(
    "objective",
    [
        AplanaticObjective(9.0, 0.8, 1.0, working_distance_mm=2.0),
        AplanaticObjective(
            9.0,
            0.94,
            1.333,
            working_distance_mm=2.0,
            field_limit=FieldFalloff((0, 0.5, 1.0, 2.0), (1, 0.8, 0.4, 0.05)),
        ),
        AplanaticObjective(9.0, 0.5, 1.0, magnification=10.0),
        AplanaticObjective(9.0, 0.9, 1.333, field_path="plane"),
        AplanaticObjective(9.0, 0.95, 1.333, pupil_distance_mm=15.0),
    ],
)
def test_optiland_surface_traces_the_same_rays_as_the_function(objective):
    rng = np.random.default_rng(3)
    count = 800
    starts = np.column_stack(
        [rng.uniform(-0.6, 0.6, count), rng.uniform(-0.6, 0.6, count), np.zeros(count)]
    )
    sine = rng.uniform(0, 1.05 * objective.sin_theta_max, count)  # some beyond the NA
    azimuth = rng.uniform(0, 2 * np.pi, count)
    directions = np.column_stack(
        [sine * np.cos(azimuth), sine * np.sin(azimuth), np.sqrt(1 - sine**2)]
    )
    expected = objective.trace(starts, directions)
    radius = objective.object_sphere_radius_mm

    after = objective.image_sphere_radius_mm if objective.magnification else 40.0
    optic = make_optic(objective, after_distance_mm=after)
    rays = RealRays(
        starts[:, 0],
        starts[:, 1],
        starts[:, 2] - radius,
        directions[:, 0],
        directions[:, 1],
        directions[:, 2],
        np.ones(count),
        np.full(count, 0.55),
    )
    optic.surfaces.trace(rays)
    surface = optic.surfaces.surfaces[1]

    np.testing.assert_allclose(surface.x, expected.positions_mm[:, 0], atol=1e-10)
    np.testing.assert_allclose(surface.y, expected.positions_mm[:, 1], atol=1e-10)
    np.testing.assert_allclose(surface.z + radius, expected.positions_mm[:, 2], atol=1e-10)
    np.testing.assert_allclose(surface.L, expected.directions[:, 0], atol=1e-12)
    np.testing.assert_allclose(surface.M, expected.directions[:, 1], atol=1e-12)
    # Optiland's own optical path to the sphere is n x the distance: the same as the function's.
    np.testing.assert_allclose(surface.opd, expected.optical_path_mm, atol=1e-10)
    np.testing.assert_array_equal(np.asarray(surface.intensity) > 0, expected.accepted)
    assert 0 < expected.accepted.sum() < count


def test_optiland_focal_length_and_serialisation():
    objective = AplanaticObjective(9.0, 0.8, 1.333, working_distance_mm=2.0)
    optic = make_optic(objective)
    assert optic.paraxial.f2() == pytest.approx(9.0)
    assert optic.paraxial.f1() == pytest.approx(-9.0 * 1.333)
    model = optic.surfaces.surfaces[1].interaction_model
    assert isinstance(model, AplanaticInteractionModel)
    rebuilt = BaseInteractionModel.from_dict(
        model.to_dict(), parent_surface=optic.surfaces.surfaces[1]
    )
    assert rebuilt.objective == objective
