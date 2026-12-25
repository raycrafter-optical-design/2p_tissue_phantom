"""Tests of the site builder (phantom_tools/site): the log parser, the Markdown and HTML helpers,
the evaluation snapshot reader, the link checker and the small calculations behind the pages."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from phantom_tools.site.decision_log import (
    cite,
    find_entry,
    first_sentence,
    load_log,
    markdown_blocks_to_html,
    parse_log,
)
from phantom_tools.site.evaluation_snapshot import read_page
from phantom_tools.site.frame import callout, inline_markdown
from phantom_tools.site.link_check import broken_links
from phantom_tools.site.pages_paths import dll_system_passes, z2_disagreements, z3_worst
from phantom_tools.site.pages_sample import worst_ratio, z1_grid_rows
from phantom_tools.site.pages_user_designs import (
    follow_up_verdict,
    load_results,
    relative_fall,
    summary_rows,
)
from phantom_tools.site.raycrafter_commits import commit_date, long_date, results_text

LOG = """# Decision log

Preamble, ignored.

## 2026-12-07: Tolerances (proposed, awaiting Rob)
**Decision:** use these tolerances:
- three points for Fig. 5a, which is
  wrapped;
- six for Fig. 6c.
**Why:** the paper's spread.

## 2026-12-08: Focus (decided, Rob)
**Decision:** in focus on the emitter (see #45 and raycrafter#316).

## 2026-12-08: A run result
**Decision:** run 20261208 is the reference.
"""


# ---------------------------------------------------------------- decision log


def test_parse_log_reads_every_entry_and_its_status():
    entries = parse_log(LOG)
    assert [entry.title for entry in entries] == [
        "Tolerances (proposed, awaiting Rob)",
        "Focus (decided, Rob)",
        "A run result",
    ]
    assert [entry.status for entry in entries] == ["proposed", "decided (Rob)", "logged"]
    assert entries[0].body.startswith("**Decision:**")
    assert entries[2].anchor == "log-2026-12-08-a-run-result"


def test_find_entry_is_unique_or_raises():
    entries = parse_log(LOG)
    assert find_entry(entries, "focus").date == "2026-12-08"
    with pytest.raises(KeyError):
        find_entry(entries, "no such entry")
    with pytest.raises(KeyError):
        find_entry(entries, "2026")  # matches no title: dates are not in titles
    with pytest.raises(KeyError):
        find_entry(entries, "o")  # matches several


def test_cite_names_the_entry_and_links_only_to_the_log():
    entries = parse_log(LOG.replace("Focus (decided, Rob)", "Focus (#45, decided, Rob)"))
    html = cite(entries, "Focus")
    assert "Focus (#45, decided, Rob)" in html or "Focus" in html
    assert 'blob/main/log.md"' in html
    assert html.count("<a ") == 1  # the #45 inside the entry's title is not linked


def test_markdown_blocks_make_paragraphs_and_lists():
    html = markdown_blocks_to_html(parse_log(LOG)[0].body)
    assert html.count("<ul>") == 1 and html.count("<li>") == 2
    assert "<li>three points for Fig. 5a, which is wrapped;</li>" in html
    assert "<p><strong>Why:</strong> the paper&#x27;s spread.</p>" in html


def test_first_sentence_skips_abbreviations_and_parentheses():
    body = "**Decision:** ±3 points for Figs 5a and 6b, and ±6 for Fig. 6c (a; b). Then more."
    assert first_sentence(body) == "±3 points for Figs 5a and 6b, and ±6 for Fig. 6c (a; b)."
    long_body = "word " * 100
    summary = first_sentence(long_body, maximum_length=50)
    assert summary.endswith(" ...") and len(summary) <= 54


# ---------------------------------------------------------------- HTML helpers


def test_inline_markdown_code_bold_and_issue_links():
    html = inline_markdown("**bold** `code #12` see #45 and raycrafter#316 <x>")
    assert "<strong>bold</strong>" in html
    assert "<code>code #12</code>" in html  # not linked inside code
    assert "/2p_tissue_phantom/issues/45" in html
    assert "/raycrafter/issues/316" in html
    assert "&lt;x&gt;" in html
    assert "<a " not in inline_markdown("see #45", link_issues=False)


@pytest.mark.parametrize("text", ["raycrafter#357", "RayCrafter #357", "raycrafter PR #357"])
def test_every_way_of_naming_a_raycrafter_issue_links_to_raycrafter(text):
    html = inline_markdown(f"includes it ({text}), see #45")
    assert '/raycrafter/issues/357">raycrafter#357</a>' in html
    assert html.count("/2p_tissue_phantom/issues/") == 1  # only this repository's own #45


def test_callout_heading_is_html():
    assert '<strong class="h"><a href="x">#1</a></strong>' in callout('<a href="x">#1</a>', "")


# ---------------------------------------------------------------- evaluation snapshot

EVALUATION_PAGE = """<html><body><h1>Lens X at infinity: RayCrafter (dev) against Zemax</h1>
<section><div class="callout"><strong class="h">Not working on this page</strong><ul>
<li><a class="row-link" href="#a">Rays at the image</a>: differs by 20 mm</li>
<li><a href="#b">Footprint</a>: differs by 36 %</li></ul></div></section>
<div class="callout warn"><strong class="h">Something else</strong><ul><li>not this</li></ul></div>
<div class="tally"><div><b style="x">13</b><span>matching</span></div><div><b>1</b><span>partial</span>
</div><div><b>7</b><span>failing</span></div></div></body></html>"""


def test_read_evaluation_page():
    page = read_page(EVALUATION_PAGE)
    assert page["heading"] == "Lens X at infinity: RayCrafter (dev) against Zemax"
    assert page["tally"] == {"matching": 13, "partial": 1, "failing": 7}
    assert page["not_working"] == [
        "Rays at the image: differs by 20 mm",
        "Footprint: differs by 36 %",
    ]


# ---------------------------------------------------------------- link checker


def test_link_checker_finds_missing_files_and_anchors(tmp_path):
    (tmp_path / "figures").mkdir()
    (tmp_path / "figures" / "a.png").write_bytes(b"")
    (tmp_path / "index.html").write_text(
        '<a href="other.html#here">ok</a><a href="other.html#gone">bad anchor</a>'
        '<img src="figures/a.png"><img src="figures/missing.png">'
        '<a href="https://example.org/x">external</a><a href="#top">self</a><p id="top"></p>'
    )
    (tmp_path / "other.html").write_text('<h2 id="here">x</h2>')
    assert broken_links(tmp_path) == [
        "index.html: other.html#gone (no such anchor)",
        "index.html: figures/missing.png (no such file)",
    ]


# ---------------------------------------------------------------- page calculations


def _z1_point(mode, scattering_length, depth, difference, verdict="PASS"):
    fraction = {"difference": difference, "tolerance": 0.005}
    return {
        "mode": mode,
        "scattering_length_um": scattering_length,
        "depth_um": depth,
        "verdict": verdict,
        "fractions": {
            "escape_fraction": fraction,
            # the labelled variant is not in the verdict and must not count
            "ofa_patent_wd_fraction": {"difference": 1.0, "tolerance": 0.005},
        },
        "distributions": {"radius_um": {"ratio_to_tolerance": 0.3}},
    }


def test_z1_worst_ratio_skips_the_variant():
    assert worst_ratio(_z1_point("fresnel", 50, 0, -0.004)) == pytest.approx(
        (0.8, "escape_fraction")
    )
    assert worst_ratio(_z1_point("fresnel", 50, 0, 0.0))[1] == "radius_um"


def test_z1_grid_marks_failures_and_missing_points():
    points_list = [
        _z1_point("fresnel", 50, 0, 0.001),
        _z1_point("fresnel", 50, 400, 0.01, verdict="FAIL"),
        _z1_point("no_fresnel", 50, 0, 0.001),
    ]
    depths, rows = z1_grid_rows(points_list)
    assert depths == [0, 400]
    assert rows[0][3][1] == "cell-bad" and "2.00" in rows[0][3][0]
    assert rows[1][3] == ("not run", "cell-none")


def test_z2_disagreements_and_z3_worst_and_dll():
    comparison = {
        "designs": [
            {"design_name": "A", "disagreements": [{"rays": 2, "raycrafter": "x", "zemax": "y"}]},
            {"design_name": "B", "disagreements": []},
        ]
    }
    assert z2_disagreements(comparison) == ["A: 2 rays, RayCrafter 'x', Zemax 'y'"]
    z3 = {
        "points": {
            "optimised/0": {"places": {"OFA": {"difference": 0.001, "tolerance": 0.005}}},
            "optimised/200": {"places": {"OBA": {"difference": -0.003, "tolerance": 0.006}}},
        }
    }
    assert z3_worst(z3) == pytest.approx((0.5, "optimised/200, OBA"))
    system = dict.fromkeys(
        ["consistency_ok", "near_axis_coma_ok", "reads_f", "reads_n", "focus_at_n_f"], True
    )
    assert dll_system_passes(system)
    assert not dll_system_passes({**system, "consistency_ok": False})


# ---------------------------------------------------------------- user designs


def test_user_designs_results_pending_valid_and_invalid(tmp_path):
    path = tmp_path / "results.json"
    assert load_results(path) is None
    design = {
        "name": "D1",
        "depths_um": [1000, 0],
        "delivered_over_emitted": [0.08, 0.10],
        "delivered_over_oba": [0.5, 0.6],
    }
    path.write_text(
        json.dumps(
            {"designs": [design, {**design, "name": "D2", "delivered_over_emitted": [0.095, 0.10]}]}
        )
    )
    results = load_results(path)
    assert relative_fall(results["designs"][0]) == pytest.approx(0.2)  # depth order is sorted
    rows = summary_rows(results)
    assert rows[0][4][1] == "cell-bad" and "yes" in rows[0][5]
    assert rows[1][4][1] == "cell-ok" and rows[1][5] == "no"
    borderline = {**design, "name": "D4", "delivered_over_emitted": [0.0899, 0.10], "fall_se": 0.01}
    assert follow_up_verdict(borderline) == "borderline"
    assert follow_up_verdict({**borderline, "fall_se": 0.001}) == "yes"
    assert summary_rows({"designs": [borderline]})[0][5] == "borderline"
    path.write_text(json.dumps({"designs": [{**design, "delivered_over_oba": [0.5]}]}))
    with pytest.raises(ValueError, match="wrong length"):
        load_results(path)
    path.write_text(json.dumps({"designs": [{"name": "D3"}]}))
    with pytest.raises(ValueError, match="lacks"):
        load_results(path)


# ---------------------------------------------------------------- the whole site


def test_site_builds_from_the_repository_with_no_broken_links(tmp_path):
    """Builds every page from the committed outputs (about 2 s) and checks its internal links."""
    from phantom_tools.site.build_site import PAGE_BUILDERS, REPOSITORY_ROOT, build

    written = build(REPOSITORY_ROOT, tmp_path / "docs")
    assert len(written) == len(PAGE_BUILDERS)
    assert broken_links(tmp_path / "docs") == []
    landing = (tmp_path / "docs" / "index.html").read_text(encoding="utf-8")
    # the failing paper comparison is on the landing page: in the headline numbers and in words
    assert "checks against the paper's figures fail" in landing
    assert 'id="trust"' in landing and 'href="#trust"' in landing
    # removed from the site (#112): they are not to come back
    assert 'id="where-we-are"' not in landing and 'id="at-a-glance"' not in landing
    assert "user collection paths" not in landing and "user-design" not in landing
    # nor is the simple model, on any page (#127)
    assert not (tmp_path / "docs" / "simple_model.html").exists()
    for page in written:
        assert "simple model" not in page.read_text(encoding="utf-8").lower(), page.name


def test_committed_site_has_every_page_in_the_bar():
    """The committed docs/ (what GitHub Pages serves) holds every page the bar links to.

    A build that stops part way has already emptied docs/, so committing its output once dropped
    three live pages (PR #91). This catches that before merge.
    """
    from phantom_tools.site.build_site import REPOSITORY_ROOT
    from phantom_tools.site.frame import SITE_PAGES

    docs = REPOSITORY_ROOT / "docs"
    missing = [name for name, _label in SITE_PAGES if not (docs / name).is_file()]
    assert missing == []
    assert broken_links(docs) == []


def test_status_reads_robs_decisions_in_the_body_and_via_the_coordinator():
    log = """## 2026-12-07: Set-up
**Why:** Rob's decisions at the start of the project.

## 2026-12-08: Output in git
**Decision:** commit the reports (Rob chose this).

## 2026-12-07: Tolerances (decided, Rob via the coordinator)
**Decision:** x.

## 2026-12-08: a reference run
**Decision:** raw data only, pending Rob's decision on whether to use them.
"""
    entries = parse_log(log)
    assert [entry.status for entry in entries] == [
        "decided (Rob)",
        "decided (Rob)",
        "decided (Rob, via the coordinator)",
        "logged",  # "pending Rob's decision" is not a decision
    ]
    assert entries[3].display_title == "A reference run"


def test_every_page_has_a_date_and_no_clock_is_read(tmp_path):
    """The footer's dates are the commits' own, so that a rebuild gives the same bytes."""
    from phantom_tools.site.build_site import PAGE_BUILDERS, REPOSITORY_ROOT, source_commit
    from phantom_tools.site.context import SiteContext
    from phantom_tools.site.frame import render_page

    a_date = r"\d{1,2} [A-Z][a-z]+ 20\d\d"
    commit = source_commit(REPOSITORY_ROOT)
    assert re.match(rf"[0-9a-f]{{8}}, {a_date}", commit)
    context = SiteContext.for_repository(REPOSITORY_ROOT, tmp_path)
    without_results = set()
    for builder in PAGE_BUILDERS:
        page = builder(context)
        results_from = results_text(page.raycrafter_commits)
        html = render_page(
            file_name=page.file_name, title=page.title, eyebrow=page.eyebrow,
            heading=page.heading, lede=page.lede, body="", commit=commit,
            results_from=results_from,
        )  # fmt: skip
        assert re.search(rf"Built from commit [0-9a-f]{{8}}, {a_date}", html)
        if not results_from:
            without_results.add(page.file_name)
        else:
            assert re.search(rf"RayCrafter commits? [0-9a-f]{{8}} \({a_date}\)", html)
    # Zemax alone, and another repository's snapshot (dated there)
    assert without_results == {
        "objective_dll.html", "patent_objectives.html",
    }  # fmt: skip


def test_commit_dates_come_from_the_file_or_stop_the_build():
    dates = {"a" * 40: "2026-12-24", "ab" * 20: "2026-12-05"}
    assert commit_date("aaaaaaaa", dates) == "2026-12-24"
    assert long_date("2026-12-05") == "5 December 2026"
    for commit in ("a", "ffffffff"):  # two of them, and none
        with pytest.raises(KeyError):
            commit_date(commit, dates)
    assert results_text(()) == ""


def test_the_pages_that_quote_zemax_name_the_commit_it_was_compared_with(tmp_path):
    from phantom_tools.site.build_site import PAGE_BUILDERS, REPOSITORY_ROOT
    from phantom_tools.site.context import SiteContext

    context = SiteContext.for_repository(REPOSITORY_ROOT, tmp_path)
    pages = {page.file_name: page for page in (builder(context) for builder in PAGE_BUILDERS)}
    for name in ("index.html", "reproduction.html"):
        text = results_text(pages[name].raycrafter_commits, pages[name].zemax_comparison_commits)
        assert re.search(r"Results from RayCrafter commit 85336285 \(", text)
        assert re.search(
            r"Zemax \(Z1 to Z3\) were made with RayCrafter commits [^.]*fad9b4a1 \(", text
        )
        # the square photocathode in Zemax (#111) was compared at a later commit
        assert re.search(r"Zemax \(Z1 to Z3\)[^.]*85336285 \(", text)


def test_a_range_in_words_says_above_or_below():
    from phantom_tools.site.pages_aplanatic_objective import above_or_below

    assert above_or_below((0.13, 0.47)) == "13 to 47 % above"
    assert above_or_below((-0.2, -0.1)) == "10 to 20 % below"
    assert above_or_below((-0.24, 0.08)) == "from 24 % below to 8 % above"


def test_the_pin_the_cathode_and_the_coatings_are_robs_decisions():
    entries = load_log(Path(__file__).resolve().parents[2] / "log.md")
    status = {
        title: find_entry(entries, title).status
        for title in (
            "The RayCrafter pin moves to 85336285",
            "The 5 x 5 mm square photocathode is the primary one",
            "The stated coatings go into the primary model",
        )
    }
    assert list(status.values()) == ["decided (Rob)"] * 3


def test_status_separates_robs_decisions_from_the_agents_choices():
    log = """## 2026-12-08: Set-up (agent's choices, logged as Rob asked)
**Decision (Rob, 2026-12-08):** 520 nm.
**Agent's choices:** (1) a copy.
"""
    assert parse_log(log)[0].status == "decided (Rob), plus agent's choices"


# ---------------------------------------------------------------- showcase (#76)


def test_showcase_share_parsing_and_kept_behind_objective():
    from phantom_tools.site.pages_showcase import kept_behind_objective, parse_share

    assert parse_share("15.89 ± 0.08%") == (15.89, 0.08)
    assert parse_share("75.0%") == (75.0, None)
    with pytest.raises(ValueError):
        parse_share("-")
    shot = {"panel_shares": {"Ballistic at objective": "2.3 ± 0.1%", "Detector": "75.0 ± 0.1%"}}
    assert kept_behind_objective(shot) == pytest.approx(75.0)


def test_showcase_histogram_helpers():
    from phantom_tools.site.pages_showcase import (
        density_percent_per_degree,
        nice_ticks,
        share_within,
    )

    histogram = {"edges_deg": [0.0, 0.5, 1.0, 2.0], "share": [0.25, 0.25, 0.5]}
    centres, densities = density_percent_per_degree(histogram)
    assert centres == [0.25, 0.75, 1.5]
    assert densities == pytest.approx([50.0, 50.0, 50.0])  # same share per degree
    assert share_within(histogram, 1.0) == pytest.approx(0.5)
    assert share_within(histogram, 0.9) == pytest.approx(0.25)  # a bin is counted only whole
    assert nice_ticks(74.0) == [0, 20, 40, 60, 80]
    assert nice_ticks(2.05)[-1] >= 2.05


def test_showcase_evidence_reads_the_committed_reports():
    from pathlib import Path

    from phantom_tools.site.context import SiteContext
    from phantom_tools.site.pages_showcase import evidence

    root = Path(__file__).resolve().parents[2]
    numbers = evidence(SiteContext.for_repository(root, root / "docs"))
    # Known values of the committed reports (Z3 with all five layouts, 2026-12-24); a changed
    # report changes them
    assert (numbers["z3_points_passing"], numbers["z3_points"]) == (30, 30)
    assert (numbers["z1_points_passing"], numbers["z1_points"]) == (42, 42)
    assert (numbers["paper_failing"], numbers["paper_checks"]) == (9, 30)
    assert (numbers["paper_6c_failing"], numbers["paper_6c_layouts"]) == (4, 5)
    assert (numbers["z2_worst_disagreeing"], numbers["z2_worst_rays"]) == (2, 35343)


def _trust_inputs():
    from pathlib import Path

    from phantom_tools.site.context import SiteContext
    from phantom_tools.site.pages_reproduction import RESULTS, Z3_FULL_COMPARISON
    from phantom_tools.site.pages_showcase import evidence
    from phantom_tools.site.reproduction_findings import FINDINGS
    from phantom_tools.site.reproduction_headlines import numbers
    from phantom_tools.site.rim_light import read_rim_light_numbers
    from phantom_tools.site.zemax_square import read_square_numbers
    from reproduction import acceptance

    root = Path(__file__).resolve().parents[2]
    context = SiteContext.for_repository(root, root / "docs")
    results = context.read_json(RESULTS.format(mode="full"))
    paper = numbers(
        context.read_json(FINDINGS),
        results["objective_transmission"],
        acceptance.independent_transmission()["transmittance_percent"],
        context.read_json(Z3_FULL_COMPARISON),
    )
    return evidence(context), paper, read_square_numbers(context), read_rim_light_numbers(context)


def test_landing_trust_section_states_the_failures_and_stops_when_untrue():
    """The landing page's first section: Zemax agreement, the paper's fails in numbers, and a
    build that stops if Zemax no longer agrees everywhere."""
    from phantom_tools.site.landing_trust import trust_items

    evidence, paper, square, rim_light = _trust_inputs()
    text = " ".join(trust_items(evidence, paper, square, rim_light))
    assert f"{paper['failing']} fail" in text and "not explained" in text
    assert "inference" not in text and "too high" in text
    assert "24 of 24 points; 12 of them can tell the square" in text
    assert "Zemax traced no coatings" in text
    # the review of PR #122: agreement is on the imaging path, and says nothing on the cause
    assert "tracing is not the cause" not in text and "trustworthy" not in text
    assert "13.50 % of the emitted light leaves the back aperture in Zemax" in text
    assert "a choice made here; the paper does not say" in text
    assert "With black rims Zemax gives 10.94 %" in text
    assert "10.90 % in RayCrafter" in text and "is not known" in text
    assert "it is not proven" in text and "HC125 at 0 and 200 µm" in text
    assert "not independent results" in text

    evidence["z3_points_passing"] -= 1
    with pytest.raises(ValueError, match="out of date"):
        trust_items(evidence, paper, square, rim_light)


def test_no_page_says_more_of_the_zemax_agreement_than_it_shows(tmp_path):
    """Zemax and RayCrafter agree on the rays that pass every lens in order. That does not rule
    the tracing out as a cause of the differences from the paper (#123)."""
    from phantom_tools.site.build_site import REPOSITORY_ROOT, build

    for page in build(REPOSITORY_ROOT, tmp_path / "docs"):
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", page.read_text(encoding="utf-8")))
        for claim in ("not the tracing", "tracing is not the cause", "probably the set-up",
                      "most trustworthy", "one factor on the light leaving"):  # fmt: skip
            assert claim not in text, (page.name, claim)
        for match in re.finditer("RayCrafter computes what", text):
            assert "every lens in order, " in text[max(0, match.start() - 40) : match.start()]


def _curve(check: str, passed: bool) -> dict:
    return {"check": check, "passed": passed, "worst_difference_points": 1.0}


def test_a_figure_caption_lists_its_curves_plainly():
    from phantom_tools.site.pages_reproduction import _outcome

    rows = [_curve("Fig. 6c No lenses", True)]
    rows += [_curve(f"Fig. 6c {name}", False) for name in ("Optimised", "Lens 2 only", "HC125")]
    assert _outcome(rows, "Fig. 6c ", 6.0) == (
        "Within 6 points of the paper: No lenses. Outside: Optimised, Lens 2 only and HC125."
    )
    assert _outcome(rows[:1], "Fig. 6c ", 6.0) == "All 1 curves are within 6 points of the paper."
    assert _outcome(rows[1:], "Fig. 6c ", 6.0) == (
        "None of the 3 curves is within 6 points of the paper."
    )
    objective = [_curve("Fig. 5a OFA, l_s 50 µm", True), _curve("Fig. 5a OBA, l_s 50 µm", False)]
    assert _outcome(objective, "Fig. 5a ", 3.0, plain_places=True) == (
        "Within 3 points of the paper: into the objective at scattering length 50 µm. "
        "Outside: out of the objective at scattering length 50 µm."
    )
