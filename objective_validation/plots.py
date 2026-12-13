"""Figures of the aplanatic-objective validation, drawn from ``results/*.json``.

Nothing is typed in: every curve is read from a result file, every tolerance line from the
tolerance stored in it. Plain figures on white (the site puts them on a white plate, so they read
in light and dark). This module draws the first sections' figures (the idea, the model's own
checks, the paraxial lens); ``plots_objectives.py`` the comparisons with real objectives.

Run: ``uv run python -m objective_validation.plots``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from objective_validation.common import RESULTS_DIR, read_result  # noqa: E402

PLOTS_DIR = RESULTS_DIR.parent / "plots"
# The blue, orange, green and amber of the site's other figures, plus neutral inks.
BLUE, ORANGE, GREEN, AMBER, PINK, PURPLE = (
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#6a4ce2",
)
COLOURS = (BLUE, ORANGE, GREEN, AMBER, PINK, PURPLE)
INK = "#191919"
GREY = "#8a8a8a"
FAIL = "#a32a2a"
DPI = 130
GRID = {"color": "#e7e7e7", "linewidth": 0.6}
SHORT_NAMES = {
    "olympus_xlumplfln20xw": "Olympus 20x/0.94W",
    "nikon_cfi75_lwd16xw": "Nikon 16x/0.8W",
    "olympus_lumplfln40xw": "Olympus 40x/0.8W",
    "olympus_uplsapo10x": "UPLSAPO 10x/0.4 (dry)",
    "cousa": "Cousa 10x/0.5 (dry)",
}
COMA_LABELS = {
    "olympus_xlumplfln20xw": "Olympus\n20x",
    "nikon_cfi75_lwd16xw": "Nikon\n16x",
    "olympus_lumplfln40xw": "Olympus\n40x",
    "olympus_uplsapo10x": "UPLSAPO\n10x",
    "cousa": "Cousa\n10x",
    "oil_1.4": "oil\nNA 1.4",
    "dry_0.95": "dry\nNA 0.95",
}
OBJECTIVE_COLOURS = dict(zip(SHORT_NAMES, COLOURS, strict=False))


def axes_grid(rows: int, columns: int, width: float = 4.4, height: float = 3.7):
    """A figure of ``rows`` x ``columns`` axes with a light grid and no top or right spine."""
    figure, axes = plt.subplots(
        rows, columns, figsize=(width * columns, height * rows), squeeze=False
    )
    for axis in axes.ravel():
        axis.grid(**GRID)
        axis.set_axisbelow(True)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
    return figure, axes


def save(figure, name: str) -> Path:
    """Write ``plots/<name>.png`` and close the figure."""
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = PLOTS_DIR / f"{name}.png"
    figure.tight_layout()
    figure.savefig(path, dpi=DPI, facecolor="white")
    plt.close(figure)
    return path


def panel_label(axis, text: str) -> None:
    """A small bold letter at the top left of a panel."""
    axis.text(-0.02, 1.04, text, transform=axis.transAxes, fontsize=10, fontweight="bold")


# ---------------------------------------------------------------------------------------------


def idea_figure() -> Path:
    """Section 1: a ray at angle theta from the focus, and the height it reaches at the back
    aperture under the sine condition (an aplanatic objective) and the tangent law (an ideal lens)."""
    data = read_result("model_checks")["diagram"]
    sphere = data["sphere_radius_mm"]
    figure, axes = axes_grid(1, 2, width=5.4, height=4.0)
    axis = axes[0, 0]
    angles = np.radians(np.linspace(-60, 60, 200))
    axis.plot(sphere * np.cos(angles), sphere * np.sin(angles), color=GREY, lw=0.9, ls=":")
    axis.axvline(sphere, color=GREY, lw=0.9)
    axis.text(
        sphere + 0.3, -13.2, "principal plane", color=GREY, fontsize=8, rotation=90, va="bottom"
    )
    axis.text(0.3, -9.6, "sphere of radius n f", color=GREY, fontsize=7.5)
    for index, (hit, sine_height, tangent_height, angle) in enumerate(
        zip(
            data["sphere_hit_yz_mm"],
            data["aplanatic_height_mm"],
            data["ideal_height_mm"],
            data["angles_deg"],
            strict=True,
        )
    ):
        last = index == len(data["angles_deg"]) - 1
        width = 1.8 if last else 1.0
        # the aplanatic ray: straight to the sphere, then parallel to the axis at n f sin(theta)
        axis.plot([0, hit[1], sphere + 7], [0, hit[0], hit[0]], color=BLUE, lw=width)
        # the ideal-lens ray: straight to the principal plane at n f tan(theta), then parallel
        axis.plot(
            [0, sphere, sphere + 7],
            [0, tangent_height, tangent_height],
            color=ORANGE,
            lw=width,
            ls="--",
        )
        if last:
            axis.annotate(
                f"{tangent_height:.1f} mm",
                (sphere + 7, tangent_height),
                xytext=(3, 3),
                textcoords="offset points",
                color=ORANGE,
                fontsize=8,
            )
            axis.annotate(
                f"{sine_height:.1f} mm",
                (sphere + 7, sine_height),
                xytext=(3, -10),
                textcoords="offset points",
                color=BLUE,
                fontsize=8,
            )
    axis.plot([0], [0], "o", color=INK, ms=4)
    axis.text(-0.3, 0.7, "focus", ha="right", fontsize=8)
    axis.set_xlim(-2.5, sphere + 11)
    axis.set_ylim(-13.8, 15.5)
    axis.set_aspect("equal")
    axis.set_xlabel("along the axis (mm)")
    axis.set_ylabel("height (mm)")
    axis.set_title(
        f"A ray at up to {data['marginal_angle_deg']:.0f} deg from the focus\n"
        f"(f {data['focal_length_mm']:g} mm, NA {data['numerical_aperture']}, water)",
        fontsize=9,
    )
    axis.plot([], [], color=BLUE, label="aplanatic: h = n f sin(theta)")
    axis.plot([], [], color=ORANGE, ls="--", label="ideal lens: h = n f tan(theta)")
    axis.legend(loc="upper left", fontsize=7.5, frameon=False)
    panel_label(axis, "a")
    axis = axes[0, 1]
    angle = np.array(data["curve_angle_deg"])
    axis.plot(angle, data["curve_sine"], color=BLUE, label="sin(theta)  (aplanatic)")
    axis.plot(angle, data["curve_tangent"], color=ORANGE, ls="--", label="tan(theta)  (ideal lens)")
    axis.axvline(data["marginal_angle_deg"], color=GREY, lw=0.9)
    axis.text(
        data["marginal_angle_deg"] - 1,
        2.3,
        "this objective's\nmaximum angle",
        ha="right",
        fontsize=8,
        color=GREY,
    )
    axis.set_ylim(0, 2.6)
    axis.set_xlabel("ray angle in the object medium, theta (deg)")
    axis.set_ylabel("height at the back aperture / (n f)")
    axis.set_title("Pupil height for the same ray angle", fontsize=9)
    axis.legend(loc="upper left", fontsize=8, frameon=False)
    panel_label(axis, "b")
    return save(figure, "idea")


def model_checks_figure() -> Path:
    """Section 4: the model's checks against their tolerances, the wavefront off axis, coma and
    the field-limit calibration."""
    result = read_result("model_checks")
    tolerance = result["tolerances"]
    figure, axes = axes_grid(2, 2, width=5.0, height=3.6)
    # (a) every check's worst value over its tolerance
    axis = axes[0, 0]
    cases = result["cases"]
    prototype = result["prototype"]["cases"]
    calibration = result["field_limit_calibration"]
    surface = result["optiland_surface"]
    checks = [
        (
            "sine mapping",
            max(c["sine_mapping"]["max_abs_residual_mm"] for c in cases.values()),
            tolerance["exact_mm"],
        ),
        (
            "back aperture",
            max(
                abs(
                    c["back_aperture"]["marginal_ray_diameter_mm"]
                    - c["back_aperture"]["two_f_na_mm"]
                )
                for c in cases.values()
            ),
            tolerance["exact_mm"],
        ),
        (
            "OPD on axis",
            max(c["on_axis_opd"]["max_abs_opd_waves"] for c in cases.values()),
            tolerance["exact_waves"],
        ),
        (
            "plane wavefront off axis",
            max(r["rms_waves_plane"] for r in result["field_wavefront_olympus_20x"]),
            tolerance["exact_waves"],
        ),
        (
            "linear coma",
            max(
                abs(c["coma"]["waves_per_mm_at_smallest_field"]["aplanatic_waves"])
                for c in cases.values()
            ),
            tolerance["coma_waves_per_mm"],
        ),
        (
            "prototype rays",
            max(
                max(p["max_position_difference_mm"], p["max_path_difference_mm"]) for p in prototype
            ),
            tolerance["prototype_agreement_mm"],
        ),
        (
            "field-limit table",
            calibration["max_abs_difference_from_table"],
            tolerance["field_limit_table_share"],
        ),
        (
            "Optiland surface",
            max(
                surface["max_position_difference_mm"],
                surface["max_path_difference_mm"],
                surface["max_direction_difference"],
            ),
            tolerance["exact_mm"],
        ),
    ]
    ratios = [max(value / limit, 1e-16) for _, value, limit in checks]
    positions = np.arange(len(checks))[::-1]
    axis.barh(positions, ratios, color=GREEN, height=0.6)
    axis.axvline(1.0, color=FAIL, lw=1.2)
    axis.text(1.3, positions[0] + 0.45, "tolerance", color=FAIL, fontsize=8, va="center")
    for position, ratio in zip(positions, ratios, strict=True):
        if ratio <= 1e-16:
            axis.text(2e-17, position, "identical (0)", fontsize=7.5, va="center")
    axis.set_xscale("log")
    axis.set_xlim(1e-17, 1e2)
    axis.set_yticks(positions)
    axis.set_yticklabels([name for name, _, _ in checks], fontsize=8)
    axis.set_xlabel("worst result / tolerance")
    axis.set_title("Every check is far inside its tolerance", fontsize=9)
    panel_label(axis, "a")
    # (b) wavefront off axis: the plane path and the rejected two-sphere path
    axis = axes[0, 1]
    rows = result["field_wavefront_olympus_20x"]
    fields = [r["field_mm"] for r in rows]
    axis.plot(
        fields,
        [max(r["rms_waves_two_sphere"], 1e-14) for r in rows],
        "o--",
        color=ORANGE,
        label="two reference spheres (rejected)",
    )
    axis.plot(
        fields,
        [max(r["rms_waves_plane"], 1e-14) for r in rows],
        "o-",
        color=BLUE,
        label="plane path (RayCrafter)",
    )
    axis.axhline(1.0 / 14.0, color=FAIL, lw=1.0)
    axis.text(
        fields[-1], 1.0 / 14.0 * 0.6, "1/14 wave", color=FAIL, fontsize=8, ha="right", va="top"
    )
    axis.set_yscale("log")
    axis.set_ylim(1e-13, 50)
    axis.set_xlabel("object height (mm), Olympus 20x")
    axis.set_ylabel("RMS wavefront, piston and tilt removed (waves)")
    axis.set_title("Wavefront of an off-axis point at 520 nm", fontsize=9)
    axis.legend(fontsize=7.5, frameon=False, loc="center right")
    panel_label(axis, "b")
    # (c) coma
    axis = axes[1, 0]
    keys = list(cases)
    width = 0.27
    positions = np.arange(len(keys))
    for offset, (name, colour, label) in enumerate(
        (
            ("aplanatic_waves", BLUE, "aplanatic objective"),
            ("ideal_correct_path_waves", GREEN, "ideal lens, correct path"),
            ("ideal_optiland_path_waves", ORANGE, "ideal lens, Optiland's own path (control)"),
        )
    ):
        values = [
            max(abs(cases[k]["coma"]["waves_per_mm_at_smallest_field"][name]), 1e-14) for k in keys
        ]
        axis.bar(positions + (offset - 1) * width, values, width, color=colour, label=label)
    axis.axhline(tolerance["coma_waves_per_mm"], color=FAIL, lw=1.0)
    axis.text(
        len(keys) - 0.5,
        tolerance["coma_waves_per_mm"] * 1.6,
        "tolerance",
        color=FAIL,
        fontsize=8,
        ha="right",
    )
    axis.set_yscale("log")
    axis.set_ylim(1e-14, 1e5)
    axis.set_xticks(positions)
    axis.set_xticklabels([COMA_LABELS[k] for k in keys], fontsize=7)
    axis.set_ylabel("Zernike coma per mm of field (waves/mm)")
    axis.set_title("Coma: the control shows the test can see it", fontsize=9)
    axis.legend(fontsize=7, frameon=False, loc="center left")
    panel_label(axis, "c")
    # (d) field limit
    axis = axes[1, 1]
    heights = np.array(calibration["heights_mm"])
    axis.plot(
        heights,
        calibration["table_shares"],
        "ks",
        ms=6,
        label="the Olympus 20x table (a Zemax-checked trace)",
    )
    axis.plot(
        calibration["fine_heights_mm"],
        calibration["falloff_shares_on_fine_heights"],
        "-",
        color=BLUE,
        label="FieldFalloff fed the table",
    )
    axis.plot(
        calibration["fine_heights_mm"],
        calibration["front_aperture_at_working_distance"]["shares"],
        "--",
        color=ORANGE,
        label=f"front aperture at the 2.05 mm WD (rms {calibration['front_aperture_at_working_distance']['rms_share_error']:.2f})",  # noqa: E501
    )
    axis.plot(
        calibration["fine_heights_mm"],
        calibration["front_aperture_best"]["shares"],
        ":",
        color=PURPLE,
        lw=1.8,
        label=f"best front aperture, {calibration['front_aperture_best']['distance_mm']:.2f} mm out (rms {calibration['front_aperture_best']['rms_share_error']:.3f})",  # noqa: E501
    )
    axis.set_xlabel("object height (mm)")
    axis.set_ylabel("accepted share of the NA cone")
    axis.set_title("Field limit: the table is returned", fontsize=9)
    axis.legend(fontsize=7, frameon=False, loc="upper right")
    panel_label(axis, "d")
    return save(figure, "model_checks")


def paraxial_figure() -> Path:
    """Section 5: back aperture and collected solid angle against NA, the pupil irradiance and
    the MTF of the aplanatic objective and the ideal lens."""
    result = read_result("paraxial")
    tolerance = result["tolerance_relative_difference"]
    figure, axes = axes_grid(2, 2, width=5.0, height=3.7)
    sweeps = result["sweep"]
    styles = {"dry": ("-", "dry (n = 1)"), "water": ("--", "water (n = 1.34)")}
    objectives = result["reference_objectives"]
    for axis, key, ylabel, title, label in (
        (
            axes[0, 0],
            "aperture_ratio",
            "back aperture needed: ideal lens / aplanatic",
            "Back aperture at the rated NA",
            "a",
        ),
        (
            axes[0, 1],
            "point_share_ratio",
            "light collected from a point: ideal lens / aplanatic",
            "Collected solid angle, same back aperture",
            "b",
        ),
    ):
        for medium, (style, name) in styles.items():
            sweep = sweeps[medium]
            axis.plot(sweep["numerical_aperture"], sweep[key], style, color=INK, lw=1.2, label=name)
        for objective_key, objective in objectives.items():
            if key == "aperture_ratio":
                value = objective["back_aperture"]["ideal_over_aplanatic"]
            else:
                value = objective["point_collection"]["ideal_over_aplanatic"]
            axis.plot(
                objective["numerical_aperture"],
                value,
                "o",
                color=OBJECTIVE_COLOURS[objective_key],
                label=SHORT_NAMES[objective_key],
                ms=6,
                mec="white",
            )
        axis.axhline(
            1.0 + (tolerance if key == "aperture_ratio" else -tolerance), color=GREY, lw=0.9, ls=":"
        )
        axis.axhline(1.0, color=INK, lw=0.7)
        axis.set_xlabel("NA")
        axis.set_ylabel(ylabel)
        axis.set_title(title, fontsize=9)
        panel_label(axis, label)
    axes[0, 0].set_xlim(0, 1.3)
    axes[0, 0].set_ylim(0.95, 2.5)
    axes[0, 1].set_xlim(0, 1.3)
    axes[0, 1].legend(fontsize=6.8, frameon=False, loc="lower left")
    # (c) pupil irradiance for the 20x
    axis = axes[1, 0]
    twenty = objectives["olympus_xlumplfln20xw"]["pupil_irradiance"]
    for name, colour, label in (("aplanatic", BLUE, "aplanatic"), ("ideal", ORANGE, "ideal lens")):
        axis.plot(
            twenty[name]["curve_radius_fraction"], twenty[name]["curve"], "-", color=colour, lw=1.0
        )
        axis.plot(
            twenty[name]["radius_fraction"],
            twenty[name]["density_over_centre"],
            "o",
            color=colour,
            ms=4.5,
            label=f"{label}: traced rays",
        )
    axis.set_xlabel("pupil radius / marginal ray's radius")
    axis.set_ylabel("light per unit area, / its value at the centre")
    axis.set_title("Spread of light across the pupil (Olympus 20x)", fontsize=9)
    axis.legend(fontsize=7.5, frameon=False, loc="upper left")
    panel_label(axis, "c")
    # (d) MTF of the 20x
    axis = axes[1, 1]
    psf = objectives["olympus_xlumplfln20xw"]["psf_mtf"]
    na = objectives["olympus_xlumplfln20xw"]["numerical_aperture"]
    for name, colour, style, label in (
        ("aplanatic", BLUE, "-", "aplanatic"),
        ("ideal_same_aperture", ORANGE, "--", "ideal lens, same back aperture"),
        ("ideal_same_cone", PURPLE, ":", "ideal lens, wide enough for the same cone"),
    ):
        axis.plot(
            psf[name]["mtf_frequency"], psf[name]["mtf_profile"], style, color=colour, label=label
        )
    axis.axvline(na, color=GREY, lw=0.8)
    axis.text(na + 0.03, 0.9, "NA", color=GREY, fontsize=8)
    axis.set_xlim(0, 2.9)
    axis.set_xlabel("spatial frequency x wavelength (cutoff 2 NA)")
    axis.set_ylabel("MTF, on-axis isotropic emitter")
    axis.set_title("MTF in the object space (Olympus 20x)", fontsize=9)
    axis.legend(fontsize=7.2, frameon=False, loc="upper right")
    panel_label(axis, "d")
    return save(figure, "paraxial")


def paraxial_phantom_figure() -> Path:
    """Section 5: the light collected from the phantom by the aplanatic objective and the ideal
    lens, with the patent model as the reference."""
    result = read_result("phantom_delivery")
    figure, axes = axes_grid(1, 2, width=5.6, height=3.8)
    plan = (
        ("patent", GREY, "o-", "patent model (reference)"),
        ("aplanatic", BLUE, "o-", "aplanatic, no field limit"),
        ("ideal_same_aperture", ORANGE, "s--", "ideal lens, same back aperture"),
        ("ideal_same_cone", PURPLE, "^:", "ideal lens, wide enough for the same cone"),
    )
    for axis, place, title, label in (
        (axes[0, 0], "objective back", "Reaching the objective's back aperture", "a"),
        (axes[0, 1], "detector", "Delivered to the detector", "b"),
    ):
        draw_delivery(axis, result, plan, place)
        axis.set_title(title, fontsize=9)
        panel_label(axis, label)
    axes[0, 0].legend(fontsize=7.5, frameon=False, loc="best")
    return save(figure, "paraxial_phantom")


def draw_delivery(axis, result: dict, plan, place: str) -> None:
    """Plot the share of the emitted light at ``place`` against depth for each model in ``plan``."""
    for kind, colour, style, label in plan:
        depths = result["kinds"][kind]["depths"]
        values = [
            next(p for p in entry["places"] if p["place"].lower().startswith(place))
            for entry in depths
        ]
        axis.errorbar(
            [entry["depth_um"] for entry in depths],
            [100 * v["fraction_of_emitted"] for v in values],
            yerr=[100 * v["standard_error_of_emitted"] for v in values],
            fmt=style,
            color=colour,
            label=label,
            ms=5,
            lw=1.4,
            capsize=2,
        )
    axis.set_xlabel("emitter depth (um); objective refocused on it")
    axis.set_ylabel("share of all the light emitted (%)")
    axis.set_ylim(bottom=0)


def main() -> None:
    """Draw this module's figures."""
    for function in (idea_figure, model_checks_figure, paraxial_figure, paraxial_phantom_figure):
        print(function())


if __name__ == "__main__":
    main()
