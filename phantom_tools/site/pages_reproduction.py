"""The paper reproduction page (WP5): RayCrafter's runs of Zinter & Levene (2011) against the
paper's digitised values. The checks are computed by ``reproduction/acceptance.py`` from the
committed results JSON, as ``reproduction/README.md``'s tables are."""

from __future__ import annotations

from phantom_tools.paper import load_digitised
from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import cite
from phantom_tools.site.frame import (
    DIGITISED,
    callout,
    chip,
    drilldown,
    escape,
    figure,
    inline_markdown,
    issue_link,
    section,
    source_link,
    table,
    tally,
)
from reproduction import acceptance

RESULTS = "reproduction/results/zinter_levene_{mode}.json"
PLOTS = "reproduction/plots/{mode}_fig_{figure}.png"

FIGURES = (
    ("5a", "Fig. 5a: light at the OFA and OBA, share of all light emitted, against depth / l_s."),
    (
        "5b",
        "Fig. 5b: share of the OBA's light inside a diameter at the dichroic plane, against "
        "the angle θ_f it subtends.",
    ),
    ("6b", "Fig. 6b: each place of the Optimised path, share of all light emitted."),
    ("6c", "Fig. 6c: detector / OBA for the five configurations."),
    ("7b_simulated", "Fig. 7b (simulated): the Optimised path's detector against depth."),
)


def _at_text(at: list | None) -> str:
    if at is None:
        return ""
    return f"{at[0]:g}" if at[0] == at[1] else f"{at[0]:g}–{at[1]:g}"


def acceptance_table(rows: list[dict]) -> str:
    """The WP5 checks as an HTML table, in the given order (failures first)."""
    body = []
    for row in rows:
        worst = row["worst_difference_points"]
        error = row["standard_error_points"]
        body.append(
            [
                chip("PASS" if row["passed"] else "FAIL"),
                inline_markdown(row["check"]),
                escape(row["tolerance"]),
                "" if worst is None else f"{worst:+.1f}",
                escape(_at_text(row["worst_at_depth_um"])),
                "" if error is None else f"{error:.2f}",
                escape(row["detail"]),
            ]
        )
    return table(
        [
            "Verdict",
            "Check",
            "Tolerance",
            "Worst Δ (points)",
            "At depth (um)",
            "Model SE",
            "Detail",
        ],
        body,
        numeric={3, 5},
    )


def sensitivity_table(rows: list[dict]) -> str:
    """Every design against its Fig. 6c curve."""
    return table(
        ["Design", "Fig. 6c curve", "Worst Δ (points)", "RMS Δ (points)", "Within ±6"],
        [
            [
                escape(row["design"]),
                escape(row["paper_curve"]),
                f"{row['worst_difference_points']:+.1f}",
                f"{row['rms_difference_points']:.1f}",
                chip("PASS" if row["passed"] else "FAIL"),
            ]
            for row in rows
        ],
        numeric={2, 3},
    )


def photons_per_depth(results: dict) -> str:
    """The photons traced per depth (all replicates together), or their range if they differ."""
    counts = sorted({count for run in results["runs"] for count in run["photons"]})
    return f"{counts[0]:,}" if len(counts) == 1 else f"{counts[0]:,} to {counts[-1]:,}"


def count_failures(rows: list[dict]) -> tuple[int, int]:
    """(failing, total) checks."""
    return sum(not row["passed"] for row in rows), len(rows)


def reproduction_page(context: SiteContext) -> Page:
    """WP5: the paper reproduced in RayCrafter."""
    entries = context.log_entries
    digitised = load_digitised()
    in_focus = context.read_json(RESULTS.format(mode="full"))
    patent_wd = context.read_json(RESULTS.format(mode="full_patent_wd"))
    rows = acceptance.acceptance_rows(in_focus, digitised)
    rows_patent = acceptance.acceptance_rows(patent_wd, digitised)
    failing, total = count_failures(rows)
    failing_patent, _ = count_failures(rows_patent)
    transmission = in_focus["objective_transmission"]

    causes = callout(
        f"{failing} of {total} checks fail (in focus on the emitter)",
        "<p>Grouped by cause (all kept as fails):</p><ul>"
        "<li><strong>Objective surface loss</strong> (" + issue_link(45) + "): the OBA and the "
        "places behind it are 5–7 points high. Our shares are geometric; times the estimated MgF₂ "
        f"transmission (T ≈ {transmission['mgf2_single_layer']:.2f}) they are within 3 points "
        "(extra table, not a verdict).</li>"
        "<li><strong>Fig. 5b shape at 1000 um:</strong> ours has no wide-angle tail; the paper's "
        "is probably non-imaged light around the front lens.</li>"
        "<li><strong>Paths behind the dichroic</strong> (Lens 2 only, HC125, Lens 1 only, and "
        "their order): the paper's model loses light there in something we do not model; Lens 2's "
        "orientation is not stated.</li>"
        "<li><strong>Focus:</strong> in focus on the emitter, the Optimised path is flat with "
        "depth where the paper falls.</li></ul>",
    )
    z3_note = callout(
        "Zemax agrees with RayCrafter on a subset",
        "<p>Z3 traces this geometry in Zemax NSC for a subset (l_s 97.9 um, Optimised and Lens 2 "
        'only, no Fresnel) and passes at every place and depth (<a href="z3.html">Z3</a>). '
        "HC125, Lens 1 only, No lenses, the other l_s and the Fresnel mode were not traced in "
        "Zemax.</p>",
        kind="info",
    )
    open_45 = callout(
        f"Open: Fig. 5a OBA level and OFA trend ({issue_link(45)})",
        "<p>Opened on the first run, where the OBA was high and the OFA fell with depth. In focus "
        "on the emitter the OFA trend checks now pass (table below). The OBA level remains 5–7 "
        "points high: our shares are geometric, with no coating or Fresnel loss in the objective. "
        "Rob decided the × T curves are shown as an estimate, never in a verdict.</p>"
        + cite(entries, "WP5 objective transmission"),
        kind="warn",
    )
    figures_html = "".join(
        figure(
            context.copy_figure(PLOTS.format(mode="full", figure=name)),
            f"{escape(caption)} Paper points are {DIGITISED} (±1–2 points).",
            caption,
        )
        for name, caption in FIGURES
    )
    body = "\n".join(
        [
            section(
                "verdict",
                "Verdict",
                f"<p>{chip('FAIL')} RayCrafter (commit <code>{escape(in_focus['raycrafter_pin'][:7])}"
                f"</code>, {photons_per_depth(in_focus)} photons a depth in "
                f"{in_focus['replicates']} replicates, depths every 25 um) against the paper's "
                f"values, all {DIGITISED} by eye (±1–2 points). Nothing is tuned. The "
                "tolerances are proposed, awaiting Rob's review (decision log, below).</p>"
                + tally(
                    [
                        (str(total - failing), "passing", "ok"),
                        (str(failing), "failing", "bad"),
                    ]
                )
                + causes
                + z3_note
                + open_45,
            ),
            section(
                "checks",
                "Checks, failures first",
                acceptance_table(rows)
                + "<p>Tolerances: ±3 points for Figs 5a, 5b and 6b, ±6 for Fig. 6c; the trend "
                "tolerances are about the paper's own spread plus the digitising uncertainty.</p>"
                + cite(
                    entries,
                    "WP5 acceptance tolerances",
                    "WP5 Optimised fall check",
                    "WP5 reproduction: focus on the emitter",
                ),
            ),
            section(
                "variants",
                "Variants and extras (not verdicts)",
                drilldown(
                    f"<p>The patent's 2.05 mm of water behind the coverslip at depth 0 (focus about "
                    f"80 um above the emitter), which the paper's model may have had: "
                    f"{failing_patent} of {len(rows_patent)} fail.</p>"
                    + acceptance_table(rows_patent),
                    f"Variant 'patent WD behind coverslip': {failing_patent} of {len(rows_patent)} "
                    "fail",
                )
                + drilldown(
                    "<p>Each place behind the objective times its estimated transmission (one "
                    f"quarter-wave MgF₂ layer at normal incidence: T = "
                    f"{transmission['mgf2_single_layer']:.3f}; RayCrafter uncoated "
                    f"{transmission['uncoated_raycrafter']:.3f}), and every digitised Fig. 5b "
                    "point. An estimate of the paper's model, probably 1–3 % optimistic.</p>"
                    + acceptance_table(acceptance.extra_rows(in_focus, digitised))
                    + cite(entries, "WP5 objective transmission"),
                    "Extra: × T (MgF₂) and every Fig. 5b point",
                )
                + drilldown(
                    sensitivity_table(acceptance.sensitivity_rows(in_focus, digitised)),
                    "Sensitivity: every design against its Fig. 6c curve",
                ),
            ),
            section("figures", "Figures", figures_html),
            section(
                "setup",
                "Set-up",
                "<p>Source plane at the tissue top; 0.1 mm N-BK7 coverslip; water to the Olympus "
                "20× (patent embodiment 4, Ø17.1 mm back aperture = OBA); behind it the Ø38 "
                "dichroic aperture, Lens 1, Lens 2 and the H7422 with its recess (Ø7.2 mm bore "
                "behind a 1 mm window, the 22° half-angle as geometry). Details, commands and all "
                "tables: " + source_link("reproduction/README.md") + ".</p>",
            ),
        ]
    )
    return Page(
        file_name="reproduction.html",
        title="Paper reproduction: Zinter & Levene (2011)",
        eyebrow="WP5",
        heading="Reproducing Zinter & Levene (2011)",
        lede=(
            f"Issues {issue_link(28)}, {issue_link(29)}. Figs 5a, 5b, 6b, 6c and 7b rebuilt in "
            "RayCrafter and checked against the paper's digitised values."
        ),
        body=body,
    )
