"""Tests of the paper's text as data (#97): quotes, the audit table, the text against the figures."""

import math

import pytest

from phantom_tools import paper, paper_audit
from phantom_tools.site.reproduction_audit import audit_section


@pytest.fixture(scope="module")
def setup():
    return paper.load_setup()


def test_every_stated_entry_has_a_quote_and_a_section(setup):
    stated = paper_audit.stated_entries(setup)
    assert len(stated) > 50
    assert [path for path, quote, section in stated if not (quote and section)] == []


def test_stated_entries_finds_a_missing_quote():
    node = {
        "good": {"provenance": "stated", "quote": "q", "section": "2.1"},
        "bad": [{"provenance": "stated"}],
        "pair": {"size_provenance": "stated", "size_quote": "q", "size_section": "3.1"},
        "ours": {"provenance": "assumed"},
    }
    assert paper_audit.stated_entries(node) == [
        ("good", "q", "2.1"),
        ("bad.0", None, None),
        ("pair.size", "q", "3.1"),
    ]


def test_quotes_are_short(setup):
    quotes = [quote for _, quote, _ in paper_audit.stated_entries(setup)]
    quotes += [row["quote"] for row in setup["text_results"]]
    assert max(len(quote) for quote in quotes) < 160  # CC BY-NC-ND: short passages only


def test_audit_covers_every_statement_about_the_model(setup):
    rows = paper_audit.audit_rows(setup)
    assert all(row["quote"] and row["section"] and row["reproduction"] for row in rows)
    listed = [row["entry"] for row in setup["audit"]["rows"]]
    assert len(listed) == len(set(listed))
    model = {key: setup[key] for key in ("monte_carlo", "collection_path")}
    stated = {path for path, _, _ in paper_audit.stated_entries(model)}
    assert stated - set(listed) == set()


def test_the_paper_uses_the_square_cathodes_area(setup):
    # "approximately 14 times larger": Ø21 over 5 x 5 mm, not over the Ø5 disc we model
    path = setup["collection_path"]
    width_mm, height_mm = path["detector"]["photocathode_mm"]["value"]
    disc_mm = path["detector"]["photocathode_modelled_diameter_mm"]["value"]
    hc125_mm2 = math.pi / 4 * path["alternative_detector"]["photocathode_diameter_mm"]["value"] ** 2
    assert hc125_mm2 / (width_mm * height_mm) == pytest.approx(13.9, abs=0.05)
    assert hc125_mm2 / (math.pi / 4 * disc_mm**2) == pytest.approx(17.6, abs=0.05)


def test_text_against_the_digitised_figures(setup):
    rows = {
        row["id"]: row for row in paper_audit.text_against_figures(setup, paper.load_digitised())
    }
    assert set(rows) == {result["id"] for result in setup["text_results"]}
    # Fig. 5b by hand: 82 -> 92 % at l_s 100 and 73 -> 87 % at l_s 50, each reading +-2 points
    lowest, highest = rows["gain_23_to_38_deep_lowest"], rows["gain_23_to_38_deep_highest"]
    assert lowest["figure_value"] == pytest.approx(100 * (92 / 82 - 1))
    assert lowest["figure_high"] == pytest.approx(100 * (94 / 80 - 1))
    assert highest["figure_value"] == pytest.approx(100 * (87 / 73 - 1))
    assert lowest["outcome"] == highest["outcome"] == "conflict"
    # 67 -> 58 %: under 10 in points, over 10 % relative to the start
    assert rows["optimised_fall_points"]["outcome"] == "agrees"
    assert rows["optimised_fall_relative"]["figure_value"] == pytest.approx(13.43, abs=0.01)
    assert rows["optimised_fall_relative"]["outcome"] == "within reading error"


def test_gains_from_the_reproductions_results():
    curve = {"depth_um": 1000.0, "diameters_mm": [23.0, 38.0], "fraction_of_oba": [0.8, 1.0]}
    results = {"fig_5b": [curve, {**curve, "depth_um": 0.0}]}
    assert paper_audit.gains_23_to_38(results, 1000) == [pytest.approx(25.0)]


def test_audit_section_shows_differences_and_the_conflict(setup):
    curve = {"depth_um": 1000.0, "diameters_mm": [23.0, 38.0], "fraction_of_oba": [0.8, 1.0]}
    html = audit_section(setup, paper.load_digitised(), {"fig_5b": [curve]})
    assert "5 mm x 5 mm" in html.split("<details")[0]  # not collapsed
    assert "20–32 %" in html and "12–19 %" in html
