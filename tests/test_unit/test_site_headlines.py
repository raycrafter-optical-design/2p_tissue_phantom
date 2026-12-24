"""Tests for the reproduction's headline findings (the first section of its page): each sentence
that states an outcome must stop the build when the files no longer support it."""

import copy
import json

import pytest

from phantom_tools.paper import load_digitised
from phantom_tools.site import reproduction_headlines as headlines
from phantom_tools.site.pages_reproduction import Z3_FULL_COMPARISON
from reproduction import acceptance, findings

ROOT = findings.FINDINGS_FILE.parents[2]


@pytest.fixture(scope="module")
def committed():
    """What the pages pass to the headline text, read from the committed files."""
    results_file = findings.FINDINGS_FILE.parent / "zinter_levene_full.json"
    results = json.loads(results_file.read_text(encoding="utf-8"))
    return {
        "content": json.loads(findings.FINDINGS_FILE.read_text(encoding="utf-8")),
        "coated_rows": acceptance.coated_rows(results, load_digitised()),
        "results": results,
        "manufacturer_percent": acceptance.independent_transmission()["transmittance_percent"],
        "z3": json.loads((ROOT / Z3_FULL_COMPARISON).read_text(encoding="utf-8")),
    }


def _numbers(inputs: dict) -> dict:
    return headlines.numbers(
        inputs["content"],
        inputs["coated_rows"],
        inputs["results"]["objective_transmission"],
        inputs["manufacturer_percent"],
        inputs["z3"],
    )


def _variant(content: dict, key: str, focus: str = "in_focus") -> dict:
    return next(v for v in content["variants"] if (v["key"], v["focus"]) == (key, focus))


def test_every_check_is_in_one_group_and_the_groups_hold_all_of_them(committed):
    groups = headlines.grouped(committed["content"])

    assert sum(len(entries) for entries in groups.values()) == 30
    assert set(groups) == set(headlines.GROUP_LABELS)
    assert all(groups.values())
    assert all("OFA" in e["check"] for e in groups[headlines.REACHING_OBJECTIVE])
    assert all(e["check"].startswith("Fig. 5b") for e in groups[headlines.ANGLES])


def test_the_limit_quoted_is_the_acceptance_tolerance(committed):
    verdict = _variant(committed["content"], findings.VERDICT_VARIANT)["checks"]

    assert verdict[headlines.LENS_2_ONLY]["tolerance"] == (
        f"±{headlines.LAYOUT_LIMIT_POINTS:g} points"
    )


def test_the_headline_counts_are_the_files_counts(committed):
    numbers = _numbers(committed)
    content = committed["content"]

    assert numbers["passing"] + numbers["failing"] == numbers["total"] == 30
    assert numbers["passing"] == sum(e["category"] == findings.PASSES for e in content["findings"])
    assert numbers["fails_patent_wd"] == _variant(content, "disc", "patent_wd")["fails"]


def test_the_section_leads_with_the_fail_and_keeps_its_caveats(committed):
    html = headlines.headline_section(**committed)
    numbers = _numbers(committed)

    assert html.index("FAIL") < html.index("Matches the paper")
    assert f"{numbers['passing']} of 30 checks pass and {numbers['failing']} fail" in html
    assert html.index("Matches the paper") < html.index("Does not match")
    # The coated checks are never shown as passes of the verdict
    assert "these checks fail in the verdict" in html
    for caveat in (
        "which is how we read the paper",
        "With only the outer surfaces coated they fail again",
        "digitised",
        "or more in every full run",
        "not all three do",
        "at normal incidence",
        "of them rest on it",
        "neither that distance nor the mirror's aperture",
        "were not traced in Zemax",
        "Waiting for Rob",
    ):
        assert caveat in html, caveat


def _altered(committed: dict, change) -> dict:
    inputs = copy.deepcopy(committed)
    change(inputs)
    return inputs


def _fail(check: str, key: str, focus: str = "in_focus"):
    def change(inputs):
        _variant(inputs["content"], key, focus)["checks"][check]["passed"] = False

    return change


def _pass(check: str, key: str, focus: str = "in_focus"):
    def change(inputs):
        _variant(inputs["content"], key, focus)["checks"][check]["passed"] = True

    return change


def _set_category(name_part: str, category: str):
    def change(inputs):
        entry = next(e for e in inputs["content"]["findings"] if name_part in e["check"])
        entry["category"] = category

    return change


def _closest(check: str, **values):
    def change(inputs):
        inputs["content"]["closest_runs"][check].update(values)

    return change


def _coated_row_fails(inputs):
    row = next(r for r in inputs["coated_rows"] if r["check"].startswith("Fig. 6b OBA ("))
    row["passed"] = False


def _z3_fails(inputs):
    inputs["z3"]["status"] = "FAIL"


def _z3_traces_another_layout(inputs):
    inputs["z3"]["points"]["hc125/0"] = {}


def _clear_rims_fit_the_narrow_circle(inputs):
    rim = inputs["content"]["fig_5b_rim_test"]
    rim["clear_rims_23"] = rim["paper_digitised_23"]


def _clear_rims_miss(inputs):
    inputs["content"]["fig_5b_rim_test"]["within_tolerance"] = False


def _verdict_difference(check: str, points: float):
    def change(inputs):
        _variant(inputs["content"], "disc")["checks"][check]["worst_difference_points"] = points

    return change


def _optimised_falls(inputs):
    row = _variant(inputs["content"], "disc")["checks"][headlines.FALL]
    row["detail"] = "model 67.0 -> 58.0 %, fall 13.4 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 %"


BEST_DICHROIC = "square_stated_dichroic_2_99_8mm"
OTHER_DICHROIC = "square_stated_dichroic_2_131_2mm"

STALE = {
    "the light reaching the objective stops matching": _set_category("OFA", findings.UNEXPLAINED),
    "the shape with depth stops matching": _set_category("OBA peaks", findings.UNEXPLAINED),
    "a coated offset fails": _coated_row_fails,
    "a Fig. 5b check passes": _set_category("Fig. 5b", findings.PASSES),
    "clear rims fit the narrower circle": _clear_rims_fit_the_narrow_circle,
    "a fifth layout fails": _fail("Fig. 6c No lenses", "disc"),
    "Lens 2 only's closest run passes": _closest(headlines.LENS_2_ONLY, passed=True),
    "Lens 2 only's closest run is far out": _closest(
        headlines.LENS_2_ONLY, worst_difference_points=-9.0
    ),
    "Lens 2 only's closest run is another design": _closest(headlines.LENS_2_ONLY, run="Disc"),
    "HC125's closest run assumes nothing": _closest(headlines.HC125, run="Disc, stated coatings"),
    "HC125 passes in a full run": _closest(headlines.HC125, passed=True),
    "the ranking passes": _pass(headlines.ORDERING, "disc"),
    "our Optimised falls": _optimised_falls,
    "the second dichroic no longer fixes all three": _fail(headlines.OPTIMISED, BEST_DICHROIC),
    "the patent working distance passes all three": _pass(
        headlines.OPTIMISED, BEST_DICHROIC, "patent_wd"
    ),
    "Lens 2 only is no longer unexplained": _set_category("Fig. 6c Lens 2 only", findings.TESTED),
    "Optimised is no longer only tested": _set_category("Fig. 6c Optimised", findings.STATED),
    "Lens 2 only misses narrowly": _verdict_difference(headlines.LENS_2_ONLY, 7.0),
    "Lens 2 only is below the paper": _verdict_difference(headlines.LENS_2_ONLY, -20.0),
    "Optimised misses by a wide margin": _verdict_difference(headlines.OPTIMISED, -30.0),
    "clear rims miss the paper's Ø38 value": _clear_rims_miss,
    "Z3 fails": _z3_fails,
    "Z3 traces another layout": _z3_traces_another_layout,
}


@pytest.mark.parametrize("change", STALE.values(), ids=STALE.keys())
def test_a_sentence_the_files_no_longer_support_stops_the_build(committed, change):
    with pytest.raises(ValueError, match="out of date"):
        _numbers(_altered(committed, change))


def test_another_place_fixing_all_three_stops_the_build(committed):
    def change(inputs):
        variant = _variant(inputs["content"], OTHER_DICHROIC)
        for check in (headlines.OPTIMISED, headlines.LENS_1_ONLY, headlines.FALL):
            variant["checks"][check]["passed"] = True
        variant["fails"] = 99  # still not the best place

    with pytest.raises(ValueError, match="other places"):
        _numbers(_altered(committed, change))


def test_coated_rows_that_do_not_match_the_checks_are_refused(committed):
    with pytest.raises(ValueError, match="coated rows"):
        _numbers(_altered(committed, lambda inputs: inputs["coated_rows"].clear()))


def test_the_landing_page_has_the_same_three_findings(committed):
    items = headlines.landing_items(**committed)

    assert len(items) == 4
    assert "ranking" in items[0] and "too high" in items[0] and "of their value" not in items[0]
    assert "not in the verdict" in items[2] and "our reading" in items[2]
    assert "unexplained" in items[3] and "HC125 was not traced in Zemax" in items[3]


def test_the_ranking_sentence_names_each_layout_with_its_own_depths():
    above = headlines._wrong_pairs(
        "0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125"
    )

    assert above == {"HC125": [0, 200], "Lens 2 only": [200]}
