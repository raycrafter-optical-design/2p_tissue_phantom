"""Tests for the paper-value loaders."""

import math

import pytest

from phantom_tools import paper


def test_json_files_load():
    digitised = paper.load_digitised()
    setup = paper.load_setup()
    figures = {entry["figure"] for entry in digitised["figures"]}
    assert figures == {"5a", "5b", "6b", "6c", "7b"}
    for entry in digitised["figures"]:
        for key in ("curve", "x_units", "y_units", "normalisation"):
            assert entry[key]
        assert entry["digitised"] is True
        assert entry["uncertainty_points"] == 2
    assert setup["monte_carlo"]["rays_per_run"]["value"] == 500000


def test_fig6c_optimised_values():
    entry = next(
        e
        for e in paper.load_digitised()["figures"]
        if e["figure"] == "6c" and e["curve"] == "Optimised"
    )
    assert [p["y"] for p in entry["points"]] == [67, 68, 68, 65, 62, 58]


@pytest.mark.parametrize("diameter_mm, expected_deg", [(23, 2.89), (38, 10.14)])
def test_theta_f(diameter_mm, expected_deg):
    assert paper.theta_f_deg(diameter_mm) == pytest.approx(expected_deg, abs=0.02)


def test_non_scattering_reference():
    fraction = paper.non_scattering_fraction(0.95, 1.333)
    assert fraction == pytest.approx(0.149, abs=0.002)
    stored = paper.load_setup()["monte_carlo"]["non_scattering_reference_fraction"]["value"]
    assert fraction == pytest.approx(stored, abs=0.002)


def test_lens_1_prescription_matches_setup():
    lens = paper.load_setup()["collection_path"]["lens_1"]
    result = paper.plano_convex_prescription(
        lens["focal_length_mm"]["value"],
        lens["back_focal_length_mm"]["value"],
        lens["index"]["value"],
    )
    assert result["radius_mm"] == pytest.approx(41.34, abs=0.01)
    assert result["centre_thickness_mm"] == pytest.approx(7.13, abs=0.01)
    assert lens["radius_of_curvature_mm"]["value"] == pytest.approx(result["radius_mm"], abs=0.01)
    assert lens["centre_thickness_mm"]["value"] == pytest.approx(
        result["centre_thickness_mm"], abs=0.01
    )
    # Edge thickness at diameter 40 and convex-face position.
    sag_mm = result["radius_mm"] - math.sqrt(result["radius_mm"] ** 2 - 20**2)
    assert result["centre_thickness_mm"] - sag_mm == pytest.approx(1.97, abs=0.02)
    assert lens["plano_from_oba_mm"]["value"] + result["centre_thickness_mm"] == pytest.approx(
        lens["convex_from_oba_mm"]["value"], abs=0.01
    )
