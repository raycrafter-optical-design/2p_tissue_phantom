"""The simple-model page (issue #74): what the full Monte Carlo adds over a simple model of the
scattered light, from ``simple_model/results/comparison.json`` and ``simple_model/plots/``.

Not built into the site (Rob, 2026-12-25): the result is in ``agent_docs/off_the_site.md``. The
builder and its tests are kept, so the sentences are still checked against the numbers.

The headings and sentences state outcomes. If a new comparison no longer supports one, the site does
not build (``_require``), as for the reproduction's headline text.
"""

from __future__ import annotations

import math
import statistics

from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import cite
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
from phantom_tools.site.reproduction_headlines import _require
from simple_model.labels import (
    emitter_diameter,
    emitter_label,
    emitter_radius_mm,
    set_label,
    split_row,
)

COMPARISON_FILE = "simple_model/results/comparison.json"
PLOTS = "simple_model/plots/{name}.png"
FIG_6C = "Fig. 6c layouts"
WP7_LARGE = "WP7, emitter radius 2 mm"
WP7_SMALL = "WP7, emitter radius 0.25 mm"
# The emitter sizes in use (Rob, 2026-12-25), the smallest first: the page leads with them
SIZES_IN_USE = (WP7_SMALL, "WP7, emitter radius 0.5 mm", "WP7, emitter radius 0.75 mm")
# The names above give the emitter's radius; the page gives its diameter
LARGE, SMALL = emitter_diameter(WP7_LARGE), emitter_diameter(WP7_SMALL)

BARE, H7422 = "bare detector", "H7422 bore"
# Two detectors that carry the same light in every row of both models: counted as one
PDA45, SAME_AS_PDA45 = "PDA45", "3.0 mm square, no opening"

CLEAR_LOSS = 0.05  # a pick that loses this share of the best design's light is plainly not the best
NO_LOSS = 0.005  # a loss that rounds to 0 %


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
        "misordered_depths": sum(d["pairs_misordered"] > 0 for d in per_depth),
        "separated": sum(d["pairs_separated"] for d in per_depth),
        "ratio_first": per_depth[0]["ratio_median"],
        "ratio_last": per_depth[-1]["ratio_median"],
        "ratio_low": min(d["ratio_min"] for d in per_depth),
        "ratio_high": max(d["ratio_max"] for d in per_depth),
        "full_rises": entry["follow_ups"]["full_rises"],
        "simple_rises": entry["follow_ups"]["simple_rises"],
        "simple_rises_clear": entry["follow_ups"]["simple_rises_clear"],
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
                escape(set_label(name)),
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


def user_sets(sets: dict) -> list[str]:
    """The names of the user designs' sets (one an emitter size), the smallest emitter first."""
    return sorted((name for name in sets if name != FIG_6C), key=emitter_radius_mm)


def require_same_detectors(sets: dict) -> None:
    """Stop the build unless the PDA45 and the bare 3.0 mm square carry the same light in every row
    of both models: the page counts them as one detector."""
    values = ("full", "full_se", "simple", "simple_se")
    for name in user_sets(sets):
        by_detector: dict[str, dict] = {PDA45: {}, SAME_AS_PDA45: {}}
        for row_name, row in sets[name]["rows"].items():
            design, detector = split_row(row_name)
            if detector in by_detector:
                by_detector[detector][design] = [row[key] for key in values]
        _require(
            by_detector[PDA45] == by_detector[SAME_AS_PDA45],
            "the PDA45 and the 3.0 mm square carry the same light in every row",
        )


def fixed_detector_facts(detector_fixed: dict) -> dict:
    """One emitter size with the detector held fixed: the cases (a detector at a depth, the PDA45
    and the 3.0 mm square counted once), those not right, and the worst loss."""
    counted = [entry for name, entry in detector_fixed.items() if name != SAME_AS_PDA45]
    return {
        "cases": sum(len(entry["per_depth"]) for entry in counted),
        "tied": sum(len(entry["tied_depths_um"]) for entry in counted),
        "wrong": sum(len(entry["wrong_depths_um"]) for entry in counted),
        "worst_shortfall": max(
            d["pick_shortfall"] for entry in counted for d in entry["per_depth"]
        ),
    }


def missed_picks(entry: dict) -> list[dict]:
    """The depths where one emitter size's pick is not right: the detectors of every row the simple
    model ties for its best, the full model's best detector, and the light lost with its error."""
    return [
        {
            "depth_um": each["depth_um"],
            "picked_detectors": sorted({split_row(name)[1] for name in each["simple_ties"]}),
            "best_detector": split_row(each["full_best"])[1],
            "shortfall": each["pick_shortfall"],
            "shortfall_se": each["pick_shortfall_se"],
        }
        for each in entry["per_depth"]
        if not each["pick_within_noise"]
    ]


def user_design_facts(sets: dict) -> dict:
    """What the page says about the user designs' rows: how many designs and detectors, and for each
    emitter size the picks that are not right and the picks with the detector held fixed."""
    designs = [split_row(name)[0] for name in sets[WP7_SMALL]["rows"]]
    return {
        "designs": len(set(designs)),
        "most_detectors": max(designs.count(design) for design in designs),
        "missed": {name: missed_picks(sets[name]) for name in user_sets(sets)},
        "fixed": {
            name: fixed_detector_facts(sets[name]["detector_fixed"]) for name in user_sets(sets)
        },
    }


def _pick_result(summary: dict) -> str:
    """How often the simple model's pick is right in one set, and what the worst pick loses."""
    return (
        f"right at {summary['same_best']} of {summary['depths']} depths, worst loss "
        f"{100 * summary['worst_shortfall']:.0f} % of the light"
    )


def require_sizes(names: list[str]) -> None:
    """Stop the build unless the user designs were compared at the sizes the page is written for."""
    _require(
        names == [*SIZES_IN_USE, WP7_LARGE],
        "the user designs were compared with the emitter sizes in use and one larger",
    )


def best_design_text(
    users: dict[str, dict], layouts: dict, designs: dict, separation_se: float
) -> tuple[str, str, str]:
    """Finding a, whether the simple model picks the best design: heading, note and caption.

    Parameters
    ----------
    users
        ``set_summary`` of the user designs (WP7) by set name, the smallest emitter first.
    layouts
        ``set_summary`` of the Fig. 6c layouts.
    designs
        ``user_design_facts``.
    separation_se
        How many standard errors a pick may lie below the best and still be right.

    Raises
    ------
    ValueError
        If a stated outcome no longer holds: the simple model misses the best design at each size in
        use, always by the detector, and finds it for the Ø4 mm emitter and the Fig. 6c layouts.
    """
    _require(separation_se == 2, "a pick is right within 2 standard errors")
    require_sizes(list(users))
    for name in SIZES_IN_USE:
        _require(
            users[name]["same_best"] < users[name]["depths"]
            and users[name]["worst_shortfall"] >= CLEAR_LOSS,
            f"the simple model misses the best design for the {emitter_diameter(name)} emitter",
        )
    large = users[WP7_LARGE]
    for summary, name in ((large, f"the {LARGE} emitter"), (layouts, "the Fig. 6c layouts")):
        _require(
            summary["same_best"] == summary["depths"] and summary["worst_shortfall"] < CLEAR_LOSS,
            f"the simple model picks the best design at every depth for {name}",
        )
    _require(large["worst_shortfall"] < NO_LOSS, f"the {LARGE} emitter's pick loses nothing")
    _require(
        layouts["misordered_depths"] > 0,
        "the simple model puts some of the other Fig. 6c layouts in the wrong order",
    )
    missed = [each for name in SIZES_IN_USE for each in designs["missed"][name]]
    _require(
        all(
            each["picked_detectors"] == [H7422] and each["best_detector"] == BARE for each in missed
        ),
        "every wrong pick has the H7422 where the full model's best has the bare detector",
    )
    fixed = designs["fixed"]
    for name, facts in fixed.items():
        _require(
            facts["tied"] + facts["wrong"] > 0 and facts["worst_shortfall"] >= CLEAR_LOSS,
            "with the detector held fixed the simple model does not always find the best design "
            f"for the {emitter_diameter(name)} emitter",
        )

    first, *others = SIZES_IN_USE
    heading = (
        "Misleads: at the emitter sizes in use it picks the best design and detector at "
        f"{users[first]['same_best']} of {users[first]['depths']} depths "
        f"({emitter_diameter(first)}), "
        + " and ".join(
            f"{users[name]['same_best']} of {users[name]['depths']} ({emitter_diameter(name)})"
            for name in others
        )
    )
    losses = [each["shortfall"] for each in missed]
    fixed_loss = max(facts["worst_shortfall"] for facts in fixed.values())
    note = (
        f"The user designs are {designs['designs']} collection paths, each with up to "
        f"{designs['most_detectors']} detectors ({large['rows']} rows); a pick is right when it is "
        "the best within noise. Every wrong pick has the H7422 where the bare detector is best, "
        f"and loses {100 * min(losses):.0f} to {100 * max(losses):.0f} % of the light. With the "
        f"{LARGE} emitter every pick is right. Even with the detector fixed in advance, at every "
        "size it sometimes picks a wrong path or cannot tell the best from a worse one (losses up "
        f"to {100 * fixed_loss:.0f} %)."
    )
    caption = (
        f"The paper's {layouts['rows']} Fig. 6c layouts: {_pick_result(layouts)}. At "
        f"{layouts['misordered_depths']} of {layouts['depths']} depths some of the layouts below "
        f"the best are in the wrong order (rank correlation {layouts['spearman_low']:.2f}–"
        f"{layouts['spearman_high']:.2f})."
    )
    return heading, note, caption


def size_rows(sets: dict) -> list[list]:
    """The visible table, one row an emitter size: the depths where the pick is right and wrong, the
    worst loss with its standard error, the picks with the detector fixed, the trend with depth."""
    rows = []
    for name in user_sets(sets):
        summary, missed = set_summary(sets[name]), missed_picks(sets[name])
        missed_depths = [each["depth_um"] for each in missed]
        right = [
            each["depth_um"]
            for each in sets[name]["per_depth"]
            if each["depth_um"] not in missed_depths
        ]
        worst = max(missed, key=lambda each: each["shortfall"], default=None)
        fixed = fixed_detector_facts(sets[name]["detector_fixed"])
        fixed_right = fixed["cases"] - fixed["tied"] - fixed["wrong"]
        rows.append(
            [
                emitter_diameter(name).replace(" ", "\u00a0"),  # on one line
                _depth_list(right, "cell-ok"),
                _depth_list(missed_depths, "cell-bad"),
                f"{100 * worst['shortfall']:.1f} ± {100 * worst['shortfall_se']:.1f}"
                if worst
                else "–",
                f"{fixed_right} / {fixed['tied']} / {fixed['wrong']}",
                f"{summary['simple_rises']} / {summary['full_rises']} of {summary['rows']}",
            ]
        )
    return rows


def size_table(sets: dict, depths_um: list[float]) -> str:
    """``size_rows`` as a table."""
    return table(
        [
            "Emitter",
            "Best design and detector: right at (µm)",
            "Wrong at (µm)",
            "Worst loss (% ± SE)",
            "Cases with the detector fixed: right / tied / wrong",
            f"Rows with more light at {depths_um[-1]:g} than at {depths_um[0]:g} µm: "
            "simple / full model",
        ],
        size_rows(sets),
        numeric={3, 4, 5},
    )


def _depth_list(depths_um: list[float], colour: str) -> tuple[str, str]:
    """A table cell listing depths, coloured when it holds any."""
    if not depths_um:
        return "–", "cell-none"
    return ", ".join(f"{depth:g}" for depth in depths_um), colour


def fixed_detector_rows(sets: dict) -> list[list]:
    """One row per emitter size and detector: at which depths the simple model's pick, with the
    detector held fixed, is right, tied or wrong, and the pick at the depth where it loses most."""
    rows = []
    for name in user_sets(sets):
        for detector, entry in sets[name]["detector_fixed"].items():
            worst = max(entry["per_depth"], key=lambda each: each["pick_shortfall"])
            missed = not worst["pick_within_noise"]
            rows.append(
                [
                    emitter_diameter(name),
                    escape(detector),
                    entry["designs"],
                    _depth_list(entry["right_depths_um"], "cell-ok"),
                    _depth_list(entry["tied_depths_um"], "cell-warn"),
                    _depth_list(entry["wrong_depths_um"], "cell-bad"),
                    f"{100 * worst['pick_shortfall']:.1f}",
                    f"{worst['depth_um']:g}" if missed else "–",
                    escape(split_row(worst["simple_best"])[0]) if missed else "–",
                    escape(split_row(worst["full_best"])[0]) if missed else "–",
                ]
            )
    return rows


def _fixed_detector_detail(sets: dict) -> str:
    """The closed table of the picks with the detector held fixed."""
    return more_detail(
        "<p>The simple model's pick among the designs that share a detector. A pick is right when "
        "the full model gives it as much light as the best design, within 2 standard errors. "
        "Tied: the simple model cannot tell the right design from a worse one; the loss is that of "
        "the worst design tied. Wrong: every design tied for its best is worse than the right one. "
        "The last three columns are for the depth where the pick loses most.</p>"
        f"<p>The {PDA45} and the {SAME_AS_PDA45}, carry the same light in every row of both models, "
        "so the table above counts them as one detector.</p>"
        + table(
            [
                "Emitter",
                "Detector",
                "Designs",
                "Right at (µm)",
                "Tied with the right one at (µm)",
                "Wrong whichever tied design is taken at (µm)",
                "Worst loss (%)",
                "Depth (µm)",
                "Simple model's pick",
                "Full model's best",
            ],
            fixed_detector_rows(sets),
            numeric={2, 6, 7},
        ),
        "More detail: with the detector held fixed",
    )


def sizes_text(users: dict[str, dict]) -> tuple[str, str]:
    """Whether a size is large enough to trust the simple model: heading and text.

    Raises
    ------
    ValueError
        If the simple model is right at every depth for a size in use, does not do better as the
        emitter grows, or other sizes were compared.
    """
    require_sizes(list(users))
    right = [summary["same_best"] for summary in users.values()]
    largest_in_use = users[SIZES_IN_USE[-1]]
    _require(
        all(low < high for low, high in zip(right, right[1:])),
        "the simple model is right at more depths the larger the emitter",
    )
    diameter = emitter_diameter(SIZES_IN_USE[-1])
    wrong = largest_in_use["depths"] - largest_in_use["same_best"]
    return (
        "None of the sizes in use is large enough to trust it",
        f"It does better as the emitter grows, but with {diameter} it is still wrong at {wrong} of "
        f"{largest_in_use['depths']} depths. No size between {diameter} and {LARGE} was run, so "
        "where it becomes right at every depth is not known. The result is for these designs and "
        "one scattering length.",
    )


def _finding_best_design(
    context: SiteContext, comparison: dict, users: dict[str, dict], layouts: dict
) -> str:
    """Finding a: the best design is missed at the emitter sizes in use, found for the other sets."""
    sets = comparison["sets"]
    require_same_detectors(sets)
    heading, note, caption = best_design_text(
        users, layouts, user_design_facts(sets), comparison["separation_se"]
    )
    sizes_heading, sizes_note = sizes_text(users)
    return section(
        "best-design",
        heading,
        size_table(sets, comparison["depths_um"])
        + f"<p>{note}</p>"
        + callout(sizes_heading, f"<p>{sizes_note}</p>", kind="warn")
        + figure(
            context.copy_figure(PLOTS.format(name="fig_6c_layouts")),
            caption,
            "Fig. 6c layouts: light on the detector against depth, full and simple model",
        )
        + _fixed_detector_detail(sets),
    )


def depth_text(
    featured_design: str, depths_um: list[float], glow: dict, users: dict[str, dict]
) -> tuple[str, str]:
    """Finding b, the trend of the light with depth: heading and caption.

    Parameters
    ----------
    featured_design
        The user design plotted.
    depths_um
        The depths compared, the shallowest first.
    glow
        ``glow_check`` of the Ø0.5 mm emitter at the deepest depth.
    users
        ``set_summary`` of the user designs by set name, the smallest emitter first.

    Raises
    ------
    ValueError
        If the trends no longer differ as the sentences say.
    """
    require_sizes(list(users))
    in_use = [users[name] for name in SIZES_IN_USE]
    large = users[WP7_LARGE]
    _require(
        all(each["full_rises"] == 0 for each in users.values()),
        "the light falls in every row of the full model",
    )
    _require(
        all(each["simple_rises_clear"] > each["rows"] / 4 for each in in_use),
        "at the emitter sizes in use the light rises in many rows of the simple model",
    )
    _require(
        large["simple_rises"] == 0,
        f"with the {LARGE} emitter the light falls in every row of the simple model",
    )
    _require(
        large["simple_median_fall"] > large["full_median_fall"],
        f"with the {LARGE} emitter the light falls more steeply in the simple model",
    )
    full_radius_um = glow["full_median_radius_um"]
    simple_radius_um = glow["simple_glow_radius_um"] / math.sqrt(2)  # half of a uniform disc
    _require(simple_radius_um < full_radius_um, "the simple model's glow is narrower")

    wrong_rows = _listed(
        [f"{users[name]['simple_rises']} ({emitter_diameter(name)})" for name in SIZES_IN_USE]
    )
    heading = (
        "Misleads: at the emitter sizes in use it gets the trend with depth wrong in "
        f"{wrong_rows} of {large['rows']} rows"
    )
    clear = _listed([str(each["simple_rises_clear"]) for each in in_use])
    caption = (
        f"Plotted: {escape(featured_design)}. In those rows the simple model has more light at "
        f"{depths_um[-1]:g} µm than at {depths_um[0]:g} µm (beyond 2 standard errors in {clear}); "
        "the full model never has. The simple model's glow is narrower: with the "
        f"{SMALL} emitter its median radius at {glow['depth_um']:g} µm is "
        f"{simple_radius_um / 1000:.2f} mm, against {full_radius_um / 1000:.2f} mm. With the "
        f"{LARGE} emitter the light falls in every row of both, but the simple model's median fall "
        f"is {100 * large['simple_median_fall']:.0f} %, against "
        f"{100 * large['full_median_fall']:.0f} %."
    )
    return heading, caption


def _listed(items: list[str]) -> str:
    """The items as a list in words: "a, b and c"."""
    return f"{', '.join(items[:-1])} and {items[-1]}"


def require_radii(glow_check: dict) -> None:
    """Stop the build unless the sizes that name the glow checks are the emitters' radii: the glow's
    radius is the emitter's radius plus its depth."""
    for size, records in glow_check.items():
        for each in records:
            expected_um = 1000 * emitter_radius_mm(size) + each["depth_um"]
            _require(
                math.isclose(each["simple_glow_radius_um"], expected_um),
                "the emitter sizes in the results' names are radii",
            )


def _finding_depth(context: SiteContext, comparison: dict, users: dict[str, dict]) -> str:
    """Finding b: the light's trend with depth is wrong at the sizes in use, too steep for Ø4 mm."""
    require_radii(comparison["glow_check"])
    heading, caption = depth_text(
        comparison["featured"]["typical_design"],
        comparison["depths_um"],
        comparison["glow_check"]["0.25 mm"][-1],
        users,
    )
    return section(
        "depth",
        heading,
        figure(
            context.copy_figure(PLOTS.format(name="typical_design")),
            caption,
            "One user design: delivered light against depth, one panel an emitter size",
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
        "Simple / full for every row, one panel a set, thin lines, the median bold. Over all "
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
    users = {name: set_summary(sets[name]) for name in user_sets(sets)}
    layouts = set_summary(sets[FIG_6C])
    pins = comparison["raycrafter_pins"]
    glow_rows = [
        [
            escape(emitter_label(size)),
            escape(f"{each['depth_um']:g}"),
            f"{each['full_median_radius_um'] / 1000:.2f}",
            f"{each['full_radius_90_um'] / 1000:.2f}",
            f"{each['simple_glow_radius_um'] / 1000:.2f}",
            f"{each['simple_glow_radius_um'] / 1000 / math.sqrt(2):.2f}",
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
            "<li>The glow is Lambertian in the medium in front of the objective (air for the "
            "user designs, water for Fig. 6c), so all of it gets out: no Fresnel loss, no total internal "
            "reflection. Ballistic light beyond the critical angle is lost at the coverslip's "
            "air face, as it really is; the full model sends it back into the tissue, where it "
            "scatters and leaves later.</li>"
            "<li>Fig. 6c uses the paper's 100 × 100 µm box emitter, as the full model's run "
            "did; the glow starts from the disc of the same area.</li>"
            f"<li>Simple model: {comparison['photons_per_depth']:,} photons a depth in "
            f"{comparison['replicates']} replicates. Full model: "
            f"{escape(comparison['full_sampling']['WP7'])} (user designs), "
            f"{escape(comparison['full_sampling'][FIG_6C])} (Fig. 6c). Quantity: "
            f"{escape(comparison['quantity'])}; phantom l<sub>s</sub> 97.9 µm, g 0.9254. Two "
            f"rows count as told apart when they differ by more than "
            f"{comparison['separation_se']:g} standard errors of the difference.</li>"
            "<li>Some rows of the user designs carry the same light in both models (the PDA45 and the bare "
            "3.0 mm square always, several Ø12 back-aperture rows too), so they count more than "
            "once in the rank correlation and the pair counts.</li>"
            f"<li>RayCrafter: simple model at {escape(pins['simple'][:8])}, full model (user "
            f"designs and Fig. 6c) at {escape(pins['WP7 full'][:8])} and {escape(pins['Fig. 6c full'][:8])}. "
            "Choices are in the decision log (2026-12-09).</li>"
            "</ul>"
        )
        + more_detail(
            "<p>The full model's scattered light leaving the tissue into air (Stage A, the "
            "user designs' coverslip), beside the simple model's glow. Its angles are close to Lambertian "
            "(mean cos θ 2/3); its size is not the simple model's. Half the light of a "
            "uniform disc lies within its radius / √2, which gives the simple model's median "
            "radius.</p>"
            + table(
                [
                    "Emitter",
                    "Depth (µm)",
                    "Full: median radius (mm)",
                    "Full: 90 % radius (mm)",
                    "Simple: glow radius (mm)",
                    "Simple: median radius (mm)",
                    "Full: mean cos θ in air",
                    "Full: scattered out, % of emitted",
                    "Simple: glow, % of emitted",
                ],
                glow_rows,
                numeric={1, 2, 3, 4, 5, 6, 7, 8},
            ),
            "Check of the glow against the full model",
        ),
    )

    findings = "".join(
        [
            _finding_best_design(context, comparison, users, layouts),
            _finding_depth(context, comparison, users),
            _finding_absolute(context, [*users.values(), layouts]),
            '<p class="note">Both models use the paper\'s 520 nm tissue values and the same '
            "geometric optics (no glass or coating loss), so the percentages are not absolute "
            "predictions.</p>"
            + cite(
                context.log_entries,
                "A simple model of the scattered light",
                "one plot per finding",
                "emitter sizes in use",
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
                f"Simple / full ({depths[0]:g} / {depths[-1]:g} µm, median)",
                f"Rows with less light at {depths[-1]:g} µm than at {depths[0]:g} µm",
            ],
            summary_rows(comparison),
            numeric={1, 2, 5},
        )
        + f"<p>Fig. 6c layouts:{switch_text(sets[FIG_6C]['per_depth'])}</p>",
    )

    every_row = _collapsed(
        "rows",
        "More detail: every row",
        "".join(
            drilldown(row_table(entry, depths), set_label(name)) for name, entry in sets.items()
        )
        + f'<p class="cites">Source: {source_link(COMPARISON_FILE)} '
        f"({source_link('simple_model/compare.py')}, {source_link('simple_model/score.py')}, "
        f"{source_link('simple_model/score_sizes.py')}); "
        f"issues {issue_link(74)}, {issue_link(127)}.</p>",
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
            f"the light leaving the tissue differs. Depths shown: {depths[0]:g}–{depths[-1]:g} µm, where the light "
            "passes through scattering tissue."
        ),
        body="\n".join([findings, summary, method, every_row]),
    )
