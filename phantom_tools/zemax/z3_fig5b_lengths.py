"""Fig. 5b's tail at the paper's three scattering lengths, from Z3's saved Zemax rays (#111).

``z3_fig5b.py`` (#100) found, at l_s 97.9 µm, that light leaving the imaging path inside the
objective gives a tail of the paper's size inside the Ø38 circle. This repeats its rim variants
at l_s 48.95 and 73.43 µm (Rob's runs of 2026-12-24, sets ``full_ls50`` and ``full_ls75``) and
puts the three side by side with the paper's digitised values, from 1000 µm deep.

It reads the ray files (``rays.npz``, ``segments.npz``), which are in Dropbox and not in git, and
writes ``comparison/fig5b/lengths.json`` and ``lengths.md``::

    uv run python -m phantom_tools.zemax.z3_fig5b_lengths <.../Zemax_reference_output>
    uv run python -m phantom_tools.zemax.z3_fig5b_lengths --report-only

The model traced here has no surface losses and a Ø5 round photocathode; neither matters at the
plane behind the objective where Fig. 5b is taken.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.zemax import z3_fig5b
from phantom_tools.zemax import z3_layout as layout

DEPTH_UM = 1000
# The paper's nominal l_s -> the Z3 set that holds its rays
SETS = {50: "full_ls50", 75: "full_ls75", 100: "full"}
# The circles of ``rim_variants_17_1_23_38``: diameter in mm and Fig. 5b's angle for it
CIRCLES = ((17.1, 0.0), (23.0, 2.9), (38.0, 10.0))
TOLERANCE_POINTS = 3.0  # WP5's tolerance for Fig. 5b
OUTPUT_FOLDER = z3_fig5b.OUTPUT_FOLDER


def collect(reference_root: Path) -> list[dict[str, Any]]:
    """The rim variants at each scattering length, with the paper's digitised values."""
    from reproduction import reproduce_zinter_levene as reproduce  # noqa: PLC0415

    diameters = np.array(reproduce.FIG_5B_DIAMETERS_MM)
    found = []
    for nominal, run_set in SETS.items():
        folder = (
            reference_root / run_set / layout.GridPoint(z3_fig5b.CONFIGURATION, DEPTH_UM).folder
        )
        entry = z3_fig5b.zemax_fig_5b(folder, diameters)
        found.append(
            {
                "nominal_l_s_um": nominal,
                "l_s_um": entry["l_s_um"],
                "set": run_set,
                "rim_variants": entry["rim_variants_17_1_23_38"],
                "paper_digitised": z3_fig5b.paper_curve(DEPTH_UM, nominal),
            }
        )
    return found


def table_rows(found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per scattering length, rim variant and circle: Zemax's share of the light in the
    back aperture inside the circle, the paper's, the difference, and whether it is within WP5's
    tolerance."""
    rows = []
    for entry in found:
        paper = {point["theta_f_deg"]: point["share_percent"] for point in entry["paper_digitised"]}
        for variant, result in entry["rim_variants"].items():
            for number, (diameter_mm, angle_deg) in enumerate(CIRCLES):
                share = 100.0 * result["share_of_oba"][number]
                rows.append(
                    {
                        "nominal_l_s_um": entry["nominal_l_s_um"],
                        "variant": variant,
                        "diameter_mm": diameter_mm,
                        "zemax_percent": share,
                        "standard_error_points": 100.0 * result["se"][number],
                        "paper_percent": paper[angle_deg],
                        "difference_points": share - paper[angle_deg],
                        "within_tolerance": abs(share - paper[angle_deg]) <= TOLERANCE_POINTS,
                    }
                )
    return rows


def markdown(rows: list[dict[str, Any]]) -> str:
    """The rows as a table, with the paper's values labelled digitised."""
    lines = [
        "# Fig. 5b from 1000 µm deep at three scattering lengths: Zemax's rays, by what the "
        "objective's rims do",
        "",
        "Share of the light inside the Ø17.1 back aperture that is inside each circle 58.45 mm "
        "behind it (percent). Paper values are **digitised** (±2 points). 500 000 rays a run, one "
        f"seed. \"Within\" is WP5's ±{TOLERANCE_POINTS:g} points. Not a verdict: RayCrafter's "
        "model is the imaging path.",
        "",
        "| l_s | Rims | Circle | Zemax | SE | Paper (digitised) | Zemax − paper | Within |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['nominal_l_s_um']} | {z3_fig5b.RIM_VARIANTS[row['variant']]} | "
            f"Ø{row['diameter_mm']:g} | {row['zemax_percent']:.1f} | "
            f"{row['standard_error_points']:.1f} | {row['paper_percent']:g} | "
            f"{row['difference_points']:+.1f} | {'yes' if row['within_tolerance'] else 'no'} |"
        )
    return "\n".join(lines) + "\n"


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
        results_file.write_text(
            json.dumps(content, indent=1, default=float) + "\n", encoding="utf-8"
        )
    (options.output / "lengths.md").write_text(markdown(table_rows(found)), encoding="utf-8")
    print(options.output / "lengths.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
