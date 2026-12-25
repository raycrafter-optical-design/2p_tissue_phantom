"""Compare the simple model with the full one (issue #74): rankings, absolute values, depth trends.

Reads the simple model's ``simple_model/results/simple_<mode>.json`` and the full model's
results for the same rows (``user_designs/results/wp7_full.json`` for WP7,
``reproduction/results/zinter_levene_full.json`` for Fig. 6c, at l_s 97.90 µm), with the 100 µm
depth from the extra runs (``*_extra_100um.json``) and the emitters of Ø1.0 and Ø1.5 mm from
``simple_model.score_sizes`` (``*_typical_sizes.json``, #127). Only the depths of ``PAGE_DEPTHS_UM`` are
compared: the page is about scattering tissue above the emitter, so 0 µm stays in the JSON files
and out of the comparison. The quantity compared is the light on the detector per light emitted. Writes
``simple_model/results/comparison.json`` and the figures in ``simple_model/plots/``.

    uv run python -m simple_model.compare [--quick]
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

from simple_model import score, score_sizes  # noqa: E402
from simple_model.labels import emitter_label, emitter_radius_mm, set_label, split_row  # noqa: E402
from user_designs import report as wp7_report  # noqa: E402

REPOSITORY = Path(__file__).resolve().parents[1]
WP7_FULL = "user_designs/results/wp7_full.json"
FIG_6C_FULL = "reproduction/results/zinter_levene_full.json"
COMPARISON = Path(__file__).resolve().parent / "results" / "comparison.json"
PLOTS = Path(__file__).resolve().parent / "plots"
PAGE_DEPTHS_UM = [100.0, 200.0, 400.0, 600.0, 800.0, 1000.0]
FIG_6C = "Fig. 6c layouts"
WP7_LARGE = "WP7, emitter radius 2 mm"
WP7_SMALL = "WP7, emitter radius 0.25 mm"
# Two rows are told apart by a model when their difference is more than this many standard
# errors (of the difference); a pair both models tell apart but order oppositely is misordered.
SEPARATION_SE = 2.0
# WP7's trigger for design follow-ups: a relative fall of more than this over the depths
FOLLOW_UP_FALL = wp7_report.FOLLOW_UP_FALL_PERCENT / 100.0
PALETTE = wp7_report.PALETTE  # the validated reference palette, fixed order
TEXT, TEXT_SECONDARY, GRID = wp7_report.TEXT, wp7_report.TEXT_SECONDARY, wp7_report.GRID


# ---------------------------------------------------------------- reading the runs


def extra_path(path: Path) -> Path:
    """The extra 100 µm run beside a results file (``wp7_full.json``: ``wp7_full_extra_100um.json``)."""
    return path.with_name(f"{path.stem}_extra_100um{path.suffix}")


def merge_simple(base: dict, extra: dict) -> dict:
    """The simple model's results with the extra run's depths added to every row and check."""
    merged = json.loads(json.dumps(base))
    for name, entry in merged["sets"].items():
        for row, records in entry["rows"].items():
            records.extend(extra["sets"][name]["rows"][row])
            records.sort(key=lambda each: each["depth_um"])
    for size, records in merged["glow_check"].items():
        records.extend(extra["glow_check"][size])
        records.sort(key=lambda each: each["depth_um"])
    merged["depths_um"] = sorted(base["depths_um"] + extra["depths_um"])
    return merged


def merge_wp7(base: dict, extra: dict) -> dict:
    """The full WP7 results with the extra run's depths added to each design's variants."""
    merged = json.loads(json.dumps(base))
    for added in extra["runs"]:
        for run in merged["runs"]:
            if (run["project"], run["emitter_radius_um"], run["phantom"]["scattering_length_um"]) == (
                added["project"], added["emitter_radius_um"], added["phantom"]["scattering_length_um"],
            ):  # fmt: skip
                for design, record in added["designs"].items():
                    for variant, records in record.items():
                        if variant in ("notes", "clearances"):
                            continue
                        run["designs"][design][variant].extend(records)
                        run["designs"][design][variant].sort(key=lambda each: each["depth_um"])
    merged["depths_um"] = sorted(base["depths_um"] + extra["depths_um"])
    return merged


def add_sizes(simple: dict, wp7_full: dict, simple_sizes: dict, full_sizes: dict) -> tuple:
    """The simple and the full WP7 results with the emitter sizes of ``score_sizes`` added, the
    WP7 sets from the smallest emitter to the largest and the Fig. 6c layouts last.

    Raises
    ------
    ValueError
        If the added sizes were not run as the others were (RayCrafter commit, photons,
        replicates, seed, phantom, depths), or a size is there twice.
    """
    for base, added in ((simple, simple_sizes), (wp7_full, full_sizes)):
        for key in ("raycrafter_pin", "photons_per_depth", "replicates", "seed", "depths_um"):
            if base[key] != added[key]:
                raise ValueError(f"the added sizes differ in {key}: {added[key]}, not {base[key]}")
    phantoms = [run["phantom"] for run in wp7_full["runs"]]
    if simple["phantom"] != simple_sizes["phantom"] or full_sizes["phantom"] not in phantoms:
        raise ValueError("the added sizes have another phantom")
    if set(simple["sets"]) & set(simple_sizes["sets"]):
        raise ValueError("an added size is already in the results")

    sets = {**simple["sets"], **simple_sizes["sets"]}
    by_size = sorted(sets, key=lambda name: sets[name]["radius_um"] or math.inf)
    checks = {**simple["glow_check"], **simple_sizes["glow_check"]}
    merged = {
        **simple,
        "sets": {name: sets[name] for name in by_size},
        "glow_check": {size: checks[size] for size in sorted(checks, key=emitter_radius_mm)},
    }
    return merged, {**wp7_full, "runs": wp7_full["runs"] + full_sizes["runs"]}


def page_depths_only(simple: dict) -> dict:
    """The simple results restricted to ``PAGE_DEPTHS_UM``."""
    kept = json.loads(json.dumps(simple))

    def on_page(records: list[dict]) -> list[dict]:
        return [each for each in records if each["depth_um"] in PAGE_DEPTHS_UM]

    for entry in kept["sets"].values():
        entry["rows"] = {name: on_page(records) for name, records in entry["rows"].items()}
    kept["glow_check"] = {size: on_page(records) for size, records in kept["glow_check"].items()}
    kept["depths_um"] = list(PAGE_DEPTHS_UM)
    return kept


# ---------------------------------------------------------------- the full model's rows


def _wp7_full_rows(full: dict, radius_um: float, depths_um: list[float]) -> dict[str, dict]:
    """The full model's detector share (of emitted) and its standard error, by row name."""
    rows = {}
    for design, record in wp7_report.runs_for(full, score.SCATTERING_LENGTH_UM, radius_um).items():
        for variant in wp7_report.VARIANTS:
            if variant not in record:
                continue
            by_depth = {each["depth_um"]: each for each in record[variant]}
            arrivals = [
                wp7_report.place(by_depth[depth], wp7_report.DETECTOR) for depth in depths_um
            ]
            rows[f"{design} ({variant})"] = {
                "value": [a["fraction_of_emitted"] for a in arrivals],
                "se": [a["standard_error_of_emitted"] for a in arrivals],
            }
    return rows


def _fig_6c_full_rows(full: dict, depths_um: list[float]) -> dict[str, dict]:
    """The full model's detector share for the Fig. 6c layouts, by design name."""
    rows = {}
    for run in full["runs"]:
        if abs(run["l_s_um"] - score.SCATTERING_LENGTH_UM) > 0.01:
            continue
        indices = [run["depths_um"].index(depth) for depth in depths_um]
        detector = run["places"]["Detector"]
        rows[run["design"]] = {
            "value": [detector["fraction_of_emitted"][i] for i in indices],
            "se": [detector["se_of_emitted"][i] for i in indices],
        }
    return rows


# ---------------------------------------------------------------- the comparison


def misordered_pairs(full: list[tuple], simple: list[tuple]) -> tuple[int, int]:
    """(pairs the full model tells apart, of those the simple model tells apart the other way
    round). Each list holds (value, standard error) per row, in the same order."""
    separated = misordered = 0
    for a, b in itertools.combinations(range(len(full)), 2):
        full_difference = full[a][0] - full[b][0]
        if abs(full_difference) <= SEPARATION_SE * math.hypot(full[a][1], full[b][1]):
            continue
        separated += 1
        simple_difference = simple[a][0] - simple[b][0]
        told_apart = abs(simple_difference) > SEPARATION_SE * math.hypot(simple[a][1], simple[b][1])
        if told_apart and simple_difference * full_difference < 0:
            misordered += 1
    return separated, misordered


def simple_pick(rows: dict, names: list[str], index: int) -> tuple[str, list[str]]:
    """The simple model's best row, and every row it cannot tell from its best (within
    SEPARATION_SE standard errors of the difference, by its own errors; ties included). Of
    those, the pick is the one the full model rates lowest, so a tie is never broken in the
    simple model's favour by row order."""
    simple = {name: rows[name]["simple"][index] for name in names}
    top = max(simple, key=simple.get)
    tied = [
        name
        for name in names
        if simple[top] - simple[name]
        <= SEPARATION_SE * math.hypot(rows[top]["simple_se"][index], rows[name]["simple_se"][index])
    ]
    return min(tied, key=lambda name: rows[name]["full"][index]), tied


def pick_within_noise(rows: dict, full_best: str, simple_best: str, index: int) -> bool:
    """Whether the full model cannot tell the simple model's pick from its own best (they differ
    by at most SEPARATION_SE standard errors of the difference). This also covers ties, which
    ``argmax`` breaks by row order."""
    best, pick = rows[full_best], rows[simple_best]
    difference = best["full"][index] - pick["full"][index]
    error = math.hypot(best["full_se"][index], pick["full_se"][index])
    return bool(difference <= SEPARATION_SE * error)


def shortfall_error(rows: dict, full_best: str, simple_best: str, index: int) -> float:
    """The standard error of the light lost by the simple model's pick (``pick_shortfall``), from
    the full model's errors of the two rows, taken as independent."""
    if full_best == simple_best:
        return 0.0
    best, pick = rows[full_best], rows[simple_best]
    kept = pick["full"][index] / best["full"][index]
    return kept * math.hypot(
        best["full_se"][index] / best["full"][index], pick["full_se"][index] / pick["full"][index]
    )


def relative_fall(values: list[float]) -> float:
    """The relative fall from the first depth (100 µm) to the last (1000 µm)."""
    return (values[0] - values[-1]) / values[0] if values[0] else math.nan


def compare_set(simple_rows: dict, full_rows: dict, depths_um: list[float]) -> dict:
    """Every row and every depth of one set, and its summary per depth."""
    names = [name for name in simple_rows if name in full_rows]
    # Simple rows with no full-model row (the full Fig. 6c run also has sensitivity rows, unused)
    missing = sorted(set(simple_rows) - set(full_rows))
    rows = {}
    for name in names:
        simple = simple_rows[name]
        full = full_rows[name]
        simple_values = [each["detector"] for each in simple]
        rows[name] = {
            "full": full["value"],
            "full_se": full["se"],
            "simple": simple_values,
            "simple_se": [each["detector_se"] for each in simple],
            "simple_glow": [each["detector_from_glow"] for each in simple],
            "ratio": [s / f if f else math.nan for s, f in zip(simple_values, full["value"])],
            "fall_full": relative_fall(full["value"]),
            "fall_simple": relative_fall(simple_values),
        }
    per_depth = []
    for index, depth in enumerate(depths_um):
        full_values = [rows[name]["full"][index] for name in names]
        simple_values = [rows[name]["simple"][index] for name in names]
        full_best = names[int(np.argmax(full_values))]
        simple_best, simple_ties = simple_pick(rows, names, index)
        ratios = [rows[name]["ratio"][index] for name in names]
        separated, misordered = misordered_pairs(
            [(rows[n]["full"][index], rows[n]["full_se"][index]) for n in names],
            [(rows[n]["simple"][index], rows[n]["simple_se"][index]) for n in names],
        )
        per_depth.append(
            {
                "depth_um": depth,
                "spearman": float(spearmanr(full_values, simple_values).statistic),
                "full_best": full_best,
                "simple_best": simple_best,
                # What picking the simple model's best costs, by the full model
                "pick_shortfall": 1.0 - rows[simple_best]["full"][index] / max(full_values),
                "pick_shortfall_se": shortfall_error(rows, full_best, simple_best, index),
                # The simple model's pick is as good as the full model's best, within noise
                "pick_within_noise": pick_within_noise(rows, full_best, simple_best, index),
                # Rows the simple model cannot tell from its best (``simple_pick``)
                "simple_ties": simple_ties,
                "ratio_median": float(np.median(ratios)),
                "ratio_min": float(np.min(ratios)),
                "ratio_max": float(np.max(ratios)),
                "pairs_separated": separated,
                "pairs_misordered": misordered,
            }
        )
    follow_ups = {
        "full_flags": sum(row["fall_full"] > FOLLOW_UP_FALL for row in rows.values()),
        "simple_flags": sum(row["fall_simple"] > FOLLOW_UP_FALL for row in rows.values()),
        "agree": sum(
            (row["fall_full"] > FOLLOW_UP_FALL) == (row["fall_simple"] > FOLLOW_UP_FALL)
            for row in rows.values()
        ),
        "simple_rises": sum(row["fall_simple"] < 0 for row in rows.values()),
        # Of those, the rises larger than SEPARATION_SE standard errors
        "simple_rises_clear": sum(
            row["simple"][-1] - row["simple"][0]
            > SEPARATION_SE * math.hypot(row["simple_se"][0], row["simple_se"][-1])
            for row in rows.values()
        ),
        "full_rises": sum(row["fall_full"] < 0 for row in rows.values()),
    }
    return {
        "rows_compared": len(names),
        "rows_unmatched": missing,
        "per_depth": per_depth,
        "follow_ups": follow_ups,
        "rows": rows,
    }


def fixed_detector_picks(rows: dict, depths_um: list[float]) -> dict[str, dict]:
    """The simple model's pick among the designs that share a detector, for each detector of a
    WP7 set, scored as in ``compare_set`` (the same tie rule and noise test).

    A pick that is not right is one of two things, listed apart: "tied", when the designs the simple
    model cannot tell from its best include one as good as the full model's best, or "wrong", when
    every one of them is worse.
    """
    names_by_detector: dict[str, list[str]] = {}
    for name in rows:
        names_by_detector.setdefault(split_row(name)[1], []).append(name)

    picks = {}
    for detector, names in names_by_detector.items():
        per_depth = []
        depths_by_outcome: dict[str, list[float]] = {"right": [], "tied": [], "wrong": []}
        for index, depth in enumerate(depths_um):
            full_best = max(names, key=lambda name: rows[name]["full"][index])
            simple_best, simple_ties = simple_pick(rows, names, index)
            shortfall = 1.0 - rows[simple_best]["full"][index] / rows[full_best]["full"][index]
            right = pick_within_noise(rows, full_best, simple_best, index)
            tied = any(pick_within_noise(rows, full_best, name, index) for name in simple_ties)
            depths_by_outcome["right" if right else "tied" if tied else "wrong"].append(depth)
            per_depth.append(
                {
                    "depth_um": depth,
                    "full_best": full_best,
                    "simple_best": simple_best,
                    "pick_shortfall": shortfall,
                    "pick_within_noise": right,
                    "simple_ties": simple_ties,
                }
            )
        picks[detector] = {
            "designs": len(names),
            "right_depths_um": depths_by_outcome["right"],
            "tied_depths_um": depths_by_outcome["tied"],
            "wrong_depths_um": depths_by_outcome["wrong"],
            "per_depth": per_depth,
        }
    return picks


def compare(simple: dict, wp7_full: dict, fig_6c_full: dict) -> dict:
    """The comparison of every set (see the module's description)."""
    depths = simple["depths_um"]
    sets = {}
    for name, entry in simple["sets"].items():
        full_rows = (
            _fig_6c_full_rows(fig_6c_full, depths)
            if name == FIG_6C
            else _wp7_full_rows(wp7_full, entry["radius_um"], depths)
        )
        sets[name] = compare_set(entry["rows"], full_rows, depths)
        if name != FIG_6C:
            sets[name]["detector_fixed"] = fixed_detector_picks(sets[name]["rows"], depths)
    return {
        "source": "simple_model/compare.py",
        "simple": f"simple_model/results/simple_{simple['mode']}.json",
        "extra_runs": {
            "note": "The 100 µm depth was run on its own (same settings and RayCrafter commit, "
            "see the files' extra_run_note) and added to the runs of 0 to 1000 µm by 200. "
            "0 µm is in the files but not compared.",
            "simple": f"simple_model/results/simple_{simple['mode']}_extra_100um.json",
            "WP7 full": "user_designs/results/wp7_full_extra_100um.json",
            "Fig. 6c full": "100 µm is in the full run itself",
        },
        "typical_sizes": {
            "note": "The emitters of radius 0.5 and 0.75 mm were run on their own (#127), with the "
            "same settings, project files and RayCrafter commit as the other two sizes.",
            "simple": f"simple_model/results/simple_{simple['mode']}_typical_sizes.json",
            "WP7 full": "user_designs/results/wp7_full_typical_sizes.json",
        },
        "full": {"WP7": WP7_FULL, FIG_6C: FIG_6C_FULL},
        "raycrafter_pins": {
            "simple": simple["raycrafter_pin"],
            "WP7 full": wp7_full["raycrafter_pin"],
            "Fig. 6c full": fig_6c_full["raycrafter_pin"],
        },
        "quantity": "light on the detector per light emitted (4 pi)",
        "photons_per_depth": simple["photons_per_depth"],
        "replicates": simple["replicates"],
        "full_sampling": {
            "WP7": f"{wp7_full['photons_per_depth']:,} photons a depth in "
            f"{wp7_full['replicates']} replicates",
            FIG_6C: f"{fig_6c_full['photons_requested_per_depth']:,} photons a depth in "
            f"{fig_6c_full['replicates']} replicates",
        },
        "separation_se": SEPARATION_SE,
        "follow_up_fall": FOLLOW_UP_FALL,
        "depths_um": depths,
        "sets": sets,
        "glow_check": simple["glow_check"],
        "featured": featured_rows({"sets": sets}),
    }


# ---------------------------------------------------------------- figures


def _style(axis) -> None:
    axis.grid(True, **GRID)
    axis.set_axisbelow(True)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.tick_params(colors=TEXT_SECONDARY, labelsize=8)


def featured_rows(comparison: dict) -> dict:
    """The row the page's plot singles out, at the deepest depth (name from the comparison).

    ``typical_design`` is the full model's best WP7 design for the large emitter."""
    large = comparison["sets"][WP7_LARGE]["per_depth"][-1]
    return {"depth_um": large["depth_um"], "typical_design": large["full_best"]}


def _line_pair(axis, depths, row, colour, label) -> None:
    """One row against depth: the full model solid with 2 SE bars, the simple model dashed."""
    axis.errorbar(depths, 100 * np.array(row["full"]), yerr=200 * np.array(row["full_se"]),
                  color=colour, linewidth=2, marker="o", markersize=4, capsize=2,
                  label=f"{label}: full model")  # fmt: skip
    axis.plot(depths, 100 * np.array(row["simple"]), color=colour, linewidth=2, linestyle="--",
              marker="s", markersize=4, markerfacecolor="white",
              label=f"{label}: simple model")  # fmt: skip


def _style_key() -> list:
    """Legend handles for the line styles: full model solid, simple model dashed (grey)."""
    return [
        Line2D([], [], color=TEXT_SECONDARY, linewidth=2, marker="o", markersize=4),
        Line2D([], [], color=TEXT_SECONDARY, linewidth=2, linestyle="--", marker="s",
               markersize=4, markerfacecolor="white"),
    ]  # fmt: skip


def _depth_axes(axis, ylabel: str) -> None:
    """Label an against-depth axis (µm) and start it at zero."""
    axis.set_xlabel("Emitter depth (µm)", fontsize=9, color=TEXT)
    axis.set_ylabel(ylabel, fontsize=9, color=TEXT)
    axis.set_ylim(bottom=0)
    _style(axis)


def plot_fig_6c(comparison: dict, path: Path) -> None:
    """The five Fig. 6c layouts against depth, one colour each: full solid, simple dashed."""
    entry = comparison["sets"][FIG_6C]
    figure, axis = plt.subplots(figsize=(6.4, 3.8))
    for colour, (name, row) in zip(PALETTE, entry["rows"].items()):
        _line_pair(axis, comparison["depths_um"], row, colour, name.split(" ", 1)[1])
    _depth_axes(axis, "Light on the detector (% of emitted)")
    layouts = [
        Line2D([], [], color=colour, linewidth=2) for colour in PALETTE[: len(entry["rows"])]
    ]
    names = [name.split(" ", 1)[1] for name in entry["rows"]]
    axis.legend(layouts + _style_key(), names + ["full model (bars: 2 SE)", "simple model"],
                fontsize=7, frameon=False, loc="upper right", ncol=2)  # fmt: skip
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_typical_design(comparison: dict, path: Path) -> None:
    """One WP7 design's delivered light against depth, full and simple model: one panel an emitter
    size, the smallest first."""
    featured = featured_rows(comparison)
    depths = comparison["depths_um"]
    set_names = [name for name in comparison["sets"] if name != FIG_6C]
    figure, axes = plt.subplots(2, 2, figsize=(8.4, 6.2), sharex=True, sharey=True)
    for axis, set_name in zip(axes.flat, set_names, strict=True):
        row = comparison["sets"][set_name]["rows"][featured["typical_design"]]
        axis.errorbar(depths, 100 * np.array(row["full"]), yerr=200 * np.array(row["full_se"]),
                      color=PALETTE[0], linewidth=2, marker="o", markersize=4, capsize=2,
                      label="full model (bars: 2 SE)")  # fmt: skip
        axis.plot(depths, 100 * np.array(row["simple"]), color=PALETTE[1], linewidth=2,
                  linestyle="--", marker="s", markersize=4, markerfacecolor="white",
                  label="simple model")  # fmt: skip
        axis.set_title(emitter_label(set_name), fontsize=10, color=TEXT)
        _depth_axes(axis, "Detector / emitted (%)")
        axis.label_outer()
    # The panels share one scale, and ``_depth_axes`` fixed its top at the first panel's data
    highest = max(
        max(comparison["sets"][name]["rows"][featured["typical_design"]][model])
        for name in set_names
        for model in ("full", "simple")
    )
    axes[0, 0].set_ylim(0, 108 * highest)
    axes[0, 0].legend(fontsize=8, frameon=False, loc="lower left")
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_ratio(comparison: dict, path: Path) -> None:
    """Simple / full against depth for every row (thin lines), the median bold, one panel a set."""
    sets = comparison["sets"]
    depths = comparison["depths_um"]
    columns = math.ceil(len(sets) / 2)
    figure, axes = plt.subplots(2, columns, figsize=(4.0 * columns, 6.4), sharex=True, sharey=True)
    for axis, (name, entry) in zip(axes.flat, sets.items()):
        for row in entry["rows"].values():
            axis.plot(depths, row["ratio"], color=PALETTE[0], linewidth=0.6, alpha=0.35)
        medians = [each["ratio_median"] for each in entry["per_depth"]]
        axis.plot(depths, medians, color=PALETTE[1], linewidth=2.2, label="median of all rows")
        axis.axhline(1.0, color=TEXT_SECONDARY, linewidth=1, linestyle="--")
        axis.set_title(set_label(name), fontsize=10, color=TEXT)
        axis.set_xlabel("Emitter depth (µm)", fontsize=9, color=TEXT)
        axis.tick_params(labelbottom=True)
        _style(axis)
    for axis in axes.flat[len(sets) :]:
        axis.set_visible(False)
    for axis in axes[:, 0]:
        axis.set_ylabel("Simple / full (detector / emitted)", fontsize=9, color=TEXT)
    axes[0, 0].legend(fontsize=8, frameon=False)
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true", help="compare the quick simple run")
    options = parser.parse_args(argv)
    simple = json.loads(score.results_path(options.quick).read_text())
    simple = merge_simple(
        simple, json.loads(extra_path(score.results_path(options.quick)).read_text())
    )
    wp7_path = REPOSITORY / WP7_FULL
    wp7_full = merge_wp7(
        json.loads(wp7_path.read_text()), json.loads(extra_path(wp7_path).read_text())
    )
    simple_sizes = json.loads(score_sizes.results_paths(options.quick)[1].read_text())
    full_sizes = json.loads(score_sizes.results_paths(quick=False)[0].read_text())
    simple, wp7_full = add_sizes(simple, wp7_full, simple_sizes, full_sizes)
    simple = page_depths_only(simple)
    fig_6c_full = json.loads((REPOSITORY / FIG_6C_FULL).read_text())
    comparison = compare(simple, wp7_full, fig_6c_full)
    COMPARISON.write_text(json.dumps(comparison, indent=1) + "\n", encoding="utf-8")
    PLOTS.mkdir(exist_ok=True)
    plot_fig_6c(comparison, PLOTS / "fig_6c_layouts.png")
    plot_typical_design(comparison, PLOTS / "typical_design.png")
    plot_ratio(comparison, PLOTS / "ratio_vs_depth.png")
    print(COMPARISON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
