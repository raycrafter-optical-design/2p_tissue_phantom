"""The user-designs page (WP7): the user's DFM-cube collection paths under scattering.

The results come from ``user_designs/results.json`` in this repository, written when WP7's
runs are done (the work itself is recorded in
``Claude_collection_path_challenge/ballistic_collection/working.md``). Until the file exists the
page says the results are pending. The file's form::

    {
      "source": "where the numbers come from (script, commit)",
      "date": "2026-12-10",
      "phantom": "Zinter 2011 l_s 100 (520 nm)",
      "assumptions": ["short sentence", ...],
      "designs": [
        {
          "name": "DFM2/M + AC508-100-A + ACL2520U-A",
          "objective": "paraxial, Ø20 back aperture",
          "emitter_radius_mm": 2.0,
          "depths_um": [0, 200, 400, 600, 800, 1000],
          "delivered_over_emitted": [0.12, ...],
          "delivered_over_oba": [0.61, ...],
          "standard_error_over_emitted": [0.001, ...],      (optional)
          "fall_se": 0.008,                               (optional, SE of the relative fall)
          "losses_at_deepest": {"cube entrance port": 0.05, ...},   (optional, share of emitted)
          "note": "one or two sentences"                  (optional)
        }
      ]
    }
"""

from __future__ import annotations

import json
from pathlib import Path

from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import cite
from phantom_tools.site.frame import (
    callout,
    drilldown,
    escape,
    issue_link,
    points,
    section,
    table,
)

RESULTS_FILE = "user_designs/results.json"
FULL_RUN = "user_designs/results/wp7_full.json"  # the runs behind it; names their RayCrafter commit

# Plan WP7: a relative fall of more than this from 0 to 1000 µm triggers design follow-ups.
FOLLOW_UP_RELATIVE_FALL = 0.10

REQUIRED_DESIGN_KEYS = ("name", "depths_um", "delivered_over_emitted", "delivered_over_oba")


def load_results(path: Path) -> dict | None:
    """The WP7 results, or None if the file does not exist yet.

    Raises
    ------
    ValueError
        If a design lacks a required key or its lists differ in length.
    """
    if not path.exists():
        return None
    results = json.loads(path.read_text(encoding="utf-8"))
    for design in results.get("designs", []):
        missing = [key for key in REQUIRED_DESIGN_KEYS if key not in design]
        if missing:
            raise ValueError(f"design {design.get('name')!r} lacks {missing}")
        length = len(design["depths_um"])
        for key in ("delivered_over_emitted", "delivered_over_oba", "standard_error_over_emitted"):
            if key in design and len(design[key]) != length:
                raise ValueError(f"design {design['name']!r}: {key} has the wrong length")
    return results


def relative_fall(design: dict) -> float:
    """Relative fall of delivered/emitted from the shallowest to the deepest depth."""
    order = sorted(range(len(design["depths_um"])), key=lambda i: design["depths_um"][i])
    first = design["delivered_over_emitted"][order[0]]
    last = design["delivered_over_emitted"][order[-1]]
    return (first - last) / first if first else 0.0


def follow_up_verdict(design: dict) -> str:
    """ "yes" if the relative fall is above the plan's threshold, "no" if below, "borderline"
    if it is within one standard error (``fall_se``, when given) of it."""
    fall = relative_fall(design)
    error = design.get("fall_se")
    if error is not None and abs(fall - FOLLOW_UP_RELATIVE_FALL) <= error:
        return "borderline"
    return "yes" if fall > FOLLOW_UP_RELATIVE_FALL else "no"


def summary_rows(results: dict) -> list[list]:
    """One row per design: delivered at the shallowest and deepest depth and the relative fall
    (flagged if above the plan's follow-up threshold)."""
    rows = []
    for design in results["designs"]:
        order = sorted(range(len(design["depths_um"])), key=lambda i: design["depths_um"][i])
        fall = relative_fall(design)
        verdict = follow_up_verdict(design)
        error = design.get("fall_se")
        fall_text = f"{100 * fall:.1f} %" + ("" if error is None else f" ± {100 * error:.1f}")
        style = {"yes": "cell-bad", "borderline": "cell-warn", "no": "cell-ok"}[verdict]
        rows.append(
            [
                escape(design["name"]),
                escape(design.get("objective", "")),
                points(design["delivered_over_emitted"][order[0]]),
                points(design["delivered_over_emitted"][order[-1]]),
                (fall_text, style),
                {"yes": "<strong>yes</strong>", "borderline": "borderline", "no": "no"}[verdict],
            ]
        )
    return rows


def design_table(design: dict) -> str:
    """Every depth of one design."""
    errors = design.get("standard_error_over_emitted")
    rows = []
    for index, depth in enumerate(design["depths_um"]):
        emitted = points(design["delivered_over_emitted"][index])
        if errors is not None:
            emitted += f" ± {points(errors[index])}"
        rows.append([escape(depth), emitted, points(design["delivered_over_oba"][index], digits=1)])
    html = table(["Depth (µm)", "Delivered / emitted %", "Delivered / OBA %"], rows, {0, 1, 2})
    losses = design.get("losses_at_deepest")
    if losses:
        html += (
            "<p>Where the light is lost at the deepest depth (share of emitted): "
            + ", ".join(f"{escape(place)} {points(share)} %" for place, share in losses.items())
            + ".</p>"
        )
    if design.get("note"):
        html += f"<p>{escape(design['note'])}</p>"
    return html


def user_designs_page(context: SiteContext) -> Page:
    """The user's designs under scattering, or a pending notice."""
    results = load_results(context.path(RESULTS_FILE))
    caveats = callout(
        "Assumptions that will apply",
        "<p>The phantom uses the paper's 520 nm tissue properties, while the designs' fields are "
        "at 555 nm (Rob: use 520 nm for now; GFP peaks near 510 nm). The paraxial objective has a "
        "Ø20 mm back aperture by default (Ø12 for comparison). The emitter is a disc of the "
        f"design's field radius. Issues {issue_link(35)}, {issue_link(37)}, {issue_link(24)}.</p>"
        + cite(
            context.log_entries,
            "WP7 user designs under scattering: set-up",
            "WP7 results and follow-ups",
            "WP7 review fixes",
            "H7422 window glass",
        ),
        kind="warn",
    )
    if results is None:
        body = section(
            "pending",
            "Results pending",
            callout(
                "Not run yet",
                "<p>WP7 runs the user's DFM-cube collection paths (paraxial objective and Cousa "
                "designs) through the phantom at 0–1000 µm. This page fills from "
                f"<code>{RESULTS_FILE}</code> when the results are committed.</p>",
                kind="info",
            )
            + caveats,
        )
    else:
        verdicts = [follow_up_verdict(d) for d in results["designs"]]
        flagged, borderline = verdicts.count("yes"), verdicts.count("borderline")
        radii = sorted({d.get("emitter_radius_mm") for d in results["designs"]}, key=str)
        per_radius = len(results["designs"]) // max(len(radii), 1)
        assumptions = "".join(f"<li>{escape(a)}</li>" for a in results.get("assumptions", []))
        body = "\n".join(
            [
                section(
                    "summary",
                    "Summary",
                    f"<p>{per_radius} design and detector rows × {len(radii)} emitter sizes, "
                    f"phantom {escape(results.get('phantom', ''))}. {flagged} rows lose more than "
                    f"{100 * FOLLOW_UP_RELATIVE_FALL:.0f} % (relative) of their delivered light from "
                    "the shallowest to the deepest depth, the plan's trigger for design "
                    f"follow-ups; {borderline} more are borderline (within one standard error "
                    "of it).</p>"
                    + table(
                        [
                            "Design",
                            "Objective",
                            "Delivered % (shallowest)",
                            "Delivered % (deepest)",
                            "Relative fall",
                            "Follow-up (fall > 10 %)",
                        ],
                        summary_rows(results),
                        numeric={2, 3, 4},
                    )
                    + caveats
                    + (f"<ul>{assumptions}</ul>" if assumptions else "")
                    + f'<p class="cites">Source: {escape(results.get("source", ""))}, '
                    f"{escape(results.get('date', ''))}.</p>",
                ),
                section(
                    "designs",
                    "Every design",
                    "".join(
                        drilldown(design_table(design), design["name"])
                        for design in results["designs"]
                    ),
                ),
            ]
        )
    return Page(
        file_name="user_designs.html",
        raycrafter_commits=(context.read_json(FULL_RUN)["raycrafter_pin"],),
        title="User designs under scattering",
        eyebrow="WP7",
        heading="The user's collection paths under scattering",
        lede=(
            "How much scattered fluorescence the DFM-cube collection designs deliver to the "
            "detector from 0 to 1000 µm deep."
        ),
        body=body,
    )
