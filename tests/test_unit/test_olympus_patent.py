"""The US 6,501,603 B2 transcription loads and reproduces the patent's stated values."""

import pytest

from phantom_tools import olympus_patent

STATED_FOCAL_LENGTH_MM = 9.0  # 180 mm tube lens / 20x


@pytest.mark.parametrize("embodiment", olympus_patent.EMBODIMENTS)
def test_transcription_loads(embodiment):
    """Each table loads, object side first, ending with a surface that has no spacing."""
    surfaces = olympus_patent.load_patent_table(embodiment)

    expected_surface_count = {3: 27, 4: 26}[embodiment]
    assert len(surfaces) == expected_surface_count
    assert [s["surface"] for s in surfaces] == list(range(1, expected_surface_count + 1))
    assert surfaces[0]["radius_mm"] == float("inf")  # plane front surface in water
    assert surfaces[-1]["spacing_mm"] is None


@pytest.mark.parametrize("embodiment", olympus_patent.EMBODIMENTS)
def test_focal_length_within_two_percent_of_nine_mm(embodiment):
    """Paraxial EFL is within 2 % of 9.0 mm (and within 0.01 mm of the patent's F)."""
    surfaces = olympus_patent.load_patent_table(embodiment)
    stated = olympus_patent.load_stated_values()["embodiments"][str(embodiment)]

    focal_length_mm = olympus_patent.paraxial_focal_length_mm(surfaces)

    assert focal_length_mm == pytest.approx(STATED_FOCAL_LENGTH_MM, rel=0.02)
    assert focal_length_mm == pytest.approx(stated["focal_length_mm"], abs=0.01)


@pytest.mark.parametrize("embodiment", olympus_patent.EMBODIMENTS)
def test_condition_1_matches_patent(embodiment):
    """D/F from the transcribed spacings matches the patent's printed Condition (1) value.

    A known value from the patent itself: a mistyped spacing would break it.
    """
    surfaces = olympus_patent.load_patent_table(embodiment)
    stated = olympus_patent.load_stated_values()["embodiments"][str(embodiment)]

    computed = (
        olympus_patent.total_length_mm(surfaces, stated["working_distance_mm"])
        / stated["focal_length_mm"]
    )

    assert computed == pytest.approx(stated["condition_1_total_length_over_focal_length"], abs=2e-3)


def test_optiland_build_agrees_with_paraxial_trace():
    """The reversed Optiland model has the same EFL as the independent paraxial trace."""
    embodiment = olympus_patent.DEFAULT_EMBODIMENT
    optic = olympus_patent.build_reversed_objective(embodiment)
    water_index = olympus_patent.load_stated_values()["embodiments"][str(embodiment)][
        "immersion_n_d"
    ]

    optiland_focal_length_mm = float(optic.paraxial.f2()) / water_index
    paraxial_focal_length_mm = olympus_patent.paraxial_focal_length_mm(
        olympus_patent.load_patent_table(embodiment)
    )

    assert optiland_focal_length_mm == pytest.approx(paraxial_focal_length_mm, abs=1e-3)


@pytest.mark.parametrize("embodiment", olympus_patent.EMBODIMENTS)
@pytest.mark.parametrize(
    "condition, stated_key",
    [
        ("condition_6", "condition_6_rn_over_rp"),
        ("condition_7", "condition_7_f_over_f_g2a"),
        ("condition_8", "condition_8_f_over_f_g2c"),
    ],
)
def test_conditions_6_to_8_match_patent(embodiment, condition, stated_key):
    """Conditions (6)-(8) from the table match the printed values to their printed precision.

    These check the front meniscus and every surface of the Gauss sets G2A and G2C.
    """
    stated = olympus_patent.load_stated_values()["embodiments"][str(embodiment)]

    computed = olympus_patent.patent_conditions(embodiment)[condition]

    assert computed == pytest.approx(stated[stated_key], abs=1.5e-3)


@pytest.mark.parametrize("embodiment", olympus_patent.EMBODIMENTS)
def test_paraxial_working_distance_matches_patent(embodiment):
    """The water distance imaged to infinity rounds to the printed WD (within 0.006 mm)."""
    stated = olympus_patent.load_stated_values()["embodiments"][str(embodiment)]

    working_distance_mm = olympus_patent.paraxial_working_distance_mm(
        olympus_patent.load_patent_table(embodiment)
    )

    assert working_distance_mm == pytest.approx(stated["working_distance_mm"], abs=6e-3)


def test_default_embodiment_real_numerical_aperture():
    """A 2*F*NA beam reaches NA 0.940 in water: the sine condition holds."""
    optic = olympus_patent.build_reversed_objective(olympus_patent.DEFAULT_EMBODIMENT)

    numerical_aperture = olympus_patent.marginal_ray_numerical_aperture(optic, 1.333)

    assert numerical_aperture == pytest.approx(0.940, abs=1e-3)


def test_default_embodiment_diffraction_limited_on_axis():
    """At d-line best focus the on-axis RMS wavefront error is below lambda/14."""
    working_distance_mm, rms_waves = olympus_patent.best_focus(
        olympus_patent.DEFAULT_EMBODIMENT, olympus_patent.D_LINE_UM
    )

    assert working_distance_mm == pytest.approx(2.05, abs=6e-3)
    assert rms_waves < olympus_patent.DIFFRACTION_LIMIT_RMS_WAVES
