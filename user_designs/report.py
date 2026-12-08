"""Tables and figures for the WP7 write-up, from ``results/wp7_<mode>.json`` (issue #35).

Writes ``user_designs/report/wp7_tables.md`` (Markdown tables, every number from the JSON) and the
figures in ``user_designs/report/``:

- ``delivered_vs_depth.png``: light on the detector per light emitted against depth;
- ``delivered_of_oba_vs_depth.png``: the same per light leaving the objective;
- ``cube_entrance_cumulative.png``: Fig. 5b-style curves at the cube entrance;
- ``follow_ups_vs_depth.png``: the follow-up designs beside the designs they start from.

    uv run python -m user_designs.report [--quick]
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from user_designs.score_designs import (  # noqa: E402
    BARE,
    H7422,
    PDA45,
    VARIANTS,
    results_path,
)

REPORT_DIRECTORY = Path(__file__).resolve().parent / "report"
MAIN_SCATTERING_LENGTH_UM = 97.90  # Z3 validated this one
FOLLOW_UP_FALL_PERCENT = 10.0  # plan WP7: a larger relative fall 0 -> 1000 um triggers follow-ups
DETECTOR = "detector"
OBA = "objective back aperture (OBA)"
# The dataviz reference palette, in fixed order (validated: scripts/validate_palette.js)
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT = "#191919"
TEXT_SECONDARY = "#666666"
GRID = {"color": "#e5e5e5", "linewidth": 0.6}
BORE = H7422
FIGURE_VARIANTS = (BARE, PDA45, BORE)  # the 3.0 mm square with no opening: tables only
PORT_LABELS = {22.9: "DFM1", 29.2: "DFM32R1/M", 48.3: "DFM2/M"}


def load(quick: bool) -> dict:
    """The run's results."""
    return json.loads(results_path(quick).read_text())


def runs_for(results: dict, scattering_length_um: float, radius_um: float) -> dict:
    """Every design's record for one phantom and emitter, by design name."""
    found = {}
    for run in results["runs"]:
        length = run["phantom"]["scattering_length_um"]
        same = (
            math.isinf(scattering_length_um)
            and str(length) in ("inf", "Infinity")
            or not math.isinf(scattering_length_um)
            and isinstance(length, (int, float))
            and abs(length - scattering_length_um) < 0.01
        )
        if same and run["emitter_radius_um"] == radius_um:
            found.update(run["designs"])
    return found


def place(depth_record: dict, name: str) -> dict:
    """One place of one depth's record."""
    return next(each for each in depth_record["places"] if each["place"] == name)


def delivered(record: dict, variant: str, depth_index: int, of: str = "emitted") -> tuple:
    """(share, standard error) at the detector, in percent."""
    if variant not in record:
        return (math.nan, math.nan)
    arrival = place(record[variant][depth_index], DETECTOR)
    return 100 * arrival[f"fraction_of_{of}"], 100 * arrival[f"standard_error_of_{of}"]


def relative_change(first: tuple, last: tuple) -> tuple:
    """(relative change in percent, its standard error), the two taken as independent (the
    common seeds make that conservative)."""
    (a, sa), (b, sb) = first, last
    if not (a > 0 and b > 0):
        return (math.nan, math.nan)
    ratio = b / a
    return 100 * (ratio - 1), 100 * ratio * math.hypot(sa / a, sb / b)


def trigger(change: tuple) -> str:
    """The plan's follow-up trigger (a fall of more than FOLLOW_UP_FALL_PERCENT, relative):
    "yes", "no", or "borderline" when the fall is within one standard error of it."""
    value, error = change
    if math.isnan(value):
        return "n/a"
    fall = -value
    if abs(fall - FOLLOW_UP_FALL_PERCENT) <= error:
        return "borderline"
    return "yes" if fall > FOLLOW_UP_FALL_PERCENT else "no"


def _cell(value: tuple, digits: int = 2) -> str:
    share, error = value
    if math.isnan(share):
        return "n/a"
    return f"{share:.{digits}f} ± {error:.{digits}f}"


def design_order(results: dict) -> list[str]:
    """Design names in the order they were built (scattering designs, then follow-ups)."""
    names: list[str] = []
    for run in results["runs"]:
        names += [name for name in run["designs"] if name not in names]
    return names


def main_table(results: dict, radius_um: float) -> str:
    """Delivered per emitted at 0 and 1000 um (l_s 97.9), both detector variants."""
    scattering = runs_for(results, MAIN_SCATTERING_LENGTH_UM, radius_um)
    clear = runs_for(results, math.inf, radius_um)
    rows = [
        "| Design | Detector | No scattering, 0 um | 0 um | 1000 um | Change 0→1000 (rel.) "
        "| Fall > 10 %? | Delivered/OBA 0 um | Delivered/OBA 1000 um |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name in design_order(results):
        record = scattering[name]
        for variant in VARIANTS:
            if variant not in record:
                continue
            first, last = delivered(record, variant, 0), delivered(record, variant, -1)
            change = relative_change(first, last)
            reference = delivered(clear.get(name, {}), variant, 0)
            rows.append(
                f"| {name} | {variant} | {_cell(reference)} | {_cell(first)} | {_cell(last)} "
                f"| {_cell(change, 1)} % | {trigger(change)} "
                f"| {_cell(delivered(record, variant, 0, 'oba'), 1)} "
                f"| {_cell(delivered(record, variant, -1, 'oba'), 1)} |"
            )
    return "\n".join(rows)


def losses_table(results: dict, radius_um: float, variant: str, top: int = 4) -> str:
    """Where the light leaving the objective is lost at 1000 um (share of the OBA's light)."""
    scattering = runs_for(results, MAIN_SCATTERING_LENGTH_UM, radius_um)
    rows = [
        "| Design | Largest losses at 1000 um (% of the light leaving the objective) |",
        "|---|---|",
    ]
    for name in design_order(results):
        record = scattering[name]
        if variant not in record:
            continue
        losses = record[variant][-1]["losses"]
        text = "; ".join(
            f"{place_name.split(' (element')[0]} {100 * share:.1f}"
            for place_name, share in list(losses.items())[:top]
        )
        rows.append(f"| {name} | {text} |")
    return "\n".join(rows)


def scattering_length_table(results: dict, radius_um: float) -> str:
    """Delivered per emitted at 1000 um for each l_s (bare and bore)."""
    lengths = sorted(
        {
            run["phantom"]["scattering_length_um"]
            for run in results["runs"]
            if not math.isinf(float(run["phantom"]["scattering_length_um"]))
        }
    )
    header = " | ".join(f"l_s {length:g} um" for length in lengths)
    rows = [f"| Design | Detector | {header} |", "|---|---|" + "---|" * len(lengths)]
    by_length = {length: runs_for(results, length, radius_um) for length in lengths}
    for name in design_order(results):
        for variant in VARIANTS:
            if variant not in by_length[lengths[0]][name]:
                continue
            cells = " | ".join(
                _cell(delivered(by_length[length][name], variant, -1)) for length in lengths
            )
            rows.append(f"| {name} | {variant} | {cells} |")
    return "\n".join(rows)


def clearance_table(results: dict) -> str:
    """Free space from the last lens's back vertex to each detector's front."""
    rows = [
        "| Design | Last lens | Lens to detector | PDA45 SM1 boss (Ø26.3) clearance "
        "| PDA45 housing face clearance | H7422 module front clearance |",
        "|---|---|---|---|---|---|",
    ]
    seen = set()
    for run in results["runs"]:
        for name, record in run["designs"].items():
            if name in seen or "clearances" not in record:
                continue
            seen.add(name)
            c = record["clearances"]
            rows.append(
                f"| {name} | {c['last_lens']} | {c['lens_to_detector_mm']:.2f} "
                f"| {c['pda45_boss_clearance_mm']:.2f} | {c['pda45_face_clearance_mm']:.2f} "
                f"| {c['h7422_front_clearance_mm']:.2f} |"
            )
    return "\n".join(rows)


def outside_fit_table(results: dict) -> str:
    """The Cousa's light outside its surrogate's fit (as much as leaves the objective)."""
    rows = ["| Design | Emitter radius (um) | 0 um | 1000 um |", "|---|---|---|---|"]
    for radius in results["emitter_radii_um"]:
        scattering = runs_for(results, MAIN_SCATTERING_LENGTH_UM, radius)
        for name, record in scattering.items():
            if not name.startswith("C1"):
                continue
            depths = record[BORE]
            rows.append(
                f"| {name} | {radius:g} | {100 * depths[0]['outside_fit']:.0f} % "
                f"| {100 * depths[-1]['outside_fit']:.0f} % |"
            )
    return "\n".join(rows)


def cumulative_table(results: dict, radius_um: float) -> str:
    """Share of the OBA's light inside each cube port's diameter at the cube entrance."""
    ports = sorted(results["cube_ports_mm"].items(), key=lambda item: item[1])
    header = " | ".join(f"{name} Ø{size:g}" for name, size in ports)
    rows = [f"| Path | Depth (um) | {header} | Ø80 |", "|---|---|" + "---|" * (len(ports) + 1)]
    for run in results["runs"]:
        if run["emitter_radius_um"] != radius_um:
            continue
        for name, curves in run["cumulative"].items():
            for curve in curves:
                diameters = curve["diameters_mm"]

                def at(size: float) -> str:
                    index = min(range(len(diameters)), key=lambda i: abs(diameters[i] - size))
                    # the curve is sampled each mm: take the nearest sample at or below the port
                    while index > 0 and diameters[index] > size + 1e-9:
                        index -= 1
                    share = 100 * curve["fraction_of_oba"][index]
                    error = 100 * curve["se_of_oba"][index]
                    return f"{share:.1f} ± {error:.1f} (Ø{diameters[index]:g})"

                cells = " | ".join(at(size) for _name, size in ports)
                rows.append(f"| {name} | {curve['depth_um']:g} | {cells} | {at(80.0)} |")
    return "\n".join(rows)


# ---------------------------------------------------------------- figures


def _style(axes, title: str, ylabel: str) -> None:
    axes.set_title(title, fontsize=10, color=TEXT, loc="left")
    axes.set_xlabel("Emitter depth (um)", color=TEXT_SECONDARY)
    axes.set_ylabel(ylabel, color=TEXT_SECONDARY)
    axes.grid(True, **GRID)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    axes.tick_params(colors=TEXT_SECONDARY)


def _curve(axes, record, variant, of, colour, label, linestyle="-") -> None:
    if variant not in record:
        return
    depths = [each["depth_um"] for each in record[variant]]
    values = [100 * place(each, DETECTOR)[f"fraction_of_{of}"] for each in record[variant]]
    errors = [100 * place(each, DETECTOR)[f"standard_error_of_{of}"] for each in record[variant]]
    axes.errorbar(
        depths, values, yerr=errors, color=colour, linewidth=2, linestyle=linestyle,
        marker="o", markersize=4, capsize=2, label=label,
    )  # fmt: skip


def depth_figure(results: dict, of: str, path: Path, names_by_panel: dict) -> None:
    """Delivered (per emitted or per OBA) against depth: a row per detector variant, a column
    per group of designs; Ø12 back-aperture variants dashed in their Ø20 design's colour."""
    scattering = runs_for(results, MAIN_SCATTERING_LENGTH_UM, results["emitter_radii_um"][0])
    columns = list(names_by_panel)
    rows = len(FIGURE_VARIANTS)
    figure, grid = plt.subplots(
        rows, len(columns), figsize=(5.2 * len(columns), 3.75 * rows), squeeze=False
    )
    ylabel = (
        "On detector (% of light emitted)" if of == "emitted" else "On detector (% of OBA light)"
    )
    for column, panel in enumerate(columns):
        for row, variant in enumerate(FIGURE_VARIANTS):
            axes = grid[row][column]
            for slot, (name, linestyle) in enumerate(names_by_panel[panel]):
                colour = PALETTE[
                    (slot if linestyle == "-" else slot - len(names_by_panel[panel]) // 2) % 8
                ]
                _curve(axes, scattering.get(name, {}), variant, of, colour, name, linestyle)
            _style(axes, f"{panel}, {variant}", ylabel)
            axes.legend(fontsize=7, frameon=False, loc="best")
    figure.suptitle(
        f"l_s {MAIN_SCATTERING_LENGTH_UM:g} um, 2 mm disc emitter, 520 nm; error bars: SE over "
        f"{results['replicates']} replicates",
        fontsize=9, color=TEXT_SECONDARY,
    )  # fmt: skip
    figure.tight_layout()
    figure.savefig(path, dpi=130)
    plt.close(figure)


def cumulative_figure(results: dict, path: Path) -> None:
    """Fig. 5b-style curves at the cube entrance, one panel per path."""
    radius = results["emitter_radii_um"][0]
    curves_by_name = {}
    for run in results["runs"]:
        if run["emitter_radius_um"] == radius:
            curves_by_name.update(run["cumulative"])
    names = list(curves_by_name)
    figure, grid = plt.subplots(1, len(names), figsize=(3.6 * len(names), 3.8), squeeze=False)
    for axes, name in zip(grid[0], names):
        for slot, curve in enumerate(curves_by_name[name]):
            values = [100 * value for value in curve["fraction_of_oba"]]
            axes.plot(
                curve["diameters_mm"], values, color=PALETTE[slot], linewidth=2,
                label=f"{curve['depth_um']:g} um",
            )  # fmt: skip
        for size, port in PORT_LABELS.items():
            axes.axvline(size, color=TEXT_SECONDARY, linewidth=0.8, linestyle=":")
            axes.text(size, 2, f" {port}", rotation=90, fontsize=7, color=TEXT_SECONDARY)
        axes.set_xlabel("Port diameter at cube entrance (mm)", color=TEXT_SECONDARY)
        axes.set_ylabel("Inside it (% of OBA light)", color=TEXT_SECONDARY)
        axes.set_ylim(0, 100)
        axes.set_title(name, fontsize=8, color=TEXT, loc="left")
        axes.grid(True, **GRID)
        axes.legend(fontsize=7, frameon=False, loc="lower right")
    figure.suptitle(
        f"Through the Ø52 opening and L1; l_s {MAIN_SCATTERING_LENGTH_UM:g} um, 2 mm disc",
        fontsize=9, color=TEXT_SECONDARY,
    )  # fmt: skip
    figure.tight_layout()
    figure.savefig(path, dpi=130)
    plt.close(figure)


def panels(results: dict) -> tuple[dict, dict]:
    """The designs of each figure: Rob's designs, and the follow-ups with their bases."""
    names = design_order(results)
    paraxial = [n for n in names if n.startswith("S") and "Ø20" in n]
    paraxial_12 = [n for n in names if n.startswith("S") and "Ø12" in n]
    cousa = [n for n in names if n.startswith("C")]
    main = {
        "Paraxial objective (dashed: BA Ø12)": [(n, "-") for n in paraxial]
        + [(n, "--") for n in paraxial_12],
        "Cousa": [(n, "-") for n in cousa],
    }
    follow = {
        "Paraxial: S1 and follow-ups": [("S1 DFM2/M, BA Ø20", "-")]
        + [(n, "-") for n in names if n.startswith("F") and "paraxial" in n],
        "Cousa: C1 and follow-ups": [("C1 Cousa, DFM2/M", "-")]
        + [(n, "-") for n in names if n.startswith("F") and "Cousa" in n],
    }
    return main, follow


SITE_FILE = Path(__file__).resolve().parent / "results.json"
SITE_ASSUMPTIONS = [
    "Phantom: Zinter & Levene 2011 presets at 520 nm (l_s 97.9 um, g 0.9254, n 1.335); Rob's "
    "fields are at 555 nm.",
    "Emitter: a 1 um thick disc on the axis (radius as given), isotropic; the objective is "
    "refocused on it at each depth.",
    "0.17 mm N-BK7 coverslip on the tissue, air to the objective (both objectives are air "
    "objectives).",
    "Detector: 'bare detector' is Rob's 3.5 x 3.5 mm square as designed (the reference). 'PDA45' "
    "is the Thorlabs PDA45 SiPM he means (STEP TTN305143-E0W): a 3.0 x 3.0 mm active area (not "
    "3.5) with its tightest opening Ø9.9 mm 2.1 mm in front of it, no window (none found). "
    "'3.0 mm square, no opening' is the same without the opening. 'H7422 bore' is "
    "the H7422's Ø5 round photocathode behind its window and Ø7.2 bore (22 degrees half-angle at "
    "the cathode centre), as validated in Z3.",
    "Ø12 back aperture: NA 0.3 by the sine condition, NA 0.287 under the paraxial tangent "
    "mapping. With the H7422, S1 and S2 at Ø12 give the same numbers: everything the bore "
    "accepts also passes the DFM32R1/M's Ø29.2 port.",
    "fall_se: standard error of the relative fall, the two depths taken as independent; a fall "
    "within one SE of 10 % is borderline for the plan's follow-up trigger.",
    "Shares are fractions (0 to 1), geometric: no glass, coating or Fresnel loss in the optics.",
    "The paraxial objective maps angle by its tangent, so its Ø20 back aperture takes NA about "
    "0.45; the Cousa surrogate is unreliable outside its fit (see the Cousa note).",
]


def _objective(name: str, state_variant: str) -> str:
    if name.startswith("C") or "Cousa" in name:
        objective = "Cousa (black box, reversed)"
    else:
        objective = (
            "paraxial, Ø12 back aperture" if "Ø12" in name else "paraxial, Ø20 back aperture"
        )
    return f"{objective}; {state_variant}"


def site_results(results: dict, source: str, date: str) -> dict:
    """The results in the schema the WP8 site reads (``phantom_tools/site/pages_user_designs.py``):
    one entry per design, detector variant and emitter radius, at l_s 97.9 um."""
    entries = []
    for radius in results["emitter_radii_um"]:
        scattering = runs_for(results, MAIN_SCATTERING_LENGTH_UM, radius)
        for name in design_order(results):
            record = scattering[name]
            for variant in VARIANTS:
                if variant not in record:
                    continue
                depths = record[variant]
                deepest = depths[-1]
                oba_share = place(deepest, OBA)["fraction_of_emitted"]
                entry = {
                    "name": f"{name} ({variant})",
                    "objective": _objective(name, variant),
                    "emitter_radius_mm": radius / 1000.0,
                    "depths_um": [each["depth_um"] for each in depths],
                    "delivered_over_emitted": [
                        place(each, DETECTOR)["fraction_of_emitted"] for each in depths
                    ],
                    "delivered_over_oba": [
                        place(each, DETECTOR)["fraction_of_oba"] for each in depths
                    ],
                    "standard_error_over_emitted": [
                        place(each, DETECTOR)["standard_error_of_emitted"] for each in depths
                    ],
                    "fall_se": relative_change(
                        delivered(record, variant, 0), delivered(record, variant, -1)
                    )[1]
                    / 100.0,
                    "losses_at_deepest": {
                        place_name.split(" (element")[0]: share * oba_share
                        for place_name, share in deepest["losses"].items()
                    },
                }
                if name.startswith("C") or "Cousa" in name:
                    entry["note"] = (
                        "Light equal to "
                        f"{100 * deepest['outside_fit']:.0f}% of what leaves the Cousa falls "
                        "outside its surrogate's fit and is counted as lost: these numbers are a "
                        "lower bound."
                    )
                entries.append(entry)
    return {
        "source": source,
        "date": date,
        "phantom": f"Zinter 2011 l_s {MAIN_SCATTERING_LENGTH_UM:g} um (520 nm)",
        "assumptions": SITE_ASSUMPTIONS,
        "designs": entries,
    }


def write_report(quick: bool) -> Path:
    """Write the tables and figures; return the tables' file."""
    results = load(quick)
    REPORT_DIRECTORY.mkdir(exist_ok=True)
    main, follow = panels(results)
    depth_figure(results, "emitted", REPORT_DIRECTORY / "delivered_vs_depth.png", main)
    depth_figure(results, "oba", REPORT_DIRECTORY / "delivered_of_oba_vs_depth.png", main)
    depth_figure(results, "emitted", REPORT_DIRECTORY / "follow_ups_vs_depth.png", follow)
    cumulative_figure(results, REPORT_DIRECTORY / "cube_entrance_cumulative.png")
    large, small = results["emitter_radii_um"]
    sections = [
        f"Generated by `python -m user_designs.report` from `{results_path(quick).name}` "
        f"({results['photons_per_depth']} photons a depth in {results['replicates']} replicates; "
        f"RayCrafter {results['raycrafter_pin'][:7]}). Values ± SE, in percent.",
        f"## Light on the detector, % of light emitted (l_s 97.9 um, {large:g} um disc)",
        main_table(results, large),
        f"## Light on the detector, % of light emitted (l_s 97.9 um, {small:g} um disc)",
        main_table(results, small),
        f"## Where the light is lost (bare detector, {large:g} um disc)",
        losses_table(results, large, BARE),
        f"## Where the light is lost (PDA45, {large:g} um disc)",
        losses_table(results, large, PDA45),
        f"## Where the light is lost (H7422 bore, {large:g} um disc)",
        losses_table(results, large, BORE),
        "## Room for the detector behind the last lens (mm; negative: they collide)",
        clearance_table(results),
        f"## Other scattering lengths: on detector at 1000 um, % of emitted ({large:g} um disc)",
        scattering_length_table(results, large),
        f"## Cube entrance (Fig. 5b style), % of OBA light inside each port ({large:g} um disc)",
        cumulative_table(results, large),
        f"## Cube entrance, {small:g} um disc",
        cumulative_table(results, small),
        "## Cousa: light outside the surrogate's fit, as much as leaves the objective",
        outside_fit_table(results),
    ]
    if not quick:
        import datetime
        import subprocess

        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
            cwd=REPORT_DIRECTORY,
        ).stdout.strip()  # fmt: skip
        site = site_results(
            results,
            f"user_designs/score_designs.py ({results_path(quick).name}), commit {commit}",
            datetime.date.today().isoformat(),
        )
        SITE_FILE.write_text(json.dumps(site, indent=1) + "\n", encoding="utf-8")
    path = REPORT_DIRECTORY / f"wp7_tables{'_quick' if quick else ''}.md"
    path.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true")
    options = parser.parse_args(argv)
    print(write_report(options.quick))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
