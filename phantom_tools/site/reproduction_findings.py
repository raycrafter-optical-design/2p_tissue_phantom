"""The reproduction page's file-derived pieces on the causes of its failing checks (#101), all read
from ``reproduction/results/findings.json`` (written by ``reproduction/findings.py``)."""

from __future__ import annotations

from phantom_tools.site.context import SiteContext
from phantom_tools.site.decision_log import cite
from phantom_tools.site.frame import (
    chip,
    drilldown,
    escape,
    issue_link,
    section,
    source_link,
    table,
    tally,
)
from phantom_tools.zemax import z3_fig5b_lengths
from reproduction import findings

FIG_5B_LENGTHS = "zemax_runs/z3_end_to_end/comparison/fig5b/lengths.json"
FINDINGS = "reproduction/results/findings.json"
CATEGORY_COLOURS = {
    findings.PASSES: "ok",
    findings.STATED: "warn",
    findings.TESTED: "bad",
    findings.UNEXPLAINED: "bad",
}


def category_tally(content: dict) -> str:
    """How many of the 30 checks are in each category, as boxes."""
    labels = dict(findings.SHORT_LABELS)
    labels[findings.PASSES] += (
        f" ({content['passing_resting_on_every_face_coated']} rest on every face being coated)"
    )
    return tally(
        [
            (str(count), labels[key], CATEGORY_COLOURS[key])
            for key, count in content["counts"].items()
        ]
    )


def run_counts_table(content: dict) -> str:
    """How many checks fail in every variant, those that do not help too, at both focus settings."""
    header, *rows = findings.count_rows(content["variants"])
    return table(header, [[escape(cell) for cell in row] for row in rows])


def causes_table(content: dict) -> str:
    """Every failing check with its category, evidence and issues."""
    rows = []
    for entry in findings.by_category(content):
        if entry["category"] == findings.PASSES:
            continue
        worst = entry["worst_difference_points"]
        rows.append(
            [
                escape(entry["check"]),
                "" if worst is None else f"{worst:+.1f}",
                escape(findings.SHORT_LABELS[entry["category"]]),
                escape(entry["evidence"]),
                ", ".join(issue_link(issue) for issue in entry["issues"]),
            ]
        )
    return table(["Check", "Worst Δ (points)", "Cause", "Evidence", "Issues"], rows, numeric={1})


def fig_5b_note(context: SiteContext) -> str:
    """That the three Fig. 5b checks rest on the same evidence, and that no treatment of the lens
    rims meets #111's test (HTML); it stops the build if one does."""
    found = context.read_json(FIG_5B_LENGTHS)["lengths"]
    treatments = z3_fig5b_lengths.criterion(z3_fig5b_lengths.table_rows(found))
    variants = z3_fig5b_lengths.variant_counts(found)
    if any(each["meets_criterion"] for each in treatments.values()) or any(
        each["within"] == each["points"] for each in variants
    ):
        raise ValueError("a treatment of the rims meets #111's test: rewrite fig_5b_note")
    return (
        "<p>The three Fig. 5b checks rest on the same evidence, whatever their category: no treatment "
        "of the objective's lens rims meets the test of "
        f"{issue_link(111)}, to match the paper at every circle, depth and scattering length.</p>"
    )


def _variants_table(all_rows: list[list[str]]) -> str:
    """A table of ``findings.variant_rows``, with verdict chips."""
    header, *rows = all_rows

    def cell(text: str) -> str:
        points, _, verdict = text.rpartition(" ")
        return f"{escape(points)} {chip(verdict)}" if verdict in ("PASS", "FAIL") else escape(text)

    return table(header, [[escape(row[0]), *map(cell, row[1:])] for row in rows])


def cathode_table(content: dict, focus: str) -> str:
    """The primary square cathode beside the disc, with each set of surface losses."""
    return _variants_table(findings.cathode_rows(content["variants"], focus))


def dichroic_2_table(content: dict, focus: str) -> str:
    """The primary set-up, with Dichroic 2 left out and at each place tried."""
    return _variants_table(findings.dichroic_2_rows(content["variants"], focus))


def findings_section(context: SiteContext) -> str:
    """The whole section: counts, causes, and the photocathode's shape."""
    content = context.read_json(FINDINGS)
    return section(
        "causes",
        "Every check by cause",
        category_tally(content)
        + "<p>“Explained” means that the check passes with Dichroic 2 in, wherever it is put: the paper "
        "states it, but not its place, so the verdict run leaves it out. "
        f"<strong>{escape(findings.coatings_condition(content))}</strong></p>"
        "<p>“Tested” means that something the paper does not state would make it pass. The rule is "
        "the agents'; Rob has no opinion on it. "
        f"Built from {source_link(FINDINGS)} ({issue_link(101)}).</p>"
        + cite(context.log_entries, "every check by cause")
        + causes_table(content)
        + "<p>How many of the 30 checks fail in the verdict run and beside it. The places of "
        "Dichroic 2, and the window, are <strong>assumed here</strong>. "
        f"{escape(findings.DICHROIC_2_APERTURE)}.</p>"
        f"<p>{escape(findings.count_table_note(content))}</p>"
        + run_counts_table(content)
        + "".join(
            drilldown(
                "<p>Worst difference in points, and verdict, for the checks on the photocathode's "
                "light. Only the first column in focus is the verdict. The window in front of the "
                "photocathode is <strong>assumed here</strong>: the paper mentions none.</p>"
                + cathode_table(content, focus),
                f"The paper's 5 × 5 mm photocathode beside the Ø5 disc, {label}",
            )
            for focus, label in findings.FOCUS_LABELS.items()
        )
        + "".join(
            drilldown(
                "<p>The coatings and Dichroic 2 are in. "
                f"{escape(findings.DICHROIC_2_APERTURE)}. Only the first column in focus is the verdict.</p>"
                + dichroic_2_table(content, focus),
                f"Dichroic 2 at the three places tried, {label}",
            )
            for focus, label in findings.FOCUS_LABELS.items()
        ),
    )
