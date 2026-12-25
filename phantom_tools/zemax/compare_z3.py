"""Compare Z3 (Zemax NSC, end to end) with RayCrafter, place by place, and report the paper's
digitised values beside them (issue #34).

    uv run compare-z3 zemax_runs/z3_end_to_end/Zemax_reference_output/full

**RayCrafter's side** is the WP5 reproduction (``reproduction/``: the same designs, phantom, emitter
and focus) run in Zemax's mode: ``fresnel=False`` in the sample, as Zemax's ``no_fresnel``. It is
run here (``raycrafter_side``) for each configuration and depth, with WP5's photons and replicates,
and kept in ``zemax_runs/z3_end_to_end/raycrafter_no_fresnel.json`` (committed, so that the Zemax
script can print it beside its own numbers; ``--rerun-raycrafter`` runs it again).
WP5's own results (``fresnel=True``) are shown beside it, not tested.

**The photocathode** follows the set's name: a set with ``square`` in it (``full_square``, #111) is
compared with RayCrafter's designs with the 5 x 5 mm photocathode, whose values are in
``raycrafter_no_fresnel_square.json`` (``--write-raycrafter --cathode square`` makes it), and all
four layouts that have it are expected. Any other set has the round one.

**The test** is Z1's (log.md, 2026-12-07), applied to each place's share of the emitted light:
``|RayCrafter - Zemax| <= max(4 x combined SE, 0.5 points)`` (``compare_stats.fraction_verdict``).
A point passes when every place passes; the set passes when every expected point is there and
passes (FAIL, ERROR, INCOMPLETE otherwise; worst wins; exit status 1, 2, 3).

**The paper** (Figs 6b and 6c, **digitised**) is reported only, with no verdict.

Zemax's numbers are read from each run's ``meta.json``. With ``--recompute`` they are worked out
again from ``segments.npz`` with ``z3_sequence`` (no Zemax needed). The report goes to
``zemax_runs/z3_end_to_end/comparison/<set>/``: ``comparison.json``, ``comparison.md`` and a plot
per configuration.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.paper import load_digitised
from phantom_tools.zemax import compare_stats as stats
from phantom_tools.zemax import z3_layout as layout
from phantom_tools.zemax import z3_sequence
from phantom_tools.zemax.compare_definitions import EXIT_STATUS, STATUS_ORDER
from phantom_tools.zemax.compare_report import check_not_reference_output

WATER_TOP_COMPARED = "absorbing"  # the only --water-top setting that matches RayCrafter's model

# --- Zemax ----------------------------------------------------------------------------------------


def zemax_point(folder: Path, recompute: bool = False) -> dict[str, Any]:
    """One run's places (share of the emitted light and its SE) from its ``meta.json``, or worked
    out again from ``segments.npz`` with ``recompute``."""
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    if "water_top" not in meta and (folder / "run.json").exists():
        run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        meta["water_top"] = run.get("settings", {}).get("water_top")
    places = meta["places"]
    if recompute:
        places = recompute_places(folder, meta)
    return {"meta": meta, "places": places}


def recompute_places(folder: Path, meta: dict[str, Any]) -> dict[str, dict[str, float]]:
    """The places from the raw segments (``segments.npz``), as the Zemax script found them."""
    configuration = meta["configuration_at_depth"]
    surfaces = z3_sequence.surfaces_from(configuration)
    with np.load(folder / "segments.npz") as data:
        columns = {name: data[name] for name in data.files}
    found = z3_sequence.follow_all(columns["ray_number"], columns, surfaces)
    return z3_sequence.place_fractions(
        found.progress,
        found.power,
        configuration["places"],
        meta["rays_launched"],
        meta["source_power_w"],
    )


def zemax_set(set_folder: Path, recompute: bool = False) -> dict[tuple[str, int], dict]:
    """Every run of a set: ``{(configuration, depth): point or {"error": ...}}``."""
    found: dict[tuple[str, int], dict] = {}
    for meta_file in sorted(set_folder.glob("*/depth_*um/meta.json")):
        folder = meta_file.parent
        key = (folder.parent.name, int(folder.name[len("depth_") : -len("um")]))
        try:
            found[key] = zemax_point(folder, recompute)
        except Exception as error:  # noqa: BLE001  (a run that cannot be read is an ERROR)
            found[key] = {"error": f"{type(error).__name__}: {error}"}
    return found


# --- RayCrafter -----------------------------------------------------------------------------------


def raycrafter_side(
    points: list[tuple[str, int]], cathode: str = layout.DEFAULT_CATHODE
) -> dict[str, Any]:
    """RayCrafter's WP5 set-up with ``fresnel=False`` at each (configuration, depth)."""
    from raycrafter import Bench  # noqa: PLC0415
    from raycrafter.core import scattered_collection  # noqa: PLC0415

    from reproduction import reproduce_zinter_levene as reproduce  # noqa: PLC0415
    from reproduction import zinter_levene_design as design  # noqa: PLC0415

    phantom = next(
        each
        for each in reproduce.phantoms()
        if abs(each.scattering_length_um - layout.SCATTERING_LENGTH_UM) < 0.01
    )
    phantom = dataclasses.replace(phantom, fresnel=False)
    bench = Bench.from_project(design.PROJECT_FILE)
    results: dict[str, Any] = {}
    for configuration, depth in points:
        bench.choose_design(layout.configurations_with(cathode)[configuration])
        state = reproduce.state_at(bench.state(), float(depth), "in_focus")
        result = scattered_collection.compute_scattered_collection(
            state,
            phantom,
            reproduce.emitter(),
            depths_um=[float(depth)],
            photons=reproduce.PHOTONS_FULL,
            replicates=reproduce.REPLICATES,
        )
        if result.unavailable_reason:
            raise RuntimeError(f"{configuration}: {result.unavailable_reason}")
        at_depth = result.depths[0]
        results[f"{configuration}/{depth}"] = {
            "photons": at_depth.photons,
            "replicates": reproduce.REPLICATES,
            "places": {
                reproduce.place_key(arrival.place): {
                    "fraction_of_emitted": arrival.fraction_of_emitted,
                    "replicate_error": arrival.standard_error_of_emitted,
                    "fraction_of_oba": arrival.fraction_of_oba,
                }
                for arrival in at_depth.places
            },
        }
    return {
        "source": "phantom_tools/zemax/compare_z3.py (reproduction/ set-up, fresnel=False)",
        "raycrafter_pin": reproduce.raycrafter_pin(),
        "focus": "in_focus",
        "results": results,
    }


def write_raycrafter(raycrafter: dict[str, Any], path: Path = layout.RAYCRAFTER_NO_FRESNEL) -> None:
    """Keep RayCrafter's side (``raycrafter_side``) for the Zemax script and later comparisons."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(raycrafter, indent=1) + "\n", encoding="utf-8")


def all_points(cathode: str = layout.DEFAULT_CATHODE) -> list[tuple[str, int]]:
    """Every configuration with this photocathode at every depth of the grid."""
    points = layout.grid_points(layout.configurations_with(cathode), cathode=cathode)
    return [(point.configuration, point.depth_um) for point in points]


def wp5_values(
    configuration: str, depth: int, cathode: str = layout.DEFAULT_CATHODE
) -> dict[str, float]:
    """WP5's own share of the emitted light at each place (fresnel=True), or {}."""
    try:
        runs = [
            run
            for path in (layout.RAYCRAFTER_RESULTS, layout.RAYCRAFTER_DISC_RESULTS)
            for run in json.loads(path.read_text(encoding="utf-8"))["runs"]
        ]
    except OSError:
        return {}
    design = layout.configurations_with(cathode)[configuration]
    for run in runs:
        if run["design"] == design and abs(run["l_s_um"] - layout.SCATTERING_LENGTH_UM) < 0.01:
            if float(depth) in run["depths_um"]:
                index = run["depths_um"].index(float(depth))
                return {k: v["fraction_of_emitted"][index] for k, v in run["places"].items()}
    return {}


# --- the paper (digitised) -----------------------------------------------------------------------


def paper_values(configuration: str, paper_curve: str, depth: int) -> dict[str, float]:
    """The digitised Fig. 6b places (Optimised only) and the Fig. 6c ratio, as fractions."""
    found: dict[str, float] = {}
    for figure in load_digitised()["figures"]:
        if figure.get("figure") not in ("6b", "6c"):
            continue
        points = {point["x"]: point["y"] / 100.0 for point in figure.get("points", [])}
        if depth not in points:
            continue
        if figure["figure"] == "6b" and configuration == "optimised":
            found[figure["curve"]] = points[depth]
        elif figure["figure"] == "6c" and figure.get("configuration") == paper_curve:
            found["Detector / OBA"] = points[depth]
    return found


# --- the comparison --------------------------------------------------------------------------------


def compare_point(zemax: dict[str, Any], raycrafter: dict[str, Any]) -> dict[str, Any]:
    """Every place both have, by ``compare_stats.fraction_verdict``."""
    rows = {}
    photons = raycrafter["photons"]
    for place in layout.PLACES:
        if place not in zemax["places"] or place not in raycrafter["places"]:
            continue
        ours = raycrafter["places"][place]
        value = ours["fraction_of_emitted"]
        binomial = math.sqrt(max(value * (1 - value), 0.0) / photons)
        replicate = ours["replicate_error"]
        replicate = 0.0 if replicate is None or not math.isfinite(replicate) else replicate
        comparison = stats.fraction_verdict(
            zemax["places"][place]["fraction_of_emitted"],
            zemax["places"][place]["standard_error"],
            value,
            binomial,
            replicate,
        )
        rows[place] = comparison.as_dict()
    status = (
        stats.PASS if rows and all(r["verdict"] == stats.PASS for r in rows.values()) else "FAIL"
    )
    return {"status": status, "places": rows}


def ratio(places: dict[str, Any], key: str = "fraction_of_emitted") -> float | None:
    """Detector / OBA from a place table."""
    try:
        return places["Detector"][key] / places["OBA"][key]
    except (KeyError, ZeroDivisionError):
        return None


def compare_set(
    zemax: dict[tuple[str, int], dict],
    raycrafter: dict[str, Any],
    expected: list[tuple[str, int]],
    cathode: str = layout.DEFAULT_CATHODE,
) -> dict[str, Any]:
    """Every expected point: its verdict, the WP5 and paper values beside it, and the set's."""
    points = {}
    for configuration, depth in expected:
        key = f"{configuration}/{depth}"
        entry: dict[str, Any] = {"configuration": configuration, "depth_um": depth}
        found = zemax.get((configuration, depth))
        if found is None:
            entry["status"] = "INCOMPLETE"
        elif "error" in found:
            entry.update(status="ERROR", error=found["error"])
        elif found["meta"].get("water_top") != WATER_TOP_COMPARED:
            # the open top is a diagnostic: light RayCrafter loses can come back into the tissue
            entry.update(
                status="ERROR",
                error=f"run with --water-top {found['meta'].get('water_top')}, not "
                f"{WATER_TOP_COMPARED}: a diagnostic, not comparable with RayCrafter (no verdict)",
            )
        elif found["meta"].get("photocathode", layout.DEFAULT_CATHODE) != cathode:
            # runs from before #111 do not say: they all had the round one
            entry.update(status="ERROR", error=f"not run with the {cathode} photocathode")
        else:
            ours = raycrafter["results"][key]
            entry.update(compare_point(found, ours))
            curve = found["meta"].get("paper_curve") or ""
            entry["detector_over_oba"] = {
                "zemax": ratio(found["places"]),
                "raycrafter_no_fresnel": ratio(ours["places"]),
                "paper_digitised": paper_values(configuration, curve, depth).get("Detector / OBA"),
            }
            entry["wp5_fresnel"] = wp5_values(configuration, depth, cathode)
            entry["paper_digitised"] = paper_values(configuration, curve, depth)
            entry["rays_launched"] = found["meta"]["rays_launched"]
        points[key] = entry
    statuses = [entry["status"] for entry in points.values()]
    overall = (
        next((s for s in STATUS_ORDER if s in statuses), stats.PASS) if statuses else "INCOMPLETE"
    )
    return {
        "status": overall,
        "test": "|RayCrafter - Zemax| <= max(4 x combined SE, 0.5 points of the emitted light), "
        "per place (log.md, Z1 tolerances)",
        "raycrafter": {key: value for key, value in raycrafter.items() if key != "results"},
        "points": points,
    }


# --- the report ------------------------------------------------------------------------------------


def _points(value: float | None) -> str:
    return "—" if value is None else f"{100 * value:.2f}"


def markdown(report: dict[str, Any], set_name: str) -> str:
    """The report: failures first, then a table per configuration."""
    lines = [
        f"# Z3 comparison: set `{set_name}`: **{report['status']}**",
        "",
        "Shares of all the emitted light (percent) at each place. Zemax NSC (no_fresnel) against "
        "RayCrafter's WP5 set-up with fresnel=False. Test: "
        + report["test"]
        + ". WP5 (fresnel=True) "
        "and the paper's values (**digitised**, ±1-2 points) are shown, not tested.",
        "",
    ]
    failing = [
        (key, place, row)
        for key, entry in report["points"].items()
        for place, row in entry.get("places", {}).items()
        if row["verdict"] != stats.PASS
    ]
    others = [
        (k, e["status"] + (f" ({e['error']})" if e.get("error") else ""))
        for k, e in report["points"].items()
        if e["status"] in ("ERROR", "INCOMPLETE")
    ]
    if failing or others:
        lines += ["## Failures", ""]
        lines += [
            f"- {key} {place}: Zemax {_points(row['zemax'])}, RayCrafter {_points(row['raycrafter'])}"
            f" (difference {100 * row['difference']:+.2f}, tolerance {100 * row['tolerance']:.2f})"
            for key, place, row in failing
        ]
        lines += [f"- {key}: {status}" for key, status in others]
        lines.append("")
    for configuration in dict.fromkeys(e["configuration"] for e in report["points"].values()):
        lines += [
            f"## {configuration}",
            "",
            "| Depth (µm) | Place | Zemax | ± SE | RayCrafter | Difference | Tolerance | Verdict "
            "| WP5 fresnel | Paper (digitised) |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for entry in report["points"].values():
            if entry["configuration"] != configuration:
                continue
            if "places" not in entry:
                lines.append(f"| {entry['depth_um']} | — | | | | | | {entry['status']} | | |")
                continue
            for place, row in entry["places"].items():
                lines.append(
                    f"| {entry['depth_um']} | {place} | {_points(row['zemax'])} | "
                    f"{_points(row['zemax_standard_error'])} | {_points(row['raycrafter'])} | "
                    f"{100 * row['difference']:+.2f} | {_points(row['tolerance'])} | "
                    f"{row['verdict']} | {_points(entry['wp5_fresnel'].get(place))} | "
                    f"{_points(entry['paper_digitised'].get(place))} |"
                )
            ratios = entry["detector_over_oba"]
            lines.append(
                f"| {entry['depth_um']} | Detector / OBA (Fig. 6c, not tested) | "
                f"{_points(ratios['zemax'])} | | {_points(ratios['raycrafter_no_fresnel'])} | | | | "
                f"| {_points(ratios['paper_digitised'])} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def plot(report: dict[str, Any], folder: Path) -> list[Path]:
    """One figure per configuration: each paper place against depth (Zemax with 2 SE bars,
    RayCrafter, the digitised paper)."""
    import matplotlib  # noqa: PLC0415

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    written = []
    configurations = dict.fromkeys(e["configuration"] for e in report["points"].values())
    for configuration in configurations:
        entries = [
            e for e in report["points"].values()
            if e["configuration"] == configuration and "places" in e
        ]  # fmt: skip
        if not entries:
            continue
        figure, axes = plt.subplots(figsize=(7, 4.5))
        for number, place in enumerate(layout.PAPER_PLACES):
            rows = [(e["depth_um"], e["places"][place], e) for e in entries if place in e["places"]]
            if not rows:
                continue
            colour = f"C{number}"
            depths = [r[0] for r in rows]
            axes.errorbar(
                depths, [100 * r[1]["zemax"] for r in rows],
                yerr=[200 * r[1]["zemax_standard_error"] for r in rows],
                fmt="o", color=colour, label=f"{place} Zemax",
            )  # fmt: skip
            axes.plot(depths, [100 * r[1]["raycrafter"] for r in rows], "-", color=colour)
            paper = [(r[0], r[2]["paper_digitised"].get(place)) for r in rows]
            paper = [(d, v) for d, v in paper if v is not None]
            if paper:
                axes.plot(*zip(*[(d, 100 * v) for d, v in paper]), "x", color=colour)
        axes.set_xlabel("depth (µm)")
        axes.set_ylabel("share of emitted light (%)")
        axes.set_title(
            f"Z3 {configuration}: dots Zemax (±2 SE), lines RayCrafter, x paper (digitised)"
        )
        axes.legend(fontsize=7, ncol=2)
        figure.tight_layout()
        path = folder / f"z3_{configuration}.png"
        figure.savefig(path, dpi=120)
        plt.close(figure)
        written.append(path)
    return written


def raycrafter_for(
    wanted: list[tuple[str, int]], rerun: bool = False, cathode: str = layout.DEFAULT_CATHODE
) -> dict[str, Any]:
    """RayCrafter's side for ``wanted``, from the kept file, running (and keeping) what it lacks."""
    cache = layout.raycrafter_file(cathode)
    raycrafter = None if rerun or not cache.exists() else json.loads(cache.read_text())
    missing = [
        (c, d) for c, d in wanted if raycrafter is None or f"{c}/{d}" not in raycrafter["results"]
    ]
    if missing:
        found = raycrafter_side(missing, cathode)
        if raycrafter is not None:
            found["results"] = {**raycrafter["results"], **found["results"]}
        raycrafter = found
        write_raycrafter(raycrafter, cache)
    return raycrafter


def main(argv: list[str] | None = None) -> int:
    """Command line; the exit status is 0 PASS, 1 FAIL, 2 ERROR, 3 INCOMPLETE."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("set_folder", type=Path, nargs="?", help=".../Zemax_reference_output/<set>")
    parser.add_argument(
        "--configs",
        help="expected configurations (default optimised,lens_2_only; all four for a square set)",
    )
    parser.add_argument("--depths", help="expected depths in um (default: those of the set name)")
    parser.add_argument("--recompute", action="store_true", help="places from segments.npz")
    parser.add_argument("--rerun-raycrafter", action="store_true")
    parser.add_argument(
        "--write-raycrafter",
        action="store_true",
        help="only run RayCrafter's side at every configuration and depth and keep it",
    )
    parser.add_argument(
        "--cathode",
        choices=layout.CATHODES,
        default=layout.DEFAULT_CATHODE,
        help="with --write-raycrafter: which photocathode (a set's own is in its name)",
    )
    parser.add_argument(
        "--output", type=Path, help="default: zemax_runs/z3_end_to_end/comparison/<set>"
    )
    options = parser.parse_args(argv)
    if options.write_raycrafter:
        raycrafter_for(all_points(options.cathode), options.rerun_raycrafter, options.cathode)
        print(layout.raycrafter_file(options.cathode))
        return 0
    if options.set_folder is None:
        parser.error("give the set folder (or --write-raycrafter)")

    set_name = options.set_folder.name
    cathode = layout.cathode_of_set(set_name)
    configurations = tuple(options.configs.split(",")) if options.configs else None
    if options.depths:
        depths = tuple(int(d) for d in options.depths.split(","))
    else:
        depths = layout.QUICK_DEPTHS_UM if set_name.split("_")[0] == "quick" else layout.DEPTHS_UM
    points = layout.grid_points(configurations, depths, cathode)
    expected = [(point.configuration, point.depth_um) for point in points]
    output = options.output or (layout.Z3_FOLDER / "comparison" / set_name)
    check_not_reference_output(output)
    output.mkdir(parents=True, exist_ok=True)

    zemax = zemax_set(options.set_folder, options.recompute)
    wanted = sorted({*expected, *(k for k, v in zemax.items() if "error" not in v)})
    raycrafter = raycrafter_for(wanted, options.rerun_raycrafter, cathode)
    report = compare_set(zemax, raycrafter, expected, cathode)
    (output / "comparison.json").write_text(json.dumps(report, indent=1, default=str) + "\n")
    (output / "comparison.md").write_text(markdown(report, set_name))
    for path in plot(report, output):
        print(path)
    print(f"{output / 'comparison.md'}: {report['status']}")
    return EXIT_STATUS[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
