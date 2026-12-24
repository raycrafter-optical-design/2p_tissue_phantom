"""The tables (``fig5b.md``) and the plot (``fig5b.png``) of ``z3_fig5b`` (issue #100).

Every number is read from ``fig5b.json``; ``z3_fig5b --report-only`` writes both again from it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.zemax import z3_fig5b as analysis

# The circles of the T1 table: theta_f 0, the paper's two apertures, and the end of its axis
T1_ANGLES_DEG = (0.0, 2.9, 10.14, 18.0)
PLOT_STYLES = {
    analysis.SEQUENTIAL: ("C0", "o", "Zemax, imaging path only (sequential rule)"),
    analysis.IN_OBA: ("C3", "-", "Zemax, every ray through the Ø17.1 OBA (clear rims)"),
    analysis.IN_LARGEST_LENS: ("C1", "--", "Zemax, every ray within the largest lens (Ø19.8)"),
    analysis.ANYWHERE: ("C7", ":", "Zemax, every ray at any radius"),
}


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(row) + " |" for row in rows] + [""]


def _with_error(value: float, error: float) -> str:
    return f"{100 * value:.2f} ± {100 * error:.2f}"


def _joined(values: list[float]) -> str:
    return " / ".join(f"{value:.1f}" for value in values)


def _gain(found: dict[str, float]) -> str:
    return f"{found['points']:.1f} ({found['relative_percent']:.0f} %)"


def _at_angles(results: dict, curve: dict) -> list[str]:
    """A curve at the circles nearest T1_ANGLES_DEG, with its standard error."""
    theta = np.asarray(results["theta_f_deg"])
    rows = [int(np.argmin(np.abs(theta - angle))) for angle in T1_ANGLES_DEG]
    return [_with_error(curve["share_of_oba"][row], curve["se"][row]) for row in rows]


def _curve_gain(results: dict, curve: dict) -> str:
    """The Ø23 to Ø38 gain of a curve."""
    diameters = np.asarray(results["diameters_mm"])
    shares = [
        curve["share_of_oba"][int(np.flatnonzero(np.isclose(diameters, each))[0])]
        for each in (analysis.APERTURE_23_MM, analysis.APERTURE_38_MM)
    ]
    return _gain(analysis.gains(*shares))


FIRST_EVENTS = {
    "annulus": "through (or off) the flat glass annulus of a lens face",
    "edge": "totally reflected at a lens's polished cylinder",
    "beside": "travelled beside a lens",
    "other": "other",
}


def _first_event_line(what: str, light: dict[str, Any], source_w: float) -> str:
    """The off-path light by its first event, with the three largest annuli."""
    events = ", ".join(
        f"{FIRST_EVENTS[kind]} {100 * share:.1f} %"
        for kind, share in light["share_by_first_event"].items()
    )
    faces = sorted(light["annulus_share_by_face"].items(), key=lambda item: -item[1])[:3]
    return (
        f"- {what}: {100 * light['power_w'] / source_w:.2f} % of the emitted light "
        f"({light['rays']} rays). By the first thing they did that an imaged ray does not: "
        f"{events}. Largest annuli: "
        + ", ".join(f"{name} {100 * share:.1f} %" for name, share in faces)
        + "."
    )


def _rim_lines(results: dict, entry: dict) -> list[str]:
    """The variants without the light that used the rims, and the cut's diameter."""

    def cells(curve: dict) -> list[str]:
        return [
            _with_error(curve["oba_share_of_emitted"], curve["oba_share_se"]),
            *(_with_error(v, e) for v, e in zip(curve["share_of_oba"], curve["se"], strict=True)),
        ]

    header = ["OBA, % of emitted", "in Ø17.1", "in Ø23", "in Ø38"]
    variants = entry["rim_variants_17_1_23_38"]
    return [
        "Every ray through the Ø17.1 OBA, less the rays that ever did what is blocked:",
        "",
        *_table(
            ["Kept", *header],
            [[text, *cells(variants[name])] for name, text in results["rim_variants"].items()],
        ),
        "Every ray inside another circle at the OBA's plane (rims clear):",
        "",
        *_table(
            ["Cut (mm)", *header],
            [[f"Ø{row['cut_diameter_mm']:g}", *cells(row)] for row in entry["cut_at_oba_plane"]],
        ),
    ]


def _t1_lines(results: dict) -> list[str]:
    lines = [
        "## T1: light that does not follow the imaging path (l_s 97.9 µm only)",
        "",
        "Percent of the light crossing the OBA's plane that is inside each circle at the "
        "dichroic's plane, ± 1 SE.",
        "",
    ]
    for entry in results["t1"]:
        ours, files = entry["raycrafter_no_fresnel"], entry["files"]
        off_path = entry["off_path"]
        source_w = off_path["source_power_w"]
        paper = [f"{point['share_percent']:g}" for point in entry["paper_digitised"]]
        rows = [
            ["Paper (**digitised**)", "", *paper, ""],
            [
                "RayCrafter (no Fresnel)",
                f"{100 * ours['oba_share_of_emitted']:.2f}",
                *_at_angles(results, ours),
                _curve_gain(results, ours),
            ],
        ]
        for name, curve in entry["curves"].items():
            rows.append(
                [
                    f"Zemax: {results['populations'][name]}",
                    _with_error(curve["oba_share_of_emitted"], curve["oba_share_se"]),
                    *_at_angles(results, curve),
                    _curve_gain(results, curve),
                ]
            )
        lines += [f"### z {entry['depth_um']} µm", ""]
        lines += _table(
            [
                "Rays",
                "OBA, % of emitted",
                "θ_f 0° (Ø17.1)",
                "2.9° (Ø23)",
                "10° (Ø38)",
                "18°",
                "Ø23 to Ø38: points (relative)",
            ],
            rows,
        )
        check = entry["sequential_against_raycrafter"]
        lines += [
            f"- **Zemax's sequential rays against RayCrafter: {check['verdict']}** "
            f"(tolerance max(4 SE, 0.5 points) at each of {check['circles']} circles of one "
            "cumulative curve from one Zemax seed, so not independent tests); worst difference "
            f"{check['worst_difference_points']:+.2f} points (combined SE "
            f"{check['combined_se_there_points']:.2f}) at Ø{check['worst_at_diameter_mm']:g}; "
            f"at most {check['most_sigmas']:.1f} SE.",
            _first_event_line(
                "Light through the Ø17.1 that is off the imaging path", off_path["in_oba"], source_w
            ),
            _first_event_line("The part of it outside Ø38", off_path["in_oba_beyond_38"], source_w),
            f"- Files: {files['rays_saved']} of {files['rays_launched']} rays saved (filter "
            f"`{files['zrd_filter']}`), {files['rays_through_front_lens']} of them through the "
            f"front lens; {files['rays_crossing_oba_plane']} cross the OBA's plane going up "
            f"({files['of_which_left_the_scene']} of these then leave the scene). On the whole "
            "image plane Zemax's own detector, which no filter touches, has "
            f"{100 * files['image_plane_share_on_zemax_detector']:.3f} % of the emitted light and "
            f"the saved rays {100 * files['image_plane_share_in_files']:.3f} %. The water's top "
            f"was {files['water_top']} outside the front lens.",
            "",
            *_rim_lines(results, entry),
        ]
    return lines


def _t2_lines(results: dict) -> list[str]:
    rows = [
        [
            str(row["l_s_nominal_um"]),
            str(row["depth_um"]),
            f"{row['back_aperture_mm']:g}",
            f"{100 * row['oba_share_of_emitted']:.2f}",
            *(_with_error(v, e) for v, e in zip(row["share_17_1_23_38"], row["se"], strict=True)),
        ]
        for row in results["t2"]
    ]
    header = ["l_s (µm)", "z (µm)", "Back aperture (mm)", "OBA, % of emitted"]
    return [
        "## T2: a larger back aperture (RayCrafter, sensitivity only)",
        "",
        "The last lens is Ø17.5, but its rim is in front of the aperture's plane, so spreading light "
        "gains until about Ø20, where the lens itself is the limit. Percent of the OBA's light.",
        "",
        *_table([*header, "in Ø17.1", "in Ø23", "in Ø38"], rows),
    ]


def _t3_lines(results: dict) -> list[str]:
    reading_keys = (
        "paper_digitised",
        "from_oba_edge",
        "from_axis",
        "ray_angle",
        "paper_normalised_to_18",
        "from_oba_edge_normalised_to_18",
    )
    readings, texts = [], []
    for row in results["t3"]:
        where = [str(row["l_s_nominal_um"]), str(row["depth_um"])]
        readings.append(where + [_joined(row[key]) for key in reading_keys])
        text = "about 5 %" if row["depth_um"] == 0 else "20-32 %, depending on l_s"
        gain_keys = ("raycrafter_23_to_38", "digitised_23_to_38", "digitised_oba_to_38")
        texts.append([*where, text, *(_gain(row[key]) for key in gain_keys)])
    checks = []
    for row in results["t3_text"]:
        text = row["text_percent"]
        angles = [
            "none" if row[key] is None else f"{row[key]:.1f}°"
            for key in ("angle_if_relative_deg", "angle_if_points_deg")
        ]
        diameter = row["oba_diameter_if_relative_mm"]
        checks.append(
            [
                str(row["l_s_nominal_um"]),
                str(row["depth_um"]),
                f"{text:g}",
                *(
                    f"{row[who][unit] - text:+.1f}"
                    for unit in ("relative_percent", "points")
                    for who in ("raycrafter", "digitised")
                ),
                *angles,
                "none" if diameter is None else f"Ø{diameter:.1f}",
            ]
        )
    return [
        "## T3: another reading of the axis or of the normalisation",
        "",
        "Percent at the digitised angles (0 / 2.9 / 10 / 18°). θ_f from the axis, or as the ray's "
        "own angle, must give 0 at 0°, where the paper has 56-92 %: neither is the paper's axis.",
        "",
        *_table(
            [
                "l_s (µm)",
                "z (µm)",
                "Paper (**digitised**)",
                "RayCrafter, θ_f from the OBA's edge",
                "θ_f from the axis",
                "θ_f as the ray's angle",
                "Paper / its 18° value",
                "RayCrafter / its 18° value",
            ],
            readings,
        ),
        "The gain of Ø38 over Ø23 in the paper's **text**, which does not depend on our "
        "digitising: points (relative).",
        "",
        *_table(
            [
                "l_s (µm)",
                "z (µm)",
                "Text",
                "RayCrafter Ø23 to Ø38",
                "Digitised 2.9° to 10°",
                "Digitised 0° to 10°",
            ],
            texts,
        ),
        "Against the text, with its gain taken as relative and as points. At depth the text gives "
        "only a range; its 32 % is put at l_s 50 and its 20 % at l_s 100 (inferred). The last "
        "three columns say where the digitised curve would have to be read for Ø23 to agree with "
        "the text (straight lines between the digitised points), and the OBA that would put Ø23 "
        "there. The figure prints the Ø23 line at about 2.9°, so none of these readings is shown "
        "to be right.",
        "",
        *_table(
            [
                "l_s (µm)",
                "z (µm)",
                "Text",
                "RayCrafter − text, relative",
                "Digitised − text, relative",
                "RayCrafter − text, points",
                "Digitised − text, points",
                "Ø23 read at, relative",
                "Ø23 read at, points",
                "OBA for that angle, relative",
            ],
            checks,
        ),
    ]


def _t4_lines(results: dict) -> list[str]:
    rows = [
        [
            f"{row['focus']} (`{row['from']}`)",
            str(row["l_s_nominal_um"]),
            str(row["depth_um"]),
            *(_with_error(v, e) for v, e in zip(row["share_17_1_23_38"], row["se"], strict=True)),
        ]
        for row in results["t4"]
    ]
    return [
        "## T4: the focus (RayCrafter, committed WP5 results)",
        "",
        *_table(["Focus", "l_s (µm)", "z (µm)", "in Ø17.1", "in Ø23", "in Ø38"], rows),
    ]


def _conclusion(results: dict) -> list[str]:
    """What the deep run shows, and its limits, with the numbers from the results."""
    deep = next(entry for entry in results["t1"] if entry["depth_um"] == 1000)
    in_38 = {
        name: 100 * curve["share_of_oba"][2]
        for name, curve in deep["rim_variants_17_1_23_38"].items()
    }
    near = [
        100 * row["share_of_oba"][2]
        for row in deep["cut_at_oba_plane"]
        if row["cut_diameter_mm"] <= 21
    ]
    paper = next(p for p in deep["paper_digitised"] if p["theta_f_deg"] == 10.0)
    return [
        f"**Result (l_s {deep['l_s_um']:g} µm, 1000 µm).** Clear, unblackened lens rims in our model "
        f"of the objective can make a tail of the paper's size: {in_38['everything']:.1f} % of all "
        f"the light through the OBA is inside Ø38 (paper {paper['share_percent']:g} %). With the "
        f"rims blocked it is {in_38['no_rims']:.1f} %, and {in_38['imaging_path']:.1f} % on the "
        "imaging path alone. A real objective's rims are blackened or mounted, and whether the "
        "paper's model had clear rims is unknown, so the cause of the three failing checks is "
        "**not demonstrated**.",
        "",
        "**Limits.**",
        "",
        "- **The lens rims decide T1.** The scene's rims (flat annuli and cylinders outside the "
        "clear radii) are clear glass, with each edge at the larger clear radius of the lens's two "
        "faces. Both are our choices, not the patent's or the paper's. The errors in the tables "
        f"are statistical only; the treatment of the rims moves Ø38 from {in_38['everything']:.0f} "
        f"to {in_38['no_rims']:.0f} %.",
        f"- A barrel would change little (without light beside a lens: {in_38['not_beside']:.1f} %), "
        f"and so would another cut at the OBA's plane (Ø13 to Ø21: {min(near):.1f} to {max(near):.1f} %).",
        "- The scene has total reflection but no partial reflections (ghosts).",
        "- Its water is absorbing outside the front lens, so the flat annulus around that lens "
        "(#34) is not tested.",
        "- T1 covers l_s 97.9 µm only, from one seed; l_s 50 and 75 are in `lengths.md` (#111).",
        "",
    ]


def markdown(results: dict[str, Any]) -> str:
    """The report."""
    lines = [
        "# Fig. 5b's wide-angle tail (#100)",
        "",
        "Written by `python -m phantom_tools.zemax.z3_fig5b` from `fig5b.json` (RayCrafter "
        f"{results['raycrafter_pin'][:7]}). Paper values are **digitised** (±1-2 points). Not a "
        "verdict on any WP5 check.",
        "",
        *_conclusion(results),
        *_t1_lines(results),
        *_t2_lines(results),
        *_t3_lines(results),
        *_t4_lines(results),
    ]
    return "\n".join(lines).rstrip() + "\n"


def plot(results: dict[str, Any], path: Path) -> Path:
    """Fig. 5b at both depths: the paper, RayCrafter and Zemax's populations."""
    import matplotlib  # noqa: PLC0415

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    theta = np.asarray(results["theta_f_deg"])
    figure, panels = plt.subplots(1, len(results["t1"]), figsize=(11, 5), sharey=True)
    for axes, entry in zip(panels, results["t1"], strict=True):
        ours = 100 * np.asarray(entry["raycrafter_no_fresnel"]["share_of_oba"])
        axes.plot(theta, ours, "-", color="C0", label="RayCrafter (no Fresnel)")
        for name, (colour, style, label) in PLOT_STYLES.items():
            shares = 100 * np.asarray(entry["curves"][name]["share_of_oba"])
            every = 4 if style == "o" else 1
            axes.plot(
                theta[::every], shares[::every], style, color=colour, label=label, markersize=4
            )
        circles = (17.1, analysis.APERTURE_23_MM, analysis.APERTURE_38_MM)
        axes.plot(
            np.interp(circles, results["diameters_mm"], theta),
            100 * np.asarray(entry["rim_variants_17_1_23_38"]["no_rims"]["share_of_oba"]),
            "D",
            color="C2",
            markersize=6,
            markerfacecolor="none",
            label="Zemax, through the Ø17.1 OBA, black rims",
        )
        points = entry["paper_digitised"]
        axes.errorbar(
            [point["theta_f_deg"] for point in points],
            [point["share_percent"] for point in points],
            yerr=2,
            fmt="s",
            color="black",
            markerfacecolor="white",
            capsize=3,
            label="Paper, l_s 100 (digitised, ±2)",
        )
        for diameter in (analysis.APERTURE_23_MM, analysis.APERTURE_38_MM):
            angle = float(np.interp(diameter, results["diameters_mm"], theta))
            axes.axvline(angle, color="0.7", linewidth=0.8)
            axes.text(angle + 0.2, 26.5, f"Ø{diameter:g}", fontsize=8, color="0.4")
        axes.set_title(f"z = {entry['depth_um']} µm")
        axes.set_xlabel("θ_f (degrees)")
        axes.set_xlim(-0.5, 18.5)
        axes.set_ylim(25, 102)
        axes.grid(alpha=0.25)
    panels[0].set_ylabel("% of the light at the OBA's plane")
    figure.legend(
        *panels[0].get_legend_handles_labels(),
        fontsize=8,
        loc="lower center",
        ncol=3,
        frameon=False,
    )
    largest = max(max(curve["se"]) for e in results["t1"] for curve in e["curves"].values())
    figure.suptitle(
        f"Fig. 5b, l_s {results['t1'][0]['l_s_um']:g} µm "
        f"(Zemax's standard errors: at most {100 * largest:.2f} points)"
    )
    figure.tight_layout(rect=(0, 0.11, 1, 1))
    figure.savefig(path, dpi=130)
    plt.close(figure)
    return path


def write(results: dict[str, Any], folder: Path) -> list[Path]:
    """Write ``fig5b.md`` and ``fig5b.png`` into ``folder``; return them."""
    report = folder / "fig5b.md"
    report.write_text(markdown(results), encoding="utf-8")
    return [report, plot(results, folder / "fig5b.png")]
