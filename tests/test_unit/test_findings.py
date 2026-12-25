"""Tests for the table of every check by cause (#101)."""

import json

import pytest

from phantom_tools.site import reproduction_findings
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


NO_RIMS = {"within_tolerance": True}


def test_only_a_run_with_what_the_paper_states_explains_a_fail():
    def category(tables, elsewhere):
        return findings.category_of("check", tables, elsewhere, NO_RIMS)

    assert category(_tables(True, False, False), []) == findings.PASSES
    assert category(_tables(False, True, False), []) == findings.STATED
    # Passing with something assumed is a test, not an explanation
    assert category(_tables(False, False, True), ["a run"]) == findings.TESTED
    assert category(_tables(False, False, False), []) == findings.UNEXPLAINED
    # Dichroic 2 is stated, its place is not: one place that fails, and nothing is explained
    tables = _tables(False, True, False)
    tables[findings.DICHROIC_2_VARIANTS[1]]["check"]["passed"] = False
    assert category(tables, ["a run"]) == findings.TESTED


def test_the_rim_test_counts_only_for_the_l_s_that_was_traced():
    def category(check, rims):
        tables = {key: {check: rows["check"]} for key, rows in _tables(False, False, False).items()}
        return findings.category_of(check, tables, [], rims)

    assert category(findings.FIG_5B_TRACED, NO_RIMS) == findings.TESTED
    assert category("Fig. 5b Ø38 at 1000 µm, l_s 50 µm", NO_RIMS) == findings.UNEXPLAINED
    assert category(findings.FIG_5B_TRACED, {"within_tolerance": False}) == findings.UNEXPLAINED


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
    """The digitised 87, 90 and 92 % inside Ø38; the rim test counts for l_s 100 µm only (#100;
    #111 traced the others)."""
    rows = {e["check"]: e for e in committed["findings"] if e["check"].startswith("Fig. 5b")}
    for l_s, percent in ((50, 87), (75, 90), (100, 92)):
        entry = rows[f"Fig. 5b Ø38 at 1000 µm, l_s {l_s} µm"]
        assert f"{percent} %" in entry["evidence"]
        expected = findings.TESTED if l_s == 100 else findings.UNEXPLAINED
        assert entry["category"] == expected
    assert "Ø23" in rows[findings.FIG_5B_TRACED]["evidence"]  # what the clear rims get wrong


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
