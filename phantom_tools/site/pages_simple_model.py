"""The simple-model page (issue #74): what the full Monte Carlo adds over a simple model of the
scattered light, from ``simple_model/results/comparison.json`` and ``simple_model/plots/``.

The headings and sentences state outcomes. If a new comparison no longer supports one, the site does
not build (``_require``), as for the reproduction's headline text.
"""

from __future__ import annotations

import math
import statistics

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
from phantom_tools.site.reproduction_headlines import _require

COMPARISON_FILE = "simple_model/results/comparison.json"
PLOTS = "simple_model/plots/{name}.png"
FIG_6C = "Fig. 6c layouts"
WP7_LARGE = "WP7, emitter radius 2 mm"
WP7_SMALL = "WP7, emitter radius 0.25 mm"

CLEAR_LOSS = 0.05  # a pick that loses this share of the best design's light is plainly not the best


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
        "full_median_fall": statistics.median(r["fall_full"] for r in entry["rows"].values()),
        "simple_median_fall": statistics.median(r["fall_simple"] for r in entry["rows"].values()),
    }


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
        best_style = "cell-ok" if s["worst_shortfall"] < CLEAR_LOSS else "cell-bad"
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


def _pick_result(summary: dict) -> str:
    """How often the simple model's pick is right in one set, and what the worst pick loses."""
    return (
        f"right at {summary['same_best']} of {summary['depths']} depths, worst loss "
        f"{100 * summary['worst_shortfall']:.0f} % of the light, rank correlation "
        f"{summary['spearman_low']:.2f}–{summary['spearman_high']:.2f}"
    )


def best_design_text(large: dict, small: dict, layouts: dict) -> tuple[str, str, str]:
    """Finding a, whether the simple model picks the best design: heading, note and caption.

    Parameters
    ----------
    large, small, layouts
        ``set_summary`` of the WP7 designs with the 2 mm and the 0.25 mm emitter, and of the
        Fig. 6c layouts.

    Raises
    ------
    ValueError
        If the simple model no longer fails for the 0.25 mm emitter and succeeds for the others.
    """
    _require(
        small["same_best"] < small["depths"] / 2 and small["worst_shortfall"] >= CLEAR_LOSS,
        "the simple model misses the best design for the 0.25 mm emitter",
    )
    for summary, name in ((large, "the 2 mm emitter"), (layouts, "the Fig. 6c layouts")):
        _require(
            summary["same_best"] == summary["depths"] and summary["worst_shortfall"] < CLEAR_LOSS,
            f"the simple model picks the best design at every depth for {name}",
        )
    _require(
        layouts["spearman_low"] < 1 and layouts["misordered"] > 0,
        "the simple model puts some of the other Fig. 6c layouts in the wrong order",
    )

    heading = (
        f"Misleads: with the 0.25 mm emitter it picks the best design at {small['same_best']} of "
        f"{small['depths']} depths (2 mm emitter: {large['same_best']} of {large['depths']}; "
        f"Fig. 6c layouts: {layouts['same_best']} of {layouts['depths']})"
    )
    note = (
        "A pick is right when the full model gives it as much light as the best design, within "
        f"2 standard errors. WP7 designs, 0.25 mm emitter ({small['rows']} rows): "
        f"{_pick_result(small)}. The same designs, 2 mm emitter: {_pick_result(large)}. "
        "Neither is plotted here."
    )
    caption = (
        f"The paper's five Fig. 6c layouts: {_pick_result(layouts)}. At some depths the "
        "layouts below the best are in the wrong order."
    )
    return heading, note, caption


def _finding_best_design(
    context: SiteContext, comparison: dict, large: dict, small: dict, layouts: dict
) -> str:
    """Finding a: the best design is missed for the 0.25 mm emitter, found for the other sets."""
    _require(comparison["separation_se"] == 2, "a pick is right within 2 standard errors")
    heading, note, caption = best_design_text(large, small, layouts)
    return section(
        "best-design",
        heading,
        f"<p>{note}</p>"
        + figure(
            context.copy_figure(PLOTS.format(name="fig_6c_layouts")),
            caption,
            "Fig. 6c layouts: light on the detector against depth, full and simple model",
        ),
    )


def depth_text(featured_design: str, glow: dict, large: dict, small: dict) -> tuple[str, str]:
    """Finding b, the trend of the light with depth: heading and caption.

    Parameters
    ----------
    featured_design
        The WP7 design plotted.
    glow
        ``glow_check`` of the 0.25 mm emitter at the deepest depth.
    large, small
        ``set_summary`` of the WP7 designs with the 2 mm and the 0.25 mm emitter.

    Raises
    ------
    ValueError
        If the trends no longer differ as the sentences say.
    """
    _require(
        small["full_rises"] == 0 and small["simple_rises"] > small["rows"] / 2,
        "with the 0.25 mm emitter the light falls in the full model and mostly rises in the "
        "simple one",
    )
    _require(
        large["full_rises"] == large["simple_rises"] == 0,
        "with the 2 mm emitter the light falls in every row of both models",
    )
    _require(
        large["simple_median_fall"] > large["full_median_fall"],
        "with the 2 mm emitter the light falls more steeply in the simple model",
    )
    full_radius_um = glow["full_median_radius_um"]
    simple_radius_um = glow["simple_glow_radius_um"] / math.sqrt(2)  # half of a uniform disc
    _require(simple_radius_um < full_radius_um, "the simple model's glow is narrower")

    heading = (
        "Misleads: with the 0.25 mm emitter it gets the trend with depth wrong in "
        f"{small['simple_rises']} of {small['rows']} rows"
    )
    caption = (
        f"Plotted: {escape(featured_design)}. With the 0.25 mm emitter the light is higher at "
        f"1000 µm than at 100 µm in {small['simple_rises']} of {small['rows']} rows of the simple "
        f"model and {small['full_rises']} of the full one; the simple model's glow is narrower "
        f"(median radius at {glow['depth_um']:g} µm {simple_radius_um / 1000:.2f} mm, against "
        f"{full_radius_um / 1000:.2f} mm). With the 2 mm emitter the light falls in all "
        f"{large['rows']} rows of both, but the simple model's median fall is "
        f"{100 * large['simple_median_fall']:.0f} %, against {100 * large['full_median_fall']:.0f} %."
    )
    return heading, caption


def _finding_depth(context: SiteContext, comparison: dict, large: dict, small: dict) -> str:
    """Finding b: the light's trend with depth is wrong for 0.25 mm and too steep for 2 mm."""
    heading, caption = depth_text(
        comparison["featured"]["typical_design"],
        comparison["glow_check"]["0.25 mm"][-1],
        large,
        small,
    )
    return section(
        "depth",
        heading,
        figure(
            context.copy_figure(PLOTS.format(name="typical_design")),
            caption,
            "One WP7 design: delivered light against depth, 2 mm and 0.25 mm emitters",
        ),
    )


def absolute_text(summaries: list[dict]) -> tuple[str, str]:
    """Finding c, the simple model's absolute light levels: heading and caption.

    Raises
    ------
    ValueError
        If the simple model no longer reads both clearly low and clearly high.
    """
    low = min(each["ratio_low"] for each in summaries)
    high = max(each["ratio_high"] for each in summaries)
    _require(
        low < 1 - CLEAR_LOSS and high > 1 + CLEAR_LOSS,
        "the simple model's light is too low in some rows and too high in others",
    )
    heading = f"Misleads: its light is {_ratio(low)} to {_ratio(high)} the full model's"
    caption = (
        "Simple / full for every row of the three sets, thin lines, the median bold. Over all "
        f"rows and depths the ratio runs from {_ratio(low)} to {_ratio(high)}. So the simple "
        "model's numbers cannot be trusted for how much light reaches the detector."
    )
    return heading, caption


def _finding_absolute(context: SiteContext, summaries: list[dict]) -> str:
    """Finding c: the simple model's absolute light levels are off."""
    heading, caption = absolute_text(summaries)
    return section(
        "absolute",
        heading,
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
            _finding_best_design(context, comparison, large, small, layouts),
            _finding_depth(context, comparison, large, small),
            _finding_absolute(context, [large, small, layouts]),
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
                "Simple / full (100 / 1000 µm, median)",
                "Rows with less light at 1000 µm than at 100 µm",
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
        raycrafter_commits=tuple(pins.values()),
        title="Full model versus a simple model",
        eyebrow="#74",
        heading="What the full model adds over a simple one",
        lede=(
            "The simple model is the ballistic light plus a uniform Lambertian glow of radius "
            "emitter radius + depth. Both models go through the same RayCrafter optics, so only "
            "the light leaving the tissue differs. Depths shown: 100–1000 µm, where the light "
            "passes through scattering tissue."
        ),
        body="\n".join([findings, summary, method, every_row]),
    )
