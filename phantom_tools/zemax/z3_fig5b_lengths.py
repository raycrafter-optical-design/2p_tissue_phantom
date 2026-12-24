"""Fig. 5b's tail at the paper's three scattering lengths, from Z3's saved Zemax rays (#111).

``z3_fig5b.py`` (#100) found, at l_s 97.9 µm, that light leaving the imaging path inside the
objective gives a tail of the paper's size inside the Ø38 circle. This repeats its rim variants
at l_s 48.95 and 73.43 µm (Rob's runs of 2026-12-24, sets ``full_ls50`` and ``full_ls75``), at
both of Fig. 5b's depths, and sets all three lengths beside the paper's digitised values.

#111's criterion: the rims explain the figure only if one treatment of them matches the paper at
every circle, both depths and all three lengths. ``criterion`` counts that; no treatment meets it.

It reads the ray files (``rays.npz``, ``segments.npz``), which are in Dropbox and not in git, and
writes ``comparison/fig5b/lengths.json`` and ``lengths.md``::

    uv run python -m phantom_tools.zemax.z3_fig5b_lengths <.../Zemax_reference_output>
    uv run python -m phantom_tools.zemax.z3_fig5b_lengths --report-only

The model traced has no surface losses and a Ø5 round photocathode; neither matters at the plane
behind the objective where Fig. 5b is taken. The rims' shape (flat annuli, cylinders) and their
being clear glass are this project's choices: neither the patent nor the paper gives them.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.zemax import z3_fig5b
from phantom_tools.zemax import z3_layout as layout

DEPTHS_UM = z3_fig5b.DEPTHS_UM
# The paper's nominal l_s -> the Z3 set that holds its rays
SETS = {50: "full_ls50", 75: "full_ls75", 100: "full"}
# The paper's digitised angles (theta_f, degrees) that are compared. 18 degrees is the far end of
# the paper's plateau: the light beyond it is the tail.
ANGLES_DEG = (0.0, 2.9, 10.0, 18.0)
# The paper's apertures behind its digitised angles: the back aperture, Ø23 and Ø38 (its 2.9 and
# 10 degrees are these, rounded). 18 degrees has no aperture: its circle is computed.
APERTURE_MM = {0.0: 17.1, 2.9: z3_fig5b.APERTURE_23_MM, 10.0: z3_fig5b.APERTURE_38_MM}
# What the rims do -> (the population of ``zemax_fig_5b``'s curves, the label)
TREATMENTS = {
    "clear_rims": (z3_fig5b.IN_OBA, "clear glass rims (every ray inside the Ø17.1 back aperture)"),
    "imaging_path": (z3_fig5b.SEQUENTIAL, "imaging path only (as RayCrafter traces)"),
}
TOLERANCE_POINTS = 3.0  # WP5's tolerance for Fig. 5b
OUTPUT_FOLDER = z3_fig5b.OUTPUT_FOLDER


def collect(reference_root: Path) -> list[dict[str, Any]]:
    """Zemax's curves for each scattering length and depth, with the paper's digitised values."""
    from reproduction import reproduce_zinter_levene as reproduce  # noqa: PLC0415

    diameters = np.array(reproduce.FIG_5B_DIAMETERS_MM)
    found = []
    for nominal, run_set in SETS.items():
        for depth in DEPTHS_UM:
            folder = (
                reference_root / run_set / layout.GridPoint(z3_fig5b.CONFIGURATION, depth).folder
            )
            entry = z3_fig5b.zemax_fig_5b(folder, diameters)
            found.append(
                {
                    "nominal_l_s_um": nominal,
                    "l_s_um": entry["l_s_um"],
                    "depth_um": depth,
                    "set": run_set,
                    "diameters_mm": diameters.tolist(),
                    "curves": {name: entry["curves"][name] for name, _ in TREATMENTS.values()},
                    "rim_variants_17_1_23_38": entry["rim_variants_17_1_23_38"],
                    "paper_digitised": z3_fig5b.paper_curve(depth, nominal),
                }
            )
    return found


def table_rows(found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per scattering length, depth, treatment of the rims and digitised angle: Zemax's
    share of the treatment's back-aperture light inside the circle (read at the nearest circle
    traced), the paper's, the difference, and whether it is within WP5's tolerance."""
    oba_radius_mm, distance_mm = z3_fig5b.fig_5b_definition()
    rows = []
    for entry in found:
        paper = {point["theta_f_deg"]: point["share_percent"] for point in entry["paper_digitised"]}
        diameters = np.asarray(entry["diameters_mm"])
        for treatment, (population, _label) in TREATMENTS.items():
            curve = entry["curves"][population]
            for angle_deg in ANGLES_DEG:
                wanted_mm = APERTURE_MM.get(
                    angle_deg, z3_fig5b.diameter_mm(angle_deg, oba_radius_mm, distance_mm)
                )
                index = int(np.argmin(np.abs(diameters - wanted_mm)))
                share = 100.0 * curve["share_of_oba"][index]
                rows.append(
                    {
                        "nominal_l_s_um": entry["nominal_l_s_um"],
                        "l_s_um": entry["l_s_um"],
                        "depth_um": entry["depth_um"],
                        "treatment": treatment,
                        "theta_f_deg": angle_deg,
                        "diameter_mm": float(diameters[index]),
                        "back_aperture_percent_of_emitted": 100.0 * curve["oba_share_of_emitted"],
                        "zemax_percent": share,
                        "standard_error_points": 100.0 * curve["se"][index],
                        "paper_percent": paper[angle_deg],
                        "difference_points": share - paper[angle_deg],
                        "within_tolerance": abs(share - paper[angle_deg]) <= TOLERANCE_POINTS,
                    }
                )
    return rows


def criterion(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """#111's criterion for each treatment: how many of its rows are within tolerance, and its
    worst difference. A treatment explains Fig. 5b only if every row is within."""
    summary = {}
    for treatment in TREATMENTS:
        own = [row for row in rows if row["treatment"] == treatment]
        worst = max(own, key=lambda row: abs(row["difference_points"]))
        summary[treatment] = {
            "within": sum(row["within_tolerance"] for row in own),
            "rows": len(own),
            "meets_criterion": all(row["within_tolerance"] for row in own),
            "worst_difference_points": worst["difference_points"],
            "worst_at": f"l_s {worst['nominal_l_s_um']}, {worst['depth_um']} µm, "
            f"Ø{worst['diameter_mm']:g}",
        }
    return summary


def paper_back_aperture(depth_um: int) -> float:
    """The paper's digitised share of the emitted light at the back aperture (Fig. 6b, l_s 100)."""
    from phantom_tools.paper import load_digitised  # noqa: PLC0415

    entry = next(
        each
        for each in load_digitised()["figures"]
        if each["figure"] == "6b" and each["place"] == "OBA"
    )
    return next(point["y"] for point in entry["points"] if point["x"] == depth_um)


def markdown(rows: list[dict[str, Any]], variants: list[dict[str, Any]] | None = None) -> str:
    """The criterion's outcome, then the rows as a table, then (``variants``, from
    ``variant_counts``) every rim variant's count; paper values labelled digitised."""
    lines = [
        "# Fig. 5b at three scattering lengths and two depths: Zemax's rays, by what the "
        "objective's rims do (#111)",
        "",
        "**No treatment of the rims matches the paper at every circle, depth and scattering "
        "length, which is #111's criterion for an explanation. Not a verdict: the Fig. 5b checks "
        "stand as they are.**",
        "",
    ]
    for treatment, summary in criterion(rows).items():
        lines.append(
            f"- {TREATMENTS[treatment][1]}: {summary['within']} of {summary['rows']} points within "
            f"±{TOLERANCE_POINTS:g}; worst {summary['worst_difference_points']:+.1f} points "
            f"({summary['worst_at']})."
        )
    lines += [
        "",
        "Zemax: share of the treatment's own back-aperture light that is inside each circle "
        "58.45 mm behind the back aperture (percent). The denominator differs between treatments: "
        '"Back aperture" is its size, in percent of the emitted light (the paper\'s digitised '
        f"Fig. 6b has {paper_back_aperture(0):g} % at the surface and "
        f"{paper_back_aperture(1000):g} % at 1000 µm for l_s 100, with its coatings; this "
        "model has no surface losses). Paper values are **digitised** (±2 points); at the surface "
        "the paper gives one curve for all three lengths. l_s is the paper's nominal value; the "
        "traced values are 48.95, 73.43 and 97.9 µm. 500 000 rays a run, one seed. The rims' shape "
        "and clear glass are this project's choices, not the patent's or the paper's.",
        "",
        "| l_s (µm) | Depth (µm) | Rims | θ_f | Circle | Back aperture | Zemax | SE | "
        "Paper (digitised) | Zemax − paper | Within |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['nominal_l_s_um']} | {row['depth_um']} | {TREATMENTS[row['treatment']][1]} | "
            f"{row['theta_f_deg']:g}° | Ø{row['diameter_mm']:g} | "
            f"{row['back_aperture_percent_of_emitted']:.1f} | {row['zemax_percent']:.1f} | "
            f"{row['standard_error_points']:.1f} | {row['paper_percent']:g} | "
            f"{row['difference_points']:+.1f} | {'yes' if row['within_tolerance'] else 'no'} |"
        )
    lines += [
        "",
        "θ_f 2.9° and 10° are the paper's rounded labels for its Ø23 and Ø38 apertures (10° is "
        "10.14°); 18° has no aperture, and is read at the nearest circle traced. A point at the "
        f"edge of ±{TOLERANCE_POINTS:g} (l_s 75 at 18°, clear rims) counts as within by less than "
        "its standard error.",
    ]
    if variants:
        lines += [
            "",
            "## Every rim variant of #100, at the three apertures",
            "",
            "Points within tolerance over Ø17.1, Ø23 and Ø38, both depths and the three lengths. "
            "None has all of them.",
            "",
            "| Rims | Within | Worst difference (points) |",
            "|---|---|---|",
        ]
        lines += [
            f"| {each['label']} | {each['within']} of {each['points']} | "
            f"{each['worst_difference_points']:+.1f} |"
            for each in variants
        ]
    return "\n".join(lines) + "\n"


def variant_counts(found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """#111's criterion for each of #100's rim variants, at the three apertures they are computed
    for: points within tolerance, and the worst difference from the paper's digitised value."""
    counts = []
    for variant, label in z3_fig5b.RIM_VARIANTS.items():
        differences = []
        for entry in found:
            paper = {p["theta_f_deg"]: p["share_percent"] for p in entry["paper_digitised"]}
            shares = entry["rim_variants_17_1_23_38"][variant]["share_of_oba"]
            differences += [
                100.0 * share - paper[angle_deg] for share, angle_deg in zip(shares, APERTURE_MM)
            ]
        counts.append(
            {
                "variant": variant,
                "label": label,
                "within": sum(abs(each) <= TOLERANCE_POINTS for each in differences),
                "points": len(differences),
                "worst_difference_points": max(differences, key=abs),
            }
        )
    return counts


def main(argv: list[str] | None = None) -> int:
    """Command line: see the module's description."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("reference_root", type=Path, nargs="?", help=".../Zemax_reference_output")
    parser.add_argument("--output", type=Path, default=OUTPUT_FOLDER)
    parser.add_argument("--report-only", action="store_true", help="the table from lengths.json")
    options = parser.parse_args(argv)
    z3_fig5b.check_not_reference_output(options.output)
    results_file = options.output / "lengths.json"
    if options.report_only:
        found = json.loads(results_file.read_text(encoding="utf-8"))["lengths"]
    else:
        if options.reference_root is None:
            parser.error("give the reference output folder (or --report-only)")
        found = collect(options.reference_root)
        content = {"written_by": "phantom_tools/zemax/z3_fig5b_lengths.py", "lengths": found}
        options.output.mkdir(parents=True, exist_ok=True)
        results_file.write_text(
            json.dumps(content, indent=1, default=float) + "\n", encoding="utf-8"
        )
    (options.output / "lengths.md").write_text(
        markdown(table_rows(found), variant_counts(found)), encoding="utf-8"
    )
    print(options.output / "lengths.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
