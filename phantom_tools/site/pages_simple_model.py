"""The simple-model page (issue #74): what the full Monte Carlo adds over a simple model of the
scattered light, from ``simple_model/results/comparison.json`` and ``simple_model/plots/``."""

from __future__ import annotations

from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.frame import (
    callout,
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


def _percent(fraction: float) -> str:
    """A share as a percentage, "< 0.1 %" for a small one."""
    return "less than 0.1 %" if 100 * fraction < 0.1 else f"{100 * fraction:.1f} %"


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
            f"Full % ({first} um)",
            f"Simple % ({first} um)",
            f"Full % ({last} um)",
            f"Simple % ({last} um)",
            "Full: fall %",
            "Simple: fall %",
        ],
        rows,
        numeric={1, 2, 3, 4, 5, 6},
    )


def simple_model_page(context: SiteContext) -> Page:
    """The comparison of the simple and full models."""
    comparison = context.read_json(COMPARISON_FILE)
    sets = comparison["sets"]
    depths = comparison["depths_um"]
    large, small, layouts = (set_summary(sets[name]) for name in (WP7_LARGE, WP7_SMALL, FIG_6C))
    pins = comparison["raycrafter_pins"]
    # The glow check at the second depth (the first with a real glow), small emitter
    glow = comparison["glow_check"]["0.25 mm"][1]
    surface = comparison["glow_check"]["2 mm"][0]
    deepest_small = sets[WP7_SMALL]["per_depth"][-1]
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

    model = section(
        "model",
        "The simple model",
        "<p>Light heading up reaches the tissue top unscattered with probability "
        "exp(−z / (l<sub>s</sub> cos θ)); the downward half is lost. The rest of the upward light "
        "leaves as a uniform Lambertian glow from a disc whose radius is the emitter's radius plus "
        "its depth. Nothing in it comes from the full model, and both are traced through the same "
        "RayCrafter optics, so only the light leaving the tissue differs.</p>"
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
                    "Depth (um)",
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

    verdict = section(
        "verdict",
        "Where it agrees and where it misleads",
        table(
            [
                "Set",
                "Rows",
                "Rank correlation (by depth)",
                "Best pick as good as the full model's (within 2 SE)",
                "Pairs misordered (summed over depths)",
                "Simple / full (0 / 1000 um, median)",
                "Rows with less light at 1000 um than at 0",
            ],
            summary_rows(comparison),
            numeric={1, 2, 5},
        )
        + callout(
            "Agrees: which wide-field design or Fig. 6c layout is best",
            f"<p>For the 2 mm emitter the ranks correlate at {large['spearman_low']:.2f}–"
            f"{large['spearman_high']:.2f}, and the simple model's best pick falls short of the "
            f"full model's best by {_percent(large['worst_shortfall'])} at most. For "
            f"the paper's layouts its pick is as good at {layouts['same_best']} of "
            f"{layouts['depths']} depths, though lower places swap (rank correlation down to "
            f"{layouts['spearman_low']:.2f})." + switch_text(sets[FIG_6C]["per_depth"]) + "</p>",
            kind="ok",
        )
        + callout(
            "Misleads: how the light changes with depth",
            f"<p>For the WP7 designs (2 mm emitter) the simple model delivers more light from "
            f"1000 µm than from the surface in {large['simple_rises']} of {large['rows']} rows; "
            f"the full model delivers less in {large['rows'] - large['full_rises']}. So it flags "
            f"{large['simple_flags']} rows for the plan's follow-up trigger (a fall over 10 %), "
            f"against the full model's {large['full_flags']}. The cause: at the surface the "
            f"simple model has almost no scattered light ({_percent(surface['simple_glow_share'])} "
            "of the light emitted), while in the full model "
            f"{points(surface['full_escaped_scattered'], digits=0)} % of the light emitted "
            "leaves scattered (light sent down, or trapped at the coverslip's air face, comes "
            "back up).</p>",
        )
        + callout(
            "Misleads: small emitters and the detector choice",
            f"<p>For the 0.25 mm emitter the ranks correlate at only "
            f"{small['spearman_low']:.2f}–{small['spearman_high']:.2f}, and the simple model's "
            f"pick ({escape(deepest_small['simple_best'])} at {deepest_small['depth_um']:g} µm) "
            f"delivers up to {100 * small['worst_shortfall']:.0f} % less than the full model's "
            f"({escape(deepest_small['full_best'])}). Its scattered light is missing at the "
            f"surface and too narrow below it: at {glow['depth_um']:g} µm the full model's has a "
            f"median radius of {glow['full_median_radius_um'] / 1000:.1f} mm, the simple glow "
            f"{glow['simple_glow_radius_um'] / 1000:.2f} mm. So a detector that accepts only a "
            "small patch, such as the H7422 behind its Ø7.2 bore, looks better than it is.</p>",
        )
        + callout(
            "Misleads: absolute values",
            f"<p>Simple / full runs from {_ratio(min(s['ratio_low'] for s in (large, small, layouts)))} "
            f"to {_ratio(max(s['ratio_high'] for s in (large, small, layouts)))} over all rows and "
            "depths. Use the full model for how much light a design delivers.</p>",
        ),
    )

    figures = section(
        "figures",
        "Figures",
        figure(
            context.copy_figure(PLOTS.format(name="simple_vs_full")),
            "Each row's delivered light, simple model against full, at 0 and 1000 µm. On the "
            "dashed line the two agree; a row's order along each axis is its rank.",
            "Simple against full model, delivered light per row",
        )
        + figure(
            context.copy_figure(PLOTS.format(name="ratio_vs_depth")),
            "Simple / full against depth: each row a thin line, the median bold.",
            "Ratio of simple to full model against depth",
        )
        + figure(
            context.copy_figure(PLOTS.format(name="fig_6c_layouts")),
            "The paper's five Fig. 6c layouts. Full model (with 2 SE bars), simple model, and the "
            "simple model's ballistic part (dotted).",
            "Fig. 6c layouts, both models against depth",
        ),
    )

    every_row = section(
        "rows",
        "Every row",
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
            "The same collection paths scored with a simple model of the scattered light (the "
            "ballistic light plus a uniform glow from the tissue surface) and with the full Monte "
            "Carlo."
        ),
        body="\n".join([verdict, model, figures, every_row]),
    )
