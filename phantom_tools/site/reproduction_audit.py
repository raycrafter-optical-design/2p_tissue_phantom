"""The "What the paper says" section of the reproduction page (#97): the paper's statements against
the reproduction, and the numbers in its text against its own figures."""

from __future__ import annotations

import math

from phantom_tools import paper_audit
from phantom_tools.paper import load_setup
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
from reproduction import zinter_levene_design as design
from reproduction.reproduce_zinter_levene import emitter, phantoms

SETUP_FILE = "paper/zinter_levene_2011_setup.json"
AUDIT_FILE = "paper/zinter_levene_2011_audit.json"


def _configuration(paper_curve: str) -> design.Configuration:
    """The default design of a Fig. 6c curve (its sensitivity runs come after it)."""
    return next(each for each in design.CONFIGURATIONS if each.paper_curve == paper_curve)


def reproduction_values(results: dict) -> dict[str, str]:
    """The reproduction's numbers for the audit table, from its design code and results, as text.

    The keys are the names in braces in the audit file. A few numbers (OFA, NA) and the words are
    still typed there.
    """
    positions = design.collection_positions()
    optimised, hc125 = _configuration("Optimised"), _configuration("HC125")
    source, tissue = emitter(), phantoms()
    depths_um = results["depths_um"]
    photons = {count for run in results["runs"] for count in run["photons"]}
    width_mm, height_mm = load_setup()["collection_path"]["detector"]["photocathode_mm"]["value"]
    disc_mm = design.DATASHEET_CATHODE_DIAMETER_MM
    disc_mm2 = math.pi / 4 * disc_mm**2
    side_mm = optimised.photocathode_side_mm
    lens_1 = design.lens_1_part()["lenses"][0]["part"]

    lengths = {
        "dichroic": positions["dichroic"],
        "lens_1_plano": positions["lens_1_plano"],
        "lens_1_to_lens_2": positions["lens_2_convex"] - positions["lens_1_convex"],
        "lens_2_to_photocathode": positions["photocathode"] - positions["lens_2_plano"],
        "photocathode": positions["photocathode"],
    }
    plain = {
        "wavelength_nm": tissue[0].wavelength_nm,
        "anisotropy_g": tissue[0].anisotropy_g,
        "tissue_index": tissue[0].refractive_index,
        "dichroic_mm": optimised.aperture_diameter_mm,
        "lens_1_diameter_mm": lens_1["clear_diameter_mm"],
        "h7422_disc_mm": disc_mm,
        "bore_mm": design.H7422_RECESS["bore_diameter_mm"],
        "window_mm": design.H7422_RECESS["window_thickness_mm"],
        "hc125_cathode_mm": hc125.photocathode_diameter_mm,
        "hc125_aperture_mm": hc125.aperture_diameter_mm,
        "replicates": results["replicates"],
    }
    return {
        **{name: f"{value:.2f}" for name, value in lengths.items()},
        **{name: f"{value:g}" for name, value in plain.items()},
        "h7422_cathode_mm": f"{side_mm:g} × {side_mm:g}",
        "emitter_um": f"{source.size_x_um:g} × {source.size_y_um:g} × {source.thickness_um:g}",
        "box_mm": " × ".join(f"{size:g}" for size in tissue[0].box_mm),
        "scattering_lengths_um": ", ".join(f"{each.scattering_length_um:.2f}" for each in tissue),
        "depths_um": f"{depths_um[0]:g}–{depths_um[-1]:g}, every {depths_um[1] - depths_um[0]:g}",
        "photons": " to ".join(f"{count:,}" for count in sorted(photons)),
        "photons_requested": f"{results['photons_requested_per_depth']:,}",
        "coverslip_material": design.COVERSLIP_MATERIAL,
        "lens_2_part": design.LENS_2_PART_NUMBER,
        "acceptance_deg": f"{design.recess_half_angle_deg():.0f}",
        "cathode_area_lost_percent": f"{100 * (1 - disc_mm2 / (width_mm * height_mm)):.0f}",
    }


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


def _text_cell(row: dict) -> str:
    """The text's number, with the range we read it as unless it is exact."""
    shown = escape(row["text_shown"])
    if row["text_low"] == row["text_high"]:
        return shown
    return f"{shown} ({row['text_low']:g} to {row['text_high']:g})"


def _figure_cell(row: dict) -> str:
    """The figure's value and range, and where it comes from."""
    value, low, high = (
        _number(row[name], row["units"]) for name in ("figure_value", "figure_low", "figure_high")
    )
    if "source" in row:
        return f"{value} ({escape(row['source'])})"
    return f"{value} ({low} to {high}) {DIGITISED}"


def text_against_figures_table(rows: list[dict]) -> str:
    """The numbers in the paper's text against its figures."""
    return table(
        ["Statement", "Text (read as)", "Section", "Figure (range)", "Units", "Outcome"],
        [
            [
                f"{escape(row['statement'])}: {_quoted(row['quote'])}",
                _text_cell(row),
                escape(row["section"]),
                _figure_cell(row),
                escape(row["units"]),
                chip("conflict") if row["outcome"] == "conflict" else escape(row["outcome"]),
            ]
            for row in rows
        ],
        numeric={1, 3},
    )


def _span(low: float, high: float) -> str:
    return f"{low:.0f}–{high:.0f}"


def audit_section(
    setup: dict, audit: dict, digitised: dict, results: dict, checks: list[dict]
) -> str:
    """The whole section.

    Parameters
    ----------
    setup, audit, digitised : dict
        ``phantom_tools.paper.load_setup()``, ``load_audit()`` and ``load_digitised()``.
    results : dict
        The default full run (``reproduction/results/zinter_levene_full.json``).
    checks : list of dict
        That run's WP5 checks (``acceptance.acceptance_rows``).
    """
    rows = paper_audit.audit_rows(setup, audit, reproduction_values(results))
    same = [row for row in rows if row["status"] == "same"]
    other = [row for row in rows if row["status"] != "same"]
    different = sum(row["status"] == "different" for row in rows)
    text_rows = paper_audit.text_against_figures(audit, digitised)
    by_id = {row["id"]: row for row in text_rows}
    lowest, highest = by_id["gain_23_to_38_deep_lowest"], by_id["gain_23_to_38_deep_highest"]
    figure_points = _span(
        by_id["gain_23_to_38_deep_lowest_points"]["figure_value"],
        by_id["gain_23_to_38_deep_highest_points"]["figure_value"],
    )
    ours = paper_audit.gains_23_to_38(results, 1000)
    ours_points = paper_audit.gains_23_to_38(results, 1000, in_points=True)
    fig_5b_fails = sum(row["check"].startswith("Fig. 5b") and not row["passed"] for row in checks)
    reading_errors = sorted({entry["uncertainty_points"] for entry in digitised["figures"]})
    reading_error = " or ".join(f"{error:g}" for error in reading_errors)

    conflict = callout(
        "The paper's text and its Fig. 5b disagree",
        "<p>The text says that at 1000 µm the Ø38 aperture collects "
        f"{lowest['text_shown']}–{highest['text_shown']} % more than Ø23. Its Fig. 5b "
        f"({DIGITISED}) gives {_span(lowest['figure_value'], highest['figure_value'])} % "
        f"({figure_points} points of the OBA's light); the model gives {_span(min(ours), max(ours))} % "
        f"({_span(min(ours_points), max(ours_points))} points). The failing Fig. 5b checks "
        f"({fig_5b_fails}) compare with the figure, and stay as fails ({issue_link(100)}).</p>",
        kind="warn",
    )
    return section(
        "audit",
        "What the paper says, and what the reproduction does",
        f"<p>Each statement of the paper about its model against the default run: {len(same)} the "
        f"same, {different} different, {len(other) - different} ambiguous; "
        f"{len(audit['not_stated'])} things are not stated. Built from "
        f"{source_link(SETUP_FILE)} and {source_link(AUDIT_FILE)} ({issue_link(97)}).</p>"
        + audit_table(other)
        + conflict
        + drilldown(audit_table(same), f"The same as the paper ({len(same)})")
        + drilldown(
            not_stated_table(audit["not_stated"]),
            f"Not stated by the paper ({len(audit['not_stated'])})",
        )
        + drilldown(
            "<p>How the text's “about” and “~” are read is chosen here (in brackets). The figure's "
            f"range moves every reading by its ±{reading_error} points the worst way. Not WP5 "
            "checks.</p>" + text_against_figures_table(text_rows),
            f"Numbers in the text against the paper's own figures ({len(text_rows)})",
        ),
    )
