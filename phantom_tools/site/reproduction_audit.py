"""The "What the paper says" section of the reproduction page (#97): the paper's statements against
the reproduction, and the numbers in its text against its own figures."""

from __future__ import annotations

from phantom_tools import paper_audit
from phantom_tools.site.frame import (
    DIGITISED,
    callout,
    chip,
    drilldown,
    escape,
    inline_markdown,
    issue_link,
    section,
    source_link,
    table,
)

SETUP_FILE = "paper/zinter_levene_2011_setup.json"


def _quoted(quote: str) -> str:
    return f"“{escape(quote)}”"


def audit_table(rows: list[dict]) -> str:
    """The statements of the paper beside what the reproduction does (``paper_audit.audit_rows``)."""
    return table(
        ["Topic", "The paper", "Section", "The reproduction", "Status"],
        [
            [
                escape(row["topic"]),
                _quoted(row["quote"]),
                escape(row["section"]),
                inline_markdown(row["reproduction"]),
                chip(row["status"]),
            ]
            for row in rows
        ],
    )


def not_stated_table(rows: list[dict]) -> str:
    """What the paper does not say, and what the reproduction does about it."""
    return table(
        ["The paper does not state", "The reproduction", "Status"],
        [
            [
                escape(row["item"]) + (f" ({escape(row['note'])})" if "note" in row else ""),
                inline_markdown(row["reproduction"]),
                chip("not stated"),
            ]
            for row in rows
        ],
    )


def _number(value: float, units: str) -> str:
    return f"{value:.2f}" if units == "ratio" else f"{value:.1f}"


def text_against_figures_table(rows: list[dict]) -> str:
    """The numbers in the paper's text against its digitised figures."""
    return table(
        ["Statement", "Text", "Section", "Figure, digitised (range)", "Units", "Outcome"],
        [
            [
                f"{escape(row['statement'])}: {_quoted(row['quote'])}",
                escape(row["text_shown"]),
                escape(row["section"]),
                f"{_number(row['figure_value'], row['units'])} "
                f"({_number(row['figure_low'], row['units'])} to "
                f"{_number(row['figure_high'], row['units'])})",
                escape(row["units"]),
                chip("conflict") if row["outcome"] == "conflict" else escape(row["outcome"]),
            ]
            for row in rows
        ],
        numeric={1, 3},
    )


def audit_section(setup: dict, digitised: dict, results: dict) -> str:
    """The whole section.

    Parameters
    ----------
    setup, digitised : dict
        ``phantom_tools.paper.load_setup()`` and ``load_digitised()``.
    results : dict
        The default full run (``reproduction/results/zinter_levene_full.json``).
    """
    rows = paper_audit.audit_rows(setup)
    same = [row for row in rows if row["status"] == "same"]
    other = [row for row in rows if row["status"] != "same"]
    different = sum(row["status"] == "different" for row in rows)
    text_rows = paper_audit.text_against_figures(setup, digitised)
    by_id = {row["id"]: row for row in text_rows}
    lowest = by_id["gain_23_to_38_deep_lowest"]
    highest = by_id["gain_23_to_38_deep_highest"]
    ours = sorted(paper_audit.gains_23_to_38(results, 1000))

    conflict = callout(
        "The paper's text and its Fig. 5b disagree",
        "<p>The text says that at 1000 µm the Ø38 aperture collects "
        f"{lowest['text_shown']}–{highest['text_shown']} % more than Ø23. Its Fig. 5b "
        f"({DIGITISED}) gives {lowest['figure_value']:.0f}–{highest['figure_value']:.0f} %; ours "
        f"gives {ours[0]:.0f}–{ours[-1]:.0f} %. The three failing Fig. 5b checks compare with the "
        f"figure, and stay as fails ({issue_link(100)}).</p>",
        kind="warn",
    )
    return section(
        "audit",
        "What the paper says, and what we do",
        f"<p>Each statement of the paper about its model against the default run: {len(same)} the "
        f"same, {different} different, {len(other) - different} ambiguous; "
        f"{len(setup['not_stated'])} things are not stated. Built from "
        f"{source_link(SETUP_FILE)} ({issue_link(97)}).</p>"
        + audit_table(other)
        + conflict
        + drilldown(audit_table(same), f"The same as the paper ({len(same)})")
        + drilldown(
            not_stated_table(setup["not_stated"]),
            f"Not stated by the paper ({len(setup['not_stated'])})",
        )
        + drilldown(
            "<p>The range moves every figure reading by its ±2 points the worst way. Not WP5 "
            "checks.</p>" + text_against_figures_table(text_rows),
            f"Numbers in the text against the paper's own figures ({len(text_rows)})",
        ),
    )
