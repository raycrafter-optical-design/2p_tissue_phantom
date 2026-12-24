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
from reproduction import findings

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
    labels[findings.STATED] += (
        f" ({content['explained_resting_on_every_face_coated']} of "
        f"{content['counts'][findings.STATED]} rest on it)"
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


def _variants_table(all_rows: list[list[str]]) -> str:
    """A table of ``findings.variant_rows``, with verdict chips."""
    header, *rows = all_rows

    def cell(text: str) -> str:
        points, _, verdict = text.rpartition(" ")
        return f"{escape(points)} {chip(verdict)}" if verdict in ("PASS", "FAIL") else escape(text)

    return table(header, [[escape(row[0]), *map(cell, row[1:])] for row in rows])


def cathode_table(content: dict, focus: str) -> str:
    """The disc beside the paper's square cathode, with each set of surface losses."""
    return _variants_table(findings.cathode_rows(content["variants"], focus))


def dichroic_2_table(content: dict, focus: str) -> str:
    """All that the paper states, with Dichroic 2 left out and at each place tried."""
    return _variants_table(findings.dichroic_2_rows(content["variants"], focus))


def findings_section(context: SiteContext) -> str:
    """The whole section: counts, causes, and the photocathode's shape."""
    content = context.read_json(FINDINGS)
    return section(
        "causes",
        "Every check by cause",
        category_tally(content)
        + "<p>“Explained” means that a committed run passes the check once the coatings and the "
        "photocathode are as the paper states, wherever we put Dichroic 2. "
        f"<strong>{escape(findings.coatings_condition(content))}</strong></p>"
        "<p>“Tested” means that something the paper does not state would make it pass. This rule is "
        "<strong>proposed, awaiting Rob</strong>. "
        f"Built from {source_link(FINDINGS)} ({issue_link(101)}).</p>"
        + cite(context.log_entries, "every check by cause")
        + causes_table(content)
        + "<p>How many of the 30 checks fail in the verdict run and beside it. The places of "
        "Dichroic 2, and the window, are <strong>our assumptions</strong>. "
        f"{escape(findings.DICHROIC_2_APERTURE)}.</p>"
        f"<p>{escape(findings.count_table_note(content))}</p>"
        + run_counts_table(content)
        + "".join(
            drilldown(
                "<p>Worst difference in points, and verdict, for the checks on the photocathode's "
                "light. Only the first column in focus is the verdict. The window in front of the "
                "photocathode is <strong>our assumption</strong>: the paper mentions none.</p>"
                + cathode_table(content, focus),
                f"The Ø5 disc beside the paper's 5 × 5 mm photocathode, {label}",
            )
            for focus, label in findings.FOCUS_LABELS.items()
        )
        + "".join(
            drilldown(
                "<p>The coatings, the square photocathode and Dichroic 2 are in. "
                f"{escape(findings.DICHROIC_2_APERTURE)}. Only the first column in focus is the verdict.</p>"
                + dichroic_2_table(content, focus),
                f"Dichroic 2 at the three places we tried, {label}",
            )
            for focus, label in findings.FOCUS_LABELS.items()
        ),
    )
