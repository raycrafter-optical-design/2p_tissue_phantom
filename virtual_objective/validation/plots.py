"""Figures of the validation, one per comparison, drawn from ``virtual_objective/results/*.json``.

Nothing is typed in: every curve is read from a result file, every tolerance line from the
tolerance stored in it. Run: ``uv run python -m virtual_objective.validation.plots``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from virtual_objective.validation.common import RESULTS_DIR, read_result  # noqa: E402

PLOTS_DIR = RESULTS_DIR.parent / "plots"
# The dataviz palette used by the other figures (blue, orange, green, amber), plus neutral inks.
COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#6a4ce2")
INK = "#191919"
GREY = "#666666"
FAIL = "#a32a2a"
DPI = 130
GRID = {"color": "#e7e7e7", "linewidth": 0.6}


def _axes(count: int, width: float = 4.2, height: float = 3.6):
    figure, axes = plt.subplots(1, count, figsize=(width * count, height), squeeze=False)
    for axis in axes[0]:
        axis.grid(**GRID)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
    return figure, axes[0]


def _save(figure, name: str) -> Path:
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = PLOTS_DIR / f"{name}.png"
    figure.tight_layout()
    figure.savefig(path, dpi=DPI)
    plt.close(figure)
    return path


def dll_figure() -> Path:
    """The DLL's pupil position against the virtual objective's, and the wavefront."""
    result = read_result("dll")
    figure, axes = _axes(2)
    tolerance = result["tolerances"]["pupil_mapping_relative"]
    for colour, (key, system) in zip(COLOURS, result["systems"].items(), strict=False):
        heights = [f["field_fraction"] for f in system["fields"]]
        axes[0].plot(
            heights,
            [100 * f["position_error_max_over_f_na"] for f in system["fields"]],
            "o-",
            color=colour,
            label=system["label"].split(" (")[0],
        )
        axes[1].plot(
            heights,
            [f["rms_wavefront_waves_sphere"] for f in system["fields"]],
            "o--",
            color=colour,
        )
    axes[0].axhline(100 * tolerance, color=FAIL, lw=1)
    axes[0].text(0.02, 100 * tolerance, "  tolerance", color=FAIL, va="bottom", fontsize=8)
    axes[0].set(
        xlabel="field (fraction of the rated field radius)",
        ylabel="worst pupil position error (% of f NA)",
        title="DLL against the virtual objective (rays)",
    )
    axes[0].legend(fontsize=7)
    axes[1].axhline(result["tolerances"]["wavefront_absolute_waves"], color=FAIL, lw=1)
    axes[1].set(
        xlabel="field (fraction of the rated field radius)",
        ylabel="RMS wavefront, sphere path (waves)",
        title="The sphere path's wavefront (plane path: 0)",
    )
    return _save(figure, "dll")


def patents_figure() -> Path:
    """Pupil mapping, wavefront and acceptance of each patent objective against the virtual one."""
    result = read_result("patents")
    figure, axes = _axes(3, width=4.4)
    for colour, (key, objective) in zip(COLOURS, result["objectives"].items(), strict=False):
        heights = np.array([f["height_mm"] for f in objective["fields"]])
        edge = objective["values"]["field_radius_mm"]
        fraction = heights / edge
        name = objective["label"].split(" (")[0].replace("XLUMPLFLN", "").replace("LUMPLFLN", "")
        axes[0].plot(
            fraction,
            [100 * f["pupil_mapping"]["max_error_over_f_na"] for f in objective["fields"]],
            "o-",
            color=colour,
            label=name,
        )
        axes[1].plot(
            fraction,
            [f["rms_wavefront_waves"]["real"] for f in objective["fields"]],
            "o-",
            color=colour,
        )
        axes[1].plot(
            fraction,
            [f["rms_wavefront_waves"]["sphere"] for f in objective["fields"]],
            "x--",
            color=colour,
        )
        acceptance = objective["acceptance"]
        axes[2].plot(
            np.array(acceptance["heights_mm"]) / edge,
            acceptance["shares"]["real"],
            "o-",
            color=colour,
        )
        axes[2].plot(
            np.array(acceptance["heights_mm"]) / edge,
            acceptance["shares"]["virtual_no_field_limit"],
            ":",
            color=colour,
        )
    axes[0].axhline(100 * result["tolerances"]["pupil_mapping_relative"], color=FAIL, lw=1)
    axes[0].set(
        xlabel="field / rated field radius",
        ylabel="worst pupil error (% of f NA)",
        title="Pupil mapping (virtual: sine)",
    )
    axes[0].legend(fontsize=7)
    axes[1].axhline(result["tolerances"]["marechal_rms_waves"], color=FAIL, lw=1)
    axes[1].set(
        xlabel="field / rated field radius",
        ylabel="RMS wavefront (waves)",
        title="Real (solid) and virtual sphere path (x, dashed)\nplane path: about 0",
    )
    axes[2].set(
        xlabel="field / rated field radius",
        ylabel="accepted share of the NA cone",
        title="Real (solid) and virtual, no limit (dotted)",
    )
    return _save(figure, "patents")


def ideal_lens_figure() -> Path:
    """Pupil intensity and the MTF of the virtual objective against the ideal lens (Olympus 20x)."""
    result = read_result("ideal_lens")
    objective = result["objectives"]["olympus_xlumplfln20xw"]
    figure, axes = _axes(2)
    intensity = objective["pupil_intensity"]
    axes[0].plot(
        intensity["radius_fraction"], intensity["virtual"], color=COLOURS[0], label="virtual (sine)"
    )
    axes[0].plot(
        intensity["radius_fraction"],
        intensity["ideal"],
        color=COLOURS[1],
        label="ideal lens (tangent)",
    )
    axes[0].set(
        xlabel="pupil radius / marginal radius",
        ylabel="relative intensity",
        title="Light across the back aperture",
    )
    axes[0].legend(fontsize=7)
    mtf = objective["psf_mtf"]
    for key, label, colour, style in (
        ("virtual", "virtual", COLOURS[0], "-"),
        ("ideal_same_cone", "ideal, same cone", COLOURS[1], "-"),
        ("ideal_same_aperture", "ideal, same aperture", COLOURS[1], "--"),
    ):
        axes[1].plot(
            mtf[key]["mtf_frequency"], mtf[key]["mtf_profile"], style, color=colour, label=label
        )
    axes[1].set(
        xlabel="spatial frequency (cycles per wavelength)",
        ylabel="MTF",
        title="MTF at the focus (Olympus 20x)",
    )
    axes[1].legend(fontsize=7)
    return _save(figure, "ideal_lens")


def defocus_figure() -> Path:
    """The real objective's share of the light and the virtual objective's through focus."""
    result = read_result("defocus")
    figure, axes = _axes(2)
    for colour, fraction in zip(COLOURS, result["height_fractions"], strict=False):
        rows = [
            s
            for s in result["sources"]
            if abs(s["height_mm"] - fraction * result["values"]["field_radius_mm"]) < 1e-9
        ]
        rows.sort(key=lambda s: s["axial_offset_mm"])
        offsets = [s["axial_offset_mm"] for s in rows]
        label = f"{fraction:g} of field radius"
        axes[0].plot(
            offsets,
            [s["real_relative_to_real_on_axis"] for s in rows],
            "o-",
            color=colour,
            label=label,
        )
        axes[0].plot(
            offsets,
            [s["virtual_no_limit_relative_to_real_on_axis"] for s in rows],
            ":",
            color=colour,
        )
        axes[1].plot(
            offsets,
            [100 * s["position_error_max_over_f_na_no_limit"] for s in rows],
            "o-",
            color=colour,
        )
    axes[0].set(
        xlabel="source offset from the focal plane (mm)",
        ylabel="light collected, relative to the real one in focus",
        title="Real (solid) and virtual, no limit (dotted)",
    )
    axes[0].legend(fontsize=7)
    axes[1].axhline(100 * result["tolerances"]["pupil_mapping_relative"], color=FAIL, lw=1)
    axes[1].set(
        xlabel="source offset from the focal plane (mm)",
        ylabel="worst pupil position error (% of f NA)",
        title="Ray mapping through focus",
    )
    return _save(figure, "defocus")


def cousa_figure() -> Path:
    """The Cousa box against a datasheet-only virtual objective."""
    result = read_result("cousa")
    figure, axes = _axes(3, width=4.4)
    axis = result["on_axis"]
    axes[0].plot(
        axis["pupil_height_over_f_na"], axis["box_sine_over_na"], "o", color=COLOURS[1], label="box"
    )
    axes[0].plot(
        axis["pupil_height_over_f_na"],
        axis["sine_mapping_over_na"],
        "-",
        color=COLOURS[0],
        label="sine (virtual)",
    )
    axes[0].plot(
        axis["pupil_height_over_f_na"],
        axis["tangent_mapping_over_na"],
        "--",
        color=GREY,
        label="tangent",
    )
    axes[0].set(
        xlabel="pupil height / (f NA)", ylabel="n sin(theta) / NA", title="On-axis pupil mapping"
    )
    axes[0].legend(fontsize=7)
    angles = [f["field_deg"] for f in result["fields"]]
    axes[1].plot(
        angles,
        [f["rms_wavefront_waves"]["box"] for f in result["fields"]],
        "o-",
        color=COLOURS[1],
        label="box",
    )
    axes[1].plot(
        angles,
        [f["rms_wavefront_waves"]["plane"] for f in result["fields"]],
        "o-",
        color=COLOURS[0],
        label="virtual, plane",
    )
    axes[1].plot(
        angles,
        [f["rms_wavefront_waves"]["sphere"] for f in result["fields"]],
        "x--",
        color=COLOURS[0],
        label="virtual, sphere",
    )
    zemax = result["zemax_reference"]["own_fields"]
    axes[1].plot(
        [r["field_deg"] for r in zemax],
        [r["rms_wavefront_waves_centroid"] for r in zemax],
        "s",
        mfc="none",
        color=INK,
        label="Zemax",
    )
    axes[1].axhline(result["tolerances"]["marechal_rms_waves"], color=FAIL, lw=1)
    axes[1].set(
        xlabel="field angle (deg)",
        ylabel="RMS wavefront (waves, 0.92 um)",
        title="Wavefront (virtual sphere path off scale)",
        ylim=(0, 0.5),
    )
    axes[1].legend(fontsize=7)
    acceptance = result["acceptance"]
    for name, label, style in (
        ("box", "box", "o-"),
        ("virtual_no_field_limit", "virtual, no limit", ":"),
        ("virtual_datasheet_front_aperture", "virtual, datasheet front aperture", "--"),
    ):
        axes[2].plot(
            acceptance["field_deg"],
            acceptance["shares"][name],
            style,
            color=COLOURS[1] if name == "box" else COLOURS[0],
            label=label,
        )
    axes[2].set(
        xlabel="field angle (deg)",
        ylabel="accepted share of the NA cone",
        title="Acceptance against field",
        ylim=(0.8, 1.05),
    )
    axes[2].legend(fontsize=7)
    return _save(figure, "cousa")


def main() -> None:
    """Write every figure."""
    for draw in (dll_figure, patents_figure, ideal_lens_figure, defocus_figure, cousa_figure):
        print(draw())


if __name__ == "__main__":
    main()
