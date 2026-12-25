"""Why each of the 30 checks passes or fails, and the primary square photocathode beside the disc
(#101, #110). Everything is worked out from committed results; no photons are traced.

The verdict run is the primary set-up in focus, with what the paper states: its 5 x 5 mm photocathode
(Rob, 2026-12-24; the datasheet's Ø5 disc before that) and its coatings (Rob, 2026-12-25; no surface
losses before that). It is compared with VARIANTS (the cathode's
shape crossed with the surface losses of #99, and Dichroic 2 at three places, under both focus
settings) and with the replacement designs of #98.

The paper states one thing that the verdict run leaves out: Dichroic 2 between the lenses, as it does
not state where. Each of the three places tried is an assumption of this reproduction. Each check
gets one of CATEGORIES, by a rule that is the same for every check (``category_of``; the agents' rule,
but for Fig. 5b, which Rob decided: log.md, 2026-12-24):

- **passes** in the verdict run. "The coatings" are this reproduction's reading of the paper: every
  air-glass face of the objective. ``outer_faces`` in the JSON says which passes rest on that;
- **stated difference**: it fails there, and passes with Dichroic 2 at every place tried;
- **tested, not demonstrated**: it passes only in a run with something the paper does not state
  (the focus, the window, an aperture's place). That shows what could cause it, not what did;
- **unexplained**: no committed full run passes it.

The three Fig. 5b checks are unexplained (Rob, 2026-12-25). Clear rims on the objective's lenses match
the paper inside Ø38, the circle the checks look at, but not inside the narrower circles, at all three
scattering lengths (#100, #111). No treatment of the rims meets #111's test, to match the paper at every
circle, depth and scattering length, so the rim test does not count as "tested".

Only full runs count: at quick settings a check near its limit can pass by chance.

It writes ``results/findings.json`` and the block in ``README.md``, which the site reads too::

    uv run python -m reproduction.findings
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass

import numpy as np

from phantom_tools.paper import load_audit, load_digitised
from phantom_tools.zemax import z3_fig5b_lengths
from phantom_tools.zemax.z3_fig5b import OUTPUT_FOLDER
from reproduction import acceptance, coating_effects
from reproduction import reproduce_zinter_levene as reproduce
from reproduction import sensitivity_fig6c as sensitivity
from reproduction import zinter_levene_design as design

FINDINGS_FILE = reproduce.RESULTS_DIRECTORY / "findings.json"
BLOCK_NAME = "findings"
FOCUS_LABELS = {"in_focus": "in focus on the emitter", "patent_wd": "patent working distance"}
DISC, SQUARE = "Ø5 disc", "5 x 5 mm square"

PASSES, STATED, TESTED, UNEXPLAINED = "passes", "stated_difference", "tested", "unexplained"
SHORT_LABELS = {
    PASSES: "passes",
    STATED: "fails: explained by what the paper states",
    TESTED: "fails: a cause tested, not demonstrated",
    UNEXPLAINED: "fails: unexplained",
}
CATEGORIES = {
    PASSES: "Passes",
    STATED: "Fails; explained by what the paper states",
    TESTED: "Fails; a possible cause was tested, but it is not demonstrated",
    UNEXPLAINED: "Fails; unexplained",
}


@dataclass(frozen=True)
class Variant:
    """One cathode with one set of surface losses, and Dichroic 2 or not.

    Attributes
    ----------
    key : str
        Its name in the JSON.
    cathode : str
        SQUARE (the primary designs, the paper's 5 x 5 mm) or DISC (the datasheet's, #98's H1).
    losses : coating_effects.CoatingSet or None
        The surface losses put in; None for none.
    label : str
        For the tables.
    assumed : bool
        Whether it has something that is our assumption, not in the paper (the PMT's window,
        Dichroic 2's place).
    dichroic_2_mm : float or None
        Where Dichroic 2 is, from the OBA; None if it is left out.
    """

    key: str
    cathode: str
    losses: coating_effects.CoatingSet | None
    label: str
    assumed: bool = False
    dichroic_2_mm: float | None = None


_WINDOW = coating_effects.SENSITIVITIES[coating_effects.WINDOW]
VERDICT_VARIANT = "square_stated"
VARIANTS = (
    Variant(VERDICT_VARIANT, SQUARE, coating_effects.STATED, "Square, stated coatings"),
    Variant("square", SQUARE, None, "Square, no surface losses"),
    Variant("disc_stated", DISC, coating_effects.STATED, "Disc, stated coatings"),
    Variant("disc", DISC, None, "Disc, no surface losses"),
    Variant(
        "square_window", SQUARE, _WINDOW, "Square, stated coatings + window (assumed here)", True
    ),
    Variant("disc_window", DISC, _WINDOW, "Disc, stated coatings + window (assumed here)", True),
    *(
        Variant(
            f"square_stated_dichroic_2_{place:g}mm".replace(".", "_"), SQUARE,
            coating_effects.STATED,
            f"Square, stated coatings, Dichroic 2 at {place:g} mm (place assumed)", True, place,
        )
        for place in design.DICHROIC_2_PLACES_MM
    ),
)  # fmt: skip
DICHROIC_2_VARIANTS = tuple(each.key for each in VARIANTS if each.dichroic_2_mm is not None)
LOSS_LABELS = (
    (None, "no surface losses"),
    (coating_effects.STATED, "stated coatings"),
    (_WINDOW, "stated coatings + window (assumed here)"),
)
LENS_2_TURNED = 12  # Lens 2 only, plano first: the paper does not say which way round it is
FIRST_SENSITIVITY_DESIGNS = range(5, 13)  # those of #29, in the committed runs of the primary ones
OUTER_FACES = coating_effects.SENSITIVITIES[coating_effects.OUTER_FACES]
DICHROIC_2_APERTURE = (
    f"Dichroic 2's Ø{design.DICHROIC_2_DIAMETER_MM:g} clear aperture is inferred (the paper states "
    "25.4 × 36 mm)"
)
FIG_5B_L_S_UM = (50, 75, 100)
# What the paper does not state that bears on a check: ids of the audit's "not_stated" list
NOT_STATED = {
    **{f"Fig. 5b Ø38 at 1000 µm, l_s {l_s} µm": ("objective_lens_rims",) for l_s in FIG_5B_L_S_UM},
    "Fig. 6c Lens 2 only": ("lens_2_only_orientation",),
    "Fig. 6c HC125": ("hc125_housing",),
    coating_effects.ORDERING_CHECK: ("lens_2_only_orientation", "hc125_housing"),
}


# ---------------------------------------------------------------- the runs


def dichroic_2_replacement(place_mm: float) -> dict[str, int]:
    """The primary (square) designs with Dichroic 2 at ``place_mm`` (#98's H6)."""
    return sensitivity.REPLACEMENTS[f"H6: Dichroic 2 at {place_mm:g} mm"]


def variant_results(results: dict, variant: Variant) -> dict:
    """A mode's results with the variant's cathode, losses and Dichroic 2 in."""
    if variant.dichroic_2_mm is not None:
        results = sensitivity.with_primaries(results, dichroic_2_replacement(variant.dichroic_2_mm))
    elif variant.cathode == DISC:
        results = sensitivity.with_primaries(results, sensitivity.DISC_DESIGNS)
    return acceptance.coated_results(results, variant.losses.key) if variant.losses else results


def check_table(results: dict, digitised: dict) -> dict[str, dict]:
    """Every check of ``results`` by name: whether it passes, its worst difference, its detail."""
    return {
        row["check"]: {
            "passed": row["passed"],
            "worst_difference_points": row["worst_difference_points"],
            "worst_at_depth_um": row["worst_at_depth_um"],
            "standard_error_points": row["standard_error_points"],
            "tolerance": row["tolerance"],
            "detail": row["detail"],
        }
        for row in acceptance.every_check(results, digitised)
    }


def variant_tables(all_results: dict[str, dict], digitised: dict) -> list[dict]:
    """Every variant under both focus settings, with its 30 checks (full runs)."""
    tables = []
    for focus in sensitivity.FOCUSES:
        results = all_results[reproduce.mode_name(False, focus)]
        for variant in VARIANTS:
            checks = check_table(variant_results(results, variant), digitised)
            tables.append(
                {
                    "key": variant.key,
                    "focus": focus,
                    "cathode": variant.cathode,
                    "label": variant.label,
                    "assumed": variant.assumed,
                    "dichroic_2_mm": variant.dichroic_2_mm,
                    "fails": sum(not check["passed"] for check in checks.values()),
                    "of": len(checks),
                    "checks": checks,
                }
            )
    return tables


def other_replacements() -> dict[str, dict[str, int]]:
    """Every other design in the place of its curve's primary one: #98's replacements (but not the
    disc, which is a variant) and designs 5-12."""
    others = {
        name: replacement
        for name, replacement in sensitivity.REPLACEMENTS.items()
        if replacement not in ({}, sensitivity.DISC_DESIGNS)
    }
    for number in FIRST_SENSITIVITY_DESIGNS:
        configuration = design.CONFIGURATIONS[number]
        others[configuration.name] = {configuration.paper_curve: number}
    return others


def other_runs(all_results: dict[str, dict], digitised: dict) -> tuple[dict, dict]:
    """For each check, the full runs of the other replacement designs that pass it, under both focus
    settings, with no losses, the stated coatings, and those and the assumed window. A run is left
    out if the check already passes without the replacement (or with only the disc of it).

    Also, for each check, the run that comes closest: its name, its worst difference and standard
    error in points, and the same run's at quick settings.
    """
    passing: dict[str, list[str]] = {}
    closest: dict[str, dict] = {}

    def keep_closest(check: str, row: dict, run_name: str, made_by: tuple) -> None:
        worst = row["worst_difference_points"]
        best = closest[check]["worst_difference_points"] if check in closest else math.inf
        if worst is not None and abs(worst) < abs(best):
            closest[check] = {"run": run_name, **row, "made_by": made_by}

    dichroic_2 = [dichroic_2_replacement(place) for place in design.DICHROIC_2_PLACES_MM]
    # The verdict's losses first, so that a run no closer than one with them is not named
    in_order = sorted(LOSS_LABELS, key=lambda each: each[0] is not coating_effects.STATED)
    for focus in sensitivity.FOCUSES:
        results = all_results[reproduce.mode_name(False, focus)]
        for losses, label in in_order:
            run = acceptance.coated_results(results, losses.key) if losses else results
            disc = sensitivity.with_primaries(run, sensitivity.DISC_DESIGNS)
            base = {
                False: check_table(run, digitised),
                True: check_table(disc, digitised),
            }
            for has_disc, table in base.items():
                cathode = "Disc" if has_disc else "Square"
                for check, row in table.items():  # first, so that a run no closer is not named
                    keep_closest(
                        check,
                        row,
                        f"{cathode}, {label}, {FOCUS_LABELS[focus]}",
                        (focus, losses, sensitivity.DISC_DESIGNS if has_disc else {}),
                    )
            for name, replacement in other_replacements().items():
                if losses is coating_effects.STATED and replacement in dichroic_2:
                    continue  # one of VARIANTS
                has_disc = replacement.get("No lenses") == sensitivity.DISC_DESIGNS["No lenses"]
                replaced = sensitivity.with_primaries(run, replacement)
                name = name.replace("H1 + ", "Disc photocathode + ")
                run_name = f"{name}, {label}, {FOCUS_LABELS[focus]}"
                for check, row in check_table(replaced, digitised).items():
                    if row["passed"] and not base[has_disc][check]["passed"]:
                        passing.setdefault(check, []).append(run_name)
                    keep_closest(check, row, run_name, (focus, losses, replacement))
    for check, best in closest.items():
        focus, losses, replacement = best.pop("made_by")
        for quick in (False, True):
            results = all_results[reproduce.mode_name(quick, focus)]
            results = sensitivity.with_primaries(results, replacement)
            results = acceptance.coated_results(results, losses.key) if losses else results
            if quick:
                best["quick"] = check_table(results, digitised)[check]
            elif check.removeprefix("Fig. 6c ") in acceptance.FIG_6C_CURVES:
                best["error_at_worst_points"] = error_at_worst(results, check, best)
    return passing, closest


def error_at_worst(results: dict, check: str, row: dict) -> float:
    """The standard error in points at the depth of a Fig. 6c check's worst difference (a row's own
    is the largest on its curve)."""
    curve = check.removeprefix("Fig. 6c ")
    run = acceptance.find_run(results, acceptance.design_for_curve(results, curve), 100)
    low, high = row["worst_at_depth_um"]
    errors = run["places"]["Detector"]["se_of_oba"]
    return 100 * max(e for z, e in zip(run["depths_um"], errors) if low <= z <= high)


def lens_2_turned_row(results: dict, digitised: dict) -> dict:
    """The verdict's Fig. 6c check on Lens 2 only with that lens turned plano first."""
    replaced = sensitivity.with_primaries(
        acceptance.primary_results(results), {"Lens 2 only": LENS_2_TURNED}
    )
    return check_table(replaced, digitised)["Fig. 6c Lens 2 only"]


def between_cathodes(results: dict, digitised: dict) -> dict[str, dict]:
    """Where the paper lies between the square and the round photocathode, with the stated coatings.

    Returns
    -------
    dict
        For Optimised and Lens 1 only (the layouts where the two miss on opposite sides), at the
        paper's digitised depths: ``depths_um``, the paper's value and each model's (percent of the
        OBA's light), and ``between_um``, the depths at which the paper's is between the two.
    """
    square = acceptance.primary_results(results)
    disc = sensitivity.with_primaries(square, sensitivity.DISC_DESIGNS)
    found = {}
    for layout in ("Optimised", "Lens 1 only"):
        entry = next(
            each
            for each in digitised["figures"]
            if each["figure"] == "6c" and each["configuration"] == layout
        )
        depths = [point["x"] for point in entry["points"]]
        paper = [point["y"] for point in entry["points"]]
        model = {}
        for name, run_set in (("square", square), ("disc", disc)):
            design_name = acceptance.design_for_curve(run_set, layout)
            run = acceptance.find_run(run_set, design_name, entry["l_s_um"])
            model_depths, values, _ = acceptance.curve(run, "Detector", "oba")
            model[name] = np.interp(depths, model_depths, values).tolist()
        found[layout] = {
            "depths_um": depths,
            "paper": paper,
            **model,
            "between_um": [
                depth
                for depth, value, one, other in zip(depths, paper, model["square"], model["disc"])
                if min(one, other) < value < max(one, other)
            ],
        }
    return found


def outer_faces_test(all_results: dict[str, dict], digitised: dict) -> dict:
    """The verdict's focus with MgF2 on the objective's outer faces only, the other reading of the
    paper's sentence on its coatings (#99): how many checks fail with each cathode, and every check
    with the square one."""
    results = all_results[reproduce.mode_name(False, "in_focus")]
    disc = sensitivity.with_primaries(results, sensitivity.DISC_DESIGNS)
    square_table, disc_table = (
        check_table(acceptance.coated_results(run, OUTER_FACES.key), digitised)
        for run in (results, disc)
    )
    return {
        "label": OUTER_FACES.label,
        "fails_disc": sum(not row["passed"] for row in disc_table.values()),
        "fails_square": sum(not row["passed"] for row in square_table.values()),
        "of": len(square_table),
        "checks_square": square_table,
    }


# ---------------------------------------------------------------- the causes


def fig_5b_paper_percent(digitised: dict) -> dict[str, float]:
    """The paper's digitised percent inside Ø38 (theta_f 10 degrees) at 1000 µm, by nominal l_s."""
    return {
        f"{entry['l_s_um']}": next(p["y"] for p in entry["points"] if p.get("x") == 10)
        for entry in digitised["figures"]
        if entry["figure"] == "5b" and entry["z_um"] == 1000
    }


def fig_5b_rim_test(fig5b: dict, digitised: dict) -> dict:
    """#100's test on Z3's saved Zemax rays (l_s 97.9 µm, 1000 µm): the percent of the OBA's light
    inside Ø38, and inside Ø23 (``*_23``), with clear lens rims, with black ones and on the imaging
    path alone, beside the paper's."""
    entry = next(each for each in fig5b["t1"] if each["depth_um"] == 1000)
    paper = {each["theta_f_deg"]: each["share_percent"] for each in entry["paper_digitised"]}
    shares = {}
    for suffix, index, theta_f_deg in (("", 2, 10), ("_23", 1, 2.9)):  # of Ø17.1, Ø23 and Ø38
        for name, variant in (
            ("clear_rims", "everything"), ("imaging_path", "imaging_path"), ("black_rims", "no_rims"),
        ):  # fmt: skip
            rays = entry["rim_variants_17_1_23_38"][variant]
            shares[name + suffix] = 100 * rays["share_of_oba"][index]
        shares["paper_digitised" + suffix] = paper[theta_f_deg]
    return {
        **shares,
        "paper_digitised_by_l_s_um": fig_5b_paper_percent(digitised),
        "l_s_traced_um": entry["l_s_um"],
    }


def fig_5b_rims_by_length(lengths: list[dict]) -> dict[str, dict[str, dict]]:
    """The rim test at 1000 µm for each scattering length (#111), with the objective's rims clear.

    Parameters
    ----------
    lengths : list of dict
        The ``lengths`` of ``comparison/fig5b/lengths.json``.

    Returns
    -------
    dict
        By nominal l_s ("50"), then by circle ("Ø38"): Zemax's percent of the back aperture's light
        inside it, the paper's, and whether they agree within the tolerance.

    Raises
    ------
    ValueError
        If a treatment of the rims meets #111's test, or clear rims no longer match Ø38 only: the
        checks' category and evidence would then have to be decided again.
    """
    rows = z3_fig5b_lengths.table_rows(lengths)
    met = [
        name for name, each in z3_fig5b_lengths.criterion(rows).items() if each["meets_criterion"]
    ] + [
        each["label"]
        for each in z3_fig5b_lengths.variant_counts(lengths)
        if each["within"] == each["points"]
    ]
    circles = {0.0: "Ø17.1", 2.9: "Ø23", 10.0: "Ø38"}
    found: dict[str, dict[str, dict]] = {str(l_s): {} for l_s in FIG_5B_L_S_UM}
    for row in rows:
        if (row["treatment"], row["depth_um"]) != ("clear_rims", 1000):
            continue
        if row["theta_f_deg"] in circles:
            found[str(row["nominal_l_s_um"])][circles[row["theta_f_deg"]]] = {
                "zemax": row["zemax_percent"],
                "paper": row["paper_percent"],
                "within_tolerance": row["within_tolerance"],
            }
    only_38 = all(
        each["Ø38"]["within_tolerance"]
        and not each["Ø23"]["within_tolerance"]
        and not each["Ø17.1"]["within_tolerance"]
        for each in found.values()
    )
    if met or not only_38:
        raise ValueError(f"Fig. 5b's rim test has another outcome (meets #111's test: {met})")
    return found


def category_of(check: str, in_focus: dict[str, dict], elsewhere: list[str]) -> str:
    """The check's category (see the module's description).

    Parameters
    ----------
    check : str
        Its name.
    in_focus : dict
        Every variant's ``check_table`` in the verdict's focus, by key.
    elsewhere : list of str
        The other full runs that pass it.
    """
    if in_focus[VERDICT_VARIANT][check]["passed"]:
        return PASSES
    if all(in_focus[key][check]["passed"] for key in DICHROIC_2_VARIANTS):
        return STATED
    return TESTED if elsewhere else UNEXPLAINED


def _worst(row: dict) -> str:
    """A check's worst difference, or its detail if it has none."""
    worst = row["worst_difference_points"]
    return row["detail"] if worst is None else f"{worst:+.1f} points"


def _dichroic_2_evidence(check: str, in_focus: dict[str, dict]) -> str:
    """The check with Dichroic 2 in the verdict's set-up, at each place tried."""
    places = [
        f"{variant.dichroic_2_mm:g} mm from the OBA it {'passes' if row['passed'] else 'fails'} "
        f"({_worst(row)})"
        for variant in VARIANTS
        if variant.key in DICHROIC_2_VARIANTS
        for row in [in_focus[variant.key][check]]
    ]
    return (
        "The paper has Dichroic 2 too, but does not state its place, so the verdict run leaves it "
        f"out. With it in, at {'; at '.join(places)}. The places are assumed here, and "
        f"{DICHROIC_2_APERTURE}."
    )


def _tested_evidence(check: str, in_focus: dict[str, dict], elsewhere: list[str]) -> str:
    """The check with Dichroic 2 in, or if no place helps the first other run that passes it."""
    if any(in_focus[key][check]["passed"] for key in DICHROIC_2_VARIANTS):
        return _dichroic_2_evidence(check, in_focus)
    return f"It passes only with something the paper does not state: {elsewhere[0]}."


def _rims_evidence(check: str, worst: float, rims: dict) -> str:
    """Fig. 5b's evidence: the rim test at the check's own l_s, and what it gets wrong."""
    clear = rims["clear_rims_by_l_s_um"][check.split("l_s ")[1].removesuffix(" µm")]
    paper = clear["Ø38"]["paper"]
    return (
        f"Ø38 holds {paper + worst:.1f} % in the model and {paper:g} % in the paper. In Zemax, clear "
        f"rims on the objective's lenses match that circle ({clear['Ø38']['zemax']:.1f} %) but not the "
        f"narrower ones: Ø23 holds {clear['Ø23']['zemax']:.1f} % (paper {clear['Ø23']['paper']:g} %) "
        f"and Ø17.1 {clear['Ø17.1']['zemax']:.1f} % ({clear['Ø17.1']['paper']:g} %). So the rims do "
        "not count as a cause: tested at all three scattering lengths, no treatment of them matches the paper "
        "at every circle and depth (zemax_runs/z3_end_to_end/comparison/fig5b/lengths.md)."
    )


def _unexplained_evidence(row: dict, best: dict | None) -> str:
    """Which pairs are in the wrong order, if it is the ordering check, and the full run that comes
    closest, with the quick run's value if that one passes."""
    detail = f"In the wrong order: {row['detail']}. " if best is None else ""
    text = detail + "No committed full run passes it."
    if best is None:
        return text
    worst = best["worst_difference_points"]
    misses_by = abs(worst) - acceptance.FIG_6C_TOLERANCE
    text += (
        f" The closest is {worst:+.2f} ± {best['error_at_worst_points']:.2f} points (limit "
        f"{best['tolerance']}, so it misses by {misses_by:.2f}): {best['run']}."
    )
    if best["quick"]["passed"]:
        text += (
            f" The same run at quick settings passes ({_worst(best['quick'])}), so this fail is a "
            "close call."
        )
    return text


def not_stated_text(check: str, audit: dict) -> str:
    """What the paper does not state that bears on the check, in the audit's words, or ""."""
    items = {each["id"]: each["item"] for each in audit["not_stated"]}
    texts = [items[key] for key in NOT_STATED.get(check, ())]
    return "; ".join(text[0].lower() + text[1:] for text in texts)


def findings(
    tables: list[dict],
    others: dict[str, list[str]],
    closest: dict[str, dict],
    rims: dict,
    outer_faces: dict,
) -> list[dict]:
    """One entry per check, in the verdict run's order: its category, its evidence, what the paper
    does not state about it, and the issues that hold it."""
    in_focus = {t["key"]: t["checks"] for t in tables if t["focus"] == "in_focus"}
    audit = load_audit()
    entries = []
    for check, row in in_focus[VERDICT_VARIANT].items():
        elsewhere = [
            f"{table['label']}, {FOCUS_LABELS[table['focus']]}"
            for table in sorted(tables, key=lambda table: table["assumed"])
            if table["checks"][check]["passed"]
        ] + others.get(check, [])
        category = category_of(check, in_focus, elsewhere)
        evidence, issues = "", [98]
        if category == PASSES:
            issues = []
        elif category == STATED:
            evidence = _dichroic_2_evidence(check, in_focus)
        elif check.startswith("Fig. 5b"):
            evidence = _rims_evidence(check, row["worst_difference_points"], rims)
            issues = [100, 111]
        elif category == TESTED:
            evidence = _tested_evidence(check, in_focus, elsewhere)
        else:
            evidence = _unexplained_evidence(row, closest.get(check))
        not_stated = "" if category == PASSES else not_stated_text(check, audit)
        if not_stated:
            evidence += f" Not stated in the paper: {not_stated}."
        entries.append(
            {
                "check": check,
                "category": category,
                "worst_difference_points": row["worst_difference_points"],
                "detail": row["detail"],
                "evidence": evidence,
                "not_stated": not_stated,
                "rests_on_every_face_coated": category == PASSES
                and not outer_faces["checks_square"][check]["passed"],
                "issues": issues,
                "passes_in": [] if category == PASSES else elsewhere,
            }
        )
    return entries


def build(all_results: dict[str, dict], fig5b: dict, lengths: list[dict]) -> dict:
    """``findings.json``'s content, from every mode's merged results, #100's results and #111's
    (``lengths``)."""
    digitised = load_digitised()
    tables = variant_tables(all_results, digitised)
    rims = fig_5b_rim_test(fig5b, digitised) | {
        "clear_rims_by_l_s_um": fig_5b_rims_by_length(lengths)
    }
    outer_faces = outer_faces_test(all_results, digitised)
    others, closest = other_runs(all_results, digitised)
    entries = findings(tables, others, closest, rims, outer_faces)
    full = all_results["full"]
    return {
        "source": "reproduction/findings.py",
        "raycrafter_pins": sorted({r[k] for r in all_results.values()
                                   for k in ("raycrafter_pin", "sensitivity_pin")}
                                  | {fig5b["raycrafter_pin"]}),
        "verdict_run": f"{SQUARE} photocathode, the paper's stated coatings, "
        f"{FOCUS_LABELS['in_focus']}, full run",
        "photons_per_depth": full["runs"][0]["photons"][0],
        "replicates": full["replicates"],
        "categories": CATEGORIES,
        "counts": {key: sum(e["category"] == key for e in entries) for key in CATEGORIES},
        "passing_resting_on_every_face_coated": sum(
            e["rests_on_every_face_coated"] for e in entries
        ),
        "outer_faces": outer_faces,
        "worse_runs": worse_runs(all_results, digitised),
        "closest_runs": closest,
        "lens_2_turned": lens_2_turned_row(full, digitised),
        "between_cathodes": between_cathodes(full, digitised),
        "fig_5b_rim_test": rims,
        "findings": entries,
        "variants": tables,
    }  # fmt: skip


# ---------------------------------------------------------------- the tables


def variant_cell(row: dict) -> str:
    """A check's worst difference and verdict, as "-8.4 FAIL"; "FAIL" if it has no difference."""
    verdict = "PASS" if row["passed"] else "FAIL"
    worst = row["worst_difference_points"]
    return verdict if worst is None else f"{worst:+.1f} {verdict}"


def shown_checks(tables: list[dict]) -> list[str]:
    """The checks of the cathode's table: those on the photocathode's light (Fig. 6c, the fall, and
    Fig. 6b's detector). The cathode cannot change the others."""
    return [
        check
        for check in tables[0]["checks"]
        if check.startswith(("Fig. 6c", "Optimised relative fall", "Fig. 6b Detector"))
        or "detector parallel" in check
    ]


def variant_rows(tables: list[dict], focus: str, keys: tuple[str, ...]) -> list[list[str]]:
    """Some variants under one focus setting: a header row, one row per check, and the count of the
    30 that fail; one column per variant."""
    chosen = [
        table for key in keys for table in tables if (table["key"], table["focus"]) == (key, focus)
    ]
    verdict = " (the verdict)" if focus == "in_focus" else ""
    labels = [t["label"] + (verdict if t["key"] == VERDICT_VARIANT else "") for t in chosen]
    rows = [["Check", *labels]]
    for check in sorted(shown_checks(tables)):
        rows.append([check, *(variant_cell(table["checks"][check]) for table in chosen)])
    rows.append(["Failing of all 30", *(str(table["fails"]) for table in chosen)])
    return rows


def cathode_rows(tables: list[dict], focus: str) -> list[list[str]]:
    """The square photocathode beside the disc, with each set of surface losses."""
    keys = tuple(each.key for each in VARIANTS if each.dichroic_2_mm is None)
    return variant_rows(tables, focus, keys)


def dichroic_2_rows(tables: list[dict], focus: str) -> list[list[str]]:
    """The primary set-up, with Dichroic 2 left out and at each place tried."""
    return variant_rows(tables, focus, (VERDICT_VARIANT, *DICHROIC_2_VARIANTS))


def count_rows(tables: list[dict]) -> list[list[str]]:
    """How many of the 30 checks fail in every variant, under both focus settings."""
    rows = [["Failing of 30, full runs", *(label.capitalize() for label in FOCUS_LABELS.values())]]
    for variant in VARIANTS:
        fails = {t["focus"]: str(t["fails"]) for t in tables if t["key"] == variant.key}
        if variant.key == VERDICT_VARIANT:
            fails["in_focus"] += " (the verdict)"
        rows.append([variant.label, *(fails[focus] for focus in FOCUS_LABELS)])
    return rows


def worse_runs(all_results: dict[str, dict], digitised: dict) -> list[dict]:
    """The other designs' full runs in the verdict's set-up (in focus, stated coatings) that fail more
    checks than the verdict run: each one's designs and count. The count table leaves them out."""
    results = acceptance.primary_results(all_results[reproduce.mode_name(False, "in_focus")])

    def failing(run: dict) -> int:
        return sum(not row["passed"] for row in check_table(run, digitised).values())

    limit = failing(results)
    worse = []
    for replacement in other_replacements().values():
        fails = failing(sensitivity.with_primaries(results, replacement))
        if fails > limit:
            names = [design.CONFIGURATIONS[number].name for number in replacement.values()]
            worse.append({"designs": names, "fails": fails})
    return worse


def count_table_note(content: dict) -> str:
    """What the count table lists, and the committed runs it leaves out that do worse."""
    left_out = "; ".join(
        " with ".join(f"design {name.removesuffix(' (sensitivity)')}" for name in each["designs"])
        + f" ({each['fails']} fail)"
        for each in content["worse_runs"]
    )
    return (
        f"The table lists {len(VARIANTS)} variants, not every committed run. These, left out, do "
        f"worse than the verdict run (in focus, stated coatings): {left_out}."
    )


def coatings_condition(content: dict) -> str:
    """How far the passes rest on this reproduction's reading of the coatings."""
    outer = content["outer_faces"]
    return (
        f"{content['passing_resting_on_every_face_coated']} of the {content['counts'][PASSES]} "
        "passing checks rest on this reproduction's reading of the paper, that every air–glass face "
        "of the objective is coated. With only its outer faces coated they fail, and "
        f"{outer['fails_square']} of {outer['of']} fail ({outer['fails_disc']} with the disc)."
    )


def _markdown_table(rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join([lines[0], "|" + "---|" * len(rows[0]), *lines[1:]])


def markdown(content: dict) -> str:
    """The README's block: the counts, every failing check with its evidence, and the cathode's
    table under both focus settings."""
    counts = [["Category", "Checks"]] + [
        [title, str(content["counts"][key])] for key, title in content["categories"].items()
    ]
    failing = [["Check", "Worst difference", "Category", "Evidence", "Issues"]] + [
        [
            entry["check"],
            _points(entry["worst_difference_points"]),
            SHORT_LABELS[entry["category"]],
            entry["evidence"],
            ", ".join(f"#{issue}" for issue in entry["issues"]),
        ]
        for entry in by_category(content)
        if entry["category"] != PASSES
    ]
    parts = [
        f"Generated by `findings.py` from the committed full runs ({content['photons_per_depth']} "
        f"photons a depth, {content['replicates']} replicates; RayCrafter "
        f"{', '.join(pin[:8] for pin in content['raycrafter_pins'])}). Verdict run: "
        f"{content['verdict_run']}. Paper values are **digitised**.",
        _markdown_table(counts),
        coatings_condition(content),
        _markdown_table(failing),
        "**Failing checks in the verdict run and beside it.** "
        + count_table_note(content)
        + f" {DICHROIC_2_APERTURE}, and its place is assumed here.",
        _markdown_table(count_rows(content["variants"])),
        "**The photocathode's shape and the surface losses.** Worst difference in points and "
        "verdict, for the checks on the photocathode's light. Only the first column in focus is "
        "the verdict. The window is **assumed here**: the paper mentions none.",
    ]
    for focus, label in FOCUS_LABELS.items():
        parts += [
            f"{label.capitalize()}:",
            _markdown_table(cathode_rows(content["variants"], focus)),
        ]
    parts += [
        "**Dichroic 2.** The paper states that it is in the model, not where. "
        f"{DICHROIC_2_APERTURE}, and the three places are **assumed here**.",
    ]
    for focus, label in FOCUS_LABELS.items():
        parts += [
            f"{label.capitalize()}:",
            _markdown_table(dichroic_2_rows(content["variants"], focus)),
        ]
    return "\n\n".join(parts)


def _points(worst: float | None) -> str:
    return "" if worst is None else f"{worst:+.1f}"


def by_category(content: dict) -> list[dict]:
    """The findings in the order of CATEGORIES."""
    order = list(content["categories"])
    return sorted(content["findings"], key=lambda entry: order.index(entry["category"]))


def main() -> None:
    """Write ``findings.json`` and the README's block."""
    fig5b = json.loads((OUTPUT_FOLDER / "fig5b.json").read_text(encoding="utf-8"))
    lengths = json.loads((OUTPUT_FOLDER / "lengths.json").read_text(encoding="utf-8"))["lengths"]
    content = build(sensitivity.every_design_results(), fig5b, lengths)
    FINDINGS_FILE.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n")
    print(FINDINGS_FILE)
    reproduce.replace_readme_block(BLOCK_NAME, markdown(content))


if __name__ == "__main__":
    main()
