"""The reproduction page's file-derived pieces on the causes of its failing checks (#101), all read
from ``reproduction/results/findings.json`` (written by ``reproduction/findings.py``)."""

from __future__ import annotations

from phantom_tools.site.context import SiteContext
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
# The runs beside the verdict, as (variant, focus, label)
COUNTED_RUNS = (
    (findings.VERDICT_VARIANT, "in_focus", "The verdict: no surface losses, in focus"),
    ("disc_stated", "in_focus", "With the coatings the paper states"),
    (findings.VERDICT_VARIANT, "patent_wd", "At the patent's working distance"),
    ("disc_stated", "patent_wd", "Both"),
)


def variant(content: dict, key: str, focus: str) -> dict:
    """One variant's table under one focus setting."""
    return next(v for v in content["variants"] if (v["key"], v["focus"]) == (key, focus))


def category_tally(content: dict) -> str:
    """How many of the 30 checks are in each category, as boxes."""
    return tally(
        [
            (str(count), findings.SHORT_LABELS[key], CATEGORY_COLOURS[key])
            for key, count in content["counts"].items()
        ]
    )


def run_counts_table(content: dict) -> str:
    """How many checks pass and fail in the verdict run, with the stated coatings, at the patent's
    working distance, and with both."""
    rows = []
    for key, focus, label in COUNTED_RUNS:
        run = variant(content, key, focus)
        rows.append([escape(label), str(run["of"] - run["fails"]), str(run["fails"])])
    return table(["Run (30 checks, full settings)", "Pass", "Fail"], rows, numeric={1, 2})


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


def cathode_table(content: dict, focus: str) -> str:
    """The disc beside the paper's square cathode, with each set of surface losses."""
    header, *rows = findings.cathode_rows(content["variants"], focus)

    def cell(text: str) -> str:
        points, _, verdict = text.rpartition(" ")
        return f"{escape(points)} {chip(verdict)}" if verdict in ("PASS", "FAIL") else escape(text)

    return table(header, [[escape(row[0]), *map(cell, row[1:])] for row in rows])


def findings_section(context: SiteContext) -> str:
    """The whole section: counts, causes, and the photocathode's shape."""
    content = context.read_json(FINDINGS)
    return section(
        "causes",
        "Every check by cause",
        category_tally(content)
        + "<p>“Explained” means that a committed run passes the check once the coatings and the "
        "photocathode are as the paper states. “Tested” means that something the paper does not "
        "state would make it pass. The verdict run has neither the coatings nor the square cathode. "
        f"Built from {source_link(FINDINGS)} ({issue_link(101)}).</p>"
        + causes_table(content)
        + "<p>How many of the 30 checks pass in the verdict run, and in runs beside it:</p>"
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
        ),
    )
