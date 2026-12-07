"""The report of the Z1 comparison (``compare_sample.py``): Markdown, JSON and plots.

Failures come first in ``comparison.md``. The files go in ``comparison/<set>/`` beside
``Zemax_reference_output/``; writing into any ``*_reference_output`` folder is refused. The plots
are drawn from histograms, so a whole set is cheap.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.reference_guard import REFERENCE_FOLDER
from phantom_tools.zemax import compare_stats as stats
from phantom_tools.zemax.compare_definitions import DISTRIBUTIONS, EDGES, FRACTION_METRICS


def check_not_reference_output(path: Path) -> None:
    """Refuse a path inside a ``*_reference_output`` folder (ground truth is never written to)."""
    if REFERENCE_FOLDER.search(path.resolve().as_posix() + "/"):
        raise ValueError(f"refusing to write into reference output: {path}")


# --- the report ------------------------------------------------------------------------------


def _json_safe(value: Any) -> Any:
    """Replace non-finite numbers by strings so that the JSON is standard."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item) for item in value]
    return value


def _point_label(point: dict[str, Any]) -> str:
    return (
        f"{point['mode']}, l_s {point['scattering_length_um']:g} um, depth {point['depth_um']:g} um"
    )


def markdown_report(report: dict[str, Any]) -> str:
    """The report as Markdown: the verdict and every failure first, then the numbers."""
    settings = report["settings"]
    lines = [f"# Z1 comparison, set `{report['set']}`: Zemax NSC against RayCrafter Stage A", ""]
    headline = (
        f"**VERDICT: {report['verdict']}.** {report['points_compared']} grid points compared"
        + (f" of {report['points_expected']} expected" if report["points_expected"] else "")
        + f", {report['points_failed']} failed."
    )
    lines += [headline, ""]
    for point in report["points"]:
        if point["verdict"] == "FAIL":
            lines.append(f"- **FAIL** {_point_label(point)}: {', '.join(point['failing'])}")
    for item in report["errors"]:
        lines.append(f"- **ERROR** `{item['folder']}`: {item['error']}")
    for item in report["not_done"]:
        lines.append(f"- **NOT DONE** `{item['folder']}`: {item['reason']}")
    lines += [""]
    lines += [
        f"RayCrafter commit `{settings['raycrafter_commit'][:10]}`, {settings['replicates']} "
        f"replicates of the Zemax photon count (seeds {settings['seed']} up). Tolerance, "
        f"decided (log.md): fractions {settings['sigma']:g} x combined SE with a floor of "
        f"{settings['fraction_floor'] * 100:g} points of emitted; distributions KS distance "
        f"D at the same tail probability with a floor of {settings['cdf_floor']:g}.",
        "",
    ]

    lines += ["## Fractions of the emitted power", ""]
    lines += [
        "| point | quantity | Zemax | RayCrafter | difference | sigma | tolerance | verdict |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for point in report["points"]:
        for key, label, counted in FRACTION_METRICS:
            item = point["fractions"][key]
            failed = item["verdict"] == "FAIL"
            if not counted:  # a labelled variant: shown, not in the verdict
                mark = "variant, " + ("FAIL" if failed else "pass")
            else:
                mark = f"**{item['verdict']}**" if failed else "pass"
            lines.append(
                f"| {_point_label(point)} | {label} | "
                f"{item['zemax']:.4f} +- {item['zemax_standard_error']:.4f} | "
                f"{item['raycrafter']:.4f} +- {item['raycrafter_standard_error']:.4f} | "
                f"{item['difference']:+.4f} | {_sigma_text(item['sigmas'])} | "
                f"{item['tolerance']:.4f} ({item['tolerance_set_by']}) | {mark} |"
            )
    lines += ["", "## Distributions (KS distance D between the CDFs)", ""]
    lines += [
        "| point | quantity | D | tolerance | median Zemax / RayCrafter | p90 Zemax / RayCrafter "
        "| verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for point in report["points"]:
        for key, label in DISTRIBUTIONS:
            item = point["distributions"][key]
            median = point["quantiles"][key]["p50"]
            upper = point["quantiles"][key]["p90"]
            mark = f"**{item['verdict']}**" if item["verdict"] == "FAIL" else "pass"
            lines.append(
                f"| {_point_label(point)} | {label} | {item['max_abs_cdf_difference']:.4f} "
                f"(at {item['at_value']:.4g}) | {item['tolerance']:.4f} "
                f"({item['tolerance_set_by']}) | {median['zemax']:.4g} / {median['raycrafter']:.4g} "
                f"| {upper['zemax']:.4g} / {upper['raycrafter']:.4g} | {mark} |"
            )

    notes = [
        f"- {_point_label(point)}: {text}"
        for point in report["points"]
        for text in point["warnings"]
    ]
    notes += [
        f"- **FAIL** {_point_label(point)}: check `{check['name']}`: {check['detail']}"
        for point in report["points"]
        for check in point["checks"]
        if not check["ok"]
    ]
    if notes:
        lines += ["", "## Warnings and failed data checks", ""] + notes
    lines += ["", "## Zemax-side differences (stated, not copied; Rob decides)", ""]
    lines += [f"- {text}" for text in report["zemax_side_differences"]]
    lines += ["", "## What this comparison can and cannot see", ""]
    lines += [f"- {text}" for text in report["limits"]]
    gaps = report["points"][0]["ofa_front_gaps_mm"] if report["points"] else {}
    lines += [
        "",
        "<details><summary>More detail: what is compared</summary>",
        "",
        "Zemax rows are the segments that hit the detector in the water, 0.02 mm above the "
        "coverslip. RayCrafter's escaped photons are carried through the coverslip and water "
        "(Snell's law, straight rays) to the same plane. Radius is taken at the tissue top by "
        "carrying the Zemax rays back the same way. Angles are in the water, where Zemax "
        "records them. The OFA is the share crossing a "
        f"O{settings['ofa_diameter_mm']:g} mm disc at the objective's front vertex, the rays "
        "straight through the water. The objective is in focus on the emitter, as in the WP5 "
        "reproduction: the water gap above the coverslip is "
        f"{settings['in_focus_water_gap_at_depth_0_mm']:.4f} mm at depth 0 (read from "
        "`reproduction/results/`) less depth x n_water / n_tissue"
        + (f" (here {gaps['ofa_fraction']:.4f} mm for the first point)" if gaps else "")
        + ". The labelled variant uses the patent's "
        f"{settings['patent_water_gap_at_depth_0_mm']:g} mm at depth 0 with the same shift. "
        "The plan's NA 0.95 cone is `n sin(theta) <= 0.95` in the water. The error of a Zemax "
        "fraction is the spread of its per-ray power; RayCrafter's is the larger of the "
        "binomial and the replicate error. Distributions are binned "
        f"({settings['radius_bin_um']:g} um, {settings['angle_bin_deg']:g} degree), so D is the "
        "largest difference at the bin edges, short of the exact KS distance by at most the "
        "largest bin's share of either sample.",
        "",
        "</details>",
        "",
    ]
    return "\n".join(lines)


def _sigma_text(sigmas: Any) -> str:
    return "inf" if sigmas == "inf" or sigmas == math.inf else f"{sigmas:.1f}"


def write_report(
    report: dict[str, Any], plotting: dict[str, Any], folder: Path, plots: bool = True
):
    """Write ``comparison.json``, ``comparison.md`` and the plots into ``folder``."""
    check_not_reference_output(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for stale in folder.glob("*.png"):  # plots of an earlier comparison of this set
        stale.unlink()
    (folder / "comparison.json").write_text(
        json.dumps(_json_safe(report), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    (folder / "comparison.md").write_text(markdown_report(report), encoding="utf-8")
    if plots and report["points"]:
        draw_plots(report, plotting, folder)


# --- the plots -------------------------------------------------------------------------------


def draw_plots(report: dict[str, Any], plotting: dict[str, Any], folder: Path) -> None:
    """One figure per grid point (CDFs and their difference), and a summary of the margins.

    Drawn from the histograms (about 2000 points a curve), so a full set is cheap.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for point in report["points"]:
        relative = point["relative_folder"]
        data = plotting[relative]
        figure, axes = plt.subplots(2, 2, figsize=(9, 6), sharex="col", height_ratios=(3, 1.5))
        for column, (key, label) in enumerate(DISTRIBUTIONS):
            counts = data["histograms"][key]
            zemax_cdf = stats.histogram_cdf(counts["zemax"])
            difference = stats.cdf_difference(counts["zemax"], counts["raycrafter"])
            edges = EDGES[key][1:]
            thin = slice(None, None, max(1, edges.size // 2000))
            comparison = data["comparisons"][key]
            colour = "tab:red" if comparison.verdict == stats.FAIL else "tab:green"
            axes[0, column].step(edges[thin], zemax_cdf[thin], where="post", label="Zemax")
            axes[0, column].step(
                edges[thin],
                (zemax_cdf + difference)[thin],
                where="post",
                ls="--",
                label="RayCrafter",
            )
            axes[0, column].set_ylabel("cumulative fraction")
            axes[0, column].set_title(
                f"{label}\nD = {comparison.max_abs_cdf_difference:.4f}, tolerance "
                f"{comparison.tolerance:.4f}: {comparison.verdict}",
                color=colour,
                fontsize=9,
            )
            axes[0, column].legend()
            axes[1, column].step(edges[thin], difference[thin], where="post", color=colour)
            for sign in (1, -1):
                axes[1, column].axhline(sign * comparison.tolerance, color="k", ls=":", lw=1)
            axes[1, column].set_ylabel("RayCrafter - Zemax")
            axes[1, column].set_xlabel(label)
        figure.suptitle(f"{_point_label(point)}: {point['verdict']}")
        figure.tight_layout()
        figure.savefig(folder / f"{relative.replace('/', '_')}.png", dpi=110)
        plt.close(figure)

    _draw_summary(report, folder, plt)


def _draw_summary(report: dict[str, Any], folder: Path, plt: Any) -> None:
    """How close each comparison in the verdict is to its tolerance (1 is the limit)."""
    rows = []
    for point in report["points"]:
        for key, label, counted in FRACTION_METRICS:
            if counted:
                item = point["fractions"][key]
                ratio = abs(item["difference"]) / max(item["tolerance"], 1e-12)
                rows.append((f"{_point_label(point)}: {label}", ratio))
        for key, label in DISTRIBUTIONS:
            item = point["distributions"][key]
            rows.append((f"{_point_label(point)}: {label}", item["ratio_to_tolerance"]))
    figure, axis = plt.subplots(figsize=(9, 0.3 * len(rows) + 1.5))
    positions = np.arange(len(rows))
    ratios = np.array([ratio for _, ratio in rows])
    axis.barh(positions, ratios, color=np.where(ratios > 1, "tab:red", "tab:green"))
    axis.axvline(1.0, color="k", ls="--")
    axis.set_yticks(positions, [label for label, _ in rows], fontsize=7)
    axis.invert_yaxis()
    axis.set_xlabel("difference / tolerance (above 1 fails)")
    axis.set_title(f"Z1 comparison, set {report['set']}: {report['verdict']}")
    figure.tight_layout()
    figure.savefig(folder / "summary.png", dpi=110)
    plt.close(figure)
