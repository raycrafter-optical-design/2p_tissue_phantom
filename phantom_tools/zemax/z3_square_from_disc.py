"""The 5 x 5 mm square photocathode applied to rays Zemax traced with the disc scene (#111).

**What this is:** the square applied to rays Zemax traced with the disc scene; Zemax's own square
detector object is not in it. In the disc scene the photocathode is only an absorbing plane, and its
Ø5 mm opening is applied afterwards to each ray's path (``z3_sequence``). So the square can be
applied to the same saved paths, and the result compared with RayCrafter's square photocathode
(``raycrafter_no_fresnel_square.json``) at the detector, by Z3's rule
(``compare_stats.fraction_verdict``: max(4 x combined SE, 0.5 points)).

What it relies on:

- the plane Zemax traced reaches 500 mm from the axis at the image plane, so the rays that land in
  the square's corners, outside the disc, were traced and saved;
- ``progress`` in ``rays.npz``, worked out when Zemax ran, for every surface up to the image plane.
  Only rays that reached the image plane in sequence are followed again, from ``segments.npz``;
- the two geometries differ in nothing but the detector's opening (checked, or it stops).

The disc is counted again as well and must give ``meta.json``'s number of rays. As everywhere in Z3,
a point within 1e-6 mm of an edge counts as inside (``z3_sequence.RADIUS_TOLERANCE_MM``). A recount
without that margin loses one ray of the disc's at lens_1_only, 200 µm (8.8e-8 mm outside Ø5), and
one of the square's at optimised, 600 µm.

It reads the ray files, which are in Dropbox and not in git, and writes
``comparison/square_on_disc_rays/square.json`` and ``square.md``::

    uv run python -m phantom_tools.zemax.z3_square_from_disc <.../Zemax_reference_output/full>
    uv run python -m phantom_tools.zemax.z3_square_from_disc --report-only
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.zemax import compare_stats as stats
from phantom_tools.zemax import compare_z3, z3_scene, z3_sequence
from phantom_tools.zemax import z3_layout as layout
from phantom_tools.zemax.compare_report import check_not_reference_output

OUTPUT_FOLDER = layout.Z3_FOLDER / "comparison" / "square_on_disc_rays"
LABEL = (
    "The square applied to rays Zemax traced with the disc scene. Zemax's own square detector "
    "object is compared in ../full_square."
)
COLUMNS = ("ray_number", "hit_object", "x", "y", "z", "L", "M", "N", "intensity")


def square_configuration(geometry: dict, configuration: str, disc: dict, depth_um: int) -> dict:
    """The square design at this depth, after checking that it is the disc's but for the opening.

    Raises
    ------
    ValueError
        If any lens, or any surface before the detector's opening, differs.
    """
    shift = layout.objective_shift_mm(geometry, depth_um)
    square = layout.at_depth(geometry["configurations"][configuration], shift)
    same = square["lenses"] == disc["lenses"] and square["places"] == disc["places"]
    if not same or square["surfaces"][:-1] != disc["surfaces"][:-1]:
        raise ValueError(f"{configuration}/{depth_um}: the square design is not the scene traced")
    return square


def power_landing_in_square(columns: dict[str, np.ndarray], square: dict, detector: int) -> float:
    """The power (W) of every saved ray that ends on the image plane inside the square, in sequence
    or not: about what Zemax's own square detector would count."""
    last = [part.stop - 1 for part in z3_sequence.split_rays(columns["ray_number"])]
    end = {name: columns[name][last] for name in ("hit_object", "x", "y", "intensity")}
    half_width = square["photocathode"]["width_mm"] / 2.0
    half_height = square["photocathode"]["height_mm"] / 2.0
    lands = (np.abs(end["x"]) <= half_width) & (np.abs(end["y"]) <= half_height)
    return float(end["intensity"][lands & (end["hit_object"] == detector)].sum())


def square_point(folder: Path, geometry: dict, point: layout.GridPoint) -> dict[str, Any]:
    """One saved run with the square instead of the disc.

    Returns
    -------
    dict
        ``square`` and ``disc``: each opening's share of the emitted light, its standard error and
        its rays; ``landing_in_the_square``: the share with the rays out of sequence included.

    Raises
    ------
    ValueError
        If the scene is not the square design's, or the disc's recount is not ``meta.json``'s.
    """
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    disc = meta["configuration_at_depth"]
    square = square_configuration(geometry, point.configuration, disc, point.depth_um)
    with np.load(folder / "rays.npz") as rays:
        reached = rays["ray_number"][rays["progress"] > disc["places"]["Image plane"]]
    with np.load(folder / "segments.npz") as segments:
        columns = {name: segments[name] for name in COLUMNS}
    launched, power = meta["rays_launched"], meta["source_power_w"]
    landing = power_landing_in_square(columns, square, z3_scene.photocathode_object(disc))
    kept = np.isin(columns["ray_number"], reached)
    columns = {name: values[kept] for name, values in columns.items()}

    found = {}
    for name, configuration in (("square", square), ("disc", disc)):
        surfaces = z3_sequence.surfaces_from(configuration)
        followed = z3_sequence.follow_all(columns["ray_number"], columns, surfaces)
        places = {"Detector": configuration["places"]["Detector"]}
        found[name] = z3_sequence.place_fractions(
            followed.progress, followed.power, places, launched, power
        )["Detector"]
    if found["disc"]["rays"] != meta["places"]["Detector"]["rays"]:
        raise ValueError(
            f"{folder}: {found['disc']['rays']} rays in the disc, meta.json has "
            f"{meta['places']['Detector']['rays']}"
        )
    return {**found, "landing_in_the_square": landing / power}


def collect(set_folder: Path) -> dict[str, Any]:
    """Every point of the square's grid, compared with RayCrafter at the detector."""
    geometry = layout.load_geometry(layout.geometry_file("square"))
    raycrafter = json.loads(layout.raycrafter_file("square").read_text(encoding="utf-8"))
    points = {}
    for point in layout.grid_points(cathode="square"):
        key = f"{point.configuration}/{point.depth_um}"
        found = square_point(set_folder / point.folder, geometry, point)
        compared = compare_z3.compare_point(
            {"places": {"Detector": found["square"]}}, raycrafter["results"][key]
        )
        points[key] = {
            "configuration": point.configuration,
            "depth_um": point.depth_um,
            "rays_in_the_square": found["square"]["rays"],
            "rays_in_the_disc": found["disc"]["rays"],
            "disc_share": found["disc"]["fraction_of_emitted"],
            "landing_in_the_square": found["landing_in_the_square"],
            "detector": compared["places"]["Detector"],
        }
    passed = all(each["detector"]["verdict"] == stats.PASS for each in points.values())
    return {
        "written_by": "phantom_tools/zemax/z3_square_from_disc.py",
        "what": LABEL,
        "zemax_set": set_folder.name,
        "raycrafter_file": layout.raycrafter_file("square").name,
        "raycrafter_pin": raycrafter["raycrafter_pin"],
        "test": "|RayCrafter - Zemax| <= max(4 x combined SE, 0.5 points of the emitted light), at "
        "the detector",
        "status": stats.PASS if passed else "FAIL",
        "points": points,
    }


def verdict_line(results: dict[str, Any]) -> str:
    """The verdict in one line: points that pass and the largest difference."""
    points = results["points"]
    passing = sum(each["detector"]["verdict"] == stats.PASS for each in points.values())
    worst = max(points, key=lambda key: abs(points[key]["detector"]["difference"]))
    difference = 100 * points[worst]["detector"]["difference"]
    tolerance = 100 * points[worst]["detector"]["tolerance"]
    return (
        f"{results['status']}: {passing} of {len(points)} points agree at the detector; largest "
        f"difference {difference:+.3f} points ({worst} µm, tolerance {tolerance:.2f})."
    )


def telling_points(results: dict[str, Any]) -> int:
    """The points where the square's share is above the disc's by more than the tolerance: only
    there would the test fail if the disc were taken for the square."""
    return sum(
        each["detector"]["zemax"] - each["disc_share"] > each["detector"]["tolerance"]
        for each in results["points"].values()
    )


def markdown(results: dict[str, Any]) -> str:
    """The report: what it is, the verdict, then every point."""
    lines = [
        "# Z3: the square photocathode on the disc's saved rays",
        "",
        f"**{results['what']}**",
        "",
        verdict_line(results),
        "",
        f"Shares of all the emitted light (percent). Zemax: the set `{results['zemax_set']}`. "
        f"RayCrafter: `{results['raycrafter_file']}` (difference: RayCrafter - Zemax). Test: "
        f"{results['test']}. No coatings and no Fresnel losses.",
        "",
        f"At {telling_points(results)} of the points the square's share is above the disc's by more "
        "than the tolerance. At the others the test cannot tell the two apart.",
        "",
        "It relies on the plane Zemax traced, which reaches 500 mm from the axis at the image plane "
        "(so the rays in the square's corners were saved), and on `progress` in `rays.npz` for every "
        "surface up to the image plane.",
        "",
        "\"Every ray landing\" adds the rays that did not pass every surface in order. Zemax's own "
        "square detector would count about that much; it is not compared.",
        "",
        "| Layout | Depth (µm) | Zemax rays, square | ± SE | RayCrafter, square | Difference "
        "| Tolerance | Verdict | Zemax, disc | Every ray landing |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]  # fmt: skip
    for each in results["points"].values():
        row = each["detector"]
        lines.append(
            f"| {each['configuration']} | {each['depth_um']} | {100 * row['zemax']:.2f} | "
            f"{100 * row['zemax_standard_error']:.2f} | {100 * row['raycrafter']:.2f} | "
            f"{100 * row['difference']:+.3f} | {100 * row['tolerance']:.2f} | {row['verdict']} | "
            f"{100 * each['disc_share']:.2f} | {100 * each['landing_in_the_square']:.2f} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Command line (see the module's description); the exit status is 1 if a point fails."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "set_folder", type=Path, nargs="?", help=".../Zemax_reference_output/full (with .npz files)"
    )
    parser.add_argument("--output", type=Path, default=OUTPUT_FOLDER)
    parser.add_argument("--report-only", action="store_true", help="the table from square.json")
    options = parser.parse_args(argv)
    check_not_reference_output(options.output)
    results_file = options.output / "square.json"
    if options.report_only:
        results = json.loads(results_file.read_text(encoding="utf-8"))
    else:
        if options.set_folder is None:
            parser.error("give the folder of the disc set (or --report-only)")
        results = collect(options.set_folder)
        options.output.mkdir(parents=True, exist_ok=True)
        results_file.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    (options.output / "square.md").write_text(markdown(results), encoding="utf-8")
    print(options.output / "square.md")
    print(verdict_line(results))
    return 0 if results["status"] == stats.PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
