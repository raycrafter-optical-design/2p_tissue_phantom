"""Figures of the reproduction, the paper's digitised values overlaid (#29).

Model curves are lines with a band of +-1 standard error (the spread of the replicates); the
paper's values, read by eye from its figures, are open markers labelled "digitised" (a range is
drawn as a bar). Each place behind the objective times the objective's estimated MgF2
transmission is a dotted line labelled as an estimate (#45): it is not part of any verdict.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from reproduction import acceptance  # noqa: E402

# Categorical slots in fixed order (the dataviz reference palette, light mode)
COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
GRID = {"color": "#dddddd", "linewidth": 0.6}
DIGITISED_STYLE = {"marker": "o", "markersize": 7, "markerfacecolor": "white", "linestyle": "none"}


def _model(axes, x, values, errors, colour, label, linestyle="-"):
    axes.plot(x, values, color=colour, linewidth=2, linestyle=linestyle, label=label)
    axes.fill_between(x, values - errors, values + errors, color=colour, alpha=0.2, linewidth=0)


def _digitised(axes, points, colour, x_scale=1.0, label=None):
    """Digitised points; a range in x or y as a bar through the marker."""
    for number, point in enumerate(points):
        if "y" in point:
            y, y_error = point["y"], 0.0
        else:
            y = (point["y_low"] + point["y_high"]) / 2
            y_error = (point["y_high"] - point["y_low"]) / 2
        if "x" in point:
            x, x_error = point["x"] * x_scale, 0.0
        else:
            x = (point["x_low"] + point["x_high"]) / 2 * x_scale
            x_error = (point["x_high"] - point["x_low"]) / 2 * x_scale
        axes.errorbar(
            x, y, xerr=x_error, yerr=y_error, color=colour, markeredgecolor=colour, capsize=3,
            label=label if number == 0 else None, **DIGITISED_STYLE,
        )  # fmt: skip


def _finish(figure, axes, title, xlabel, ylabel, path):
    axes.set_title(title, fontsize=11)
    axes.set_xlabel(xlabel)
    axes.set_ylabel(ylabel)
    axes.grid(**GRID)
    axes.legend(fontsize=7.5, frameon=False, loc="upper left", bbox_to_anchor=(1.01, 1.0))
    figure.tight_layout()
    figure.savefig(path, dpi=130)
    plt.close(figure)
    return path


def _figure(digitised, number):
    return [entry for entry in digitised["figures"] if entry["figure"] == number]


def _caption(results):
    photons = results["runs"][0]["photons"][0]
    return f"RayCrafter {results['raycrafter_pin'][:7]}, {photons} photons/depth, {results['mode']} run"


def fig_5a(results, digitised, path):
    """OFA (solid) and OBA (dashed) against depth / l_s for the three l_s."""
    figure, axes = plt.subplots(figsize=(10, 5))
    for colour, entry_l_s in zip(COLOURS, (50, 75, 100)):
        run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, entry_l_s)
        scale = run["l_s_um"]
        for place, style in (("OFA", "-"), ("OBA", "--")):
            depths, values, errors = acceptance.curve(run, place, "emitted")
            _model(
                axes, depths / scale, values, errors, colour, f"{place}, l_s {scale:g} um", style
            )
        depths, values, _ = acceptance.curve(run, acceptance.EXTRA_OBA_KEY, "emitted")
        axes.plot(depths / scale, values, color=colour, linewidth=1.2, linestyle=":",
                  label=f"OBA x T(MgF2) estimate, l_s {scale:g}")  # fmt: skip
        for entry in _figure(digitised, "5a"):
            if entry["l_s_um"] == entry_l_s:
                _digitised(
                    axes, entry["points"], colour, 1.0, f"{entry['place']} {entry_l_s} digitised"
                )
    axes.set_xlim(0, 10.5)
    return _finish(
        figure, axes, f"Fig. 5a: light at the OFA and OBA\n{_caption(results)}",
        "depth / l_s", "% of all light emitted", path,
    )  # fmt: skip


def fig_5b(results, digitised, path):
    """Share of the OBA's light inside a circle at the dichroic's plane, against theta_f."""
    figure, axes = plt.subplots(figsize=(10, 5))
    for colour, entry_l_s in zip(COLOURS, (50, 75, 100)):
        for depth, style in ((0.0, "--"), (1000.0, "-")):
            model = acceptance.fig_5b_curve(results, entry_l_s, depth)
            theta = np.asarray(model["theta_f_deg"])
            values = 100.0 * np.asarray(model["fraction_of_oba"])
            errors = 100.0 * np.asarray(model["se_of_oba"])
            _model(axes, theta, values, errors, colour,
                   f"z {depth:g} um, l_s {model['l_s_um']:g} um", style)  # fmt: skip
    for entry in _figure(digitised, "5b"):
        if entry["z_um"] == 0:
            _digitised(axes, entry["points"], "#555555", label="z 0, all l_s, digitised")
        else:
            colour = COLOURS[(50, 75, 100).index(entry["l_s_um"])]
            _digitised(
                axes, entry["points"], colour, label=f"z 1000, l_s {entry['l_s_um']} digitised"
            )
    for theta_f, name in ((2.89, "Ø23"), (10.14, "Ø38")):
        axes.axvline(theta_f, color="#999999", linewidth=0.8, linestyle=":")
        axes.text(theta_f, axes.get_ylim()[0], f" {name}", fontsize=8, color="#555555", va="bottom")
    axes.set_xlim(0, 18.5)
    return _finish(
        figure, axes, f"Fig. 5b: OBA light through a circle 58.45 mm behind the OBA\n{_caption(results)}",
        "theta_f (degrees)", "% of the OBA's light", path,
    )  # fmt: skip


def fig_6b(results, digitised, path):
    """Each place, share of all light emitted, l_s 97.9 um, Optimised path."""
    figure, axes = plt.subplots(figsize=(10, 5))
    run = acceptance.find_run(results, acceptance.PRIMARY_DESIGN, 100)
    for colour, entry in zip(COLOURS, _figure(digitised, "6b")):
        depths, values, errors = acceptance.curve(run, entry["place"], "emitted")
        _model(axes, depths, values, errors, colour, entry["place"])
        _digitised(axes, entry["points"], colour, label=f"{entry['place']} digitised")
        if entry["place"] != "OFA":  # behind the objective: times its estimated transmission
            place = entry["place"] + acceptance.TRANSMISSION_SUFFIX
            depths, values, _ = acceptance.curve(run, place, "emitted")
            axes.plot(depths, values, color=colour, linewidth=1.2, linestyle=":",
                      label=f"{place} estimate (#45)")  # fmt: skip
    return _finish(
        figure, axes, f"Fig. 6b: each place, l_s {run['l_s_um']:g} um, Optimised\n{_caption(results)}",
        "depth (um)", "% of all light emitted", path,
    )  # fmt: skip


def fig_6c(results, digitised, path, sensitivity=False):
    """Photocathode / OBA for the five configurations; with ``sensitivity`` the variants too."""
    figure, axes = plt.subplots(figsize=(10, 5))
    for colour, entry in zip(COLOURS, _figure(digitised, "6c")):
        names = [
            run["design"]
            for run in results["runs"]
            if run["paper_curve"] == entry["configuration"] and run["l_s_um"] > 90
        ]
        names.sort(key=lambda name: int(name.split()[0]))
        for number, name in enumerate(names if sensitivity else names[:1]):
            run = acceptance.find_run(results, name, entry["l_s_um"])
            depths, values, errors = acceptance.curve(run, "Detector", "oba")
            style = ("-", "--", ":")[min(number, 2)] if "Ø23" not in name else "-."
            _model(axes, depths, values, errors, colour, name, style)
        _digitised(axes, entry["points"], colour, label=f"{entry['configuration']} digitised")
    title = (
        "Fig. 6c sensitivity: Ø23 aperture (-.), bare cathode (: or --)"
        if sensitivity
        else "Fig. 6c"
    )
    return _finish(
        figure, axes, f"{title}: photocathode / OBA, l_s 97.9 um\n{_caption(results)}",
        "depth (um)", "% of the OBA's light", path,
    )  # fmt: skip


def fig_7b(results, digitised, path):
    """(Optimised - Lens 2 only) / Lens 2 only, from the detector / OBA curves."""
    figure, axes = plt.subplots(figsize=(10, 5))
    pairs = (
        ("0 Optimised (paper)", "1 Lens 2 only", "H7422 recess"),
        ("8 Optimised, bare Ø5 cathode (sensitivity)", "9 Lens 2 only, bare Ø5 cathode (sensitivity)",
         "bare Ø5 cathode (sensitivity)"),
    )  # fmt: skip
    for colour, (optimised, alone, label) in zip(COLOURS, pairs):
        depths, top, top_error = acceptance.curve(
            acceptance.find_run(results, optimised, 100), "Detector", "oba"
        )
        _, bottom, bottom_error = acceptance.curve(
            acceptance.find_run(results, alone, 100), "Detector", "oba"
        )
        improvement = 100.0 * (top - bottom) / bottom
        error = 100.0 * (top / bottom) * np.hypot(top_error / top, bottom_error / bottom)
        _model(axes, depths, improvement, error, colour, f"simulated, {label}")
    entry = next(e for e in _figure(digitised, "7b") if e.get("data_source") == "simulated")
    _digitised(axes, entry["points"], COLOURS[0], label="paper simulated, digitised")
    return _finish(
        figure, axes, f"Fig. 7b (simulated): Optimised over Lens 2 only\n{_caption(results)}",
        "depth (um)", "% improvement", path,
    )  # fmt: skip


def draw_all(results: dict, digitised: dict, folder: Path) -> list[Path]:
    """Every figure, as ``<mode>_fig_*.png`` in ``folder``; return the files."""
    mode = results["mode"]
    return [
        fig_5a(results, digitised, folder / f"{mode}_fig_5a.png"),
        fig_5b(results, digitised, folder / f"{mode}_fig_5b.png"),
        fig_6b(results, digitised, folder / f"{mode}_fig_6b.png"),
        fig_6c(results, digitised, folder / f"{mode}_fig_6c.png"),
        fig_6c(results, digitised, folder / f"{mode}_fig_6c_sensitivity.png", sensitivity=True),
        fig_7b(results, digitised, folder / f"{mode}_fig_7b_simulated.png"),
    ]
