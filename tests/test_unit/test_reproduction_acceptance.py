"""Tests for the WP5 acceptance evaluator, on synthetic results (#29)."""

import copy
import json
import re

import numpy as np
import pytest

from phantom_tools.paper import load_digitised, theta_f_deg
from reproduction import acceptance, coating_effects, reproduce_zinter_levene


def _midpoints(points, x_scale=1.0):
    """A curve through the middle of each digitised point (x and y ranges at their centre)."""
    xs, ys = [], []
    for point in points:
        x = point["x"] if "x" in point else (point["x_low"] + point["x_high"]) / 2
        y = point["y"] if "y" in point else (point["y_low"] + point["y_high"]) / 2
        xs.append(x * x_scale)
        ys.append(y)
    order = np.argsort(xs, kind="stable")
    return np.asarray(xs)[order], np.asarray(ys)[order]


def _on_grid(points, depths, x_scale=1.0):
    xs, ys = _midpoints(points, x_scale)
    return list(np.interp(depths, xs, ys) / 100.0)


def _place(emitted, oba=None):
    values = emitted if oba is None else oba
    return {
        "fraction_of_emitted": emitted,
        "se_of_emitted": [0.001] * len(emitted),
        "fraction_of_oba": values,
        "se_of_oba": [0.001] * len(values),
    }


def synthetic_results():
    """Results that follow the digitised values (midpoints of ranges) wherever they are given."""
    digitised = load_digitised()
    figures = digitised["figures"]
    depths = list(np.arange(0.0, 1201.0, 25.0))
    runs = []
    for length, nominal in ((48.95, 50), (73.43, 75), (97.9, 100)):
        places = {}
        for entry in figures:
            if entry["figure"] == "5a" and entry["l_s_um"] == nominal:
                places[entry["place"]] = _place(_on_grid(entry["points"], depths, length))
        if nominal == 100:
            for entry in figures:
                if entry["figure"] == "6b":
                    places[entry["place"]] = _place(_on_grid(entry["points"], depths))
        runs.append(
            {"design": acceptance.PRIMARY_DESIGN, "paper_curve": "Optimised", "l_s_um": length,
             "depths_um": depths, "places": places}
        )  # fmt: skip
    for number, entry in enumerate(e for e in figures if e["figure"] == "6c"):
        oba = _on_grid(entry["points"], depths)
        if number == 0:
            runs[2]["places"]["Detector"]["fraction_of_oba"] = oba
            continue
        runs.append(
            {"design": f"{number} {entry['configuration']}", "paper_curve": entry["configuration"],
             "l_s_um": 97.9, "depths_um": depths, "places": {"Detector": _place(oba, oba)}}
        )  # fmt: skip
    diameters = [17.1, 23.0, 38.0, 55.0]
    theta = [theta_f_deg(d) for d in diameters]
    fig_5b = []
    for entry in (e for e in figures if e["figure"] == "5b"):
        xs, ys = _midpoints(entry["points"])
        lengths = entry["l_s_um"] if isinstance(entry["l_s_um"], list) else [entry["l_s_um"]]
        for nominal in lengths:
            fig_5b.append(
                {"l_s_um": {50: 48.95, 75: 73.43, 100: 97.9}[nominal], "depth_um": entry["z_um"],
                 "diameters_mm": diameters, "theta_f_deg": theta,
                 "fraction_of_oba": list(np.interp(theta, xs, ys) / 100.0),
                 "se_of_oba": [0.001] * 4}
            )  # fmt: skip
    for run in runs:  # made-up coatings: half the light through the objective, 0.8 behind it
        for key in (coating_set.key for coating_set in coating_effects.ALL_SETS):
            run[key] = {place: {"OFA": 1.0, "OBA": 0.5}.get(place, 0.4) for place in run["places"]}
            run[key].setdefault("OBA", 0.5)
    return {"runs": runs, "fig_5b": fig_5b}


def test_point_exact_and_ranges():
    depths = np.array([0.0, 100.0, 200.0])
    values = np.array([10.0, 20.0, 30.0])
    errors = np.zeros(3)
    assert acceptance.compare_point(depths, values, errors, {"x": 100, "y": 18})[
        "difference_points"
    ] == pytest.approx(2.0)
    # interpolated between grid depths
    assert acceptance.compare_point(depths, values, errors, {"x": 50, "y": 15})[
        "difference_points"
    ] == pytest.approx(0.0)
    # inside a y range is no difference
    assert (
        acceptance.compare_point(depths, values, errors, {"x": 100, "y_low": 19, "y_high": 21})[
            "difference_points"
        ]
        == 0.0
    )
    # an x range takes the worst model value over it
    result = acceptance.compare_point(depths, values, errors, {"x_low": 0, "x_high": 200, "y": 20})
    assert abs(result["difference_points"]) == pytest.approx(10.0)
    # x in units of l_s
    assert acceptance.compare_point(depths, values, errors, {"x": 2, "y": 30}, x_scale=100.0)[
        "difference_points"
    ] == pytest.approx(0.0)


def test_point_beyond_the_grid_fails_the_curve():
    depths, values = np.array([0.0, 100.0]), np.array([10.0, 10.0])
    result = acceptance.compare_curve(depths, values, np.zeros(2), [{"x": 500, "y": 10}], 3.0)
    assert not result["passed"] and result["uncovered"] == 1


def test_ordering_ties_and_swaps():
    paper = {"A": 67, "B": 67, "C": 58, "D": 12}
    assert acceptance.ordering({"A": 60, "B": 70, "C": 50, "D": 10}, paper) == []  # A/B tied
    assert acceptance.ordering({"A": 60, "B": 70, "C": 65, "D": 10}, paper) == ["A / C"]


def test_synthetic_results_that_follow_the_paper():
    """Every check passes when the model is the digitised curves."""
    rows = acceptance.every_check(synthetic_results(), load_digitised())
    assert [row["check"] for row in rows if not row["passed"]] == []
    for row in rows:
        if row["worst_difference_points"] is not None:
            assert abs(row["worst_difference_points"]) <= 1.0  # midpoints are within the ranges


def test_a_shifted_curve_fails_and_comes_first():
    results = synthetic_results()
    run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 100)
    shifted = copy.deepcopy(run["places"]["OBA"])
    shifted["fraction_of_emitted"] = [value + 0.04 for value in shifted["fraction_of_emitted"]]
    run["places"]["OBA"] = shifted
    rows = acceptance.every_check(results, load_digitised())
    failing = [row["check"] for row in rows if not row["passed"]]
    assert "Fig. 6b OBA" in failing and "Fig. 5a OBA, l_s 100 µm" in failing
    assert all(not row["passed"] for row in rows[: len(failing)])
    oba = next(row for row in rows if row["check"] == "Fig. 6b OBA")
    assert oba["worst_difference_points"] == pytest.approx(4.0)


def test_rise_fails_the_fall_check():
    results = synthetic_results()
    run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 100)
    run["places"]["Detector"]["fraction_of_oba"] = list(
        np.linspace(0.6, 0.7, len(run["depths_um"]))
    )
    row = acceptance.optimised_fall_row(results, load_digitised())
    assert not row["passed"]


def test_coated_rows_scale_each_place_by_its_own_transmission():
    rows = {
        row["check"]: row for row in acceptance.coated_rows(synthetic_results(), load_digitised())
    }
    assert all(row["extra"] for row in rows.values())
    oba = rows["Fig. 6b OBA (coated)"]
    assert not oba["passed"]
    assert oba["worst_difference_points"] == pytest.approx(-7.5)  # 0.5 x 15 % at 200 µm
    # Fig. 6c is a share of the OBA's light: only the loss behind the OBA (0.8), not 0.4
    results = synthetic_results()
    run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 97.9)
    geometric = acceptance.curve(run, "Detector", "oba")[1]
    coated = acceptance.curve(run, "Detector (coated)", "oba")[1]
    assert np.allclose(coated, 0.8 * np.asarray(geometric))
    # What the coatings do not touch is not repeated
    assert not any("OFA" in check or check.startswith("Fig. 5b") for check in rows)


def test_coatings_are_applied_once_and_the_geometric_shares_kept(synthetic_transmission):
    results = synthetic_results()
    coated = acceptance.coated_results(results)
    again = acceptance.coated_results(coated)
    run, first, second = (
        acceptance.find_run(r, acceptance.PRIMARY_DESIGN, 97.9) for r in (results, coated, again)
    )
    for place in ("OBA (coated)", f"OBA{acceptance.INDEPENDENT_SUFFIX}"):
        expected = acceptance.curve(run, place, "emitted")[1]
        assert np.allclose(acceptance.curve(first, place, "emitted")[1], expected)
        assert np.allclose(acceptance.curve(second, place, "emitted")[1], expected)


def test_the_switch_is_on_and_selects_the_stated_coatings_only(monkeypatch):
    results, digitised = synthetic_results(), load_digitised()
    window = coating_effects.SENSITIVITIES[coating_effects.WINDOW]
    for run in results["runs"]:  # a window that would fail everything behind the OBA
        run[window.key] = {place: 1e-6 for place in run[window.key]}
    assert acceptance.COATED_IS_PRIMARY is True and "coated" in acceptance.primary_label()

    def failing():
        rows = acceptance.acceptance_rows(results, digitised)
        return sum(not row["passed"] for row in rows)

    stated = coating_effects.effect(results, digitised, coating_effects.STATED).failing
    assert failing() == stated > coating_effects.geometric_failing(results, digitised)
    monkeypatch.setattr(acceptance, "COATED_IS_PRIMARY", False)
    assert failing() == coating_effects.geometric_failing(results, digitised)


def test_no_loss_rows_are_the_geometric_shares_of_any_run():
    results, digitised = synthetic_results(), load_digitised()
    rows = {row["check"]: row for row in acceptance.no_loss_rows(results, digitised)}
    oba = rows["Fig. 6b OBA (no surface losses)"]
    assert oba["passed"] and oba["extra"]  # the made-up losses would take 7.5 points off
    assert not any(" OFA" in check or check.startswith("Fig. 5b") for check in rows)
    raw = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 97.9)
    coated = acceptance.find_run(
        acceptance.coated_results(results), acceptance.PRIMARY_DESIGN, 97.9
    )
    place = "Detector" + acceptance.NO_LOSS_SUFFIX
    assert np.allclose(
        acceptance.curve(coated, place, "oba")[1], acceptance.curve(raw, "Detector", "oba")[1]
    )


def test_the_readme_count_says_coated_unless_the_switch_is_off(monkeypatch):
    """The verdict's count must never be read as the geometric one."""
    path = reproduce_zinter_levene.RESULTS_DIRECTORY / "zinter_levene_quick.json"
    results = json.loads(path.read_text(encoding="utf-8"))
    count = re.compile(r"\*\*\d+ of 30 checks fail(.*?)\.\*\*")
    labels = count.findall(reproduce_zinter_levene.readme_block(results, "x.json"))
    assert labels and all("coated" in label for label in labels)
    monkeypatch.setattr(acceptance, "COATED_IS_PRIMARY", False)
    assert count.findall(reproduce_zinter_levene.readme_block(results, "x.json")) == [""]


def test_effects_list_every_check_that_flips():
    """Made-up losses on results that follow the paper: checks break, none is fixed."""
    results, digitised = synthetic_results(), load_digitised()
    found = coating_effects.effect(results, digitised, coating_effects.STATED)
    before = coating_effects.geometric_failing(results, digitised)
    assert found.failing == before + len(found.broken) - len(found.fixed)
    assert "Fig. 6b OBA" in [row["check"] for row in found.broken]
    before_row, after_row = found.fig_6c["Optimised"]
    # 0.8 of the paper's 68 % is 13.6 points low
    assert before_row["passed"] and after_row["worst_difference_points"] == pytest.approx(-13.6)
    assert "Optimised" in found.fig_6c_worse


def test_the_window_can_break_checks_that_are_not_fig_6c_curves():
    """Synthetic runs that pass, with a window case that also dims the OBA and spoils the ordering:
    checks that are not Fig. 6c curves break too."""
    digitised = load_digitised()
    results = synthetic_results()
    window = coating_effects.SENSITIVITIES[coating_effects.WINDOW]
    for run in results["runs"]:
        run["transmission_to_place"] = dict.fromkeys(run["places"], 1.0)
        run[window.key] = {place: 1.0 if place == "OFA" else 0.5 for place in run["places"]}
        if run["paper_curve"] == "Lens 2 only":
            run[window.key]["Detector"] = 0.05
    broken = coating_effects.effect(results, digitised, window).broken
    names = [row["check"] for row in broken]
    assert any(name.startswith("Fig. 6b") for name in names)
    assert "Fig. 6c ordering of the five configurations" in names
    assert any(row["worst_difference_points"] is None for row in broken)


def test_wrong_pairs_are_read_from_the_ordering_detail():
    row = {"passed": False, "detail": "0 µm: A / B, C / D; 200 µm: A / B"}
    assert coating_effects.wrong_pairs(row) == [
        "A / B at 0 µm",
        "C / D at 0 µm",
        "A / B at 200 µm",
    ]
    assert coating_effects.wrong_pairs({"passed": True, "detail": "all in order"}) == []


def test_find_run_needs_an_exact_l_s():
    results = synthetic_results()
    assert acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 100)["l_s_um"] == 97.9
    assert acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 97.9)["l_s_um"] == 97.9
    with pytest.raises(KeyError):
        acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 90.0)


def test_a_fig_5b_miss_fails():
    results = synthetic_results()
    for curve in results["fig_5b"]:
        if curve["depth_um"] == 1000:
            curve["fraction_of_oba"] = [
                min(1.0, value + 0.05) for value in curve["fraction_of_oba"]
            ]
    rows = acceptance.fig_5b_rows(results, load_digitised())
    assert [row["passed"] for row in rows] == [False, False, False]
    assert rows[0]["worst_difference_points"] == pytest.approx(5.0, abs=0.2)  # Ø38 is 10.14 deg


def test_a_flat_ofa_fails_the_rise():
    results = synthetic_results()
    run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 100)
    run["places"]["OFA"]["fraction_of_emitted"] = [0.26] * len(run["depths_um"])
    rows = acceptance.trend_rows(results, load_digitised())
    failed = [row["check"] for row in rows if not row["passed"]]
    assert failed == ["Fig. 5a OFA rises, then plateaus after 2 l_s, l_s 100 µm"]


def test_the_fall_is_compared_with_the_digitised_fall():
    results = synthetic_results()
    row = acceptance.optimised_fall_row(results, load_digitised())
    assert "digitised 67 -> 58 %, fall 13.4 %" in row["detail"]
    assert row["passed"] and abs(row["worst_difference_points"]) < 1.0
    run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 100)
    run["places"]["Detector"]["fraction_of_oba"] = [0.6] * len(run["depths_um"])  # flat
    row = acceptance.optimised_fall_row(results, load_digitised())
    assert not row["passed"] and row["worst_difference_points"] == pytest.approx(-13.4, abs=0.1)


def test_readme_tables_regenerate_from_the_committed_json():
    """The README's generated blocks are what the script makes of the committed results."""
    import json

    from reproduction import reproduce_zinter_levene as reproduce

    text = reproduce.README.read_text()
    for path in sorted(reproduce.RESULTS_DIRECTORY.glob("zinter_levene_*.json")):
        results = json.loads(path.read_text())
        start = f"<!-- acceptance-{results['mode']}:start -->\n"
        end = f"\n<!-- acceptance-{results['mode']}:end -->"
        block = text.split(start)[1].split(end)[0]
        source = str(path.relative_to(reproduce.design.REPRODUCTION_DIRECTORY))
        assert block == reproduce.readme_block(results, source)


# ---------------------------------------------------------------- independent transmission (#73)


@pytest.fixture
def synthetic_transmission(monkeypatch):
    """A made-up transmission record: 50 +- 2 %, so a place's light is halved."""
    monkeypatch.setattr(
        acceptance,
        "independent_transmission",
        lambda: {"transmittance_percent": 50.0, "uncertainty_percent": 2.0},
    )


def test_independent_factor_reading_and_ends(synthetic_transmission):
    assert acceptance.independent_transmission_factor() == pytest.approx(0.50)
    low = acceptance.independent_transmission_factor(acceptance.INDEPENDENT_END_SUFFIXES["low"])
    high = acceptance.independent_transmission_factor(acceptance.INDEPENDENT_END_SUFFIXES["high"])
    assert (low, high) == (pytest.approx(0.48), pytest.approx(0.52))


def test_curve_times_the_independent_transmission(synthetic_transmission):
    run = acceptance.find_run(synthetic_results(), acceptance.PRIMARY_DESIGN, 100)
    _, plain, plain_error = acceptance.curve(run, "OBA", "emitted")
    _, scaled, scaled_error = acceptance.curve(
        run, "OBA" + acceptance.INDEPENDENT_SUFFIX, "emitted"
    )
    assert scaled == pytest.approx(0.5 * plain)
    assert scaled_error == pytest.approx(0.5 * plain_error)
    for end, factor in (("low", 0.48), ("high", 0.52)):
        suffix = acceptance.INDEPENDENT_END_SUFFIXES[end]
        assert acceptance.curve(run, "OBA" + suffix, "emitted")[1] == pytest.approx(factor * plain)


def test_independent_rows_are_the_eight_extra_checks(synthetic_transmission):
    rows = acceptance.independent_rows(synthetic_results(), load_digitised())
    assert len(rows) == 8
    assert all(row["extra"] for row in rows)
    assert all(row["check"].count(acceptance.INDEPENDENT_SUFFIX) == 1 for row in rows)
    oba = next(row for row in rows if row["check"] == "Fig. 6b OBA x T (Evident)")
    # The synthetic OBA sits on the paper's values, so halving it misses by half of them
    assert not oba["passed"]
    assert "fails across the uncertainty" in oba["detail"]
    # worst at the low end, T 48 %: the OBA's difference is -0.52 x the paper's (14-15 %) there
    assert oba["worst_difference_points"] == pytest.approx(-7.7, abs=0.5)
    low, reading, high = (float(x) for x in oba["detail"].split(": ")[-1].split(" / "))
    assert low < reading < high < 0


def test_independent_row_that_depends_on_the_uncertainty_fails(monkeypatch):
    """Lowering T by its uncertainty moves one end past the tolerance: the row fails and says so."""
    results = synthetic_results()
    digitised = load_digitised()
    run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 100)
    # Put the OBA 2.9 points above the digitised value at 100 % transmission
    run["places"]["OBA"]["fraction_of_emitted"] = [
        value + 0.029 for value in run["places"]["OBA"]["fraction_of_emitted"]
    ]
    monkeypatch.setattr(
        acceptance,
        "independent_transmission",
        lambda: {"transmittance_percent": 100.0, "uncertainty_percent": 5.0},
    )
    row = next(
        each
        for each in acceptance.independent_rows(results, digitised)
        if each["check"] == "Fig. 6b OBA x T (Evident)"
    )
    # reading: +2.9 passes; T 105 % raises it past 3 (the same values times 1.05); T 95 % passes
    assert not row["passed"]
    assert "depends on T" in row["detail"]


def test_independent_rows_leave_the_verdict_rows_alone(synthetic_transmission):
    results, digitised = synthetic_results(), load_digitised()
    before = acceptance.acceptance_rows(results, digitised)
    acceptance.independent_rows(results, digitised)
    assert acceptance.acceptance_rows(results, digitised) == before
    assert not any(row["extra"] for row in before)


def test_the_committed_transmission_record_has_its_provenance():
    record = acceptance.independent_transmission()
    assert 0 < record["transmittance_percent"] < 100
    assert 0 < record["uncertainty_percent"] < 5
    assert record["wavelength_nm"] == 520.0
    for key in ("graph_url", "graph_sha256", "page_url"):
        assert record["source"][key]
    assert record["how_read"] and record["caveats"]
