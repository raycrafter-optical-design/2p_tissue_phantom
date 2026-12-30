"""Figures of the comparisons with real objectives and with the DLL, drawn from ``results/*.json``.

Plain figures on white, as ``plots.py``. Run: ``uv run python -m objective_validation.plots_objectives``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from objective_validation.common import read_result
from objective_validation.plots import (
    AMBER,
    BLUE,
    COLOURS,
    FAIL,
    GREEN,
    GREY,
    INK,
    OBJECTIVE_COLOURS,
    ORANGE,
    PURPLE,
    SHORT_NAMES,
    axes_grid,
    draw_delivery,
    panel_label,
    save,
)


def patents_figure() -> Path:
    """Section 6: pupil mapping on axis and across the field, the wavefront at best focus and the
    back aperture of each patent objective against the aplanatic model."""
    result = read_result("patents")
    tolerance = result["tolerances"]
    figure, axes = axes_grid(2, 2, width=5.0, height=3.7)
    objectives = result["objectives"]
    # (a) on axis
    axis = axes[0, 0]
    for key, objective in objectives.items():
        on_axis = objective["on_axis"]
        accepted = np.array(on_axis["accepted"], dtype=bool)
        sine_fraction = np.array(on_axis["sine_theta"]) / (
            objective["values"]["numerical_aperture"] / objective["values"]["object_index"]
        )
        residual = 100 * (
            np.array(on_axis["real_height_over_f_na"]) - np.array(on_axis["sine_height_over_f_na"])
        )
        axis.plot(
            sine_fraction[accepted],
            residual[accepted],
            "-",
            color=OBJECTIVE_COLOURS[key],
            label=SHORT_NAMES[key],
        )
    limit = 100 * tolerance["pupil_mapping_relative"]
    axis.axhspan(-limit, limit, color=GREEN, alpha=0.12, lw=0)
    axis.set_xlabel("sin(theta) / sin(theta_max)")
    axis.set_ylabel("real height - n f sin(theta)  (% of f NA)")
    axis.set_title("On axis: the sine condition holds", fontsize=9)
    axis.legend(fontsize=7, frameon=False, loc="lower left")
    panel_label(axis, "a")
    # (b) across the field
    axis = axes[0, 1]
    for key, objective in objectives.items():
        fraction = (
            np.array([f["height_mm"] for f in objective["fields"]])
            / objective["values"]["field_radius_mm"]
        )
        axis.plot(
            fraction,
            [100 * f["pupil_mapping"]["max_error_over_f_na"] for f in objective["fields"]],
            "o-",
            color=OBJECTIVE_COLOURS[key],
            label=SHORT_NAMES[key],
            ms=4.5,
        )
        axis.plot(
            fraction,
            [
                100 * f["pupil_mapping"]["two_sphere_rule_max_error_over_f_na"]
                for f in objective["fields"]
            ],
            "x:",
            color=OBJECTIVE_COLOURS[key],
            ms=5,
        )
    axis.axhline(100 * tolerance["pupil_mapping_relative"], color=FAIL, lw=1.0)
    axis.text(
        0.02,
        100 * tolerance["pupil_mapping_relative"] * 1.08,
        "tolerance 1 %",
        color=FAIL,
        fontsize=8,
    )
    axis.set_xlabel("object height / rated field radius")
    axis.set_ylabel("worst pupil position error (% of f NA)")
    axis.set_title("Across the field (dotted x: the DLL's two-sphere rule)", fontsize=9)
    panel_label(axis, "b")
    # (c) wavefront at best focus
    axis = axes[1, 0]
    for key, objective in objectives.items():
        fraction = (
            np.array([f["height_mm"] for f in objective["fields"]])
            / objective["values"]["field_radius_mm"]
        )
        axis.plot(
            fraction,
            [f["rms_difference_from_real_best_focus_waves"] for f in objective["fields"]],
            "o-",
            color=OBJECTIVE_COLOURS[key],
            ms=4.5,
        )
    axis.axhline(tolerance["marechal_rms_waves"], color=FAIL, lw=1.0)
    axis.text(0.02, tolerance["marechal_rms_waves"] * 1.12, "1/14 wave", color=FAIL, fontsize=8)
    axis.set_xlabel("object height / rated field radius")
    axis.set_ylabel("RMS wavefront, best focus (waves)")
    axis.set_title("The real objective's residual (the aplanat's is 0)", fontsize=9)
    panel_label(axis, "c")
    # (d) back aperture
    axis = axes[1, 1]
    keys = list(objectives)
    positions = np.arange(len(keys))
    width = 0.27
    for offset, (name, colour, label) in enumerate(
        (
            ("sine", BLUE, "aplanatic: 2 f NA"),
            ("model", GREEN, "the real design's own back aperture"),
            ("tangent", ORANGE, "ideal lens: 2 n f tan(theta_max)"),
        )
    ):
        values = []
        for k in keys:
            on_axis = objectives[k]["on_axis"]
            two_f_na = on_axis["back_aperture_diameter_sine_mm"]
            if name == "model":
                values.append(on_axis["back_aperture_diameter_model_mm"] / two_f_na)
            else:
                values.append(on_axis[f"marginal_height_{name}_mm"] * 2 / two_f_na)
        axis.bar(positions + (offset - 1) * width, values, width, color=colour, label=label)
    axis.axhline(1.0, color=INK, lw=0.7)
    axis.set_xticks(positions)
    axis.set_xticklabels(
        [SHORT_NAMES[k].split("/")[0].replace("Olympus ", "").replace(" ", "\n") for k in keys],
        fontsize=8,
    )
    axis.set_ylabel("back aperture / 2 f NA")
    axis.set_ylim(0.9, 1.6)
    axis.set_title("Back aperture at the rated NA", fontsize=9)
    axis.legend(fontsize=7, frameon=False, loc="upper right")
    panel_label(axis, "d")
    return save(figure, "patents")


def acceptance_figure() -> Path:
    """Section 6: the share of the NA cone accepted against object height."""
    result = read_result("patents")
    figure, axes = axes_grid(1, 4, width=3.6, height=3.5)
    for axis, (key, objective) in zip(axes[0], result["objectives"].items(), strict=True):
        acceptance = objective["acceptance"]
        heights = acceptance["heights_mm"]
        shares = acceptance["shares"]
        axis.plot(heights, shares["real"], "ko-", ms=4, label="real objective")
        axis.plot(
            heights,
            shares["virtual_no_field_limit"],
            "-",
            color=BLUE,
            label="aplanatic, no field limit",
        )
        axis.plot(
            heights,
            shares["virtual_datasheet_front_aperture"],
            "--",
            color=ORANGE,
            label="datasheet front aperture",
        )
        axis.plot(
            heights,
            shares["virtual_calibrated_falloff"],
            ":",
            color=PURPLE,
            lw=1.8,
            label="FieldFalloff (calibrated)",
        )
        axis.axvline(objective["values"]["field_radius_mm"], color=GREY, lw=0.8)
        axis.set_xlabel("object height (mm)")
        axis.set_title(SHORT_NAMES[key], fontsize=9)
        axis.set_ylim(-0.03, 1.08)
    axes[0, 0].set_ylabel("accepted share of the NA cone")
    axes[0, 0].legend(fontsize=6.8, frameon=False, loc="lower left")
    axes[0, 3].text(
        0.97,
        0.92,
        "grey line: rated\nfield radius",
        transform=axes[0, 3].transAxes,
        fontsize=7,
        color=GREY,
        ha="right",
        va="top",
    )
    return save(figure, "acceptance")


def delivered_figure() -> Path:
    """Section 6: the light the phantom delivers with each stand-in against the patent model."""
    result = read_result("phantom_delivery")
    figure, axes = axes_grid(1, 2, width=5.6, height=3.8)
    plan = (
        ("patent", "k", "o-", "patent model (reference)"),
        ("aplanatic", BLUE, "o-", "aplanatic, no field limit"),
        ("aplanatic_automatic_limit", GREEN, "d-", "aplanatic, automatic field limit"),
        (
            "aplanatic_datasheet_front_aperture",
            ORANGE,
            "s--",
            "aplanatic, datasheet front aperture",
        ),
        ("aplanatic_calibrated_falloff", PURPLE, "^:", "aplanatic, FieldFalloff (calibrated)"),
    )
    for axis, place, title, label in (
        (axes[0, 0], "objective back", "Reaching the objective's back aperture", "a"),
        (axes[0, 1], "detector", "Delivered to the detector", "b"),
    ):
        draw_delivery(axis, result, plan, place)
        axis.set_title(title, fontsize=9)
        panel_label(axis, label)
    axes[0, 1].legend(fontsize=7.2, frameon=False, loc="lower left")
    return save(figure, "delivered")


def through_focus_figure() -> Path:
    """Section 6: the Olympus 20x through focus, ray mapping and accepted light."""
    result = read_result("through_focus")
    sources = result["sources"]
    field_radius = result["values"]["field_radius_mm"]
    figure, axes = axes_grid(1, 2, width=5.6, height=3.8)
    heights = sorted({s["height_mm"] for s in sources})
    colours = {
        height: colour for height, colour in zip(heights, (BLUE, ORANGE, GREEN), strict=True)
    }
    axis = axes[0, 0]
    for height in heights:
        chosen = sorted(
            (s for s in sources if s["height_mm"] == height), key=lambda s: s["axial_offset_mm"]
        )
        axis.plot(
            [1000 * s["axial_offset_mm"] for s in chosen],
            [100 * s["position_error_max_over_f_na_no_limit"] for s in chosen],
            "o-",
            color=colours[height],
            label=f"object height {height:.2f} mm ({height / field_radius:.1f} of the field)",
            ms=4.5,
        )
    axis.axhline(100 * result["tolerances"]["pupil_mapping_relative"], color=FAIL, lw=1.0)
    axis.axvspan(0, 1000, color=GREY, alpha=0.10, lw=0)
    axis.set_xlabel("source towards the objective (µm); shaded: 0 to 1000 µm depth")
    axis.set_ylabel("worst pupil position error (% of f NA)")
    axis.set_title("Ray mapping through focus", fontsize=9)
    axis.legend(fontsize=7.2, frameon=False, loc="upper left")
    panel_label(axis, "a")
    axis = axes[0, 1]
    for height in heights:
        chosen = sorted(
            (s for s in sources if s["height_mm"] == height), key=lambda s: s["axial_offset_mm"]
        )
        offsets = [1000 * s["axial_offset_mm"] for s in chosen]
        axis.plot(
            offsets,
            [s["real_relative_to_real_on_axis"] for s in chosen],
            "o-",
            color=colours[height],
            ms=4.5,
        )
        axis.plot(
            offsets,
            [s["virtual_calibrated_falloff_relative_to_real_on_axis"] for s in chosen],
            "x:",
            color=colours[height],
            ms=6,
        )
    axis.axhline(1.0, color=BLUE, lw=0.9, ls="--")
    axis.text(-480, 1.015, "aplanatic, no field limit: 1 everywhere", color=BLUE, fontsize=7.5)
    axis.axvspan(0, 1000, color=GREY, alpha=0.10, lw=0)
    axis.set_xlabel("source towards the objective (µm)")
    axis.set_ylabel("accepted light / real, on axis in focus")
    axis.set_title("Accepted light (o: real; x: FieldFalloff calibrated in focus)", fontsize=9)
    axis.set_ylim(0, 1.12)
    panel_label(axis, "b")
    return save(figure, "through_focus")


def cousa_figure() -> Path:
    """Section 6 and 8: the datasheet-only aplanat against the Cousa black box."""
    result = read_result("cousa")
    tolerance = result["tolerances"]
    nominal = 3.0
    fields = result["fields"]
    angles = np.array([f["field_deg"] for f in fields])
    figure, axes = axes_grid(1, 3, width=4.8, height=3.7)
    axis = axes[0, 0]
    axis.plot(
        angles,
        [100 * f["pupil_mapping"]["max_error_over_f_na"] for f in fields],
        "o-",
        color=BLUE,
        ms=4.5,
    )
    axis.axhline(100 * tolerance["pupil_mapping_relative"], color=FAIL, lw=1.0)
    axis.text(
        0.1,
        100 * tolerance["pupil_mapping_relative"] * 1.04,
        "tolerance 1 %",
        color=FAIL,
        fontsize=8,
    )
    axis.set_ylabel("worst pupil position error (% of f NA)")
    axis.set_title("Pupil mapping", fontsize=9)
    panel_label(axis, "a")
    axis = axes[0, 1]
    axis.plot(
        angles, [f["rms_difference_from_box_waves"] for f in fields], "o-", color=BLUE, ms=4.5
    )
    axis.axhline(tolerance["marechal_rms_waves"], color=FAIL, lw=1.0)
    axis.text(0.1, tolerance["marechal_rms_waves"] * 1.08, "1/14 wave", color=FAIL, fontsize=8)
    axis.set_ylabel("RMS wavefront of the box at its focus (waves)")
    axis.set_title("The box's residual (the aplanat's is 0)", fontsize=9)
    panel_label(axis, "b")
    axis = axes[0, 2]
    acceptance = result["acceptance"]
    degrees = acceptance["field_deg"]
    axis.plot(degrees, acceptance["shares"]["box"], "ko-", ms=4, label="Cousa box (surrogate)")
    axis.plot(
        degrees,
        acceptance["shares"]["virtual_no_field_limit"],
        "-",
        color=BLUE,
        label="aplanatic, no field limit",
    )
    axis.plot(
        degrees,
        acceptance["shares"]["virtual_datasheet_front_aperture"],
        "--",
        color=ORANGE,
        label="datasheet-sized front aperture",
    )
    axis.set_ylim(0.8, 1.05)
    axis.set_ylabel("accepted share of the NA cone")
    axis.set_title("Field acceptance", fontsize=9)
    axis.legend(fontsize=7, frameon=False, loc="lower left")
    panel_label(axis, "c")
    for axis in axes[0]:
        axis.axvspan(nominal, max(degrees) + 0.3, color=AMBER, alpha=0.18, lw=0)
        axis.set_xlabel("field angle (deg)")
        axis.set_xlim(-0.2, max(degrees) + 0.2)
    axes[0, 0].text(
        3.1,
        axes[0, 0].get_ylim()[1] * 0.04,
        "pending Zemax\n(surrogate only)",
        fontsize=7.5,
        color="#8a5a00",
        va="bottom",
    )
    return save(figure, "cousa")


def dll_figure() -> Path:
    """Section 7: the two conventions of the pupil position, and how well each fits the real
    objectives."""
    result = read_result("dll")
    example = result["convention_example"]
    figure, axes = axes_grid(1, 3, width=5.2, height=4.2)
    axis = axes[0, 0]
    radius = example["sphere_radius_mm"]
    start = example["start_yz"]
    hit = example["dll_sphere_point_yz"]
    exit_point = example["raycrafter_exit_point_yz"]
    sphere_point = example["raycrafter_sphere_point_yz"]
    pupil_z = example["pupil_plane_z_mm"]
    beam = example["beam_direction_yz"]  # (y, z) components of the collimated beam
    angles = np.radians(np.linspace(-62, 62, 200))
    # (z, y) drawn: z across, y up
    axis.plot(radius * np.cos(angles), radius * np.sin(angles), ":", color=GREY, lw=1.1)
    axis.plot(
        start[0] * 0 + radius * np.cos(angles),
        start[0] + radius * np.sin(angles),
        ":",
        color=BLUE,
        lw=1.1,
    )
    axis.axvline(radius, color=GREY, lw=0.8)
    axis.axvline(pupil_z, color=INK, lw=1.0)
    axis.text(
        pupil_z - 0.3, 15.0, "back aperture plane", rotation=90, fontsize=8, va="top", ha="right"
    )
    axis.text(
        radius - 0.3,
        15.0,
        "principal plane",
        rotation=90,
        fontsize=8,
        va="top",
        ha="right",
        color=GREY,
    )
    axis.plot([0], [0], "ko", ms=4)
    axis.text(-0.6, -0.2, "on-axis focus", ha="right", va="center", fontsize=7.5)
    axis.plot([0], [start[0]], "o", color=BLUE, ms=4)
    axis.text(-0.6, start[0], "object point", ha="right", va="center", fontsize=7.5, color=BLUE)
    # the ray, up to the DLL's sphere point
    axis.plot([0, hit[1]], [start[0], hit[0]], "-", color=INK, lw=1.2)
    # DLL: refracts at H, beam runs on from H
    scale = (pupil_z - hit[1]) / beam[1]
    axis.plot([hit[1], pupil_z], [hit[0], hit[0] + beam[0] * scale], "-", color=ORANGE, lw=1.5)
    axis.plot([hit[1]], [hit[0]], "o", color=ORANGE, ms=5)
    # RayCrafter: refracts where it meets the sphere about the object point, beam runs on from
    # the principal plane at the same height
    axis.plot([0, sphere_point[1]], [start[0], sphere_point[0]], "-", color=INK, lw=0.0)
    scale = (pupil_z - radius) / beam[1]
    axis.plot(
        [radius, pupil_z], [exit_point[0], exit_point[0] + beam[0] * scale], "-", color=BLUE, lw=1.5
    )
    axis.plot([sphere_point[1]], [sphere_point[0]], "s", color=BLUE, ms=4, mfc="white")
    axis.plot([radius], [exit_point[0]], "o", color=BLUE, ms=5)
    axis.plot([sphere_point[1], radius], [sphere_point[0], exit_point[0]], ":", color=BLUE, lw=1.0)
    axis.plot([pupil_z], [example["dll_pupil_position_mm"]], "o", color=ORANGE, ms=6)
    axis.plot([pupil_z], [example["raycrafter_pupil_position_mm"]], "o", color=BLUE, ms=6)
    axis.annotate(
        "",
        xy=(pupil_z + 0.5, example["raycrafter_pupil_position_mm"]),
        xytext=(pupil_z + 0.5, example["dll_pupil_position_mm"]),
        arrowprops={"arrowstyle": "<->", "color": INK},
    )
    axis.text(
        pupil_z + 1.3,
        (example["raycrafter_pupil_position_mm"] + example["dll_pupil_position_mm"]) / 2,
        f"{example['difference_mm']:.2f} mm",
        fontsize=8,
        va="center",
    )
    axis.text(hit[1] + 0.6, hit[0] - 3.3, "DLL", color=ORANGE, fontsize=9, fontweight="bold")
    axis.text(
        radius + 1.0, exit_point[0] + 2.3, "RayCrafter", color=BLUE, fontsize=9, fontweight="bold"
    )
    axis.set_aspect("equal")
    axis.set_xlim(-7, pupil_z + 7)
    axis.set_ylim(-9.5, 15.5)
    axis.set_xlabel("along the axis (mm)")
    axis.set_ylabel("height (mm)")
    axis.set_title(
        f"One ray, field exaggerated to {example['field_mm']:g} mm (schematic)", fontsize=9
    )
    panel_label(axis, "a")
    # (b) position error against field, with the explained terms
    axis = axes[0, 1]
    for colour, (key, system) in zip(COLOURS, result["systems"].items(), strict=False):
        height = [f["height_mm"] for f in system["fields"]]
        axis.plot(
            height,
            [100 * f["position_error_max_over_f_na"] for f in system["fields"]],
            "o-",
            color=colour,
            ms=4,
            label=system["label"].split(" (")[0],
        )
        axis.plot(
            height,
            [100 * f["position_error_beyond_both_terms_max_over_f_na"] for f in system["fields"]],
            "x",
            color=colour,
            ms=5,
        )
    axis.axhline(100 * result["tolerances"]["pupil_mapping_relative"], color=FAIL, lw=1.0)
    axis.set_xlabel("object height (mm)")
    axis.set_ylabel("worst pupil position difference (% of f NA)")
    axis.set_title("DLL against RayCrafter (x: left after the two terms)", fontsize=9)
    axis.legend(fontsize=6.5, frameon=False, loc="upper left")
    panel_label(axis, "b")
    # (c) which convention the real objectives follow
    axis = axes[0, 2]
    patents = read_result("patents")["objectives"]
    keys = list(patents)
    positions = np.arange(len(keys))
    for offset, (name, colour, label) in enumerate(
        (
            ("max_error_over_f_na", BLUE, "RayCrafter's mapping"),
            ("two_sphere_rule_max_error_over_f_na", ORANGE, "the DLL's two-sphere rule"),
        )
    ):
        values = [100 * patents[k]["fields"][-1]["pupil_mapping"][name] for k in keys]
        axis.bar(positions + (offset - 0.5) * 0.38, values, 0.38, color=colour, label=label)
    axis.axhline(100 * result["tolerances"]["pupil_mapping_relative"], color=FAIL, lw=1.0)
    axis.set_xticks(positions)
    axis.set_xticklabels(
        [SHORT_NAMES[k].split("/")[0].replace("Olympus ", "").replace(" ", "\n") for k in keys],
        fontsize=8,
    )
    axis.set_ylabel("error against the real objective, field edge (% of f NA)")
    axis.set_title("Which rule the real objectives follow", fontsize=9)
    axis.legend(fontsize=7.5, frameon=False, loc="upper right")
    panel_label(axis, "c")
    return save(figure, "dll")


def main() -> None:
    """Draw this module's figures."""
    for function in (
        patents_figure,
        acceptance_figure,
        delivered_figure,
        through_focus_figure,
        cousa_figure,
        dll_figure,
    ):
        print(function())


if __name__ == "__main__":
    main()
