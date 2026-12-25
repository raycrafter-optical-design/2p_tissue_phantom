"""Figures of the reproduction against the paper's digitised values (#29, #70).

One figure per figure of the paper, as small multiples: one panel per curve, each with

- the model's curve (RayCrafter), with a band of ±1 standard error (the spread of the replicates; often
  thinner than the line);
- the paper's values, read by eye from its figures: open black markers labelled "digitised" (a
  range is drawn as a bar);
- the tolerance of the WP5 check around each digitised value (shaded box);
- below it a residual strip: model − paper at each digitised point (0 inside a digitised range;
  over an x range, the worst value in it), with ±tolerance shaded.

Each panel's PASS/FAIL and worst difference are the rows of ``acceptance.acceptance_rows`` (the
verdicts), ``acceptance.no_loss_rows`` and ``acceptance.independent_rows`` (extras, in grey), never
typed in. The main curves have the paper's stated coatings in (``acceptance.COATED_IS_PRIMARY``); the
dashed ones are the same run with no surface losses, a sensitivity. The overview figure shows every check as its worst
difference over its tolerance, grouped by figure.
"""

from __future__ import annotations

import itertools
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

from phantom_tools.paper import theta_f_deg  # noqa: E402
from reproduction import acceptance  # noqa: E402

# Categorical slots in fixed order (the dataviz reference palette, light mode; validated for
# colour-blind separation). The model is slot 1 (blue), the tolerance slot 2 (orange).
COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
MODEL = COLOURS[0]
TOLERANCE = COLOURS[1]
TOLERANCE_ALPHA = 0.2
PAPER = "#191919"  # primary ink: the digitised points
NEUTRAL = "#666666"  # secondary ink: extras, notes
# The site's verdict colours (style.css --ok, --bad), always with a marker shape and a word
PASS_COLOUR = "#1f7a4a"
FAIL_COLOUR = "#a32a2a"
PASS_MARKER = "o"
FAIL_MARKER = "X"
GRID = {"color": "#e7e7e7", "linewidth": 0.6}
NO_LOSS_LABEL = "model, no surface losses (sensitivity)"
INDEPENDENT_COLOUR = COLOURS[5]
INDEPENDENT_LABEL = "model × T(Evident): manufacturer's curve ±1 point (#73; extra)"
FIGURE_ORDER = ("5a", "5b", "6b", "6c")
PAPER_DEPTH_LIMITS_UM = (-20.0, 1020.0)  # Figs 6b, 6c and 7b run 0-1000 µm
DPI = 130


# ---------------------------------------------------------------- helpers (no drawing)


def tolerance_points(row: dict) -> float | None:
    """The tolerance of a check in points, read from its "±N points" text.

    Parameters
    ----------
    row : dict
        A row of ``acceptance.acceptance_rows`` or ``extra_rows``.

    Returns
    -------
    float or None
        None for a check with no tolerance in points (trends, ordering).
    """
    match = re.match(r"±\s*([0-9.]+)\s*points", row["tolerance"])
    return float(match.group(1)) if match else None


def figure_of_check(check: str) -> str:
    """The paper figure ("5a", ...) a check belongs to, from its name; ValueError if none."""
    match = re.match(r"Fig\. (\d[a-z])\b", check)
    if match:
        return match.group(1)
    if check.startswith("Optimised relative fall"):
        return "6c"  # the fall of the Fig. 6c Optimised curve
    raise ValueError(f"no figure in check {check!r}")


def row_named(rows: list[dict], check: str) -> dict:
    """The one row named ``check``; KeyError if there is not exactly one."""
    found = [row for row in rows if row["check"] == check]
    if len(found) != 1:
        raise KeyError(f"{len(found)} rows named {check!r}")
    return found[0]


def verdict_text(row: dict, prefix: str = "") -> str:
    """ "PASS" or "FAIL" after ``prefix``, with the worst difference and the tolerance where the
    check has them (e.g. "FAIL, worst Δ +7.1 (±3)")."""
    text = prefix + ("PASS" if row["passed"] else "FAIL")
    worst = row["worst_difference_points"]
    tolerance = tolerance_points(row)
    if worst is not None:
        text += f", worst Δ {worst:+.1f}"
        if tolerance is not None:
            text += f" (±{tolerance:g})"
    return text


def overview_entries(rows: list[dict]) -> list[dict]:
    """The checks for the overview, by figure (``FIGURE_ORDER``), failures first in each.

    Parameters
    ----------
    rows : list of dict
        ``acceptance.acceptance_rows``.

    Returns
    -------
    list of dict
        ``figure``, ``label`` (the check without its "Fig. 5a " prefix), ``ratio`` (worst
        difference / tolerance; None for a check with no difference in points), ``passed``,
        ``worst`` and ``tolerance``.
    """
    entries = []
    for row in rows:
        tolerance = tolerance_points(row)
        worst = row["worst_difference_points"]
        label = re.sub(r"^Fig\. \d[a-z] ", "", row["check"])
        entries.append(
            {
                "figure": figure_of_check(row["check"]),
                "label": label[:1].upper() + label[1:],
                "ratio": None if tolerance is None or worst is None else worst / tolerance,
                "passed": bool(row["passed"]),
                "worst": worst,
                "tolerance": tolerance,
            }
        )
    return sorted(entries, key=lambda entry: (FIGURE_ORDER.index(entry["figure"]), entry["passed"]))


def point_ranges(point: dict) -> tuple[float, float, float, float]:
    """(x low, x high, y low, y high) of a digitised point; equal ends for a single value."""
    x_low, x_high = (point["x"], point["x"]) if "x" in point else (point["x_low"], point["x_high"])
    y_low, y_high = (point["y"], point["y"]) if "y" in point else (point["y_low"], point["y_high"])
    return float(x_low), float(x_high), float(y_low), float(y_high)


def residual_limit(differences: list[float], tolerance: float | None) -> float:
    """A symmetric y limit for the residual strips: every difference, and twice the tolerance."""
    largest = max((abs(each) for each in differences), default=0.0)
    return max(1.15 * largest + 0.5, 2.0 * (tolerance or 1.0))


def improvement_percent(
    top: np.ndarray, top_error: np.ndarray, bottom: np.ndarray, bottom_error: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """(top − bottom) / bottom in percent (Fig. 7b), and its standard error (relative errors
    added in quadrature)."""
    improvement = 100.0 * (top - bottom) / bottom
    error = 100.0 * (top / bottom) * np.hypot(top_error / top, bottom_error / bottom)
    return improvement, error


# ---------------------------------------------------------------- drawing blocks


def _grid(
    rows: int, columns: int, width: float = 10.0, panel_height: float = 2.4,
    residual_ratio: float = 1.2,
):  # fmt: skip
    """A figure of rows × columns panels, each a main axis over a residual strip. Main axes
    share y with each other, residual strips with each other."""
    figure = plt.figure(figsize=(width, rows * (panel_height + 1.0) + 1.6), layout="constrained")
    outer = figure.add_gridspec(rows, columns)
    panels = []
    for row in range(rows):
        for column in range(columns):
            inner = outer[row, column].subgridspec(
                2, 1, height_ratios=(3, residual_ratio), hspace=0.0
            )
            main = figure.add_subplot(inner[0], sharey=panels[0][0] if panels else None)
            residual = figure.add_subplot(
                inner[1], sharex=main, sharey=panels[0][1] if panels else None
            )
            main.tick_params(labelbottom=False)
            for axes in (main, residual):
                axes.grid(**GRID)
                axes.tick_params(labelsize=8.5)
            panels.append((main, residual))
    return figure, panels


def _model(axes, x, values, errors):
    axes.fill_between(x, values - errors, values + errors, color=MODEL, alpha=0.25, linewidth=0)
    axes.plot(x, values, color=MODEL, linewidth=2)


def _no_losses(axes, x, values):
    axes.plot(x, values, color=MODEL, linewidth=1.3, linestyle=(0, (4, 2)))


def _independent(axes, x, run, place):
    """The geometric shares times the manufacturer's transmission: the reading as a dotted line, its
    uncertainty as a band between the low and high ends."""
    low = acceptance.curve(run, place + acceptance.INDEPENDENT_END_SUFFIXES["low"], "emitted")[1]
    high = acceptance.curve(run, place + acceptance.INDEPENDENT_END_SUFFIXES["high"], "emitted")[1]
    reading = acceptance.curve(run, place + acceptance.INDEPENDENT_SUFFIX, "emitted")[1]
    axes.fill_between(x, low, high, color=INDEPENDENT_COLOUR, alpha=0.3, linewidth=0)
    axes.plot(x, reading, color=INDEPENDENT_COLOUR, linewidth=1.3, linestyle=":")


def _digitised(axes, points, colour=PAPER):
    """Open markers in the points' own x units; a range in x or y as a bar through the marker."""
    for point in points:
        x_low, x_high, y_low, y_high = point_ranges(point)
        axes.errorbar(
            (x_low + x_high) / 2, (y_low + y_high) / 2, xerr=(x_high - x_low) / 2,
            yerr=(y_high - y_low) / 2, color=colour, capsize=2.5, marker="o", markersize=5.5,
            markerfacecolor="white", markeredgecolor=colour, linestyle="none", elinewidth=1.2,
            zorder=4,
        )  # fmt: skip


def _tolerance_boxes(axes, points, tolerance, x_span):
    """A shaded box of ±tolerance around each digitised value (or range)."""
    smallest_half_width = 0.012 * x_span
    for point in points:
        x_low, x_high, y_low, y_high = point_ranges(point)
        half = max((x_high - x_low) / 2, smallest_half_width)
        axes.add_patch(
            Rectangle(
                ((x_low + x_high) / 2 - half, y_low - tolerance), 2 * half,
                y_high - y_low + 2 * tolerance, facecolor=TOLERANCE, alpha=TOLERANCE_ALPHA,
                linewidth=0, zorder=1,
            )
        )  # fmt: skip


def _residuals(axes, compared, tolerance, x_per_unit=1.0, marker_size=6.0):
    """Model − paper at each compared point, ±tolerance shaded; the worst over an x range is
    drawn across it. ``x_per_unit``: um of the compared depths per plotted x unit."""
    if tolerance is not None:
        axes.axhspan(-tolerance, tolerance, color=TOLERANCE, alpha=TOLERANCE_ALPHA, linewidth=0)
    axes.axhline(0.0, color="#c2c2c2", linewidth=0.9)
    for point in compared:
        low, high = (each / x_per_unit for each in point["depth_um"])
        difference = point["difference_points"]
        if tolerance is None:
            colour, marker = NEUTRAL, "o"
        elif abs(difference) <= tolerance:
            colour, marker = PASS_COLOUR, PASS_MARKER
        else:
            colour, marker = FAIL_COLOUR, FAIL_MARKER
        if high > low:
            axes.hlines(difference, low, high, color=colour, linewidth=1.5)
        axes.errorbar(
            (low + high) / 2, difference, yerr=point["standard_error_points"], color=colour,
            marker=marker, markersize=marker_size, linestyle="none", zorder=4,
        )  # fmt: skip


def _panel(
    main, residual, depths, values, errors, points, tolerance, x_limits, x_per_unit=1.0,
    marker_size=6.0,
):  # fmt: skip
    """One curve against its digitised points (in plotted x units: depths / ``x_per_unit``)
    and the residual strip; return the compared points of ``acceptance.compare_curve``."""
    if tolerance is not None:
        _tolerance_boxes(main, points, tolerance, x_limits[1] - x_limits[0])
    _model(main, depths / x_per_unit, values, errors)
    _digitised(main, points)
    compared = acceptance.compare_curve(
        depths, values, errors, points, tolerance or 0.0, x_scale=x_per_unit
    )["points"]
    _residuals(residual, compared, tolerance, x_per_unit, marker_size)
    main.set_xlim(*x_limits)
    return compared


def _heading(axes, name: str, lines: list[tuple[str, str]] = (), reserve: int = 2):
    """A panel's name (bold) over its verdict lines, left-aligned above the panel: ``lines``
    are (text, colour); verdicts are bold, grey lines (extras, notes) are not. Space is kept
    for ``reserve`` lines, so that panels with fewer lines line up with the others."""
    lines = list(lines) + [(" ", NEUTRAL)] * max(0, reserve - len(lines))
    stacked = lines[::-1] + [(name, PAPER)]
    for number, (text, colour) in enumerate(stacked):
        is_name = number == len(stacked) - 1
        axes.annotate(
            text, xy=(0.0, 1.0), xycoords="axes fraction", xytext=(0, 3 + 11.5 * number),
            textcoords="offset points", ha="left", va="bottom",
            fontsize=9.5 if is_name else 8.5, color=colour,
            fontweight="normal" if colour == NEUTRAL else "bold",
        )  # fmt: skip


def _badge(prefix: str, row: dict, is_verdict: bool = True) -> tuple[str, str]:
    """A corner line for a check: coloured PASS/FAIL for a verdict, grey for an extra."""
    colour = (PASS_COLOUR if row["passed"] else FAIL_COLOUR) if is_verdict else NEUTRAL
    return verdict_text(row, prefix), colour


def _legend(
    figure, tolerance=True, no_losses=False, extra_handles=(), columns=3, independent=False
):
    """One legend for the figure, under it."""
    handles = [
        Line2D([], [], color=MODEL, linewidth=2, label="model (RayCrafter), stated coatings in, ±1 SE band"),
        Line2D([], [], color=PAPER, marker="o", markerfacecolor="white", linestyle="none",
               label="paper, digitised by eye (±1–2 points)"),
    ]  # fmt: skip
    if tolerance:
        handles += [
            Patch(color=TOLERANCE, alpha=TOLERANCE_ALPHA, label="WP5 tolerance"),
            Line2D([], [], color=PASS_COLOUR, marker=PASS_MARKER, linestyle="none",
                   label="model − paper within tolerance"),
            Line2D([], [], color=FAIL_COLOUR, marker=FAIL_MARKER, linestyle="none",
                   label="model − paper outside tolerance"),
        ]  # fmt: skip
    if no_losses:
        handles.append(
            Line2D([], [], color=MODEL, linewidth=1.3, linestyle=(0, (4, 2)), label=NO_LOSS_LABEL)
        )
    if independent:
        handles.append(
            Line2D([], [], color=INDEPENDENT_COLOUR, linewidth=1.3, linestyle=":",
                   label=INDEPENDENT_LABEL)
        )  # fmt: skip
    handles += list(extra_handles)
    figure.legend(
        handles=handles, loc="outside lower center", ncol=columns, fontsize=8.5, frameon=False
    )


def _title(figure, text: str, results: dict):
    photons = results["runs"][0]["photons"][0]
    replicates = results.get("replicates")
    spread = f" in {replicates} replicates" if replicates else ""
    figure.suptitle(
        f"{text}\nRayCrafter {results['raycrafter_pin'][:7]}, {photons:,} photons a depth"
        f"{spread}, {results['mode']} run",
        fontsize=10.5,
    )


def _axis_labels(panels, columns, rows, xlabel, ylabel):
    """x labels under the bottom row, y labels (and y ticks) on the left column only."""
    for index, (main, residual) in enumerate(panels):
        if index % columns == 0:
            main.set_ylabel(ylabel, fontsize=9)
            residual.set_ylabel("model − paper\n(points)", fontsize=8)
        else:
            main.tick_params(labelleft=False)
            residual.tick_params(labelleft=False)
        if index // columns == rows - 1:
            residual.set_xlabel(xlabel, fontsize=9)


def _save(figure, path, residual_axes, differences, tolerance):
    limit = residual_limit(differences, tolerance)
    residual_axes[0].set_ylim(-limit, limit)
    figure.savefig(path, dpi=DPI)
    plt.close(figure)
    return path


def _figure(digitised: dict, number: str) -> list[dict]:
    return [entry for entry in digitised["figures"] if entry["figure"] == number]


# ---------------------------------------------------------------- one figure per paper figure


def fig_5a(results: dict, digitised: dict, rows: list[dict], extras: list[dict], path: Path):
    """Fig. 5a: OFA and OBA (rows) for the three l_s (columns), against depth / l_s."""
    figure, panels = _grid(2, 3)
    differences, tolerance = [], None
    for column, nominal in enumerate((50, 75, 100)):
        run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, nominal)
        l_s = run["l_s_um"]
        for row_number, place in enumerate(acceptance.FIG_5A_PLACES):
            entry = next(
                each
                for each in _figure(digitised, "5a")
                if each["l_s_um"] == nominal and each["place"] == place
            )
            main, residual = panels[row_number * 3 + column]
            point_row = row_named(rows, f"Fig. 5a {place}, l_s {nominal} µm")
            tolerance = tolerance_points(point_row)
            depths, values, errors = acceptance.curve(run, place, "emitted")
            compared = _panel(
                main,
                residual,
                depths,
                values,
                errors,
                entry["points"],
                tolerance,
                (-0.3, 10.4),
                l_s,
            )
            differences += [point["difference_points"] for point in compared]
            if place == "OFA":
                trend = f"Fig. 5a OFA rises, then plateaus after 2 l_s, l_s {nominal} µm"
            else:
                trend = f"Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s {nominal} µm"
                no_loss_place = place + acceptance.NO_LOSS_SUFFIX
                _no_losses(main, depths / l_s, acceptance.curve(run, no_loss_place, "emitted")[1])
                _independent(main, depths / l_s, run, place)
                independent_row = row_named(
                    extras, f"Fig. 5a OBA{acceptance.INDEPENDENT_SUFFIX}, l_s {nominal} µm"
                )
            lines = [_badge("", point_row), _badge("trend: ", row_named(rows, trend))]
            if place != "OFA":
                no_loss = row_named(extras, point_row["check"] + acceptance.NO_LOSS_SUFFIX)
                lines.append(_badge("no surface losses: ", no_loss, is_verdict=False))
                lines.append(_badge("extra × T(Evident): ", independent_row, is_verdict=False))
            _heading(main, f"{place}, l_s {l_s:g} µm (paper's {nominal})", lines, reserve=4)
    _axis_labels(panels, 3, 2, "depth / l_s", "% of all light emitted")
    _legend(figure, no_losses=True, independent=True)
    _title(figure, "Fig. 5a: light at the OFA (top) and the OBA (bottom)", results)
    return _save(figure, path, [residual for _, residual in panels], differences, tolerance)


def _fig_5b_entry(digitised: dict, depth_um: float, nominal: int) -> dict:
    for entry in _figure(digitised, "5b"):
        lengths = entry["l_s_um"] if isinstance(entry["l_s_um"], list) else [entry["l_s_um"]]
        if entry["z_um"] == depth_um and nominal in lengths:
            return entry
    raise KeyError(f"no Fig. 5b entry at {depth_um} µm, l_s {nominal}")


def fig_5b(results: dict, digitised: dict, rows: list[dict], extras: list[dict], path: Path):
    """Fig. 5b: share of the OBA's light inside a circle at the dichroic plane, against
    theta_f; z 0 (top) and 1000 µm (bottom) for the three l_s (columns)."""
    figure, panels = _grid(2, 3)
    differences = []
    tolerance = tolerance_points(row_named(rows, "Fig. 5b Ø38 at 1000 µm, l_s 50 µm"))
    for column, nominal in enumerate((50, 75, 100)):
        for row_number, depth in enumerate((0, 1000)):
            entry = _fig_5b_entry(digitised, depth, nominal)
            model = acceptance.fig_5b_curve(results, nominal, float(depth))
            theta = np.asarray(model["theta_f_deg"], dtype=float)
            values = 100.0 * np.asarray(model["fraction_of_oba"], dtype=float)
            errors = 100.0 * np.asarray(model["se_of_oba"], dtype=float)
            main, residual = panels[row_number * 3 + column]
            compared = _panel(
                main, residual, theta, values, errors, entry["points"], tolerance, (-0.4, 18.6)
            )
            differences += [point["difference_points"] for point in compared]
            extra = row_named(extras, f"Fig. 5b z {depth} µm, l_s {nominal} µm, every point")
            if depth == 1000:
                verdict = row_named(rows, f"Fig. 5b Ø38 at 1000 µm, l_s {nominal} µm")
                lines = [_badge("Ø38: ", verdict), _badge("all points (extra): ", extra, False)]
            else:
                lines = [("no WP5 check at z 0", NEUTRAL), _badge("all points (extra): ", extra, False)]  # fmt: skip
            _heading(main, f"z {depth} µm, l_s {model['l_s_um']:g} (paper's {nominal})", lines)
            main.set_xticks(range(0, 20, 5))
            for diameter in (23.0, 38.0):
                angle = theta_f_deg(diameter)
                for axes in (main, residual):
                    axes.axvline(angle, color=NEUTRAL, linewidth=0.8, linestyle=":")
                main.text(angle + 0.25, 0.04, f"Ø{diameter:g}", fontsize=7.5, color=NEUTRAL,
                          transform=main.get_xaxis_transform())  # fmt: skip
    _axis_labels(panels, 3, 2, "θ_f (degrees)", "% of the OBA's light")
    _legend(figure)
    _title(figure, "Fig. 5b: OBA light inside a circle 58.45 mm behind the OBA (z 0 top, 1000 µm "
           "bottom)", results)  # fmt: skip
    return _save(figure, path, [residual for _, residual in panels], differences, tolerance)


def fig_6b(results: dict, digitised: dict, rows: list[dict], extras: list[dict], path: Path):
    """Fig. 6b: each place of the Optimised path, share of all light emitted, l_s 97.9 µm."""
    figure, panels = _grid(2, 3)
    differences, tolerance = [], None
    parallel = row_named(rows, "Fig. 6b detector parallel to the OBA")
    for (main, residual), entry in zip(panels, _figure(digitised, "6b")):
        run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, entry["l_s_um"])
        place = entry["place"]
        point_row = row_named(rows, f"Fig. 6b {place}")
        tolerance = tolerance_points(point_row)
        depths, values, errors = acceptance.curve(run, place, "emitted")
        compared = _panel(
            main, residual, depths, values, errors, entry["points"], tolerance,
            PAPER_DEPTH_LIMITS_UM,
        )  # fmt: skip
        differences += [point["difference_points"] for point in compared]
        lines = [_badge("", point_row)]
        if place == "Detector":
            lines.append(_badge("parallel to the OBA: ", parallel))
        if place != "OFA":  # behind the objective: without the paper's coatings
            no_loss_place = place + acceptance.NO_LOSS_SUFFIX
            _no_losses(main, depths, acceptance.curve(run, no_loss_place, "emitted")[1])
            no_loss = row_named(extras, point_row["check"] + acceptance.NO_LOSS_SUFFIX)
            lines.append(_badge("no surface losses: ", no_loss, is_verdict=False))
            _independent(main, depths, run, place)
            independent_row = row_named(extras, f"Fig. 6b {place}" + acceptance.INDEPENDENT_SUFFIX)
            lines.append(_badge("extra × T(Evident): ", independent_row, is_verdict=False))
        _heading(main, place, lines, reserve=4)
    _axis_labels(panels, 3, 2, "depth (µm)", "% of all light emitted")
    _legend(figure, no_losses=True, independent=True)
    l_s = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 100)["l_s_um"]
    _title(figure, f"Fig. 6b: each place of the Optimised path, l_s {l_s:g} µm", results)
    return _save(figure, path, [residual for _, residual in panels], differences, tolerance)


def fig_6c(results: dict, digitised: dict, rows: list[dict], extras: list[dict], path: Path):
    """Fig. 6c: photocathode / OBA, one panel per configuration, and one of all five (the
    ordering check)."""
    figure, panels = _grid(2, 3)
    differences, tolerance = [], None
    special = {
        "Optimised": ("fall 0–1000 µm: ",
                      "Optimised relative fall over 0-1000 µm matches the digitised fall"),
        "Lens 2 only": ("halves: ", "Fig. 6c Lens 2 only roughly halves over 0-1000 µm"),
    }  # fmt: skip
    all_main, all_residual = panels[5]
    # The all-five panel skips slot 1 (blue), which means the model in every other panel
    for colour, (main, residual), entry in zip(COLOURS[1:], panels, _figure(digitised, "6c")):
        name = entry["configuration"]
        design = acceptance.design_for_curve(results, name)
        run = acceptance.find_run(results, design, entry["l_s_um"])
        point_row = row_named(rows, f"Fig. 6c {name}")
        tolerance = tolerance_points(point_row)
        depths, values, errors = acceptance.curve(run, "Detector", "oba")
        compared = _panel(
            main, residual, depths, values, errors, entry["points"], tolerance,
            PAPER_DEPTH_LIMITS_UM,
        )  # fmt: skip
        differences += [point["difference_points"] for point in compared]
        lines = [_badge("", point_row)]
        if name in special:
            prefix, check = special[name]
            lines.append(_badge(prefix, row_named(rows, check)))
        no_loss_place = "Detector" + acceptance.NO_LOSS_SUFFIX
        _no_losses(main, depths, acceptance.curve(run, no_loss_place, "oba")[1])
        no_loss = row_named(extras, point_row["check"] + acceptance.NO_LOSS_SUFFIX)
        lines.append(_badge("no surface losses: ", no_loss, is_verdict=False))
        _heading(main, name, lines, reserve=3)
        all_main.plot(depths, values, color=colour, linewidth=2, label=name)
        _digitised(all_main, entry["points"], colour=colour)
    ordering = row_named(rows, "Fig. 6c ordering of the five configurations")
    _heading(all_main, "All five", [_badge("order: ", ordering)])
    all_main.set_xlim(*PAPER_DEPTH_LIMITS_UM)
    all_main.tick_params(labelleft=False, labelbottom=True)
    all_main.set_xlabel("depth (µm)", fontsize=9)
    all_residual.axis("off")
    handles, labels = all_main.get_legend_handles_labels()
    legend = all_residual.legend(handles, labels, fontsize=7.5, frameon=False, loc="upper left",
                                 ncol=3, bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0)  # fmt: skip
    legend.set_in_layout(False)  # it fits under the panel: keep the panel as wide as the others
    _axis_labels(panels[:5], 3, 2, "depth (µm)", "% of the OBA's light")
    _legend(figure, no_losses=True)
    _title(figure, "Fig. 6c: photocathode / OBA for the five configurations, l_s 97.9 µm", results)
    return _save(figure, path, [residual for _, residual in panels[:5]], differences, tolerance)


def fig_6c_sensitivity(
    results: dict, digitised: dict, rows: list[dict], extras: list[dict], path: Path
):
    """Every design against its Fig. 6c curve (sensitivity runs; not verdicts)."""
    sensitivity = acceptance.sensitivity_rows(results, digitised)
    entries = [
        entry
        for entry in _figure(digitised, "6c")
        if sum(row["paper_curve"] == entry["configuration"] for row in sensitivity) > 1
    ]
    columns = 2
    lines = math.ceil(len(entries) / columns)
    figure, grid = plt.subplots(
        lines, columns, figsize=(10, 3.2 * lines + 1.4), layout="constrained", sharey=True,
        squeeze=False,
    )  # fmt: skip
    tolerance = None
    for axes, entry in zip(grid.flat, entries):
        tolerance = tolerance_points(row_named(rows, f"Fig. 6c {entry['configuration']}"))
        _tolerance_boxes(axes, entry["points"], tolerance, 1040.0)
        designs = [row for row in sensitivity if row["paper_curve"] == entry["configuration"]]
        # More designs than colours: the colours again, dashed, then dotted
        styles = itertools.product(("-", "--", ":"), COLOURS)
        for (line_style, colour), row in zip(styles, designs):
            run = acceptance.find_run(results, row["design"], entry["l_s_um"])
            depths, values, _ = acceptance.curve(run, "Detector", "oba")
            label = (
                f"{row['design'].replace(' (sensitivity)', '')}: worst "
                f"{row['worst_difference_points']:+.1f} "
                f"({'within' if row['passed'] else 'outside'} ±{tolerance:g})"
            )
            axes.plot(
                depths, values, color=colour, linestyle=line_style, linewidth=1.8, label=label
            )
        _digitised(axes, entry["points"])
        axes.set_xlim(*PAPER_DEPTH_LIMITS_UM)
        axes.grid(**GRID)
        axes.tick_params(labelsize=8.5)
        axes.legend(fontsize=7.5, frameon=False, loc="best")
        _heading(axes, entry["configuration"], reserve=0)
        axes.set_xlabel("depth (µm)", fontsize=9)
    for axes in grid[:, 0]:
        axes.set_ylabel("% of the OBA's light", fontsize=9)
    for axes in list(grid.flat)[len(entries) :]:
        axes.axis("off")
    grid[0, 0].set_ylim(0, 100)
    figure.legend(
        handles=[
            Line2D([], [], color=PAPER, marker="o", markerfacecolor="white", linestyle="none",
                   label="paper, digitised by eye (±1–2 points)"),
            Patch(color=TOLERANCE, alpha=TOLERANCE_ALPHA, label=f"WP5 tolerance (±{tolerance:g})"),
        ],
        loc="outside lower center", ncol=2, fontsize=8.5, frameon=False,
    )  # fmt: skip
    _title(figure, "Fig. 6c sensitivity: each design against its curve (not verdicts)", results)
    figure.savefig(path, dpi=DPI)
    plt.close(figure)
    return path


def fig_7b_entry(digitised: dict) -> dict:
    """The paper's simulated Fig. 7b curve (digitised)."""
    return next(e for e in _figure(digitised, "7b") if e.get("data_source") == "simulated")


def fig_7b_curve(results: dict, optimised: str, alone: str):
    """(depths um, improvement %, standard error %) of ``optimised`` over ``alone`` (Fig. 7b),
    from their detector / OBA curves at l_s 97.9 µm."""
    depths, top, top_error = acceptance.curve(
        acceptance.find_run(results, optimised, 100), "Detector", "oba"
    )
    _, bottom, bottom_error = acceptance.curve(
        acceptance.find_run(results, alone, 100), "Detector", "oba"
    )
    return (depths, *improvement_percent(top, top_error, bottom, bottom_error))


def fig_7b_differences(results: dict, digitised: dict) -> list[float]:
    """Model − paper (points) at each digitised Fig. 7b point (simulated curve)."""
    depths, values, errors = fig_7b_curve(results, acceptance.PRIMARY_DESIGN, "1 Lens 2 only")
    compared = acceptance.compare_curve(
        depths, values, errors, fig_7b_entry(digitised)["points"], 0.0
    )
    return [point["difference_points"] for point in compared["points"]]


def fig_7b(results: dict, digitised: dict, rows: list[dict], extras: list[dict], path: Path):
    """Fig. 7b (simulated): (Optimised − Lens 2 only) / Lens 2 only. Not a WP5 check, so the
    residual strip shows the digitising uncertainty instead of a tolerance."""
    figure, panels = _grid(1, 1, width=7.5, panel_height=3.0, residual_ratio=2.0)
    main, residual = panels[0]
    entry = fig_7b_entry(digitised)
    uncertainty = entry["uncertainty_points"]
    residual.axhspan(-uncertainty, uncertainty, color="#e7e7e7", linewidth=0)
    depths, values, errors = fig_7b_curve(results, acceptance.PRIMARY_DESIGN, "1 Lens 2 only")
    compared = _panel(
        main, residual, depths, values, errors, entry["points"], None, PAPER_DEPTH_LIMITS_UM,
        marker_size=3.5,
    )  # fmt: skip
    for point in compared:  # the digitising uncertainty on each residual, visible at any scale
        middle = sum(point["depth_um"]) / 2
        residual.errorbar(middle, point["difference_points"], yerr=uncertainty, color=NEUTRAL,
                          capsize=5, linewidth=1.4, linestyle="none", zorder=3)  # fmt: skip
    depths, values, _ = fig_7b_curve(
        results, "8 Optimised, bare cathode (sensitivity)",
        "9 Lens 2 only, bare cathode (sensitivity)",
    )  # fmt: skip
    main.plot(depths, values, color=NEUTRAL, linewidth=1.3, linestyle=":")
    _heading(main, "Simulated", [("no WP5 check (not in the plan's checks)", NEUTRAL)], 1)
    _axis_labels(panels, 1, 1, "depth (µm)", "% improvement")
    _legend(
        figure, tolerance=False, extra_handles=[
            Line2D([], [], color=NEUTRAL, linewidth=1.3, linestyle=":",
                   label="model, bare cathode (sensitivity)"),
            Line2D([], [], color=NEUTRAL, marker="o", linestyle="none",
                   label=f"model − paper, bar ±{uncertainty:g} points (digitising uncertainty)"),
        ], columns=2,
    )  # fmt: skip
    _title(figure, "Fig. 7b (simulated): Optimised over Lens 2 only", results)
    # Its own scale, from 0 to the residuals (not symmetric), so that the ±2 bars can be seen
    differences = [point["difference_points"] for point in compared]
    margin = 2 * uncertainty + 1
    residual.set_ylim(min(min(differences), 0) - margin, max(max(differences), 0) + margin)
    figure.savefig(path, dpi=DPI)
    plt.close(figure)
    return path


def overview(results: dict, rows: list[dict], path: Path) -> Path:
    """Every WP5 check: worst difference / tolerance, grouped by figure, PASS/FAIL marked."""
    entries = overview_entries(rows)
    position, headers = 0.0, []
    for group in FIGURE_ORDER:
        members = [entry for entry in entries if entry["figure"] == group]
        if not members:
            continue
        headers.append((position, f"Fig. {group}"))
        position += 1
        for entry in members:
            entry["y"] = position
            position += 1
        position += 0.4
    figure, (dots, verdicts) = plt.subplots(
        1, 2, figsize=(10, 0.27 * position + 1.4), sharey=True, layout="constrained",
        gridspec_kw={"width_ratios": (4.0, 1.3)},
    )  # fmt: skip
    ratios = [abs(entry["ratio"]) for entry in entries if entry["ratio"] is not None]
    limit = max(2.0, math.ceil(max(ratios, default=1.0)) + 0.5)
    dots.axvspan(-1, 1, color=TOLERANCE, alpha=TOLERANCE_ALPHA, linewidth=0)
    dots.axvline(0, color="#c2c2c2", linewidth=0.9)
    for entry in entries:
        colour = PASS_COLOUR if entry["passed"] else FAIL_COLOUR
        marker = PASS_MARKER if entry["passed"] else FAIL_MARKER
        if entry["ratio"] is None:
            dots.text(-limit + 0.1, entry["y"], "trend or order check: no Δ in points",
                      va="center", fontsize=8.5, color=NEUTRAL, style="italic")  # fmt: skip
            numbers = ""
        else:
            dots.plot(entry["ratio"], entry["y"], marker=marker, color=colour, markersize=8)
            numbers = f"  Δ {entry['worst']:+.1f} (±{entry['tolerance']:g})"
        verdicts.plot(0.04, entry["y"], marker=marker, color=colour, markersize=8)
        verdicts.text(0.12, entry["y"], ("PASS" if entry["passed"] else "FAIL") + numbers,
                      va="center", fontsize=9.5, color=colour, fontweight="bold")  # fmt: skip
    for y, _ in headers[1:]:
        for axes in (dots, verdicts):
            axes.axhline(y - 0.7, color="#c2c2c2", linewidth=0.7)
    dots.set_yticks(
        [entry["y"] for entry in entries] + [y for y, _ in headers],
        [entry["label"] for entry in entries] + [header for _, header in headers],
    )
    for label in dots.get_yticklabels():
        label.set_fontsize(9.5)
    for label in dots.get_yticklabels()[len(entries) :]:
        label.set_fontweight("bold")
        label.set_fontsize(11)
    dots.tick_params(axis="y", length=0)
    dots.set_ylim(position - 0.2, -0.8)
    dots.set_xlim(-limit, limit)
    dots.grid(axis="x", **GRID)
    dots.tick_params(axis="x", labelsize=8.5)
    dots.set_xlabel(
        "worst Δ / tolerance: model − paper (digitised); shaded: within tolerance", fontsize=9.5
    )
    verdicts.set_xlim(0, 1)
    verdicts.axis("off")
    failing = sum(not entry["passed"] for entry in entries)
    figure.suptitle(
        f"WP5 checks: {failing} of {len(entries)} fail{acceptance.primary_label()} ({results['mode']} run, RayCrafter "
        f"{results['raycrafter_pin'][:7]})",
        fontsize=12,
    )
    figure.savefig(path, dpi=DPI)
    plt.close(figure)
    return path


def draw_all(results: dict, digitised: dict, folder: Path) -> list[Path]:
    """Every figure, as ``<mode>_*.png`` in ``folder`` (the overview first); return the files."""
    mode = results["mode"]
    rows = acceptance.acceptance_rows(results, digitised)
    extras = (
        acceptance.extra_rows(results, digitised)
        + acceptance.no_loss_rows(results, digitised)
        + acceptance.independent_rows(results, digitised)
    )
    results = acceptance.primary_results(results)  # the main curves are the verdict's
    paths = [overview(results, rows, folder / f"{mode}_overview.png")]
    for name, draw in (
        ("fig_5a", fig_5a), ("fig_5b", fig_5b), ("fig_6b", fig_6b), ("fig_6c", fig_6c),
        ("fig_6c_sensitivity", fig_6c_sensitivity), ("fig_7b_simulated", fig_7b),
    ):  # fmt: skip
        paths.append(draw(results, digitised, rows, extras, folder / f"{mode}_{name}.png"))
    return paths
