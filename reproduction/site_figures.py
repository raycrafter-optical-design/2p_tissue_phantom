"""The website's figures of the reproduction: the model against the paper's digitised values,
drawn to be read at a glance (#112).

Each figure is a row or grid of small panels that share their axes. A panel holds one model
curve (blue line, with a band of ±1 standard error that is usually thinner than the line), the
paper's values read by eye from its figures (open black markers, with the ±2 point reading
uncertainty as a bar), a name, one line saying what the panel is, and one line saying whether
the model is within the check's tolerance of the paper, with the largest difference. Nothing
else is drawn: no residual strips, no extra curves.

The fuller figures for agents (residuals, tolerances, extras) are ``plots.py``'s. Everything here
comes from the results file, the digitised values and ``acceptance``'s rows; nothing is typed in.

Redraw them after a full in-focus run: ``uv run python -m reproduction.site_figures``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from reproduction import acceptance  # noqa: E402
from reproduction.plots import (  # noqa: E402
    FAIL_COLOUR,
    MODEL,
    PAPER,
    PASS_COLOUR,
    point_ranges,
    row_named,
    tolerance_points,
)

DPI = 160
INK = "#191919"
SECONDARY_INK = "#5c5c5c"
GRID = {"color": "#ececec", "linewidth": 0.8}
READING_UNCERTAINTY_POINTS = 2.0  # the digitised values' stated uncertainty

# The paper's five collection layouts, the best first and then each simpler one, with what each is
LAYOUTS = (
    ("Optimised", "two lenses,\nsmall detector"),
    ("Lens 1 only", "the large lens only,\nsmall detector"),
    ("Lens 2 only", "the small lens only,\nsmall detector"),
    ("HC125", "no lens,\nlarge detector"),
    ("No lenses", "no lens,\nsmall detector"),
)
# The places along the Optimised path, from the tissue to the detector, with what each is
STAGES = (
    ("OFA", "Into the objective"),
    ("OBA", "Out of the objective"),
    ("Dichroic", "After the dichroic"),
    ("Lens 1", "After lens 1"),
    ("Lens 2", "After lens 2"),
    ("Detector", "On the detector"),
)
OBJECTIVE_PLACES = (("OFA", "Into the objective"), ("OBA", "Out of the objective"))
NOMINAL_L_S = (50, 75, 100)
FIGURE_FILES = {
    "layouts": "site_layouts.png",
    "stages": "site_stages.png",
    "objective": "site_objective.png",
    "spread": "site_spread.png",
}


def _style(axes) -> None:
    axes.grid(**GRID)
    axes.set_axisbelow(True)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color("#9a9a9a")
    axes.tick_params(labelsize=10, colors=SECONDARY_INK, length=3)


def _model(axes, x, values, errors) -> None:
    axes.fill_between(x, values - errors, values + errors, color=MODEL, alpha=0.25, linewidth=0)
    axes.plot(x, values, color=MODEL, linewidth=2.2, solid_capstyle="round")


def _paper(axes, points: list[dict]) -> None:
    """The digitised values: open markers, the reading uncertainty (or a digitised range, if
    wider) as a bar."""
    for point in points:
        x_low, x_high, y_low, y_high = point_ranges(point)
        axes.errorbar(
            (x_low + x_high) / 2,
            (y_low + y_high) / 2,
            xerr=(x_high - x_low) / 2 or None,
            yerr=max((y_high - y_low) / 2, READING_UNCERTAINTY_POINTS),
            color=PAPER,
            marker="o",
            markersize=7,
            markerfacecolor="white",
            markeredgewidth=1.5,
            linestyle="none",
            elinewidth=1.1,
            capsize=0,
            zorder=4,
        )


def verdict_line(row: dict) -> tuple[str, str]:
    """One line for a panel and its colour: whether the model is within the check's tolerance of
    the paper, or how far above or below it the model is at worst. The mark and the words carry
    it, not the colour alone."""
    worst = row["worst_difference_points"]
    tolerance = tolerance_points(row)
    if row["passed"]:
        return f"✓ within {tolerance:g} points", PASS_COLOUR
    return f"✗ up to {abs(worst):.0f} points {'above' if worst > 0 else 'below'}", FAIL_COLOUR


def _heading(axes, name: str, what: str, verdict: tuple[str, str] | None) -> None:
    """The panel's name, what it is, and its verdict line, stacked above the panel."""
    lines = what.count("\n") + 1
    offset = 6
    labels = []
    if verdict is not None:
        text, colour = verdict
        labels.append(axes.annotate(text, (0, 1), xytext=(0, offset), xycoords="axes fraction",
                      textcoords="offset points", fontsize=9.5, color=colour, va="bottom",
                      fontweight="bold"))  # fmt: skip
        offset += 15
    if what:
        labels.append(axes.annotate(what, (0, 1), xytext=(0, offset), xycoords="axes fraction",
                      textcoords="offset points", fontsize=9.5, color=SECONDARY_INK, va="bottom",
                      linespacing=1.15))  # fmt: skip
        offset += 13 * lines + 2
    labels.append(axes.annotate(name, (0, 1), xytext=(0, offset), xycoords="axes fraction",
                  textcoords="offset points", fontsize=12, color=INK, va="bottom",
                  fontweight="bold"))  # fmt: skip
    for label in labels:  # the headings must not squeeze the panels: space is kept by _figure
        label.set_in_layout(False)


def _figure(rows: int, columns: int, height: float, heading_lines: int):
    """A grid of panels sharing both axes, with room kept above each row for its headings."""
    figure, panels = plt.subplots(
        rows, columns, figsize=(13.0, height), sharex=True, sharey=True, layout="constrained"
    )
    heading_inches = 0.2 * heading_lines + 0.15
    figure.get_layout_engine().set(
        rect=(0, 0, 1, 1 - heading_inches / height), hspace=0.9 * heading_inches * rows / height
    )
    return figure, panels


def _legend(figure) -> None:
    figure.legend(
        handles=[
            Line2D([], [], color=MODEL, linewidth=2.2, label="RayCrafter model"),
            Line2D(
                [],
                [],
                color=PAPER,
                marker="o",
                markersize=7,
                markerfacecolor="white",
                markeredgewidth=1.5,
                linestyle="none",
                label="Zinter & Levene (2011), read from the figure (±2 points)",
            ),
        ],  # fmt: skip
        loc="outside lower center",
        ncol=2,
        fontsize=10.5,
        frameon=False,
        handletextpad=0.6,
        columnspacing=2.5,
    )


def _entries(digitised: dict, figure: str) -> list[dict]:
    return [entry for entry in digitised["figures"] if entry["figure"] == figure]


def _save(figure, path: Path) -> Path:
    figure.savefig(path, dpi=DPI, facecolor="white")
    plt.close(figure)
    return path


# ---------------------------------------------------------------- the figures


def layouts(results: dict, digitised: dict, rows: list[dict], path: Path) -> Path:
    """Fig. 6c: the share of the light leaving the objective that reaches the detector, for the
    paper's five collection layouts, the best first and then each simpler one."""
    figure, panels = _figure(1, len(LAYOUTS), 4.6, 4)
    entries = {entry["configuration"]: entry for entry in _entries(digitised, "6c")}
    for axes, (name, what) in zip(panels, LAYOUTS):
        entry = entries[name]
        run = acceptance.find_run(
            results, acceptance.design_for_curve(results, name), entry["l_s_um"]
        )
        depths, values, errors = acceptance.curve(run, "Detector", "oba")
        _style(axes)
        _model(axes, depths, values, errors)
        _paper(axes, entry["points"])
        _heading(axes, name, what, verdict_line(row_named(rows, f"Fig. 6c {name}")))
        axes.set_xlim(-40, 1040)
        axes.set_xticks((0, 500, 1000))
        axes.set_xlabel("depth in tissue (µm)", fontsize=10.5, color=INK)
    panels[0].set_ylim(0, 100)
    panels[0].set_ylabel(
        "light reaching the detector\n(% of the light leaving the objective)",
        fontsize=10.5,
        color=INK,
    )
    _legend(figure)
    return _save(figure, path)


def stages(results: dict, digitised: dict, rows: list[dict], path: Path) -> Path:
    """Fig. 6b: the light left at each place along the Optimised path, from the tissue to the
    detector, as a share of all the light emitted."""
    figure, panels = _figure(1, len(STAGES), 3.9, 2)
    entries = {entry["place"]: entry for entry in _entries(digitised, "6b")}
    for axes, (place, what) in zip(panels, STAGES):
        entry = entries[place]
        run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, entry["l_s_um"])
        depths, values, errors = acceptance.curve(run, place, "emitted")
        _style(axes)
        _model(axes, depths, values, errors)
        _paper(axes, entry["points"])
        _heading(axes, what, "", verdict_line(row_named(rows, f"Fig. 6b {place}")))
        axes.set_xlim(-40, 1040)
        axes.set_xticks((0, 500, 1000))
        axes.set_xlabel("depth in tissue (µm)", fontsize=10.5, color=INK)
    panels[0].set_ylim(0, 35)
    panels[0].set_ylabel("light left\n(% of all the light emitted)", fontsize=10.5, color=INK)
    _legend(figure)
    return _save(figure, path)


def objective(results: dict, digitised: dict, rows: list[dict], path: Path) -> Path:
    """Fig. 5a: the light entering and leaving the objective for the paper's three phantoms,
    against depth in scattering lengths."""
    figure, panels = _figure(2, len(NOMINAL_L_S), 7.6, 3)
    for column, nominal in enumerate(NOMINAL_L_S):
        run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, nominal)
        for row_number, (place, what) in enumerate(OBJECTIVE_PLACES):
            entry = next(
                each
                for each in _entries(digitised, "5a")
                if each["l_s_um"] == nominal and each["place"] == place
            )
            axes = panels[row_number][column]
            depths, values, errors = acceptance.curve(run, place, "emitted")
            _style(axes)
            _model(axes, depths / run["l_s_um"], values, errors)
            _paper(axes, entry["points"])
            row = row_named(rows, f"Fig. 5a {place}, l_s {nominal} µm")
            _heading(axes, what, f"scattering length {nominal} µm", verdict_line(row))
            axes.set_xlim(-0.4, 10.4)
            if row_number == 1:
                axes.set_xlabel("depth in tissue (scattering lengths)", fontsize=10.5, color=INK)
        panels[0][0].set_ylim(0, 40)
    for row_number in range(2):
        panels[row_number][0].set_ylabel(
            "light\n(% of all the light emitted)", fontsize=10.5, color=INK
        )
    _legend(figure)
    return _save(figure, path)


def spread(results: dict, digitised: dict, rows: list[dict], path: Path) -> Path:
    """Fig. 5b: how much of the light leaving the objective is inside a circle behind it, against
    the circle's angular radius, from 1000 µm deep, for the paper's three phantoms."""
    figure, panels = _figure(1, len(NOMINAL_L_S), 4.4, 3)
    for axes, nominal in zip(panels, NOMINAL_L_S):
        entry = next(
            each
            for each in _entries(digitised, "5b")
            if each["z_um"] == 1000 and each["l_s_um"] == nominal
        )
        model = acceptance.fig_5b_curve(results, nominal, 1000.0)
        theta = np.asarray(model["theta_f_deg"], dtype=float)
        values = 100.0 * np.asarray(model["fraction_of_oba"], dtype=float)
        errors = 100.0 * np.asarray(model["se_of_oba"], dtype=float)
        _style(axes)
        _model(axes, theta, values, errors)
        _paper(axes, entry["points"])
        row = row_named(rows, f"Fig. 5b Ø38 at 1000 µm, l_s {nominal} µm")
        _heading(axes, f"Scattering length {nominal} µm", "inside the Ø38 mm circle (10°):",
                 verdict_line(row))  # fmt: skip
        axes.set_xlim(-0.5, 18.5)
        axes.set_xticks((0, 5, 10, 15))
        axes.set_xlabel("angular radius of the circle (degrees)", fontsize=10.5, color=INK)
    panels[0].set_ylim(40, 102)
    panels[0].set_ylabel(
        "light inside the circle\n(% of the light leaving the objective)",
        fontsize=10.5,
        color=INK,
    )
    _legend(figure)
    return _save(figure, path)


def main() -> None:
    """Draw the figures from the committed full in-focus results (no Monte Carlo run)."""
    import json

    from phantom_tools.paper import load_digitised

    folder = Path(__file__).with_name("plots")
    results = json.loads((folder.parent / "results" / "zinter_levene_full.json").read_text())
    for path in draw_all(results, load_digitised(), folder).values():
        print(path)


def draw_all(results: dict, digitised: dict, folder: Path) -> dict[str, Path]:
    """Draw the website's four figures for the primary model into ``folder``."""
    primary = acceptance.primary_results(results)
    rows = acceptance.acceptance_rows(results, digitised)
    drawers = {"layouts": layouts, "stages": stages, "objective": objective, "spread": spread}
    return {
        name: draw(primary, digitised, rows, folder / FIGURE_FILES[name])
        for name, draw in drawers.items()
    }


if __name__ == "__main__":
    main()
