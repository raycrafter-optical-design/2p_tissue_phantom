"""Tests for the reproduction's figures (#70): the helpers on known values, and every figure
drawn from synthetic results."""

import numpy as np
import pytest
from test_reproduction_acceptance import synthetic_results

from phantom_tools.paper import load_digitised
from reproduction import acceptance, plots


def _row(check, tolerance="±3 points", worst=None, passed=True):
    return {"check": check, "tolerance": tolerance, "worst_difference_points": worst,
            "passed": passed}  # fmt: skip


def test_tolerance_is_read_from_the_row():
    assert plots.tolerance_points(_row("x", "±3 points")) == 3.0
    assert plots.tolerance_points(_row("x", "±5 points of the digitised fall")) == 5.0
    assert plots.tolerance_points(_row("x", "rise >= 1, plateau range <= 3 points")) is None
    assert plots.tolerance_points(_row("x", "same order (paper gaps < 4 points tied)")) is None


def test_figure_of_check():
    assert plots.figure_of_check("Fig. 5a OBA, l_s 50 µm") == "5a"
    assert plots.figure_of_check("Fig. 6b detector parallel to the OBA") == "6b"
    assert plots.figure_of_check("Optimised relative fall over 0-1000 µm matches the fall") == "6c"
    with pytest.raises(ValueError):
        plots.figure_of_check("something else")


def test_row_named_wants_exactly_one():
    rows = [_row("a"), _row("b"), _row("b")]
    assert plots.row_named(rows, "a") is rows[0]
    with pytest.raises(KeyError):
        plots.row_named(rows, "b")
    with pytest.raises(KeyError):
        plots.row_named(rows, "c")


def test_verdict_text():
    assert plots.verdict_text(_row("a", worst=7.08, passed=False)) == "FAIL, worst Δ +7.1 (±3)"
    assert plots.verdict_text(_row("a", "trend", None, True), "trend: ") == "trend: PASS"


def test_overview_entries_group_by_figure_failures_first():
    rows = [
        _row("Fig. 6c HC125", "±6 points", 27.0, False),
        _row("Fig. 5a OFA, l_s 50 µm", "±3 points", 1.5, True),
        _row("Fig. 5a OBA, l_s 50 µm", "±3 points", 6.0, False),
        _row("Fig. 5a OFA rises, then plateaus", "rise >= 1", None, True),
    ]
    entries = plots.overview_entries(rows)
    assert [entry["label"] for entry in entries] == [
        "OBA, l_s 50 µm", "OFA, l_s 50 µm", "OFA rises, then plateaus", "HC125",
    ]  # fmt: skip
    assert entries[0]["ratio"] == pytest.approx(2.0)
    assert entries[2]["ratio"] is None
    assert entries[3]["ratio"] == pytest.approx(4.5)


def test_point_ranges():
    assert plots.point_ranges({"x": 2, "y": 35}) == (2, 2, 35, 35)
    assert plots.point_ranges({"x_low": 4, "x_high": 10, "y_low": 36, "y_high": 37}) == (
        4, 10, 36, 37,
    )  # fmt: skip


def test_residual_limit_covers_differences_and_tolerance():
    assert plots.residual_limit([1.0, -2.0], 3.0) == 6.0  # twice the tolerance
    assert plots.residual_limit([27.5], 6.0) == pytest.approx(1.15 * 27.5 + 0.5)
    assert plots.residual_limit([], None) == 2.0


def test_improvement_percent_known_value():
    improvement, error = plots.improvement_percent(
        np.array([58.0]), np.array([0.0]), np.array([28.0]), np.array([0.0])
    )
    assert improvement[0] == pytest.approx(100 * 30 / 28)
    assert error[0] == 0.0
    _, error = plots.improvement_percent(
        np.array([60.0]), np.array([0.6]), np.array([30.0]), np.array([0.0])
    )
    assert error[0] == pytest.approx(200 * 0.01)  # 1 % relative of a ratio of 2


def test_every_figure_draws_from_synthetic_results(tmp_path):
    """Synthetic results that follow the digitised values: every figure is drawn, and every
    check the figures name exists in the acceptance rows."""
    results = synthetic_results()
    for run in results["runs"]:
        run["photons"] = [1000] * len(run["depths_um"])
        for place in ("OBA", "Dichroic", "Lens 1", "Lens 2"):  # the 6c designs' other places
            if "Detector" in run["places"]:
                run["places"].setdefault(place, run["places"]["Detector"])
                run["transmission_to_place"].setdefault(place, 0.5)
    # Fig. 7b and the sensitivity figure read these designs: copies of the primary ones
    by_name = {run["design"]: run for run in results["runs"] if run["l_s_um"] == 97.9}
    for copy_name, source in (
        ("8 Optimised, bare Ø5 cathode (sensitivity)", acceptance.PRIMARY_DESIGN),
        ("9 Lens 2 only, bare Ø5 cathode (sensitivity)", "1 Lens 2 only"),
    ):
        results["runs"].append({**by_name[source], "design": copy_name})
    results.update({"mode": "synthetic", "raycrafter_pin": "0123456789", "replicates": 2})
    paths = plots.draw_all(results, load_digitised(), tmp_path)
    assert [path.name for path in paths] == [
        "synthetic_overview.png", "synthetic_fig_5a.png", "synthetic_fig_5b.png",
        "synthetic_fig_6b.png", "synthetic_fig_6c.png", "synthetic_fig_6c_sensitivity.png",
        "synthetic_fig_7b_simulated.png",
    ]  # fmt: skip
    assert all(path.stat().st_size > 10_000 for path in paths)


def test_fig_7b_differences_one_per_digitised_point():
    """The 7b caption's numbers: one difference per digitised point, from the curves."""
    digitised = load_digitised()
    differences = plots.fig_7b_differences(synthetic_results(), digitised)
    assert len(differences) == len(plots.fig_7b_entry(digitised)["points"])
    assert all(np.isfinite(differences))
