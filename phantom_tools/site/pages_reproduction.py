"""The paper reproduction page (WP5): RayCrafter's runs of Zinter & Levene (2011) against the
paper's digitised values. The checks are computed by ``reproduction/acceptance.py`` from the
committed results JSON, as ``reproduction/README.md``'s tables are."""

from __future__ import annotations

from phantom_tools.paper import load_audit, load_digitised, load_setup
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
    more_detail,
    section,
    source_link,
    table,
    tally,
)
from phantom_tools.site.reproduction_audit import audit_section
from phantom_tools.site.reproduction_findings import FINDINGS, findings_section
from reproduction import acceptance, coating_effects, plots
from reproduction.objective_transmission import stated_coatings
from reproduction.reproduce_zinter_levene import transmission_text

RESULTS = "reproduction/results/zinter_levene_{mode}.json"
PLOTS = "reproduction/plots/{mode}_fig_{figure}.png"
OVERVIEW = "reproduction/plots/{mode}_overview.png"

# One figure per figure of the paper that has data (see PAPER_FIGURES): (file suffix, caption)
FIGURES = (
    (
        "5a",
        "Fig. 5a: light at the OFA (top) and OBA (bottom), one panel per l_s, against depth / l_s. "
        "The OFA passes; the OBA is high (objective surface loss, #45).",
    ),
    (
        "5b",
        "Fig. 5b: share of the OBA's light inside a circle at the dichroic plane, against θ_f, at "
        "z 0 (top, no check) and 1000 µm (bottom). Ours has no wide-angle tail, so Ø38 is high "
        "at 1000 µm.",
    ),
    (
        "6b",
        "Fig. 6b: each place of the Optimised path, share of all light emitted. The OFA and the "
        "detector pass; the OBA, Dichroic, Lens 1 and Lens 2 are high near the surface.",
    ),
    (
        "6c",
        "Fig. 6c: photocathode / OBA, one panel per configuration, and all five together for the "
        "ordering check. Lens 2 only and HC125 are far too high, Optimised too low at 0 µm.",
    ),
    (
        "7b_simulated",
        "Fig. 7b (simulated): improvement of the Optimised path over Lens 2 only. Not a WP5 check.",
    ),
)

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
    ("6a", "Schematic of the optimised collection path", "No data; its layout is our set-up."),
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


RUNS = (
    ("full", "Full, in focus"),
    ("full_patent_wd", "Full, patent WD"),
    ("quick", "Quick, in focus"),
    ("quick_patent_wd", "Quick, patent WD"),
    ("quick_fixed_focus", "Quick, fixed focus"),
)


def _listed(names: list[str]) -> str:
    """Names as a sentence has them: "A, B and C"."""
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _coatings_callout(context, digitised, stated, failing: int, total: int) -> str:
    """What the stated coatings do to the checks, the losses beside the gains (#99)."""
    runs = [context.read_json(RESULTS.format(mode=mode)) for mode, _label in RUNS]
    fixed = sum(
        len(coating_effects.effect(run, digitised, coating_effects.STATED).fig_6c_fixed)
        for run in runs
    )
    changes = [
        f"{name} ({before['worst_difference_points']:+.1f} to "
        f"{after['worst_difference_points']:+.1f} points)"
        for name, (before, after) in stated.fig_6c.items()
        if name in stated.fig_6c_worse
    ]
    return callout(
        "With the coatings the paper states: Figs 5a and 6b better, Fig. 6c not (not the verdict)",
        f"<p>{stated.failing} of {total} checks fail instead of {failing}; every check gained is in "
        f"Figs 5a and 6b. <strong>In all {len(runs)} runs together, {fixed or 'no'} Fig. 6c check "
        f"is fixed, and here {escape(_listed(changes))} get worse.</strong> A window in front of the "
        "photocathode, which the paper does not mention, would change Fig. 6c more; it is a "
        f"sensitivity case below. Whether the coatings go into the verdict is Rob's decision "
        f"({issue_link(99)}).</p>",
        kind="warn",
    )


def _broken_by_the_window(row: dict, stated: coating_effects.Effect) -> str:
    """A check that the assumed window breaks, with its worst differences where it has them (the
    ordering and the falls have none; the stated coatings' is at hand for the Fig. 6c curves)."""
    points = row["worst_difference_points"]
    if points is None:
        return row["check"]
    curve = row["check"].removeprefix("Fig. 6c ")
    if curve not in stated.fig_6c:
        return f"{row['check']} ({points:+.1f} points with the window)"
    with_stated = stated.fig_6c[curve][1]["worst_difference_points"]
    return (
        f"{row['check']} ({with_stated:+.1f} points with the stated coatings, "
        f"{points:+.1f} with the window)"
    )


def _variant_coatings_note(results: dict, digitised: dict) -> str:
    """What the coatings, and the assumed window, do to the patent WD variant."""
    stated = coating_effects.effect(results, digitised, coating_effects.STATED)
    window = coating_effects.effect(
        results, digitised, coating_effects.SENSITIVITIES[coating_effects.WINDOW]
    )
    broken = [_broken_by_the_window(row, stated) for row in window.broken]
    text = (
        f"With the stated coatings in, {stated.failing} fail and "
        f"{len(stated.broken) or 'no'} passing check breaks."
    )
    if broken:
        text += (
            " <strong>With a bare window as well (our assumption), a passing check fails: "
            f"{escape(_listed(broken))}.</strong>"
        )
    return f"<p>{text}</p>"


def _effects_table(context, digitised) -> str:
    """Every check that changes, for each run, with the stated coatings and each sensitivity."""
    rows = []
    for mode, label in RUNS:
        results = context.read_json(RESULTS.format(mode=mode))
        for cells in coating_effects.effect_cells(results, digitised):
            rows.append([escape(label), *(escape(cell) for cell in cells)])
    return table(
        ["Run", "Losses in", "Failing of 30", "FAIL to PASS", "PASS to FAIL"], rows, numeric={2}
    )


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
    independent = acceptance.independent_transmission()
    coated = acceptance.coated_rows(in_focus, digitised)
    lens_1 = stated_coatings()["lens_1"]
    stated = coating_effects.effect(in_focus, digitised, coating_effects.STATED)
    window = coating_effects.effect(
        in_focus, digitised, coating_effects.SENSITIVITIES[coating_effects.WINDOW]
    )
    offsets = [
        row
        for row in coated
        if row["check"].startswith(("Fig. 5a", "Fig. 6b"))
        and row["worst_difference_points"] is not None
    ]
    worst = max(abs(row["worst_difference_points"]) for row in offsets)
    passing = sum(row["passed"] for row in offsets)
    coated_offsets = f"{passing} of {len(offsets)} pass, the worst {worst:.1f} points off"

    coatings_note = _coatings_callout(context, digitised, stated, failing, total)
    rims = context.read_json(FINDINGS)["fig_5b_rim_test"]
    causes = callout(
        f"{failing} of {total} checks fail{acceptance.primary_label()} (in focus on the emitter)",
        "<p>Grouped by cause (all kept as fails):</p><ul>"
        "<li><strong>Objective surface loss</strong> (" + issue_link(45) + "): the OBA and the "
        "places behind it are 5–7 points high. Our shares are geometric. With the paper's stated "
        f"coatings in (T {transmission['coated']:.2f} for the objective) {coated_offsets}; Evident's "
        f"published transmission is {independent['transmittance_percent']:g} % (extra tables, not "
        "verdicts).</li>"
        "<li><strong>Fig. 5b shape at 1000 µm:</strong> ours has no wide-angle tail. Clear lens rims "
        "inside the objective could make one of the paper's size (tested for l_s 100 only), but then "
        f"Ø23 holds {rims['clear_rims_23']:.1f} % where the paper has {rims['paper_digitised_23']:g} %. "
        "The cause is not demonstrated (" + issue_link(100) + ").</li>"
        "<li><strong>Paths behind the dichroic</strong> (Lens 2 only, HC125, Lens 1 only, and "
        "their order): the paper's model loses light there in something we do not model; Lens 2's "
        "orientation is not stated.</li>"
        "<li><strong>Focus:</strong> in focus on the emitter, the Optimised path is flat with "
        "depth where the paper falls.</li></ul>",
    )
    z3_note = callout(
        "Zemax agrees with RayCrafter on a subset",
        "<p>Z3 traces this geometry in Zemax NSC for a subset (l_s 97.9 µm, Optimised and Lens 2 "
        'only, no Fresnel) and passes at every place and depth (<a href="z3.html">Z3</a>). '
        "HC125, Lens 1 only, No lenses, the other l_s and the Fresnel mode were not traced in "
        "Zemax.</p>",
        kind="info",
    )
    open_45 = callout(
        f"Open: Fig. 5a OBA level and OFA trend ({issue_link(45)})",
        "<p>Opened on the first run, where the OBA was high and the OFA fell with depth. In focus "
        "on the emitter the OFA trend checks now pass (table below). The OBA level remains 5–7 "
        "points high: our shares are geometric, with no coating or Fresnel loss in the objective.</p>"
        + cite(entries, "WP5 objective transmission"),
        kind="warn",
    )
    below = sorted(-difference for difference in plots.fig_7b_differences(in_focus, digitised))
    extra_captions = {
        "7b_simulated": f" Ours is {below[0]:.0f}–{below[-1]:.0f} points below the paper's, "
        "because our Fig. 6c Lens 2 only reads too high."
    }
    overview_figure = figure(
        context.copy_figure(OVERVIEW.format(mode="full")),
        "Every WP5 check: its worst difference from the paper's "
        f"{DIGITISED} values over its tolerance (shaded: within). Trend and ordering checks have "
        "no difference in points and show only their verdict. Computed from the results file by "
        f"{source_link('reproduction/acceptance.py')}.",
        "Overview of the WP5 checks",
        full_height=True,
    )
    figures_html = (
        "<p>One figure per paper figure, one panel per curve, on the paper's axes. Each panel "
        "gives its check's verdict and worst Δ; the strip below it is ours − paper.</p>"
        + more_detail(
            "<p>Blue line: ours, with a ±1 standard error band (often thinner than the line). Open "
            f"black markers: the paper's values, {DIGITISED} by eye (a bar is a range). Orange "
            "boxes: the WP5 tolerance around each paper value. Residuals: green circles within "
            "tolerance, red crosses outside; over an x range, the worst value in it. Dashed blue: "
            "with the paper's stated coatings in (" + issue_link(99) + "), in no verdict. Grey "
            "lines in a panel's heading are extras, not verdicts.</p>",
            "How to read the figures",
        )
        + "".join(
            figure(
                context.copy_figure(PLOTS.format(mode="full", figure=name)),
                f"{escape(caption)}{escape(extra_captions.get(name, ''))} Paper points are "
                f"{DIGITISED} (±1–2 points).",
                caption,
                full_height=True,
            )
            for name, caption in FIGURES
        )
        + drilldown(paper_figures_table(rows), "Every figure of the paper, and why some are not "
                    "reproduced")
    )  # fmt: skip
    body = "\n".join(
        [
            section(
                "verdict",
                "Verdict",
                f"<p>{chip('FAIL')} RayCrafter (commit <code>{escape(in_focus['raycrafter_pin'][:7])}"
                f"</code>, {photons_per_depth(in_focus)} photons a depth in "
                f"{in_focus['replicates']} replicates, depths every 25 µm) against the paper's "
                f"values, all {DIGITISED} by eye (±1–2 points). Nothing is tuned. The "
                "tolerances were reviewed and accepted by Rob (decision log, below).</p>"
                + tally(
                    [
                        (str(total - failing), "passing", "ok"),
                        (str(failing), "failing", "bad"),
                    ]
                )
                + overview_figure
                + causes
                + coatings_note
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
            findings_section(context),
            section(
                "variants",
                "Variants and extras (not verdicts)",
                drilldown(
                    f"<p>The patent's 2.05 mm of water behind the coverslip at depth 0 (focus about "
                    f"80 µm above the emitter), which the paper's model may have had: "
                    f"{failing_patent} of {len(rows_patent)} fail.</p>"
                    + figure(
                        context.copy_figure(OVERVIEW.format(mode="full_patent_wd")),
                        "Variant 'patent WD behind coverslip': every check, as above.",
                        "Overview of the checks, variant patent WD",
                        full_height=True,
                    )
                    + _variant_coatings_note(patent_wd, digitised)
                    + acceptance_table(rows_patent),
                    f"Variant 'patent WD behind coverslip': {failing_patent} of {len(rows_patent)} "
                    "fail",
                )
                + drilldown(
                    "<p>Each place times the transmission up to it: MgF₂ on the objective, the "
                    "vendors' limits for Lens 1 and Lens 2. Nothing is taken for what the paper does "
                    f"not state. {stated.failing} of {total} checks fail with these coatings, "
                    f"{failing} without ({issue_link(99)}).</p>"
                    + more_detail(
                        "<p>The transmission is the central ray's, every face at normal incidence: "
                        f"RayCrafter has no loss per ray yet ({issue_link(540, 'raycrafter')}). "
                        + inline_markdown(transmission_text(in_focus))
                        + " Lens 1 (OptoSigma A55) is at the vendor's limit, "
                        f"{lens_1['reflectance_percent']:g} % a face; the vendor's theoretical "
                        f"curve has {lens_1['reflectance_percent_curve']:.2f} %. Sources: "
                        f"{source_link('reproduction/coatings_stated.json')}.</p>",
                    )
                    + acceptance_table(coated),
                    "Extra: with the coatings the paper states (coated)",
                )
                + drilldown(
                    "<p>Every check that changes, in every run, with one thing changed at a time. "
                    "<strong>The window is our assumption, not stated</strong>: bare fused silica, "
                    f"passing {100 * transmission['assumed_window_passes']:.1f} %, at every PMT "
                    "(the HC125's is not modelled, so it is given the H7422 window's value).</p>"
                    + _effects_table(context, digitised)
                    + "<p>Fig. 6c in the full in-focus run, worst difference in points (±6). New "
                    "wrong pairs in the ordering check: "
                    f"{escape(coating_effects.pair_text(stated))} with the stated coatings; "
                    f"{escape(coating_effects.pair_text(window))} with the window.</p>"
                    + table(
                        ["Fig. 6c", "No coatings", "Stated coatings", "+ window (assumed)"],
                        [
                            [escape(cell) for cell in cells]
                            for cells in coating_effects.fig_6c_cells(in_focus, digitised)
                        ],
                    ),
                    "Extra: what the coatings change, check by check, and our assumptions",
                )
                + drilldown(
                    acceptance_table(acceptance.extra_rows(in_focus, digitised)),
                    "Extra: every digitised Fig. 5b point",
                )
                + drilldown(
                    "<p>The eight OBA-offset checks with each place times the manufacturer's "
                    f"transmission of the objective at 520 nm ({independent['transmittance_percent']:g}"
                    f" ± {independent['uncertainty_percent']:g} %, read from Evident's published "
                    "curve for the XLUMPLFLN20XW; the uncertainty is the reading of the graph, not "
                    "unit-to-unit spread). A row passes only if it passes across it. Extra rows, not "
                    "verdicts: the checks above stand "
                    f"({issue_link(73)}).</p>"
                    + acceptance_table(acceptance.independent_rows(in_focus, digitised))
                    + more_detail(
                        "<p>"
                        f'<a href="{escape(independent["source"]["graph_url"])}">Source graph</a>. '
                        + escape(independent["how_read"])
                        + " "
                        + escape(independent["caveats"])
                        + "</p>",
                        "Source, how it was read, caveats",
                    )
                    + cite(entries, "manufacturer's curve"),
                    "Extra: × T (Evident), the manufacturer's transmission (8 checks)",
                )
                + drilldown(
                    sensitivity_table(acceptance.sensitivity_rows(in_focus, digitised))
                    + figure(
                        context.copy_figure(PLOTS.format(mode="full", figure="6c_sensitivity")),
                        "Every design against its Fig. 6c curve (sensitivity runs, not verdicts). "
                        f"Paper points are {DIGITISED}.",
                        "Fig. 6c sensitivity",
                        full_height=True,
                    ),
                    "Sensitivity: every design against its Fig. 6c curve",
                ),
            ),
            section("figures", "Figures", figures_html),
            audit_section(load_setup(), load_audit(), digitised, in_focus, rows),
            section(
                "setup",
                "Set-up",
                "<p>Source plane at the tissue top; 0.1 mm N-BK7 coverslip; water to the Olympus "
                "20× (patent embodiment 4, Ø17.1 mm back aperture = OBA); behind it the Ø38 "
                "dichroic aperture, Lens 1, Lens 2 and the H7422 with its recess (Ø7.2 mm bore "
                "behind a 1 mm window, the 22° half-angle as geometry). Assumed, not stated by the "
                "paper: the window is fused silica, and the OFA is a Ø4.4 mm disc at the "
                "objective's front, a stand-in for its clear diameter. The coverslip absorbs "
                "nothing here (N-BK7 absorbs about 4e-5 per pass in Zemax, negligible against the "
                "tolerances). Details, commands "
                "and all tables: "
                + source_link("reproduction/README.md")
                + ".</p>"
                + cite(entries, "Z1 comparison tolerances", "Z0 passed", "H7422 window glass"),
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
