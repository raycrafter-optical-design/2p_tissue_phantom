"""The verdict's own checks on Zemax's rays, with and without rim light (issue #123).

``acceptance.py`` decides the 30 checks from RayCrafter's results. Here Z3's shares
(``z3_rim_light_layouts``) are put in the same form, one set of "results" per rim variant, and given
to the same functions: the checks, tolerances, digitised values, interpolation and coating factors
are all ``acceptance``'s and none is repeated here.

Zemax's rays cover l_s 97.9 um at six depths, and Fig. 5b's plane at all three lengths
(``z3_fig5b_lengths``'s kept results). So 22 of the 30 checks can be evaluated; the eight on Fig. 5a
at l_s 50 and 75 cannot. The six depths are coarser than the verdict's 25 um. ``evaluate`` therefore
also returns two controls that have no rim light in them: RayCrafter's results at the same six
depths, and the verdict itself.

**The coating factors** are the verdict's, at normal incidence, from the results it uses. For rim
light they are an assumption: a rim is not said to be coated, and rim light crosses other faces.
"""

from __future__ import annotations

import json
from typing import Any

from phantom_tools.paper import load_digitised
from phantom_tools.zemax import z3_fig5b, z3_fig5b_lengths
from phantom_tools.zemax import z3_layout as layout
from phantom_tools.zemax.z3_rim_light_layouts import DISC, EVERYTHING, IMAGING_PATH, SQUARE
from reproduction import acceptance

NOMINAL_L_S_UM = layout.DEFAULT_NOMINAL_L_S
LENGTHS_RESULTS = z3_fig5b.OUTPUT_FOLDER / "lengths.json"
THREE_APERTURES_MM = tuple(z3_fig5b_lengths.APERTURE_MM.values())  # Ø17.1, Ø23, Ø38
VERDICT, COARSE = "verdict", "raycrafter_at_z3_depths"
SCALED = "scaled"
ROBUSTNESS_STEPS = 100  # the rim light is scaled in steps of 1 %
PLACE_KEYS = ("fraction_of_emitted", "se_of_emitted", "fraction_of_oba", "se_of_oba")


def primary_design(configuration: str) -> str:
    """The verdict's design for a Z3 layout (the square photocathode; HC125 has its own)."""
    return {**layout.CONFIGURATIONS, **layout.SQUARE_CONFIGURATIONS}[configuration]


def transmission_factors(committed: dict, configuration: str) -> dict[str, float]:
    """The verdict's coating factor up to each place of a Z3 layout."""
    run = acceptance.find_run(committed, primary_design(configuration), NOMINAL_L_S_UM)
    return run[acceptance.TRANSMISSION_KEY]


def evaluable(digitised: dict) -> dict:
    """The digitised figures without Fig. 5a at the lengths Z3 has at only two depths."""
    figures = [
        entry
        for entry in digitised["figures"]
        if entry["figure"] != "5a" or entry["l_s_um"] == NOMINAL_L_S_UM
    ]
    return {**digitised, "figures": figures}


def kept_lengths() -> list[dict[str, Any]]:
    """``z3_fig5b_lengths``'s kept Fig. 5b shares, at three scattering lengths and two depths."""
    return json.loads(LENGTHS_RESULTS.read_text(encoding="utf-8"))["lengths"]


def fig_5b_entries(lengths: list[dict[str, Any]], variant: str) -> list[dict[str, Any]]:
    """The kept Fig. 5b shares of a rim variant, as ``acceptance.fig_5b_curve`` reads them."""
    return [
        {
            "l_s_um": entry["l_s_um"],
            "depth_um": float(entry["depth_um"]),
            "diameters_mm": list(THREE_APERTURES_MM),
            "fraction_of_oba": entry["rim_variants_17_1_23_38"][variant]["share_of_oba"],
            "se_of_oba": entry["rim_variants_17_1_23_38"][variant]["se"],
        }
        for entry in lengths
    ]


def as_results(
    points: dict[str, dict],
    variant: str,
    cathode: str,
    committed: dict,
    lengths: list[dict[str, Any]],
) -> dict[str, Any]:
    """One rim variant's shares in the form of RayCrafter's results, uncoated.

    Parameters
    ----------
    points : dict
        ``rim_light.json``'s points.
    variant : str
        One of ``z3_fig5b.RIM_VARIANTS``.
    cathode : str
        "square" or "disc"; a layout without the square (HC125) keeps its own in both.
    committed : dict
        The verdict's results: each run's coating factors are taken from there.
    lengths : list of dict
        ``z3_fig5b_lengths``'s kept Fig. 5b shares.
    """
    runs = []
    for configuration in dict.fromkeys(entry["configuration"] for entry in points.values()):
        design = primary_design(configuration)
        reference = acceptance.find_run(committed, design, NOMINAL_L_S_UM)
        entries = sorted(
            (e for e in points.values() if e["configuration"] == configuration),
            key=lambda entry: entry["depth_um"],
        )
        shares = [e["shares"].get(cathode, e["shares"][DISC])[variant]["places"] for e in entries]
        places = {
            place: {key: [each[place][key] for each in shares] for key in PLACE_KEYS}
            for place in shares[0]
            if place != "OFA"
        }
        # a share of the OBA's light means nothing in front of it, and no check reads it
        places["OFA"] = {
            **{key: [each["OFA"][key] for each in shares] for key in PLACE_KEYS[:2]},
            **{key: [] for key in PLACE_KEYS[2:]},
        }
        runs.append(
            {
                "design": design,
                "paper_curve": reference["paper_curve"],
                "l_s_um": reference["l_s_um"],
                "depths_um": [float(entry["depth_um"]) for entry in entries],
                "places": places,
                acceptance.TRANSMISSION_KEY: reference[acceptance.TRANSMISSION_KEY],
            }
        )
    return {"runs": runs, "fig_5b": fig_5b_entries(lengths, variant)}


def at_z3_depths(committed: dict) -> dict[str, Any]:
    """RayCrafter's results with only Z3's depths: what the coarse grid alone does to a check."""
    runs = []
    for run in committed["runs"]:
        chosen = [run["depths_um"].index(float(depth)) for depth in layout.DEPTHS_UM]
        places = {
            place: {
                key: [values[index] for index in chosen] if isinstance(values, list) else values
                for key, values in entry.items()
            }
            for place, entry in run["places"].items()
        }
        runs.append({**run, "depths_um": [run["depths_um"][i] for i in chosen], "places": places})
    return {**committed, "runs": runs}


def by_name(rows: list[dict]) -> dict[str, dict]:
    """The rows of ``acceptance`` by check, without the columns that are the same in all."""
    kept = ("passed", "worst_difference_points", "worst_at_depth_um", "standard_error_points")
    return {
        row["check"]: {**{key: row[key] for key in kept}, "detail": row["detail"]} for row in rows
    }


def evaluate(results: dict[str, Any]) -> dict[str, Any]:
    """Every evaluable check for each rim variant, photocathode and set of losses.

    Returns
    -------
    dict
        ``coated`` and ``uncoated``, each ``{photocathode: {variant: {check: row}}}``; ``controls``
        (the verdict, and RayCrafter at Z3's depths); ``not_evaluable`` (names of checks);
        ``fig_6c_distances`` and ``rim_fraction_needed`` (the functions of those names).
    """
    digitised = load_digitised()
    committed = json.loads(layout.RAYCRAFTER_RESULTS.read_text(encoding="utf-8"))
    lengths = kept_lengths()
    some = evaluable(digitised)

    verdict = by_name(acceptance.acceptance_rows(committed, digitised))
    coarse = by_name(acceptance.acceptance_rows(at_z3_depths(committed), some))
    found: dict[str, Any] = {
        "controls": {VERDICT: verdict, COARSE: coarse},
        "not_evaluable": [check for check in verdict if check not in coarse],
        "coated": {},
        "uncoated": {},
    }
    for cathode in (SQUARE, DISC):
        sets = {
            variant: as_results(results["points"], variant, cathode, committed, lengths)
            for variant in z3_fig5b.RIM_VARIANTS
        }
        # the verdict's own losses (acceptance.primary_results), and none
        found["coated"][cathode] = {
            variant: by_name(acceptance.acceptance_rows(each, some))
            for variant, each in sets.items()
        }
        found["uncoated"][cathode] = {
            variant: by_name(acceptance.every_check(each, some)) for variant, each in sets.items()
        }
    found["fig_6c_distances"] = fig_6c_distances(results["points"], committed, digitised)
    found["rim_fraction_needed"] = rim_fraction_needed(results["points"], committed, digitised)
    return found


def fig_6c_distances(
    points: dict[str, dict], committed: dict, digitised: dict
) -> dict[str, dict[str, dict[str, Any]]]:
    """Every layout's distance from the paper's Fig. 6c, depth by depth (square, coated).

    Returns
    -------
    dict
        ``{paper curve: {variant: {"differences_points": {depth: model - paper}, "mean_points":
        mean absolute difference}}}`` for the imaging path and clear rims.
    """
    found: dict[str, dict[str, dict[str, Any]]] = {}
    for variant in (IMAGING_PATH, EVERYTHING):
        coated = acceptance.primary_results(as_results(points, variant, SQUARE, committed, []))
        for entry in digitised["figures"]:
            if entry["figure"] != "6c":
                continue
            name = entry["configuration"]
            design = acceptance.design_for_curve(coated, name)
            run = acceptance.find_run(coated, design, entry["l_s_um"])
            compared = acceptance.compare_curve(
                *acceptance.curve(run, "Detector", "oba"),
                entry["points"],
                acceptance.FIG_6C_TOLERANCE,
            )["points"]
            differences = {
                f"{each['depth_um'][0]:g}": each["difference_points"] for each in compared
            }
            found.setdefault(name, {})[variant] = {
                "differences_points": differences,
                "mean_points": sum(map(abs, differences.values())) / len(differences),
            }
    return found


def with_scaled_rim_light(points: dict[str, dict], fraction: float) -> dict[str, dict]:
    """The points with one variant, ``SCALED``: the imaging path plus this fraction of all the rim
    light, the same at every place, depth and layout (its errors are the imaging path's)."""
    scaled = {}
    for key, point in points.items():
        shares = point["shares"].get(SQUARE, point["shares"][DISC])
        imaging, clear = (shares[name]["places"] for name in (IMAGING_PATH, EVERYTHING))
        emitted = {
            place: entry["fraction_of_emitted"]
            + fraction * (clear[place]["fraction_of_emitted"] - entry["fraction_of_emitted"])
            for place, entry in imaging.items()
        }
        places = {}
        for place, entry in imaging.items():
            places[place] = {**entry, "fraction_of_emitted": emitted[place]}
            if place != "OFA":
                places[place]["fraction_of_oba"] = emitted[place] / emitted["OBA"]
        scaled[key] = {**point, "shares": {DISC: {SCALED: {"places": places}}}}
    return scaled


def rim_fraction_needed(
    points: dict[str, dict], committed: dict, digitised: dict
) -> dict[str, dict[str, Any]]:
    """The smallest fraction of the clear rims' light with which each check it turns passes.

    Returns
    -------
    dict
        ``{check: {"fraction": smallest passing step, "passes_above": whether every larger step up
        to 1 passes too}}``, for the Fig. 6c and fall checks that fail at 0 and pass at 1.
    """
    passed: dict[str, list[bool]] = {}
    for step in range(ROBUSTNESS_STEPS + 1):
        scaled = with_scaled_rim_light(points, step / ROBUSTNESS_STEPS)
        coated = acceptance.primary_results(as_results(scaled, SCALED, SQUARE, committed, []))
        rows = acceptance.fig_6c_rows(coated, digitised)
        rows.append(acceptance.optimised_fall_row(coated, digitised))
        for row in rows:
            passed.setdefault(row["check"], []).append(row["passed"])
    return {
        check: {"fraction": steps.index(True) / ROBUSTNESS_STEPS,
                "passes_above": all(steps[steps.index(True) :])}
        for check, steps in passed.items()
        if steps[-1] and not steps[0]
    }  # fmt: skip


def changed_by_rim_light(rows: dict[str, dict[str, dict]], variant: str) -> dict[str, list[str]]:
    """The checks a variant turns, against the imaging path of the same rays."""
    before, after = rows[IMAGING_PATH], rows[variant]
    return {
        "now_pass": [c for c in after if after[c]["passed"] and not before[c]["passed"]],
        "now_fail": [c for c in after if before[c]["passed"] and not after[c]["passed"]],
    }


def fig_5b_and_6c(rows: dict[str, dict[str, dict]]) -> list[dict[str, Any]]:
    """For each rim variant, how much of Fig. 5b (Ø17.1, Ø23 and Ø38, two depths, three lengths)
    and how many of Fig. 6c's seven checks it meets: can one treatment do both?"""
    lengths = kept_lengths()
    found = []
    for counts in z3_fig5b_lengths.variant_counts(lengths):
        checks = [
            row
            for name, row in rows[counts["variant"]].items()
            if (name.startswith("Fig. 6c") and "halves" not in name) or "relative fall" in name
        ]
        found.append(
            {
                **counts,
                "fig_6c_passed": sum(row["passed"] for row in checks),
                "fig_6c_checks": len(checks),
            }
        )
    return found
