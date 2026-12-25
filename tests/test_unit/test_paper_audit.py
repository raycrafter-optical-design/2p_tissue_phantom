"""Tests of the paper's text as data (#97): quotes, the audit table, the text against the figures."""

import json
import math
import os
import re
from pathlib import Path

import pytest

from phantom_tools import paper, paper_audit
from phantom_tools.site.reproduction_audit import audit_section, reproduction_values

# The paper's plain text is not in the repository (CC BY-NC-ND)
FULL_TEXT = Path(
    os.environ.get(
        "ZINTER_LEVENE_FULLTEXT",
        Path.home() / "UCL Dropbox/Rob Campbell/work/Projects/2026_RayCrafter"
        "/Claude_collection_path_challenge/zinter_levene_2011_fulltext_PMC3482884.txt",
    )
)


@pytest.fixture(scope="module")
def setup():
    return paper.load_setup()


@pytest.fixture(scope="module")
def audit():
    return paper.load_audit()


@pytest.fixture(scope="module")
def values():
    results = paper.PAPER_DIRECTORY.parent / "reproduction/results/zinter_levene_full.json"
    return reproduction_values(json.loads(results.read_text()))


def quotes_below(node: object) -> list[tuple[str, str]]:
    """Every (quote, section) pair in the paper's JSON."""
    found = []
    if isinstance(node, dict):
        for key, child in node.items():
            if key == "quote" or key.endswith("_quote"):
                found.append((child, node[key.removesuffix("quote") + "section"]))
            found += quotes_below(child)
    elif isinstance(node, list):
        for child in node:
            found += quotes_below(child)
    return found


def text_of_section(full_text: str, section: str) -> str:
    """A numbered section, or a figure's caption ("Fig. 3 caption"), of the plain text."""
    if section.endswith(" caption"):
        label = re.escape(section.removesuffix(" caption"))
        return re.search(rf"^\[FIG\] {label}[A-Z].*$", full_text, re.MULTILINE).group()
    heading = re.search(rf"^## {re.escape(section)}\b", full_text, re.MULTILINE)
    # A table's title inside a section also starts with "## ", but has no number
    return re.split(r"\n## (?=\d)", full_text[heading.start() :])[0]


def misplaced_quotes(full_text: str, quotes: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The quotes that are not verbatim in the section they name."""
    return [
        (quote, section)
        for quote, section in quotes
        # the plain text loses superscripts; ours restores this one
        if quote.replace("10⁵", "105") not in text_of_section(full_text, section)
    ]


def test_misplaced_quotes_finds_a_wrong_quote_and_a_wrong_section():
    text = "## 2.1 Methods\nAbsorption was ignored.\n\n[FIG] Fig. 3Unfolded path.\n## 2.2 Design\nx"
    good = [("Absorption was ignored", "2.1"), ("Unfolded path", "Fig. 3 caption")]
    wrong = [("Absorption was modelled", "2.1"), ("Absorption was ignored", "2.2")]
    assert misplaced_quotes(text, good + wrong) == wrong


@pytest.mark.skipif(not FULL_TEXT.exists(), reason="the paper's text is not on this machine")
def test_every_quote_is_verbatim_in_its_section(setup, audit):
    quotes = quotes_below(setup) + quotes_below(audit)
    from_images = [pair for pair in quotes if "read from the image" in pair[1]]
    assert from_images == [("Dichroic 2", "Fig. 3b (label, read from the image)")]
    in_text = [pair for pair in quotes if pair not in from_images]
    assert len(in_text) > 60
    assert misplaced_quotes(FULL_TEXT.read_text(encoding="utf-8"), in_text) == []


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


def test_quotes_are_short(setup, audit):
    quotes = [quote for _, quote, _ in paper_audit.stated_entries(setup)]
    quotes += [row["quote"] for row in audit["text_results"]]
    assert max(len(quote) for quote in quotes) < 160  # CC BY-NC-ND: short passages only


def test_audit_covers_every_statement_about_the_model(setup, audit, values):
    rows = paper_audit.audit_rows(setup, audit, values)
    assert all(row["quote"] and row["section"] and row["reproduction"] for row in rows)
    listed = [row["entry"] for row in audit["rows"]]
    assert len(listed) == len(set(listed))
    bench = ("phantom_recipe", "table_1")  # the real phantoms, not the model
    model = {key: value for key, value in setup.items() if key not in bench}
    stated = {path for path, _, _ in paper_audit.stated_entries(model)}
    # The Optimised path's aperture is Dichroic 1's, which has its own rows
    dichroic_1 = {f"configurations.list.0.aperture_{name}" for name in ("diameter", "position")}
    assert stated - set(listed) == dichroic_1


def test_same_rows_hold_the_papers_numbers(setup, audit, values):
    """The design's own numbers, where a row says "same", are the stated ones."""
    path = setup["collection_path"]
    for name, entry in {
        "dichroic": path["dichroic_1"]["centre_from_oba_mm"],
        "dichroic_mm": path["dichroic_1"]["clear_aperture_diameter_mm"],
        "lens_1_plano": path["lens_1"]["plano_from_oba_mm"],
        "lens_1_diameter_mm": path["lens_1"]["diameter_mm"],
        "lens_1_to_lens_2": path["lens_1_convex_to_lens_2_convex_mm"],
        "lens_2_to_photocathode": path["lens_2_plano_to_photocathode_mm"],
        "photocathode": path["photocathode_from_oba_mm"],
        "hc125_cathode_mm": path["alternative_detector"]["photocathode_diameter_mm"],
        "acceptance_deg": path["detector"]["angular_acceptance_deg"],
    }.items():
        assert float(values[name]) == pytest.approx(entry["value"], abs=0.005)
    assert values["depths_um"] == "0–1200, every 25"
    assert values["cathode_area_lost_percent"] == "21"


def test_the_paper_uses_the_square_cathodes_area(setup):
    # "approximately 14 times larger": Ø21 over 5 x 5 mm, not over the Ø5 disc we model
    path = setup["collection_path"]
    width_mm, height_mm = path["detector"]["photocathode_mm"]["value"]
    disc_mm = path["detector"]["photocathode_modelled_diameter_mm"]["value"]
    hc125_mm2 = math.pi / 4 * path["alternative_detector"]["photocathode_diameter_mm"]["value"] ** 2
    assert hc125_mm2 / (width_mm * height_mm) == pytest.approx(13.9, abs=0.05)
    assert hc125_mm2 / (math.pi / 4 * disc_mm**2) == pytest.approx(17.6, abs=0.05)


def test_text_against_the_digitised_figures(audit):
    rows = {
        row["id"]: row for row in paper_audit.text_against_figures(audit, paper.load_digitised())
    }
    assert set(rows) == {result["id"] for result in audit["text_results"]}
    # Fig. 5b by hand: 82 -> 92 % at l_s 100 and 73 -> 87 % at l_s 50, each reading +-2 points
    lowest, highest = rows["gain_23_to_38_deep_lowest"], rows["gain_23_to_38_deep_highest"]
    assert lowest["figure_value"] == pytest.approx(100 * (92 / 82 - 1))
    assert lowest["figure_high"] == pytest.approx(100 * (94 / 80 - 1))
    assert highest["figure_value"] == pytest.approx(100 * (87 / 73 - 1))
    assert lowest["outcome"] == highest["outcome"] == "conflict"
    assert rows["gain_23_to_38_deep_lowest_points"]["figure_value"] == pytest.approx(10)
    assert rows["gain_23_to_38_deep_highest_points"]["figure_high"] == pytest.approx(18)
    # 67 -> 58 %: under 10 in points, over 10 % relative to the start
    assert rows["optimised_fall_points"]["outcome"] == "agrees"
    assert rows["optimised_fall_relative"]["figure_value"] == pytest.approx(13.43, abs=0.01)
    assert rows["optimised_fall_relative"]["outcome"] == "within reading error"


def test_gains_from_the_reproductions_results():
    curve = {"depth_um": 1000.0, "diameters_mm": [23.0, 38.0], "fraction_of_oba": [0.8, 1.0]}
    results = {"fig_5b": [curve, {**curve, "depth_um": 0.0}]}
    assert paper_audit.gains_23_to_38(results, 1000) == [pytest.approx(25.0)]
    assert paper_audit.gains_23_to_38(results, 1000, in_points=True) == [pytest.approx(20.0)]


def test_audit_section_shows_differences_and_the_conflict(setup, audit):
    results = {
        "fig_5b": [
            {"depth_um": 1000.0, "diameters_mm": [23.0, 38.0], "fraction_of_oba": [0.8, 1.0]}
        ],
        "depths_um": [0.0, 25.0],
        "runs": [{"photons": [8]}],
        "replicates": 4,
        "photons_requested_per_depth": 5,
    }
    checks = [
        {"check": "Fig. 5b Ø38", "passed": False},
        {"check": "Fig. 5b Ø38, another", "passed": True},
        {"check": "Fig. 6b OBA", "passed": False},
    ]
    html = audit_section(setup, audit, paper.load_digitised(), results, checks)
    assert "25.4 mm x 36 mm" in html.split("<details")[0]  # Dichroic 2, left out: not collapsed
    assert "5 mm x 5 mm" in html.split("<details")[1]  # the square photocathode: the same
    assert "20–32 %" in html and "12–19 %" in html and "10–14 points" in html
    assert "failing Fig. 5b checks (1)" in html
