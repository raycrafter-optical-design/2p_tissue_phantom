"""The stand-ins of the delivered-light comparison have the field limit their names say."""

import pytest

from objective_validation import phantom_designs as designs


def stand_in_limit(kind: str):
    """The field limit that cuts the rays in the stand-in ``kind``."""
    state = designs.stand_in_state(kind)
    (objective,) = [
        element.objective for element in state.elements if getattr(element, "objective", None)
    ]
    return objective.applied_field_limit


def test_no_limit_stand_in_has_none():
    """RayCrafter gives an objective with no limit stated its automatic one."""
    assert stand_in_limit("aplanatic") is None


def test_automatic_stand_in_has_the_aperture_at_the_working_distance():
    aperture = stand_in_limit("aplanatic_automatic_limit")

    assert aperture.distance_mm == pytest.approx(designs.datasheet_values().working_distance_mm)
    assert aperture.diameter_mm == pytest.approx(5.248, abs=0.001)
