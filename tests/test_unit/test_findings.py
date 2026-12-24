"""Tests for the table of every check by cause (#101)."""

import json

import pytest

from phantom_tools.site import reproduction_findings
from reproduction import findings
from reproduction import reproduce_zinter_levene as reproduce


@pytest.fixture(scope="module")
def committed():
    return json.loads(findings.FINDINGS_FILE.read_text(encoding="utf-8"))


def _tables(verdict: bool, stated: bool, assumed: bool) -> dict:
    """One made-up check's verdicts, under one focus setting."""
    row = lambda passed: {"passed": passed}  # noqa: E731
    return {
        findings.VERDICT_VARIANT: {"check": row(verdict)},
        findings.STATED_VARIANT: {"check": row(stated)},
        "square_window": {"check": row(assumed)},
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


def test_the_rim_test_counts_for_fig_5b_only():
    tables = _tables(False, False, False)
    tables = {key: {"Fig. 5b x": rows["check"]} for key, rows in tables.items()}
    assert findings.category_of("Fig. 5b x", tables, [], NO_RIMS) == findings.TESTED
    failed = {"within_tolerance": False}
    assert findings.category_of("Fig. 5b x", tables, [], failed) == findings.UNEXPLAINED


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


def test_fig_5b_is_never_called_explained(committed):
    """#100 showed that clear rims can make the tail, for l_s 100 only."""
    rows = [each for each in committed["findings"] if each["check"].startswith("Fig. 5b")]
    assert len(rows) == 3
    assert {each["category"] for each in rows} == {findings.TESTED}
    assert sum("not traced" in each["evidence"] for each in rows) == 2


def test_readme_block_regenerates_from_the_committed_json(committed):
    text = reproduce.README.read_text()
    block = text.split("<!-- findings:start -->\n")[1].split("\n<!-- findings:end -->")[0]
    assert block == findings.markdown(committed)


def test_page_tables_name_the_assumed_window(committed):
    html = reproduction_findings.cathode_table(committed, "in_focus")
    assert "our assumption" in html and "(the verdict)" in html
    assert "(the verdict)" not in reproduction_findings.cathode_table(committed, "patent_wd")
