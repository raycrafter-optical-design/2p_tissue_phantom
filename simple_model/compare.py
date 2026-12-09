"""Compare the simple model with the full one (issue #74): rankings, absolute values, depth trends.

Reads the simple model's ``simple_model/results/simple_<mode>.json`` and the full model's
results for the same rows (``user_designs/results/wp7_full.json`` for WP7,
``reproduction/results/zinter_levene_full.json`` for Fig. 6c, at l_s 97.90 um and the depths the
simple model ran). The quantity compared is the light on the detector per light emitted. Writes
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
from scipy.stats import spearmanr  # noqa: E402

from simple_model import score  # noqa: E402
from user_designs import report as wp7_report  # noqa: E402

REPOSITORY = Path(__file__).resolve().parents[1]
WP7_FULL = "user_designs/results/wp7_full.json"
FIG_6C_FULL = "reproduction/results/zinter_levene_full.json"
COMPARISON = Path(__file__).resolve().parent / "results" / "comparison.json"
PLOTS = Path(__file__).resolve().parent / "plots"
FIG_6C = "Fig. 6c layouts"
# Two rows are told apart by a model when their difference is more than this many standard
# errors (of the difference); a pair both models tell apart but order oppositely is misordered.
SEPARATION_SE = 2.0
# WP7's trigger for design follow-ups: a relative fall of more than this from 0 to 1000 um
FOLLOW_UP_FALL = wp7_report.FOLLOW_UP_FALL_PERCENT / 100.0
PALETTE = wp7_report.PALETTE  # the validated reference palette, fixed order
TEXT, TEXT_SECONDARY, GRID = wp7_report.TEXT, wp7_report.TEXT_SECONDARY, wp7_report.GRID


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


def relative_fall(values: list[float]) -> float:
    """The relative fall from the first depth to the last."""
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
        "full_rises": sum(row["fall_full"] < 0 for row in rows.values()),
    }
    return {
        "rows_compared": len(names),
        "rows_unmatched": missing,
        "per_depth": per_depth,
        "follow_ups": follow_ups,
        "rows": rows,
    }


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
    return {
        "source": "simple_model/compare.py",
        "simple": f"simple_model/results/simple_{simple['mode']}.json",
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
    }


# ---------------------------------------------------------------- figures


def _style(axis) -> None:
    axis.grid(True, **GRID)
    axis.set_axisbelow(True)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.tick_params(colors=TEXT_SECONDARY, labelsize=8)


def plot_scatter(comparison: dict, path: Path) -> None:
    """Simple against full for every row, shallowest and deepest depth, one panel a set."""
    sets = comparison["sets"]
    depths = comparison["depths_um"]
    figure, axes = plt.subplots(1, len(sets), figsize=(4.2 * len(sets), 4.2))
    for axis, (name, entry) in zip(np.atleast_1d(axes), sets.items()):
        highest = 0.0
        for colour, index in ((PALETTE[0], 0), (PALETTE[1], len(depths) - 1)):
            full = [100 * row["full"][index] for row in entry["rows"].values()]
            simple = [100 * row["simple"][index] for row in entry["rows"].values()]
            highest = max(highest, *full, *simple)
            axis.scatter(full, simple, s=18, color=colour, edgecolor="white", linewidth=0.6,
                         label=f"{depths[index]:g} um", zorder=3)  # fmt: skip
        axis.plot([0, highest * 1.05], [0, highest * 1.05], color=TEXT_SECONDARY, linewidth=1,
                  linestyle="--", zorder=2)  # fmt: skip
        axis.set_xlim(0, highest * 1.05)
        axis.set_ylim(0, highest * 1.05)
        axis.set_title(name, fontsize=10, color=TEXT)
        axis.set_xlabel("Full model: detector / emitted (%)", fontsize=9, color=TEXT)
        _style(axis)
    np.atleast_1d(axes)[0].set_ylabel(
        "Simple model: detector / emitted (%)", fontsize=9, color=TEXT
    )
    np.atleast_1d(axes)[0].legend(
        title="Emitter depth", fontsize=8, title_fontsize=8, frameon=False
    )
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_fig_6c(comparison: dict, path: Path) -> None:
    """The five Fig. 6c layouts against depth: full model, simple model, simple's ballistic part."""
    entry = comparison["sets"][FIG_6C]
    depths = comparison["depths_um"]
    figure, axes = plt.subplots(1, len(entry["rows"]), figsize=(3.0 * len(entry["rows"]), 3.2),
                                sharey=True)  # fmt: skip
    for axis, (name, row) in zip(axes, entry["rows"].items()):
        full = 100 * np.array(row["full"])
        simple = 100 * np.array(row["simple"])
        ballistic = simple - 100 * np.array(row["simple_glow"])
        axis.errorbar(depths, full, yerr=200 * np.array(row["full_se"]), color=PALETTE[0],
                      linewidth=2, marker="o", markersize=4, label="full model")  # fmt: skip
        axis.plot(depths, simple, color=PALETTE[1], linewidth=2, marker="s", markersize=4,
                  label="simple model")  # fmt: skip
        axis.plot(depths, ballistic, color=PALETTE[1], linewidth=1, linestyle=":",
                  label="simple: ballistic part")  # fmt: skip
        axis.set_title(name.split(" ", 1)[1], fontsize=10, color=TEXT)
        axis.set_xlabel("Emitter depth (um)", fontsize=9, color=TEXT)
        _style(axis)
    axes[0].set_ylabel("Detector / emitted (%)", fontsize=9, color=TEXT)
    axes[0].legend(fontsize=7, frameon=False)
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def plot_ratio(comparison: dict, path: Path) -> None:
    """Simple / full against depth for every row (thin lines), the median bold, one panel a set."""
    sets = comparison["sets"]
    depths = comparison["depths_um"]
    figure, axes = plt.subplots(1, len(sets), figsize=(4.2 * len(sets), 3.4), sharey=True)
    for axis, (name, entry) in zip(np.atleast_1d(axes), sets.items()):
        for row in entry["rows"].values():
            axis.plot(depths, row["ratio"], color=PALETTE[0], linewidth=0.6, alpha=0.35)
        medians = [each["ratio_median"] for each in entry["per_depth"]]
        axis.plot(depths, medians, color=PALETTE[1], linewidth=2.2, label="median")
        axis.axhline(1.0, color=TEXT_SECONDARY, linewidth=1, linestyle="--")
        axis.set_title(name, fontsize=10, color=TEXT)
        axis.set_xlabel("Emitter depth (um)", fontsize=9, color=TEXT)
        _style(axis)
    np.atleast_1d(axes)[0].set_ylabel("Simple / full (detector / emitted)", fontsize=9, color=TEXT)
    np.atleast_1d(axes)[0].legend(fontsize=8, frameon=False)
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true", help="compare the quick simple run")
    options = parser.parse_args(argv)
    simple = json.loads(score.results_path(options.quick).read_text())
    wp7_full = json.loads((REPOSITORY / WP7_FULL).read_text())
    fig_6c_full = json.loads((REPOSITORY / FIG_6C_FULL).read_text())
    comparison = compare(simple, wp7_full, fig_6c_full)
    COMPARISON.write_text(json.dumps(comparison, indent=1) + "\n", encoding="utf-8")
    PLOTS.mkdir(exist_ok=True)
    plot_scatter(comparison, PLOTS / "simple_vs_full.png")
    plot_ratio(comparison, PLOTS / "ratio_vs_depth.png")
    plot_fig_6c(comparison, PLOTS / "fig_6c_layouts.png")
    print(COMPARISON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
