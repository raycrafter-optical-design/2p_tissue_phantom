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
from phantom_tools.site.reproduction_audit import audit_section
from phantom_tools.site.reproduction_findings import FINDINGS, category_tally, causes_table
from phantom_tools.site.reproduction_headlines import headline_section
from reproduction import acceptance, plots, site_figures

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
    ("6a", "Schematic of the optimised collection path", "No data; its layout is the set-up used here."),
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
    ("l_s ", "scattering length "),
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


def _listed(names: list[str]) -> str:
    """Names as a sentence has them: "A; B and C"."""
    return " and ".join(["; ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _outcome(
    rows: list[dict], coated: list[dict], prefix: str, tolerance: str, plain_places: bool = False
) -> str:
    """Which of a figure's curves are within the tolerance of the paper and which are not; and,
    where the stated coatings change that, how many of the failing ones pass with them."""
    passing, failing = _curves(rows, prefix, True), _curves(rows, prefix, False)
    if not failing:
        return f"All {len(passing)} curves are within {tolerance} points of the paper."
    names = _listed([_name(row, prefix, plain_places) for row in failing])
    if passing:
        within = _listed([_name(row, prefix, plain_places) for row in passing])
        text = f"Within {tolerance} points of the paper: {within}. Not: {names}."
    else:
        text = f"None of the {len(failing)} curves is within {tolerance} points of the paper."
    coated_passes = {row["check"]: row["passed"] for row in coated}
    fixed = sum(
        coated_passes.get(row["check"] + acceptance.COATED_SUFFIX, False) for row in failing
    )
    if fixed:
        text += (
            " The model has no loss at the glass surfaces: with the coatings the paper states, "
            f"{fixed} of these {len(failing)} are within {tolerance} points."
        )
    return text


def figures_section(context: SiteContext, rows: list[dict], coated: list[dict]) -> str:
    """The four figures, the collection layouts first, each with a caption of two or three
    sentences built from the checks."""
    paper_points = f"Paper values are {DIGITISED} by eye (±2 points)."
    captions = {
        "layouts": (
            "The paper's five collection layouts, the best first (its Fig. 6c)",
            "How much of the light leaving the objective reaches the detector, from the tissue "
            "surface to 1000 µm deep. " + _outcome(rows, coated, "Fig. 6c ", "6"),
        ),
        "stages": (
            "Along the Optimised layout, from the tissue to the detector (Fig. 6b)",
            "The light left at each place, as a share of all the light emitted. "
            + _outcome(rows, coated, "Fig. 6b ", "3", plain_places=True),
        ),
        "objective": (
            "The objective alone, for three scattering lengths (Fig. 5a)",
            "The light entering and leaving the objective. "
            + _outcome(rows, coated, "Fig. 5a ", "3", plain_places=True),
        ),
        "spread": (
            "How widely the light spreads behind the objective, from 1000 µm deep (Fig. 5b)",
            "The share of the light leaving the objective that is inside a circle behind it, "
            "against the circle's angular radius. The check is at the Ø38 mm circle: "
            + _outcome(rows, coated, "Fig. 5b ", "3")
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
    coated = acceptance.coated_rows(in_focus, digitised)
    findings = context.read_json(FINDINGS)
    audit = section_body(audit_section(load_setup(), load_audit(), digitised, in_focus, rows))
    setup = (
        "<p>Source plane at the tissue top; 0.1 mm N-BK7 coverslip; water to the Olympus "
        "20× (patent embodiment 4, Ø17.1 mm back aperture); behind it the Ø38 dichroic "
        "aperture, Lens 1, Lens 2 and the H7422 with its recess (Ø7.2 mm bore behind a 1 mm "
        "window, the 22° half-angle as geometry). Assumed, not stated by the paper: the window "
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
                "photons a depth). Circles: Zinter &amp; Levene (2011). Nothing is fitted to the "
                "paper.</p>" + figures_section(context, rows, coated),
            ),
            headline_section(
                findings,
                coated,
                in_focus,
                acceptance.independent_transmission()["transmittance_percent"],
                context.read_json(Z3_FULL_COMPARISON),
            ),
            section(
                "details",
                "Tables",
                drilldown(
                    acceptance_table(rows)
                    + "<p>Tolerances: ±3 points for Figs 5a, 5b and 6b, ±6 for Fig. 6c; the trend "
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
                    category_tally(findings) + causes_table(findings),
                    "Every check by cause",
                )
                + drilldown(
                    acceptance_table(coated),
                    "The checks with the coatings the paper states",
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
        title="Paper reproduction: Zinter & Levene (2011)",
        eyebrow="WP5",
        heading="Reproducing Zinter & Levene (2011)",
        lede=(
            "The paper's Figs 5a, 5b, 6b and 6c rebuilt in RayCrafter and drawn against the "
            f"paper's own values (issues {issue_link(28)}, {issue_link(29)})."
        ),
        body=body,
    )
