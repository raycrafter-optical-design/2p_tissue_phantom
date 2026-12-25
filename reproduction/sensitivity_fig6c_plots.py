"""Plots of the Fig. 6c sensitivity runs (#98), drawn from ``results/sensitivity_fig6c_*.json``
and the paper's digitised values; none of them is a verdict."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from phantom_tools.paper import load_digitised
from reproduction import acceptance, plots
from reproduction import reproduce_zinter_levene as reproduce
from reproduction import sensitivity_fig6c as sensitivity
from reproduction import zinter_levene_design as design
from reproduction.plots import plt

FOCUS_TITLES = {"in_focus": "in focus on the emitter", "patent_wd": "patent WD behind coverslip"}
DEPTH_COLOURS = {"0": plots.COLOURS[0], "1000": plots.COLOURS[1]}


def _paper(digitised: dict, curve: str) -> dict:
    """The digitised Fig. 6c entry of a curve."""
    return next(
        entry
        for entry in digitised["figures"]
        if entry["figure"] == "6c" and entry["configuration"] == curve
    )


def _short(number: int) -> str:
    return design.CONFIGURATIONS[number].name.replace(" (sensitivity)", "")


def _save(figure, name: str) -> Path:
    path = reproduce.PLOTS_DIRECTORY / f"sensitivity_fig6c_{name}.png"
    figure.savefig(path, dpi=plots.DPI)
    plt.close(figure)
    return path


def _against_paper(all_results: dict, panels: dict[str, tuple[int, ...]], name: str, title: str):
    """One row per focus setting, one column per Fig. 6c curve: these designs against the paper.
    From the full runs if they have every design shown, else from the quick ones."""
    names = {
        design.CONFIGURATIONS[number].name for numbers in panels.values() for number in numbers
    }
    modes = {reproduce.mode_name(False, focus) for focus in FOCUS_TITLES}
    in_full = all(
        mode in all_results and names <= {run["design"] for run in all_results[mode]["runs"]}
        for mode in modes
    )
    by_focus = {
        focus: all_results[reproduce.mode_name(not in_full, focus)] for focus in FOCUS_TITLES
    }
    digitised = load_digitised()
    figure, grid = plt.subplots(
        len(by_focus), len(panels), figsize=(4.2 * len(panels), 8.2), sharex=True,
        layout="constrained", squeeze=False,
    )  # fmt: skip
    for line, (focus, results) in zip(grid, by_focus.items()):
        for axes, (curve, numbers) in zip(line, panels.items()):
            entry = _paper(digitised, curve)
            plots._tolerance_boxes(axes, entry["points"], acceptance.FIG_6C_TOLERANCE, 1040.0)
            for colour, number in zip(plots.COLOURS, numbers):
                run = acceptance.find_run(results, design.CONFIGURATIONS[number].name, 100)
                depths, values, errors = acceptance.curve(run, "Detector", "oba")
                axes.fill_between(depths, values - errors, values + errors, color=colour, alpha=0.3)
                axes.plot(depths, values, color=colour, linewidth=1.8, label=_short(number))
            plots._digitised(axes, entry["points"])
            axes.set_xlim(*plots.PAPER_DEPTH_LIMITS_UM)
            axes.set_ylim(0, 100 if curve != "No lenses" else 30)
            axes.grid(**plots.GRID)
            axes.set_title(f"{curve}, {FOCUS_TITLES[focus]}", fontsize=9)
        line[0].set_ylabel("photocathode, % of the OBA's light", fontsize=9)
    for axes in grid[-1]:
        axes.set_xlabel("depth (µm)", fontsize=9)
        # Under the column, clear of the curves; both rows have the same designs
        axes.legend(fontsize=7.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    figure.suptitle(
        f"{title} ({'full' if in_full else 'quick'} runs)\n"
        "black circles: paper, digitised (±1–2 points); shaded: ±6; no surface losses; not verdicts\n"
        + sensitivity.pins_text(
            by_focus["in_focus"]["raycrafter_pin"], by_focus["in_focus"]["sensitivity_pin"]
        ),
        fontsize=11,
    )
    return _save(figure, name)


def focus_scan(scan: dict) -> Path:
    """H5: photocathode / OBA against the focus offset, at 0 and 1000 µm."""
    digitised = load_digitised()
    offsets = [point["offset_um"] for point in scan["points"]]
    discs = sensitivity.DISC_DESIGNS
    figure, grid = plt.subplots(1, 5, figsize=(17, 4.6), layout="constrained")
    for axes, (primary, curve) in zip(grid, enumerate(sensitivity.CURVES)):
        paper = {point["x"]: point["y"] for point in _paper(digitised, curve)["points"]}
        for column, (depth, colour) in enumerate(DEPTH_COLOURS.items()):
            for number, style in ((primary, "-"), (discs.get(curve), "--")):
                if number is None:
                    continue
                name = design.CONFIGURATIONS[number].name
                values = 100 * np.array(
                    [point["photocathode_of_oba"][name][column] for point in scan["points"]]
                )
                cathode = "Ø5 disc" if number in discs.values() else "primary"
                axes.errorbar(
                    offsets, values[:, 0], values[:, 1], color=colour, linestyle=style,
                    label=f"{depth} µm, {cathode}",
                )  # fmt: skip
            axes.axhline(paper[float(depth)], color=colour, linewidth=1, linestyle=":")
        axes.set_title(curve, fontsize=10)
        axes.set_ylim(0, None)
        axes.grid(**plots.GRID)
        axes.set_xlabel("focal plane below the emitter (µm)", fontsize=9)
        axes.legend(fontsize=7, frameon=False)
    grid[0].set_ylabel("photocathode, % of the OBA's light", fontsize=9)
    figure.suptitle(
        "Focus offset scan (sensitivity only, no surface losses; no value is chosen). "
        f"Dotted: the paper at that depth, digitised. RayCrafter {scan['raycrafter_pin'][:8]}",
        fontsize=11,
    )
    return _save(figure, "focus_scan")


def footprint(content: dict) -> Path:
    """The light inside a circle at the photocathode's plane, with no recess in front."""
    diameters = content["circle_diameters_mm"]
    names = {design.CONFIGURATIONS[n].name: n for n in (0, 1, 3, 4, 17)}
    figure, grid = plt.subplots(2, 2, figsize=(11, 8), layout="constrained", sharey=True)
    for line, focus in zip(grid, sensitivity.FOCUSES):
        for axes, depth in zip(line, ("0", "1000")):
            shown = [
                each
                for each in content["footprints"]
                if each["focus"] == focus and each["design"] in names
            ]
            for colour, each in zip(plots.COLOURS, shown):
                inside = [100 * value for value, _ in each["bare"][depth]["circles"]]
                axes.plot(diameters, inside, color=colour, label=_short(names[each["design"]]))
            axes.axvline(sensitivity.DISC_MM, color=plots.NEUTRAL, linewidth=1, linestyle=":")
            axes.set_title(f"{depth} µm, {FOCUS_TITLES[focus]}", fontsize=10)
            axes.set_xlim(0, 30)
            axes.grid(**plots.GRID)
        line[0].set_ylabel("inside the circle, % of the OBA's light", fontsize=9)
    for axes in grid[-1]:
        axes.set_xlabel("circle at the photocathode's plane, Ø (mm)", fontsize=9)
    grid[0, 0].legend(fontsize=8, frameon=False, loc="lower right")
    figure.suptitle(
        "Footprint at the photocathode, H7422 recess removed (dotted: the Ø5 disc). "
        f"RayCrafter {content['raycrafter_pin'][:8]}",
        fontsize=11,
    )
    return _save(figure, "footprint")


def draw_all(all_results: dict[str, dict], footprints: dict, scan: dict) -> list[Path]:
    """Every plot; return the files."""
    h1 = {
        curve: (sensitivity.CURVES.index(curve), number)
        for curve, number in sensitivity.DISC_DESIGNS.items()
    }
    return [
        _against_paper(
            all_results, h1, "h1_cathode", "H1: the primary 5 x 5 mm cathode against the Ø5 disc"
        ),
        _against_paper(
            all_results,
            {"Lens 2 only": (1, 12, 14, 19, 17, 18, 36), "HC125": (2, 20, 21, 22, 35)},
            "h2_h3_h7",
            "H2: where 'Lens 2 only' has its lens; H3: HC125's apertures; H7: close to the OBA",
        ),
        _against_paper(
            all_results,
            {
                "Optimised": (0, 23, 24, 25, 13, 29, 30, 31),
                "Lens 1 only": (3, 26, 27, 28, 15, 32, 33, 34),
            },
            "h6_dichroic_2",
            "H6: Dichroic 2 as a Ø23 aperture between Lens 1 and Lens 2 (inferred)",
        ),
        focus_scan(scan),
        footprint(footprints),
    ]
