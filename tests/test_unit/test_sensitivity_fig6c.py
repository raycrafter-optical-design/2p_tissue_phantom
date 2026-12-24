"""Tests for the Fig. 6c sensitivity runs (#98): the hand geometry on known values, and the
replacement of a primary design."""

import copy
import json
import math

import numpy as np
import pytest
from raycrafter.core.detector import contains, pupil_points
from raycrafter.core.state import Detector, DetectorShape
from test_reproduction_acceptance import synthetic_results

from phantom_tools.paper import load_digitised
from reproduction import acceptance, cathode_geometry
from reproduction import sensitivity_fig6c as sensitivity
from reproduction import zinter_levene_design as design


def _square_share(beam_diameter_mm: float, side_mm: float) -> float:
    """Closed form for a uniform beam between the square's side and its diagonal: the circle less
    the four segments outside the square."""
    radius, half = beam_diameter_mm / 2, side_mm / 2
    segment = radius**2 * math.acos(half / radius) - half * math.sqrt(radius**2 - half**2)
    return 1.0 - 4 * segment / (math.pi * radius**2)


@pytest.mark.parametrize("beam_diameter_mm", [5.7, 6.3])
def test_uniform_beam_on_square_and_disc(beam_diameter_mm):
    """A 5 x 5 square against a Ø5 disc: closed form, the hand integral and RayCrafter's detector."""
    disc = (5.0 / beam_diameter_mm) ** 2
    square = _square_share(beam_diameter_mm, 5.0)
    share = cathode_geometry.share_on_cathode
    assert share(beam_diameter_mm, disc_diameter_mm=5.0, uniform=True) == pytest.approx(
        disc, abs=2e-4
    )
    assert share(beam_diameter_mm, square_side_mm=5.0, uniform=True) == pytest.approx(
        square, abs=2e-4
    )

    x, y = (beam_diameter_mm / 2 * each for each in pupil_points(200_000))
    detectors = {
        disc: Detector(shape=DetectorShape.ROUND, diameter_mm=5.0),
        square: Detector(shape=DetectorShape.RECTANGLE, width_mm=5.0, height_mm=5.0),
    }
    for expected, detector in detectors.items():
        assert np.mean(contains(detector, x, y)) == pytest.approx(expected, abs=1e-3)


def test_share_limits():
    share = cathode_geometry.share_on_cathode
    assert share(4.0, disc_diameter_mm=5.0) == pytest.approx(1.0)
    assert share(4.0, square_side_mm=5.0) == pytest.approx(1.0)
    # A beam far wider than the cathode: the areas' ratio, 4 / pi
    wide = share(100.0, square_side_mm=5.0, uniform=True) / share(
        100.0, disc_diameter_mm=5.0, uniform=True
    )
    assert wide == pytest.approx(4 / math.pi, rel=0.02)
    # Brighter towards the edge: a disc takes less than its share of the area
    assert share(10.0, disc_diameter_mm=5.0) < 0.25
    assert share(10.0, disc_diameter_mm=20.0, passed_radius_fraction=0.5, uniform=True) == (
        pytest.approx(0.25, abs=2e-4)
    )
    with pytest.raises(ValueError):
        share(5.0)


def test_direct_beam_by_hand():
    beams = [cathode_geometry.direct_beam(each) for each in design.CONFIGURATIONS]
    # Lens 1 alone focuses 80 mm behind its convex vertex (87.09 mm)
    assert beams[3]["focus_from_oba_mm"] == pytest.approx(167.09)
    # The window shortens the 40.45 mm behind the focus by 1 mm x (1 - 1/1.461)
    assert beams[3]["diameter_mm"] == pytest.approx(17.1 / 80 * (40.45 - 0.316), abs=2e-3)
    assert beams[2]["diameter_mm"] == beams[4]["diameter_mm"] == pytest.approx(17.1)
    assert beams[1]["diameter_mm"] < 0.3  # Lens 2 only: in focus on the cathode
    # H2: 80 mm in front of the cathode, so 50 mm behind the focus
    for number in (17, 18):
        assert beams[number]["diameter_mm"] == pytest.approx(17.1 / 30 * (50 - 0.316), abs=2e-3)
    # No lenses: the Ø7.2 bore is what lets the beam through
    assert beams[4]["passed_radius_fraction"] == pytest.approx(7.2 / 17.1)
    # Converging light (1 /m) with no lens: narrower by the distance over the focal distance
    converging = cathode_geometry.direct_beam(design.CONFIGURATIONS[2], 1.0)
    assert converging["diameter_mm"] == pytest.approx(17.1 * (1 - 0.20754))


def _with_substitute(results: dict, curve: str, number: int, factor: float) -> dict:
    run = copy.deepcopy(
        acceptance.find_run(results, acceptance.design_for_curve(results, curve), 100)
    )
    run["design"] = design.CONFIGURATIONS[number].name
    detector = run["places"]["Detector"]
    detector["fraction_of_oba"] = [factor * each for each in detector["fraction_of_oba"]]
    return {**results, "runs": [*results["runs"], run]}


def test_replacing_a_primary_changes_only_its_curve():
    digitised = load_digitised()
    results = _with_substitute(synthetic_results(), "HC125", 22, 0.5)
    before = {r["check"]: r for r in acceptance.acceptance_rows(results, digitised)}
    replaced = sensitivity.with_primaries(results, {"HC125": 22})
    after = {r["check"]: r for r in acceptance.acceptance_rows(replaced, digitised)}
    assert before["Fig. 6c HC125"]["passed"] and not after["Fig. 6c HC125"]["passed"]
    assert after["Fig. 6c HC125"]["worst_difference_points"] == pytest.approx(-29.0)  # half of 58
    changed = {check for check in before if before[check] != after[check]}
    assert changed <= {"Fig. 6c HC125", "Fig. 6c ordering of the five configurations"}
    assert results["runs"][-1]["design"] == design.CONFIGURATIONS[22].name  # not modified


def test_replacing_the_optimised_design_keeps_the_other_scattering_lengths():
    results = _with_substitute(synthetic_results(), "Optimised", 13, 1.1)
    replaced = sensitivity.with_primaries(results, {"Optimised": 13})
    for length in (50, 75):
        assert acceptance.find_run(
            replaced, acceptance.PRIMARY_DESIGN, length
        ) == acceptance.find_run(results, acceptance.PRIMARY_DESIGN, length)
    with pytest.raises(ValueError):
        sensitivity.with_primaries(results, {"HC125": 13})


def test_holding_diameter():
    diameters = np.array(sensitivity.FOOTPRINT_DIAMETERS_MM)
    # A uniform Ø8 beam, 80 % of the OBA's light: 90 % of it is inside Ø8 sqrt(0.9)
    inside = 0.8 * np.minimum(diameters / 8.0, 1.0) ** 2
    footprint = {"image_plane": [0.8, 0.0], "circles": [[each, 0.0] for each in inside]}
    assert sensitivity.holding_diameter_mm(footprint, 0.9) == pytest.approx(
        8 * math.sqrt(0.9), abs=0.02
    )
    footprint["image_plane"] = [1.0, 0.0]  # a fifth of it beyond the largest circle
    assert sensitivity.holding_diameter_mm(footprint, 0.9) is None


def test_merging_with_the_committed_run():
    """The new designs are added; design 0 stays the committed one and its change is reported."""
    committed = synthetic_results()
    for run in committed["runs"]:
        run["photons"] = [1] * len(run["depths_um"])
    new = copy.deepcopy(
        {**_with_substitute(committed, "HC125", 22, 0.5), "raycrafter_pin": "newer"}
    )
    new["runs"] = [new["runs"][2], new["runs"][-1]]  # design 0 at l_s 97.9 µm, and design 22
    new["runs"][0]["places"]["Detector"]["fraction_of_oba"][3] += 0.002
    result = sensitivity.merged(committed, new)
    assert len(result["runs"]) == len(committed["runs"]) + 1
    assert result["design_0_change_points"] == pytest.approx(0.2)
    assert acceptance.find_run(result, acceptance.PRIMARY_DESIGN, 100) == committed["runs"][2]
    new["runs"][0]["photons"] = [2]
    with pytest.raises(ValueError):
        sensitivity.merged(committed, new)


def test_replacements_with_the_surface_losses_in():
    """Made-up losses, 0.8 behind the OBA: "with losses" is the same runs' share times 0.8."""
    digitised = load_digitised()
    (row,) = sensitivity.replacement_rows(synthetic_results(), digitised)  # the primary designs
    assert set(row["with_losses"]) == {"stated", "stated_and_assumed_window"}
    for losses in row["with_losses"].values():
        # The paper's Lens 2 only is 67 % at most, and the synthetic runs follow it
        assert losses["fig_6c"]["Lens 2 only"]["worst"] == pytest.approx(-0.2 * 67.0)
        assert "Fig. 6c Lens 2 only" in losses["now_fail"]
    assert row["fig_6c"]["Lens 2 only"]["passed"]


def test_the_readme_gives_the_square_cathodes_counts_from_the_summary():
    """README's sentence on the disc and the square (#99) against the committed summary."""
    summary = json.loads(sensitivity.results_file("summary").read_text())
    counts = {}
    for mode in ("full", "full_patent_wd"):
        rows = {row["name"]: row for row in summary["modes"][mode]["replacements"]}
        pair = [rows["Primary designs (as committed)"], rows["H1: 5 x 5 mm cathode"]]
        cases = [[row["fails"] for row in pair]]
        cases += [[row["with_losses"][key]["fails"] for row in pair] for key in sensitivity.LOSSES]
        counts[mode] = [f"{disc} / {square}" for disc, square in cases]
    readme = " ".join(sensitivity.reproduce.README.read_text().split())
    (none, stated, window), patent = counts["full"], counts["full_patent_wd"]
    assert (
        f"no losses {none} in focus and {patent[0]} with the patent WD; stated coatings {stated} "
        f"and {patent[1]}; coatings and the assumed window {window} and {patent[2]}." in readme
    )


def test_constant_factor_range():
    """Curves at twice the digitised values: any factor within the tolerance of a half will do."""
    digitised = load_digitised()
    results = synthetic_results()
    factors = {"Lens 2 only": 2.0, "HC125": 2.0}
    for run in results["runs"]:
        if run["paper_curve"] in factors:
            detector = run["places"]["Detector"]
            detector["fraction_of_oba"] = [2 * each for each in detector["fraction_of_oba"]]
    low, high = sensitivity.constant_factor_range(results, digitised)
    # The largest digitised value of the two curves, 67, sets both ends: (67 -+ 6) / 134
    assert (low, high) == pytest.approx((61 / 134, 73 / 134))
    # One curve far off and the other right: no single factor
    for run in results["runs"]:
        if run["paper_curve"] == "HC125":
            detector = run["places"]["Detector"]
            detector["fraction_of_oba"] = [each / 2 for each in detector["fraction_of_oba"]]
    assert sensitivity.constant_factor_range(results, digitised) is None


def test_acceptance_angle_rows():
    digitised = load_digitised()
    paper = sensitivity._digitised_curve(digitised, "Optimised")["points"]
    values = [[(point["y"] + 7) / 100, 0.001] for point in paper]
    run = {"design": "0", "paper_curve": "Optimised", "focus": "in_focus",
           "acceptance_half_angle_deg": 11.0, "photocathode_of_oba": values}  # fmt: skip
    content = {"depths_um": [point["x"] for point in paper], "runs": [run]}
    (row,) = sensitivity.acceptance_angle_rows(content, digitised)
    assert row["worst"] == pytest.approx(7.0) and row["rms"] == pytest.approx(7.0)
    assert not row["passed"]


def test_digitised_fig_5b_at_the_surface():
    ranges = sensitivity.fig_5b_surface_digitised(load_digitised())
    assert ranges == [[90, 92], [95, 95], [98, 98]]


def test_pin_check_rows():
    """A shift of three standard errors at one depth is reported as such, with both commits."""
    before = {**synthetic_results(), "raycrafter_pin": "older", "sensitivity_pin": "old"}
    run = before["runs"][2]  # design 0 at l_s 97.9 µm
    run["photons"] = [1] * len(run["depths_um"])
    again = copy.deepcopy(run)
    again["places"]["Detector"]["fraction_of_oba"][4] += 0.003  # the standard error is 0.001
    content = {"raycrafter_pin": "new", "runs_by_mode": {"quick": [again]}}
    (row,) = sensitivity.pin_check_rows(content, {"quick": before})
    assert row["largest_change_points"] == pytest.approx(0.3)
    assert row["largest_change_in_standard_errors"] == pytest.approx(3.0)
    assert (row["before_pin"], row["now_pin"]) == ("older", "new")
    again["photons"] = [2]
    with pytest.raises(ValueError):
        sensitivity.pin_check_rows(content, {"quick": before})
