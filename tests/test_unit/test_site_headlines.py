"""Tests for the reproduction's headline findings (the first section of its page)."""

import json

import pytest

from phantom_tools.paper import load_digitised
from phantom_tools.site import reproduction_headlines as headlines
from reproduction import acceptance, findings


@pytest.fixture(scope="module")
def content():
    return json.loads(findings.FINDINGS_FILE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def coated_rows():
    results_file = findings.FINDINGS_FILE.parent / "zinter_levene_full.json"
    results = json.loads(results_file.read_text(encoding="utf-8"))
    return acceptance.coated_rows(results, load_digitised())


def test_every_check_is_in_one_group_and_the_groups_hold_all_of_them(content):
    groups = headlines.grouped(content)

    assert sum(len(entries) for entries in groups.values()) == len(content["findings"])
    assert set(groups) == set(headlines.GROUP_LABELS)
    assert all(groups.values())
    # The checks on the light reaching the objective are the ones that name the OFA
    assert all("OFA" in e["check"] for e in groups[headlines.REACHING_OBJECTIVE])
    assert all(e["check"].startswith("Fig. 5b") for e in groups[headlines.ANGLES])


def test_the_headline_counts_are_the_files_counts(content, coated_rows):
    numbers = headlines.numbers(content, coated_rows)

    assert numbers["passing"] + numbers["failing"] == numbers["total"] == 30
    assert numbers["passing"] == sum(e["category"] == findings.PASSES for e in content["findings"])
    assert sum(content["counts"].values()) == numbers["total"]
    assert numbers["offsets_coated_passing"] <= numbers["offsets_failing"]
    # The sentences under "What we reproduced" are written for these outcomes: if a rerun
    # changes one, the wording must be rewritten by hand, and this test says so.
    assert numbers["reaching_passing"] == numbers["reaching_total"]
    assert numbers["shape_passing"] == numbers["shape_total"]
    assert numbers["offsets_coated_passing"] == numbers["offsets_failing"]
    assert numbers["angles_passing"] == 0


def test_the_section_states_the_fails_and_never_calls_the_coated_rows_the_verdict(
    content, coated_rows
):
    numbers = headlines.numbers(content, coated_rows)
    html = headlines.headline_section(content, coated_rows, "597dc8550c")

    assert (
        f"{numbers['passing']} of {numbers['total']} checks pass and {numbers['failing']} fail"
        in html
    )
    assert "What we did not reproduce" in html and "Unexplained" in html
    assert "not in the verdict" in html
    assert html.index("What we reproduced") < html.index("What we did not reproduce")


def test_a_group_that_stops_passing_is_shown_as_failing(content, coated_rows):
    altered = json.loads(json.dumps(content))
    entry = next(e for e in altered["findings"] if "OFA" in e["check"])
    entry["category"] = findings.UNEXPLAINED
    altered["counts"][findings.PASSES] -= 1
    altered["counts"][findings.UNEXPLAINED] += 1

    rows = headlines.group_rows(headlines.numbers(altered, coated_rows))

    assert "FAIL" in rows[0][1] and "1 unexplained" in rows[0][3]
    items = headlines.reproduced_items(headlines.numbers(altered, coated_rows))
    assert "6 of 7 checks pass" in items[0]


def test_coated_rows_that_do_not_match_the_checks_are_refused(content):
    with pytest.raises(ValueError, match="coated rows"):
        headlines.numbers(content, [])
