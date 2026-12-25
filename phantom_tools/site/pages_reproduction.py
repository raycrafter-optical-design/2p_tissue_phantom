"""The paper reproduction page (WP5): the figures first, then the findings, then the tables in
closed drill-downs (#112). RayCrafter's runs of Zinter & Levene (2011) against the
paper's digitised values. The checks are computed by ``reproduction/acceptance.py`` from the
committed results JSON, as ``reproduction/README.md``'s tables are."""

from __future__ import annotations

from phantom_tools.paper import load_audit, load_digitised, load_setup
from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import cite
from phantom_tools.site.frame import (
    DIGITISED,
    chip,
    drilldown,
    escape,
    figure,
    inline_markdown,
    issue_link,
    section,
    section_body,
    source_link,
    table,
)
from phantom_tools.site.pages_paths import zemax_comparison_commits
from phantom_tools.site.reproduction_audit import audit_section
from phantom_tools.site.reproduction_findings import (
    FINDINGS,
    category_tally,
    causes_table,
    fig_5b_note,
)
from phantom_tools.site.reproduction_headlines import _listed, headline_section
from phantom_tools.site.rim_light import read_rim_light_numbers
from phantom_tools.site.zemax_square import read_square_numbers
from reproduction import acceptance, plots, site_figures
from reproduction.findings import coatings_condition

RESULTS = "reproduction/results/zinter_levene_{mode}.json"
Z3_FULL_COMPARISON = "zemax_runs/z3_end_to_end/comparison/full/comparison.json"
SITE_FIGURES = "reproduction/plots/{file}"

# Every figure of the paper (PMC3482884): (figure, what it shows, how it is used here). The
# reproduced ones link to their figure above.
PAPER_FIGURES = (
    ("1", "Ray diagram: emission through the objective, with and without scattering",
     "Schematic, no data."),
    ("2", "Zemax and SolidWorks drawings of the Olympus 20× objective",
     "No data; used to choose patent embodiment 4 (#20)."),
    ("3a, 3b", "Zemax ray traces: scattered photons at the OFA; the unfolded collection path",
     "Diagrams, no data."),
    ("4a–c", "Renderings of the objective, detector housing and PMT", "Drawings, no data."),
    ("5a", "OFA and OBA against depth / l_s, three l_s", "Reproduced."),
    ("5b", "OBA light inside a circle against θ_f, z 0 and 1000 µm", "Reproduced."),
    ("6a", "Schematic of the optimised collection path", "No data; its layout is the reproduction's."),
    ("6b", "Each aperture of the Optimised path against depth", "Reproduced."),
    ("6c", "Photocathode / OBA, five configurations", "Reproduced."),
    ("7a", "Measured phantom intensity against depth (log), three phantoms",
     "Not reproduced: a bench measurement (it fits the phantoms' l_s), not a model output; "
     "not digitised."),
    ("7b", "Improvement of Optimised over Lens 2 only: simulated and measured",
     "Simulated curve reproduced (no WP5 check). The measured curve is not digitised (the text: it "
     "grows more slowly beyond about 600 µm, to about 50 % at 1000 µm, because of background)."),
    ("8a–e", "In-vivo images of mouse cortex", "Micrographs, no data."),
    ("Table 1", "Phantom scattering properties", "Used as inputs: the l_s 48.95, 73.43, 97.9 µm."),
)  # fmt: skip


def paper_figures_table(rows: list[dict]) -> str:
    """Every figure of the paper and what is done with it here; for a reproduced figure, its
    WP5 checks (counted from ``rows``, the acceptance rows) and how many fail."""
    body = []
    for number, shows, here in PAPER_FIGURES:
        checks = [row for row in rows if plots.figure_of_check(row["check"]) == number]
        if checks:
            failing, total = count_failures(checks)
            here += f" {total} checks, {failing} fail."
        body.append([escape(number), escape(shows), escape(here)])
    return table(["Paper figure", "Shows", "Here"], body)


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
            "At depth (µm)",
            "Model SE",
            "Detail",
        ],
        body,
        numeric={3, 5},
    )


def photons_per_depth(results: dict) -> str:
    """The photons traced per depth (all replicates together), or their range if they differ."""
    counts = sorted({count for run in results["runs"] for count in run["photons"]})
    return f"{counts[0]:,}" if len(counts) == 1 else f"{counts[0]:,} to {counts[-1]:,}"


def count_failures(rows: list[dict]) -> tuple[int, int]:
    """(failing, total) checks."""
    return sum(not row["passed"] for row in rows), len(rows)


# The paper's names for the places along the path, in plain words (Figs 5a and 6b only)
PLACE_WORDS = (
    ("OFA", "into the objective"),
    ("OBA", "out of the objective"),
    ("Dichroic", "after the dichroic"),
    ("Lens 1", "after lens 1"),
    ("Lens 2", "after lens 2"),
    ("Detector", "on the detector"),
    (", l_s ", " at scattering length "),
)


def _curves(rows: list[dict], prefix: str, passed: bool) -> list[dict]:
    """The checks of one figure's curves (those with a difference in points) that pass (or fail)."""
    return [
        row
        for row in rows
        if row["check"].startswith(prefix)
        and row["worst_difference_points"] is not None
        and row["passed"] is passed
    ]


def _name(row: dict, prefix: str, plain_places: bool) -> str:
    name = row["check"].removeprefix(prefix).strip()
    if plain_places:
        for paper_word, plain in PLACE_WORDS:
            name = name.replace(paper_word, plain)
    return name


def _outcome(rows: list[dict], prefix: str, tolerance: float, plain_places: bool = False) -> str:
    """Which of a figure's curves are within the tolerance of the paper and which are not."""
    passing, failing = _curves(rows, prefix, True), _curves(rows, prefix, False)
    if not failing:
        return f"All {len(passing)} curves are within {tolerance:g} points of the paper."
    names = _listed([_name(row, prefix, plain_places) for row in failing])
    if passing:
        within = _listed([_name(row, prefix, plain_places) for row in passing])
        return f"Within {tolerance:g} points of the paper: {within}. Outside: {names}."
    return f"None of the {len(failing)} curves is within {tolerance:g} points of the paper."


def figures_section(context: SiteContext, rows: list[dict]) -> str:
    """The four figures, the collection layouts first, each with a caption of two or three
    sentences built from the checks."""
    paper_points = f"Paper values are {DIGITISED} by eye (±2 points)."
    captions = {
        "layouts": (
            "The paper's five collection layouts, the best first (its Fig. 6c)",
            "How much of the light leaving the objective reaches the detector, from the tissue "
            "surface to 1000 µm deep. " + _outcome(rows, "Fig. 6c ", acceptance.FIG_6C_TOLERANCE),
        ),
        "stages": (
            "Along the Optimised layout, from the tissue to the detector (Fig. 6b)",
            "The light left at each place, as a share of all the light emitted. "
            + _outcome(rows, "Fig. 6b ", acceptance.FIG_5A_6B_TOLERANCE, plain_places=True),
        ),
        "objective": (
            "The objective alone, for three scattering lengths (Fig. 5a)",
            "The light entering and leaving the objective. "
            + _outcome(rows, "Fig. 5a ", acceptance.FIG_5A_6B_TOLERANCE, plain_places=True),
        ),
        "spread": (
            "How widely the light spreads behind the objective, from 1000 µm deep (Fig. 5b)",
            "The share of the light leaving the objective that is inside a circle behind it, "
            "against the circle's angular radius. The check is at the Ø38 mm circle: "
            + _outcome(rows, "Fig. 5b ", acceptance.FIG_5A_6B_TOLERANCE)
            + " The paper's curves level off below 100 %; the model's do not.",
        ),
    }
    parts = []
    for name, (heading, caption) in captions.items():
        source = context.copy_figure(SITE_FIGURES.format(file=site_figures.FIGURE_FILES[name]))
        parts.append(
            f"<h3>{escape(heading)}</h3>"
            + figure(source, f"{escape(caption)} {paper_points}", heading, full_height=True)
        )
    return "".join(parts)


def reproduction_page(context: SiteContext) -> Page:
    """WP5: the paper reproduced in RayCrafter."""
    entries = context.log_entries
    digitised = load_digitised()
    in_focus = context.read_json(RESULTS.format(mode="full"))
    rows = acceptance.acceptance_rows(in_focus, digitised)
    failing, total = count_failures(rows)
    findings = context.read_json(FINDINGS)
    audit = section_body(audit_section(load_setup(), load_audit(), digitised, in_focus, rows))
    setup = (
        "<p>Source plane at the tissue top; 0.1 mm N-BK7 coverslip; water to the Olympus "
        "20× (patent embodiment 4, Ø17.1 mm back aperture); behind it the Ø38 dichroic "
        "aperture, Lens 1, Lens 2 and the H7422 with its recess (Ø7.2 mm bore behind a 1 mm "
        "window, the 22° half-angle as geometry) and "
        "the paper's 5 × 5 mm photocathode. Assumed, not stated by the paper: the window "
        "is fused silica, and the objective's front aperture is a Ø4.4 mm disc at its front. "
        "Details, commands and every table: "
        + source_link("reproduction/README.md")
        + ".</p>"
        + cite(entries, "Z1 comparison tolerances", "Z0 passed", "H7422 window glass")
    )
    body = "\n".join(
        [
            section(
                "figures",
                "The model against the paper",
                f"<p>{chip('FAIL')} <strong>{failing} of {total} checks against the paper's "
                "figures fail.</strong> Blue line: the RayCrafter model (commit <code>"
                f"{escape(in_focus['raycrafter_pin'][:7])}</code>, {photons_per_depth(in_focus)} "
                "photons a depth), with the paper's square photocathode and its coatings. "
                "Black dots: Zinter &amp; Levene (2011), with bars for the reading "
                "uncertainty. Nothing is fitted to the paper.</p>"
                f"<p>{escape(coatings_condition(findings))}</p>" + figures_section(context, rows),
            ),
            headline_section(
                findings,
                in_focus,
                acceptance.independent_transmission()["transmittance_percent"],
                context.read_json(Z3_FULL_COMPARISON),
                read_square_numbers(context),
                read_rim_light_numbers(context),
            ),
            section(
                "details",
                "Tables",
                drilldown(
                    acceptance_table(rows)
                    + f"<p>Tolerances: ±{acceptance.FIG_5A_6B_TOLERANCE:g} points for Figs 5a, 5b "
                    f"and 6b, ±{acceptance.FIG_6C_TOLERANCE:g} for Fig. 6c; the trend "
                    "tolerances are about the paper's own spread plus the digitising uncertainty."
                    "</p>"
                    + cite(
                        entries,
                        "WP5 acceptance tolerances",
                        "WP5 Optimised fall check",
                        "WP5 reproduction: focus on the emitter",
                    ),
                    f"All {total} checks, failures first",
                )
                + drilldown(
                    category_tally(findings) + fig_5b_note(findings) + causes_table(findings),
                    "Every check by cause",
                )
                + drilldown(
                    acceptance_table(acceptance.no_loss_rows(in_focus, digitised)),
                    "Sensitivity: the checks with no surface losses",
                )
                + drilldown(audit, "What the paper says, against this set-up")
                + drilldown(setup, "Set-up")
                + drilldown(
                    paper_figures_table(rows),
                    "Every figure of the paper, and why some are not reproduced",
                ),
            ),
        ]
    )
    return Page(
        file_name="reproduction.html",
        raycrafter_commits=tuple(findings["raycrafter_pins"]),
        zemax_comparison_commits=zemax_comparison_commits(context),
        title="Paper reproduction: Zinter & Levene (2011)",
        eyebrow="WP5",
        heading="Reproducing Zinter & Levene (2011)",
        lede=(
            "The paper's Figs 5a, 5b, 6b and 6c rebuilt in RayCrafter and drawn against the "
            f"paper's own values (issues {issue_link(28)}, {issue_link(29)})."
        ),
        body=body,
    )
