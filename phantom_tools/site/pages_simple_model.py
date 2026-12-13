"""The simple-model page (issue #74): what the full Monte Carlo adds over a simple model of the
scattered light, from ``simple_model/results/comparison.json`` and ``simple_model/plots/``."""

from __future__ import annotations

import math

from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import cite
from phantom_tools.site.frame import (
    drilldown,
    escape,
    figure,
    issue_link,
    more_detail,
    points,
    section,
    source_link,
    table,
)

COMPARISON_FILE = "simple_model/results/comparison.json"
PLOTS = "simple_model/plots/{name}.png"
FIG_6C = "Fig. 6c layouts"
WP7_LARGE = "WP7, emitter radius 2 mm"
WP7_SMALL = "WP7, emitter radius 0.25 mm"


def set_summary(entry: dict) -> dict:
    """The numbers the page quotes for one set (shares as fractions)."""
    per_depth = entry["per_depth"]
    return {
        "rows": entry["rows_compared"],
        "spearman_low": min(d["spearman"] for d in per_depth),
        "spearman_high": max(d["spearman"] for d in per_depth),
        "same_best": sum(d["pick_within_noise"] for d in per_depth),
        "depths": len(per_depth),
        "worst_shortfall": max(d["pick_shortfall"] for d in per_depth),
        "misordered": sum(d["pairs_misordered"] for d in per_depth),
        "separated": sum(d["pairs_separated"] for d in per_depth),
        "ratio_first": per_depth[0]["ratio_median"],
        "ratio_last": per_depth[-1]["ratio_median"],
        "ratio_low": min(d["ratio_min"] for d in per_depth),
        "ratio_high": max(d["ratio_max"] for d in per_depth),
        "full_rises": entry["follow_ups"]["full_rises"],
        "simple_rises": entry["follow_ups"]["simple_rises"],
        "full_flags": entry["follow_ups"]["full_flags"],
        "simple_flags": entry["follow_ups"]["simple_flags"],
    }


def overview_sentence(comparison: dict) -> str:
    """The overview's one-sentence verdict (HTML), from the comparison."""
    sets = comparison["sets"]
    large, small, layouts = (set_summary(sets[name]) for name in (WP7_LARGE, WP7_SMALL, FIG_6C))
    return (
        "the ballistic light plus a uniform glow from the tissue surface picks a design as good "
        f"as the full model's best at {large['same_best']} of {large['depths']} depths for a "
        f"2 mm field and {layouts['same_best']} of {layouts['depths']} for the paper's layouts, "
        f"but for the WP7 designs has more light from 1 mm deep than from the surface in "
        f"{large['simple_rises']} of {large['rows']} rows (the full model in "
        f"{large['full_rises']}) and, for a 0.25 mm emitter, picks a detector that delivers up to "
        f"{100 * small['worst_shortfall']:.0f} % less, so it cannot replace the full model"
    )


def best_changes(per_depth: list[dict], key: str) -> list[tuple[float, str]]:
    """(depth, best row) where the best row by ``key`` ("full_best" or "simple_best") changes,
    the shallowest depth first."""
    changes = []
    for each in per_depth:
        if not changes or changes[-1][1] != each[key]:
            changes.append((each["depth_um"], each[key]))
    return changes


def switch_text(per_depth: list[dict]) -> str:
    """How the best row changes with depth in both models. A depth where the simple model ties
    the full model's best with another row is named as a tie."""
    full = best_changes(per_depth, "full_best")
    if len(full) < 2:
        return ""
    simple_view = [
        dict(each, simple_best=each["full_best"])
        if each["full_best"] in each.get("simple_ties", [])
        else each
        for each in per_depth
    ]
    if best_changes(simple_view, "simple_best") != full:
        return " The two models' best changes with depth differently."
    steps = ", then ".join(
        f"to {escape(name.split(' ', 1)[1])} at {depth:g} µm" for depth, name in full[1:]
    )
    text = f" In both, the best changes from {escape(full[0][1].split(' ', 1)[1])} {steps}"
    ties = [each for each in per_depth if len(each.get("simple_ties", [])) > 1]
    if ties:
        text += (
            " (the simple model ties "
            + "; ".join(
                f"{' and '.join(escape(n.split(' ', 1)[1]) for n in each['simple_ties'])} at "
                f"{each['depth_um']:g} µm"
                for each in ties
            )
            + ")"
        )
    return text + "."


def _ratio(value: float) -> str:
    return f"{value:.2f}×"


def summary_rows(comparison: dict) -> list[list]:
    """One row per set: ranking, best pick, absolute level and depth trend."""
    rows = []
    for name, entry in comparison["sets"].items():
        s = set_summary(entry)
        best_style = "cell-ok" if s["worst_shortfall"] < 0.05 else "cell-bad"
        trend_bad = (s["simple_rises"] > s["rows"] / 2) != (s["full_rises"] > s["rows"] / 2)
        rows.append(
            [
                escape(name),
                escape(s["rows"]),
                f"{s['spearman_low']:.2f}–{s['spearman_high']:.2f}",
                (
                    f"{s['same_best']} of {s['depths']} depths; worst loss "
                    f"{100 * s['worst_shortfall']:.0f} %",
                    best_style,
                ),
                f"{s['misordered']} of {s['separated']}",
                f"{_ratio(s['ratio_first'])} / {_ratio(s['ratio_last'])}",
                (
                    f"full {s['rows'] - s['full_rises']}, simple {s['rows'] - s['simple_rises']}",
                    "cell-bad" if trend_bad else "cell-ok",
                ),
            ]
        )
    return rows


def row_table(entry: dict, depths_um: list[float]) -> str:
    """Every row of a set: both models at the shallowest and deepest depth, and the falls."""
    rows = []
    for name, row in entry["rows"].items():
        rows.append(
            [
                escape(name),
                points(row["full"][0]),
                points(row["simple"][0]),
                points(row["full"][-1]),
                points(row["simple"][-1]),
                points(row["fall_full"], digits=0),
                points(row["fall_simple"], digits=0),
            ]
        )
    first, last = f"{depths_um[0]:g}", f"{depths_um[-1]:g}"
    return table(
        [
            "Row",
            f"Full % ({first} µm)",
            f"Simple % ({first} µm)",
            f"Full % ({last} µm)",
            f"Simple % ({last} µm)",
            "Full: fall %",
            "Simple: fall %",
        ],
        rows,
        numeric={1, 2, 3, 4, 5, 6},
    )


def _collapsed(section_id: str, summary: str, inner_html: str) -> str:
    """A section that is one collapsed "More detail" (no heading of its own)."""
    return f'<section id="{section_id}">{more_detail(inner_html, summary)}</section>'


def _finding_agrees(context: SiteContext, comparison: dict, large: dict, layouts: dict) -> str:
    """Finding a: both models rank the designs alike (WP7, 2 mm emitter; Fig. 6c layouts)."""
    per_depth = comparison["sets"][FIG_6C]["per_depth"]
    misses = "".join(
        f" (at {each['depth_um']:g} µm it cannot tell "
        + " from ".join(escape(name.split(" ", 1)[1]) for name in each["simple_ties"][:2])
        + f" and picks {escape(each['simple_best'].split(' ', 1)[1])}, "
        f"{100 * each['pick_shortfall']:.0f} % less light)"
        for each in per_depth
        if not each["pick_within_noise"] and len(each["simple_ties"]) > 1
    )
    caption = (
        f"The paper's five Fig. 6c layouts: the simple model's best is as good as the full "
        f"model's at {layouts['same_best']} of {layouts['depths']} depths{misses}. For the 2 mm "
        f"emitter of the WP7 designs (not shown; {large['rows']} rows) it is as good at "
        f"{large['same_best']} of {large['depths']} depths, rank correlation "
        f"{large['spearman_low']:.2f}–{large['spearman_high']:.2f}."
    )
    return section(
        "agrees",
        "Agrees: it picks the best design",
        figure(
            context.copy_figure(PLOTS.format(name="fig_6c_layouts")),
            caption,
            "Fig. 6c layouts: light on the detector against depth, full and simple model",
        ),
    )


def _finding_depth(context: SiteContext, comparison: dict, large: dict) -> str:
    """Finding b: the simple model gets the light's trend with depth wrong."""
    featured = comparison["featured"]
    row = comparison["sets"][WP7_LARGE]["rows"][featured["typical_design"]]
    surface = comparison["glow_check"]["2 mm"][0]
    shallow = comparison["glow_check"]["2 mm"][1]
    caption = (
        f"{escape(featured['typical_design'])} with the 2 mm emitter (the full model's best at "
        f"{featured['depth_um']:g} µm). At the surface the simple model delivers "
        f"{100 * row['simple'][0]:.1f} % of the emitted light, the full model "
        f"{100 * row['full'][0]:.1f} %, because {100 * surface['full_escaped_scattered']:.0f} % of "
        f"the emitted light leaves scattered in the full model and {100 * surface['simple_glow_share']:.1f} "
        f"% in the simple one. From {shallow['depth_um']:g} µm the scattered shares agree but the "
        f"simple model delivers more ({100 * row['simple'][1]:.1f} % against "
        f"{100 * row['full'][1]:.1f} %), so it has more light from 1000 µm than from the surface "
        f"in {large['simple_rises']} of {large['rows']} rows (the full model: {large['full_rises']})."
    )
    return section(
        "depth",
        "Misleads: it gets the light's trend with depth wrong",
        figure(
            context.copy_figure(PLOTS.format(name="typical_design")),
            caption,
            "One WP7 design: delivered light against depth, and the scattered light leaving",
            full_height=True,
        ),
    )


def _finding_small(context: SiteContext, comparison: dict, small: dict) -> str:
    """Finding c: for a small emitter the simple model picks the wrong detector."""
    featured = comparison["featured"]
    # the glow check's second depth is the first with a real glow
    glow = comparison["glow_check"]["0.25 mm"][1]
    deepest = comparison["sets"][WP7_SMALL]["per_depth"][-1]
    # a uniform disc's median radius is its edge radius over the square root of 2
    simple_median_mm = glow["simple_glow_radius_um"] / 1000 / math.sqrt(2)
    caption = (
        f"The 0.25 mm emitter: at {featured['depth_um']:g} µm the simple model picks "
        f"{escape(featured['small_emitter_simple_pick'])}, which delivers "
        f"{100 * deepest['pick_shortfall']:.0f} % less than the full model's best, "
        f"{escape(featured['small_emitter_full_best'])}. Its glow is too narrow: at "
        f"{glow['depth_um']:g} µm the median radius is {glow['full_median_radius_um'] / 1000:.1f} "
        f"mm in the full model, {simple_median_mm:.2f} mm in the simple one "
        f"({glow['simple_glow_radius_um'] / 1000:.2f} mm at its edge). The ranks correlate at "
        f"only {small['spearman_low']:.2f}–{small['spearman_high']:.2f}."
    )
    return section(
        "small",
        "Misleads: for a small emitter it picks the wrong detector",
        figure(
            context.copy_figure(PLOTS.format(name="small_emitter")),
            caption,
            "0.25 mm emitter: the full model's best row and the simple model's pick",
        ),
    )


def _finding_absolute(context: SiteContext, comparison: dict, summaries: list[dict]) -> str:
    """Finding d: the simple model's absolute light levels are off."""
    low = min(each["ratio_low"] for each in summaries)
    high = max(each["ratio_high"] for each in summaries)
    caption = (
        f"Simple / full for every row of the three sets, thin lines, the median bold. Over all "
        f"rows and depths the ratio runs from {_ratio(low)} to {_ratio(high)}. Use the full model "
        "for how much light a design delivers."
    )
    return section(
        "absolute",
        f"Misleads: absolute values are off by {_ratio(low)} to {_ratio(high)}",
        figure(
            context.copy_figure(PLOTS.format(name="ratio_vs_depth")),
            caption,
            "Simple / full against depth for every row",
            full_height=True,
        ),
    )


def simple_model_page(context: SiteContext) -> Page:
    """The comparison of the simple and full models."""
    comparison = context.read_json(COMPARISON_FILE)
    sets = comparison["sets"]
    depths = comparison["depths_um"]
    large, small, layouts = (set_summary(sets[name]) for name in (WP7_LARGE, WP7_SMALL, FIG_6C))
    pins = comparison["raycrafter_pins"]
    glow_rows = [
        [
            escape(size),
            escape(f"{each['depth_um']:g}"),
            f"{each['full_median_radius_um'] / 1000:.2f}",
            f"{each['full_radius_90_um'] / 1000:.2f}",
            f"{each['simple_glow_radius_um'] / 1000:.2f}",
            f"{each['full_mean_cos_in_air']:.3f}",
            points(each["full_escaped_scattered"]),
            points(each["simple_glow_share"]),
        ]
        for size, records in comparison["glow_check"].items()
        for each in records
    ]

    method = _collapsed(
        "model",
        "More detail: the simple model and the checks",
        "<p>Light heading up reaches the tissue top unscattered with probability "
        "exp(−z / (l<sub>s</sub> cos θ)); the downward half is lost. The rest of the upward light "
        "leaves as a uniform Lambertian glow from a disc whose radius is the emitter's radius plus "
        "its depth. Nothing in it comes from the full model.</p>"
        + more_detail(
            "<ul>"
            "<li>The glow is Lambertian in the medium in front of the objective (air for WP7, "
            "water for Fig. 6c), so all of it gets out: no Fresnel loss, no total internal "
            "reflection. Ballistic light beyond the critical angle is lost at the coverslip's "
            "air face, as it really is; the full model sends it back into the tissue, where it "
            "scatters and leaves later.</li>"
            "<li>Fig. 6c uses the paper's 100 × 100 µm box emitter, as the full model's run "
            "did; the glow starts from the disc of the same area.</li>"
            f"<li>Simple model: {comparison['photons_per_depth']:,} photons a depth in "
            f"{comparison['replicates']} replicates. Full model: "
            f"{escape(comparison['full_sampling']['WP7'])} (WP7), "
            f"{escape(comparison['full_sampling'][FIG_6C])} (Fig. 6c). Quantity: "
            f"{escape(comparison['quantity'])}; phantom l<sub>s</sub> 97.9 µm, g 0.9254. Two "
            f"rows count as told apart when they differ by more than "
            f"{comparison['separation_se']:g} standard errors of the difference.</li>"
            "<li>Some WP7 rows carry the same light in both models (the PDA45 and the bare "
            "3.0 mm square always, several Ø12 back-aperture rows too), so they count more than "
            "once in the rank correlation and the pair counts.</li>"
            f"<li>RayCrafter: simple model at {escape(pins['simple'][:8])}, full model (WP7 and "
            f"Fig. 6c) at {escape(pins['WP7 full'][:8])} and {escape(pins['Fig. 6c full'][:8])}. "
            "Choices are in the decision log (2026-12-09).</li>"
            "</ul>"
        )
        + more_detail(
            "<p>The full model's scattered light leaving the tissue into air (Stage A, WP7's "
            "coverslip), beside the simple model's glow. Its angles are close to Lambertian "
            "(mean cos θ 2/3); its size is not the simple model's.</p>"
            + table(
                [
                    "Emitter",
                    "Depth (µm)",
                    "Full: median radius (mm)",
                    "Full: 90 % radius (mm)",
                    "Simple: glow radius (mm)",
                    "Full: mean cos θ in air",
                    "Full: scattered out, % of emitted",
                    "Simple: glow, % of emitted",
                ],
                glow_rows,
                numeric={1, 2, 3, 4, 5, 6, 7},
            ),
            "Check of the glow against the full model",
        ),
    )

    findings = "".join(
        [
            _finding_agrees(context, comparison, large, layouts),
            _finding_depth(context, comparison, large),
            _finding_small(context, comparison, small),
            _finding_absolute(context, comparison, [large, small, layouts]),
            '<p class="note">Both models use the paper\'s 520 nm tissue values and the same '
            "geometric optics (no glass or coating loss), so the percentages are not absolute "
            "predictions.</p>"
            + cite(
                context.log_entries, "A simple model of the scattered light", "one plot per finding"
            ),
        ]
    )
    summary = _collapsed(
        "verdict",
        "More detail: the summary table",
        table(
            [
                "Set",
                "Rows",
                "Rank correlation (by depth)",
                "Best pick as good as the full model's (within 2 SE)",
                "Pairs misordered (summed over depths)",
                "Simple / full (0 / 1000 µm, median)",
                "Rows with less light at 1000 µm than at 0",
            ],
            summary_rows(comparison),
            numeric={1, 2, 5},
        )
        + f"<p>Fig. 6c layouts:{switch_text(sets[FIG_6C]['per_depth'])}</p>",
    )

    every_row = _collapsed(
        "rows",
        "More detail: every row",
        "".join(drilldown(row_table(entry, depths), name) for name, entry in sets.items())
        + f'<p class="cites">Source: {source_link(COMPARISON_FILE)} '
        f"({source_link('simple_model/compare.py')}, {source_link('simple_model/score.py')}); "
        f"issue {issue_link(74)}.</p>",
    )

    return Page(
        file_name="simple_model.html",
        title="Full model versus a simple model",
        eyebrow="#74",
        heading="What the full model adds over a simple one",
        lede=(
            "The simple model is the ballistic light plus a uniform Lambertian glow of radius "
            "emitter radius + depth. Both models go through the same RayCrafter optics, so only "
            "the light leaving the tissue differs."
        ),
        body="\n".join([findings, summary, method, every_row]),
    )
