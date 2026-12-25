"""Write ``comparison/rim_light/``'s ``checks.json`` and ``rim_light.md`` (issue #123).

Every number and every PASS or FAIL comes from ``rim_light.json`` (the shares) and from
``z3_rim_light_checks`` (the verdict's own checks on them).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from phantom_tools.paper import load_digitised
from phantom_tools.zemax import compare_z3, z3_fig5b
from phantom_tools.zemax import z3_layout as layout
from phantom_tools.zemax import z3_rim_light_checks as checks
from phantom_tools.zemax.z3_rim_light_layouts import DISC, EVERYTHING, IMAGING_PATH, SQUARE

VARIANT_HEADINGS = {
    "imaging_path": "Imaging path",
    "no_rims": "Black rims",
    "no_annuli": "No annuli",
    "not_l8_rear": "No L8 rear annulus",
    "not_beside": "Barrel",
    "everything": "Clear rims (all)",
}


def cell(row: dict[str, Any]) -> str:
    """One check's outcome: PASS or FAIL, with its worst difference and standard error."""
    outcome = "PASS" if row["passed"] else "**FAIL**"
    if row["worst_difference_points"] is None:
        return outcome
    error = row["standard_error_points"]
    return f"{outcome} {row['worst_difference_points']:+.1f} ± {error:.2f}"


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *("| " + " | ".join(row) + " |" for row in rows),
        "",
    ]


def _names(found: list[str]) -> str:
    return "; ".join(found) if found else "none"


def headline(evaluated: dict[str, Any]) -> list[str]:
    """The result in plain words, counted from the checks."""
    rows = evaluated["coated"][SQUARE]
    turned = checks.changed_by_rim_light(rows, EVERYTHING)["now_pass"]
    black = checks.changed_by_rim_light(rows, "no_rims")["now_pass"]
    still = [name for name, row in rows[EVERYTHING].items() if not row["passed"]]
    broken = {n for v in rows for n in checks.changed_by_rim_light(rows, v)["now_fail"]}
    met = [
        each["label"]
        for each in checks.fig_5b_and_6c(rows)
        if each["within"] == each["points"] and each["fig_6c_passed"] == each["fig_6c_checks"]
    ]
    disc = checks.changed_by_rim_light(evaluated["coated"][DISC], EVERYTHING)["now_pass"]
    return [
        f"**With clear glass rims on the objective's lenses, {len(turned)} checks that fail on the "
        f"imaging path pass:** {_names(turned)}.",
        "",
        f"- **Still failing with clear rims:** {_names(still)}.",
        f"- **Passing on the imaging path but failing in any rim variant:** {_names(sorted(broken))}.",
        f"- **Turned to a pass with black rims:** {_names(black)}. The result rests on the rims "
        "being clear, which is this project's choice; the paper does not say.",
        f"- **Rim variants that meet all of Fig. 5b and all of Fig. 6c:** {_names(met)}.",
        f"- **Turned to a pass with the Ø5 mm disc instead of the paper's square:** {_names(disc)}.",
        f"- {len(rows[EVERYTHING])} of the 30 checks can be evaluated from Zemax's rays.",
        "",
        "**What does not follow.** This does not show that the paper's model had clear rims, nor "
        "that a real objective passes this light. It is not a verdict: `acceptance.py` and "
        "`findings.json` are unchanged. The Fig. 6c checks pass mainly because rim light raises the "
        "back-aperture light that Fig. 6c divides by, not because more light reaches the detector.",
        "",
    ]


def check_table(evaluated: dict[str, Any], cathode: str, losses: str) -> list[str]:
    """Every evaluable check for the verdict's run and each rim variant."""
    rows = evaluated[losses][cathode]
    verdict = evaluated["controls"][checks.VERDICT]
    body = [
        [name, cell(verdict[name]), *(cell(rows[variant][name]) for variant in VARIANT_HEADINGS)]
        for name in verdict
        if name in rows[IMAGING_PATH]
    ]
    return _table(["Check", "RayCrafter (verdict)", *VARIANT_HEADINGS.values()], body)


def coarse_grid_sentence(evaluated: dict[str, Any]) -> str:
    """Whether Z3's six depths alone change any check (RayCrafter's results, no rim light)."""
    verdict = evaluated["controls"][checks.VERDICT]
    coarse = evaluated["controls"][checks.COARSE]
    differ = [name for name, row in coarse.items() if row["passed"] != verdict[name]["passed"]]
    return (
        "Zemax's six depths are coarser than the verdict's 25 µm. Checks whose outcome that alone "
        f"changes in RayCrafter's own results: {_names(differ)}."
    )


def sensitivity_changes(evaluated: dict[str, Any]) -> list[str]:
    """For the disc and for no losses: the checks whose outcome differs from the main table's."""
    main = evaluated["coated"][SQUARE]
    body = []
    for label, losses, cathode in (
        ("Ø5 mm disc photocathode, coated", "coated", DISC),
        ("Square, no coating factors", "uncoated", SQUARE),
        ("Ø5 mm disc, no coating factors", "uncoated", DISC),
    ):
        rows = evaluated[losses][cathode]
        for name in main[IMAGING_PATH]:
            pair = [rows[variant][name] for variant in (IMAGING_PATH, EVERYTHING)]
            usual = [main[variant][name] for variant in (IMAGING_PATH, EVERYTHING)]
            if [each["passed"] for each in pair] != [each["passed"] for each in usual]:
                body.append([label, name, *(cell(each) for each in pair)])
    return _table(["Sensitivity", "Check", "Imaging path", "Clear rims (all)"], body)


def _percent(entry: dict[str, float], quantity: str = "emitted") -> str:
    return f"{100 * entry[f'fraction_of_{quantity}']:.2f} ± {100 * entry[f'se_of_{quantity}']:.2f}"


def _shares(entry: dict[str, Any]) -> dict[str, Any]:
    """A run's variants with the primary photocathode: the square, or HC125's own round one."""
    return entry["shares"].get(SQUARE, entry["shares"][DISC])


def denominator_table(results: dict[str, Any], depths_um: tuple[int, ...] = (0, 1000)) -> list[str]:
    """How much of Fig. 6c's change is the back aperture's light and how much the detector's."""
    body = []
    for entry in results["points"].values():
        if entry["depth_um"] not in depths_um:
            continue
        shares = _shares(entry)
        imaging, clear = (shares[v]["places"] for v in (IMAGING_PATH, EVERYTHING))
        only_oba = imaging["Detector"]["fraction_of_emitted"] / clear["OBA"]["fraction_of_emitted"]
        body.append(
            [
                entry["configuration"],
                str(entry["depth_um"]),
                _percent(imaging["OBA"]),
                _percent(clear["OBA"]),
                _percent(imaging["Detector"]),
                _percent(clear["Detector"]),
                _percent(imaging["Detector"], "oba"),
                _percent(clear["Detector"], "oba"),
                f"{100 * only_oba:.2f}",
                f"{100 * shares[EVERYTHING]['any_route']['fraction_of_oba']:.2f}",
            ]
        )
    header = [
        "Layout",
        "Depth (µm)",
        "OBA, imaging",
        "OBA, clear rims",
        "Detector, imaging",
        "Detector, clear rims",
        "Detector / OBA, imaging",
        "Detector / OBA, clear rims",
        "Ratio if only the OBA grew",
        "Ratio, any route behind the OBA",
    ]
    return _table(header, body)


def fig_6b_table(results: dict[str, Any], transmission: dict[str, float]) -> list[str]:
    """Fig. 6b's back aperture and detector against the paper, coated, depth by depth."""
    body = []
    for depth in layout.DEPTHS_UM:
        paper = compare_z3.paper_values("optimised", "Optimised", depth)
        shares = results["points"][f"optimised/{depth}"]["shares"][SQUARE]
        row = [str(depth)]
        for place in ("OBA", "Detector"):
            row.append(f"{100 * paper[place]:g}" if place in paper else "—")
            for variant in (IMAGING_PATH, EVERYTHING):
                value = shares[variant]["places"][place]["fraction_of_emitted"]
                row.append(f"{100 * value * transmission[place]:.2f}")
        body.append(row)
    header = [
        "Depth (µm)",
        "OBA, paper",
        "OBA, imaging",
        "OBA, clear rims",
        "Detector, paper",
        "Detector, imaging",
        "Detector, clear rims",
    ]
    return _table(header, body)


def fig_6b_distance(results: dict[str, Any], transmission: dict[str, float]) -> str:
    """The mean distance from the paper over the six depths, with and without rim light."""
    found = []
    for place in ("OBA", "Detector"):
        means = []
        for variant in (IMAGING_PATH, EVERYTHING):
            distances = [
                abs(
                    results["points"][f"optimised/{depth}"]["shares"][SQUARE][variant]["places"][
                        place
                    ]["fraction_of_emitted"]
                    * transmission[place]
                    - compare_z3.paper_values("optimised", "Optimised", depth)[place]
                )
                for depth in layout.DEPTHS_UM
            ]
            means.append(100 * sum(distances) / len(distances))
        found.append(f"{place} {means[0]:.1f} points on the imaging path, {means[1]:.1f} with rims")
    return f"Mean distance from the paper: {'; '.join(found)}."


def surface_sentence(transmission: dict[str, float]) -> str:
    """The one depth of Fig. 5a's OBA that Zemax does have at l_s 50 and 75: the surface."""
    lengths = json.loads(checks.LENGTHS_RESULTS.read_text(encoding="utf-8"))["lengths"]
    parts = []
    for nominal in (50, 75):
        entry = next(e for e in lengths if (e["nominal_l_s_um"], e["depth_um"]) == (nominal, 0))
        share = entry["rim_variants_17_1_23_38"][EVERYTHING]["oba_share_of_emitted"]
        paper = next(
            figure["points"][0]["y"]
            for figure in load_digitised()["figures"]
            if (figure["figure"], figure.get("place"), figure["l_s_um"]) == ("5a", "OBA", nominal)
        )
        parts.append(f"{100 * share * transmission['OBA'] - paper:+.1f} at l_s {nominal}")
    return (
        "At the surface alone, Fig. 5a's OBA with clear rims differs from the paper by "
        f"{' and '.join(parts)} points; at its other depths it is not known."
    )


def both_figures_table(evaluated: dict[str, Any]) -> list[str]:
    """Each rim variant against Fig. 5b's three apertures and Fig. 6c's checks."""
    lengths = json.loads(checks.LENGTHS_RESULTS.read_text(encoding="utf-8"))["lengths"]
    deep = next(e for e in lengths if e["nominal_l_s_um"] == 100 and e["depth_um"] == 1000)
    paper = [point["share_percent"] for point in deep["paper_digitised"]][:3]
    body = []
    for each in checks.fig_5b_and_6c(evaluated["coated"][SQUARE]):
        shares = deep["rim_variants_17_1_23_38"][each["variant"]]["share_of_oba"]
        body.append(
            [
                VARIANT_HEADINGS[each["variant"]],
                *(f"{100 * share - y:+.1f}" for share, y in zip(shares, paper, strict=True)),
                f"{each['within']} of {each['points']}",
                f"{each['fig_6c_passed']} of {each['fig_6c_checks']}",
            ]
        )
    header = [
        "Rims",
        "Fig. 5b Ø17.1",
        "Fig. 5b Ø23",
        "Fig. 5b Ø38",
        "Fig. 5b points within ±3",
        "Fig. 6c checks passed",
    ]
    return _table(header, body)


def leaving_table(results: dict[str, Any], depths_um: tuple[int, ...] = (0, 1000)) -> list[str]:
    """Where the off-path light leaves the imaging path, and where it stops behind the OBA."""
    entries = [e for e in results["points"].values() if e["depth_um"] in depths_um]
    names = list(dict.fromkeys(n for e in entries for n in e["off_path"]["first_missed_element"]))
    names.sort(key=lambda name: int(name.rsplit("L", 1)[1]))
    body = []
    for entry in entries:
        off_path = entry["off_path"]
        elements = off_path["first_missed_element"]
        stops = sorted(off_path["stopped_behind_oba_at"].items(), key=lambda item: -item[1])
        body.append(
            [
                entry["configuration"],
                str(entry["depth_um"]),
                *(f"{100 * elements.get(name, 0.0):.0f}" for name in names),
                f"{off_path['at_detector']['rays']} of {off_path['at_oba']['rays']}",
                ", ".join(f"{name.split(' (')[0]} {100 * share:.0f}" for name, share in stops[:3]),
            ]
        )
    header = ["Layout", "Depth (µm)", *(name.replace("Olympus ", "") for name in names)]
    return _table([*header, "Rays reaching the detector", "Others stop mostly at (%)"], body)


def ratio_table(results: dict[str, Any]) -> list[str]:
    """Detector / OBA, uncoated, for every layout, depth and rim variant."""
    body = []
    for entry in results["points"].values():
        cells = [_percent(_shares(entry)[v]["places"]["Detector"], "oba") for v in VARIANT_HEADINGS]
        body.append([entry["configuration"], str(entry["depth_um"]), *cells])
    return _table(["Layout", "Depth (µm)", *VARIANT_HEADINGS.values()], body)


def which_light(results: dict[str, Any]) -> list[str]:
    """How the off-path light got out, and whether a real objective would pass it."""
    deep = results["points"]["optimised/1000"]["off_path"]
    at_oba, at_detector = (deep[p]["share_by_first_event"] for p in ("at_oba", "at_detector"))
    gap = next(each for each in results["rim_gaps"] if "L8" in each["between"])
    return [
        f"For Optimised at 1000 µm, {100 * at_oba['annulus']:.0f} % of it first meets a flat "
        f"annulus, {100 * at_oba['edge']:.0f} % is first totally reflected at a polished lens "
        f"cylinder and {100 * at_oba['beside']:.0f} % first travels beside a lens (at the detector: "
        f"{100 * at_detector['annulus']:.0f}, {100 * at_detector['edge']:.0f} and "
        f"{100 * at_detector['beside']:.1f} %). So a barrel removes almost none of it, and black "
        f"rims nearly all. Its median angle at the back aperture is {deep['median_angle_deg']:.0f}°, "
        f"against {deep['imaging_path_median_angle_deg']:.0f}° on the imaging path.",
        "",
        f"The annuli of L8 and L9 face each other across {gap['gap_mm']:.2f} mm of air "
        f"(Ø{gap['inner_diameter_mm']:.1f} to Ø{gap['outer_diameter_mm']:.1f}), where a mounted "
        "pair would need a seat or spacer. That, and the usual ground or blackened edges, make this "
        "light unlikely in a real objective. This is inference: the patent gives no mounts.",
        "",
    ]


def markdown(results: dict[str, Any], evaluated: dict[str, Any]) -> str:
    """The whole report."""
    committed = json.loads(layout.RAYCRAFTER_RESULTS.read_text(encoding="utf-8"))
    transmission = checks.transmission_factors(committed, "optimised")
    lines = [
        "# Figs 6b and 6c with the light through the objective's lens rims (#123)",
        "",
        *headline(evaluated),
        "Written by `uv run z3-rim-light` from Zemax's saved rays (set "
        f"`{results['zemax_set']}`, l_s {results['l_s_um']:g} µm, one seed, 500 000 rays a run, no "
        "Fresnel loss). The checks, tolerances, digitised values and coating factors are "
        "`reproduction/acceptance.py`'s. The imaging path gives the committed Z3 ray counts at "
        f"every place of all {len(results['points'])} runs, or the script stops.",
        "",
        "## Every check that can be evaluated",
        "",
        "Square photocathode (HC125: its own Ø21), with the coating factors. Worst difference from "
        "the digitised paper in points, ± binomial standard error. The rim variants are #100's "
        "(`z3_fig5b.RIM_VARIANTS`); a ray must pass every opening behind the back aperture.",
        "",
        *check_table(evaluated, SQUARE, "coated"),
        f"Not evaluable ({len(evaluated['not_evaluable'])}), as Zemax has l_s 50 and 75 µm at 0 "
        f"and 1000 µm only: {_names(evaluated['not_evaluable'])}.",
        "",
        surface_sentence(transmission),
        "",
        coarse_grid_sentence(evaluated),
        "",
        "## Where the change comes from",
        "",
        "Percent of the emitted light, and detector / back aperture (OBA) in percent, no coating "
        'factors. In "if only the OBA grew" no rim light reaches the detector. "Any route" also '
        "counts light that misses an opening behind the OBA (the scene has no mounts there).",
        "",
        *denominator_table(results),
        "Against the paper's **digitised** Fig. 6b (±1-2 points), with the coating factors "
        "(Optimised, percent of the emitted light):",
        "",
        *fig_6b_table(results, transmission),
        fig_6b_distance(results, transmission),
        "",
        "## Can one treatment of the rims fit both figures?",
        "",
        "Fig. 5b columns: Zemax minus the paper at 1000 µm, l_s 100, in points of the back "
        "aperture's light. The count is over three apertures, two depths and three l_s.",
        "",
        *both_figures_table(evaluated),
        "## Which light it is",
        "",
        "Share (percent) of the off-path light inside the back aperture by the element where the "
        "ray first leaves the imaging path. The objective is the same in every layout.",
        "",
        *leaving_table(results),
        *which_light(results),
        "## Sensitivities",
        "",
        "Only the checks whose outcome differs from the main table's.",
        "",
        *sensitivity_changes(evaluated),
        "<details><summary>Detector / OBA for every layout, depth and rim variant (percent, no "
        "coating factors)</summary>",
        "",
        *ratio_table(results),
        "</details>",
        "",
        "## Limits",
        "",
        "- One seed and one scattering length for Fig. 6. All variants share the same rays.",
        "- The coating factors are for the imaging path at normal incidence; applying them to rim "
        "light is an assumption. Its Fresnel losses at steep faces are not in the trace.",
        '- Light through the collecting lenses\' rims is not in the variants ("any route" has it).',
        "- Paper values are **digitised** (±1-2 points).",
    ]
    return "\n".join(lines) + "\n"


def write(results: dict[str, Any], output: Path) -> list[Path]:
    """Evaluate the checks and write ``checks.json`` and ``rim_light.md``."""
    if set(VARIANT_HEADINGS) != set(z3_fig5b.RIM_VARIANTS):
        raise ValueError("the report's columns are not z3_fig5b.RIM_VARIANTS")
    evaluated = checks.evaluate(results)
    output.mkdir(parents=True, exist_ok=True)
    checks_file, report_file = output / "checks.json", output / "rim_light.md"
    checks_file.write_text(json.dumps(evaluated, indent=1) + "\n", encoding="utf-8")
    report_file.write_text(markdown(results, evaluated), encoding="utf-8")
    return [checks_file, report_file]
