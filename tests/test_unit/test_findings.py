"""Tests for the table of every check by cause (#101)."""

import json

import pytest

from phantom_tools.site import reproduction_findings
from phantom_tools.zemax.z3_fig5b import OUTPUT_FOLDER
from reproduction import findings
from reproduction import reproduce_zinter_levene as reproduce


@pytest.fixture(scope="module")
def committed():
    return json.loads(findings.FINDINGS_FILE.read_text(encoding="utf-8"))


def _tables(verdict: bool, dichroic_2: bool, assumed: bool) -> dict:
    """One made-up check's verdicts, under one focus setting."""
    row = lambda passed: {"passed": passed}  # noqa: E731
    return {
        findings.VERDICT_VARIANT: {"check": row(verdict)},
        "square_window": {"check": row(assumed)},
        **{key: {"check": row(dichroic_2)} for key in findings.DICHROIC_2_VARIANTS},
    }


def test_only_a_run_with_what_the_paper_states_explains_a_fail():
    def category(tables, elsewhere):
        return findings.category_of("check", tables, elsewhere)

    assert category(_tables(True, False, False), []) == findings.PASSES
    assert category(_tables(False, True, False), []) == findings.STATED
    # Passing with something assumed is a test, not an explanation
    assert category(_tables(False, False, True), ["a run"]) == findings.TESTED
    assert category(_tables(False, False, False), []) == findings.UNEXPLAINED
    # Dichroic 2 is stated, its place is not: one place that fails, and nothing is explained
    tables = _tables(False, True, False)
    tables[findings.DICHROIC_2_VARIANTS[1]]["check"]["passed"] = False
    assert category(tables, ["a run"]) == findings.TESTED


def test_the_rim_test_of_fig_5b_stops_if_its_outcome_changes():
    """The three checks are unexplained because clear rims match Ø38 only (Rob, 2026-12-25)."""
    lengths = json.loads((OUTPUT_FOLDER / "lengths.json").read_text(encoding="utf-8"))["lengths"]
    found = findings.fig_5b_rims_by_length(lengths)
    assert set(found) == {"50", "75", "100"}
    assert found["100"]["Ø38"]["zemax"] == pytest.approx(91.9, abs=0.05)
    assert found["100"]["Ø23"]["paper"] == 82

    for entry in lengths:  # a paper that clear rims match at every circle
        curve = entry["curves"]["in_oba"]
        for point in entry["paper_digitised"]:
            diameter = {0.0: 17.1, 2.9: 23.0, 10.0: 38.0}.get(point["theta_f_deg"])
            if diameter:
                index = entry["diameters_mm"].index(diameter)
                point["share_percent"] = 100 * curve["share_of_oba"][index]
    with pytest.raises(ValueError, match="another outcome"):
        findings.fig_5b_rims_by_length(lengths)


def test_every_check_is_in_one_category(committed):
    assert len(committed["findings"]) == 30
    assert sum(committed["counts"].values()) == 30
    verdict = next(
        v
        for v in committed["variants"]
        if (v["key"], v["focus"]) == (findings.VERDICT_VARIANT, "in_focus")
    )
    assert committed["counts"][findings.PASSES] == 30 - verdict["fails"]


def test_every_run_is_at_one_raycrafter_commit(committed):
    assert len(committed["raycrafter_pins"]) == 1


def test_fig_5b_rows_quote_their_own_digitised_value(committed):
    """The digitised 87, 90 and 92 % inside Ø38, and what clear rims get wrong at each l_s."""
    rows = {e["check"]: e for e in committed["findings"] if e["check"].startswith("Fig. 5b")}
    for l_s, percent in ((50, 87), (75, 90), (100, 92)):
        entry = rows[f"Fig. 5b Ø38 at 1000 µm, l_s {l_s} µm"]
        assert f"{percent} %" in entry["evidence"]
        assert entry["category"] == findings.UNEXPLAINED
        assert "Ø23" in entry["evidence"] and "do not count as a cause" in entry["evidence"]
        assert entry["issues"] == [100, 111]
    assert committed["counts"] == {
        findings.PASSES: 21, findings.STATED: 0, findings.TESTED: 3, findings.UNEXPLAINED: 6,
    }  # fmt: skip


def test_what_rests_on_the_reading_of_the_coatings(committed):
    resting = [e for e in committed["findings"] if e["rests_on_every_face_coated"]]
    assert len(resting) == committed["passing_resting_on_every_face_coated"] == 8
    assert all(e["category"] == findings.PASSES for e in resting)
    assert committed["outer_faces"]["fails_square"] == 17
    text = findings.coatings_condition(committed)
    assert "8 of the 21" in text and "this reproduction's reading" in text


def test_the_lens_turned_round_has_the_verdicts_losses(committed):
    """Not the closest run, which has no surface losses."""
    turned = committed["lens_2_turned"]
    closest = committed["closest_runs"]["Fig. 6c Lens 2 only"]
    assert not turned["passed"]
    assert abs(turned["worst_difference_points"]) > abs(closest["worst_difference_points"])


def test_every_failing_category_says_fails(committed):
    html = reproduction_findings.category_tally(committed)
    assert html.count("fails:") == len(findings.CATEGORIES) - 1


def test_the_count_table_has_every_run(committed):
    rows = findings.count_rows(committed["variants"])[1:]
    assert len(rows) == len(findings.VARIANTS) == len(committed["variants"]) / 2
    assert all(row[0].startswith(("Disc", "Square")) for row in rows)


def test_readme_block_regenerates_from_the_committed_json(committed):
    text = reproduce.README.read_text()
    block = text.split("<!-- findings:start -->\n")[1].split("\n<!-- findings:end -->")[0]
    assert block == findings.markdown(committed)


def test_page_tables_name_the_assumed_window(committed):
    html = reproduction_findings.cathode_table(committed, "in_focus")
    assert "assumed here" in html and "(the verdict)" in html
    assert "(the verdict)" not in reproduction_findings.cathode_table(committed, "patent_wd")


def test_the_count_table_names_the_worse_runs_it_leaves_out(committed):
    verdict_fails = 30 - committed["counts"][findings.PASSES]
    assert committed["worse_runs"]
    assert all(each["fails"] > verdict_fails for each in committed["worse_runs"])
    assert "Lens 2 only" in findings.count_table_note(committed)
