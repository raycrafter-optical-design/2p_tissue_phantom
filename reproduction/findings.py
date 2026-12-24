"""Why each of the 30 checks passes or fails, and the paper's square photocathode beside the disc
(#101). Everything is worked out from committed results; no photons are traced.

The verdict run is the primary set-up in focus: Ø5 disc, no surface losses. It is compared with
VARIANTS (the cathode's shape crossed with the surface losses of #99, under both focus settings) and
with the replacement designs of #98. Each check then gets one of CATEGORIES, by a rule that is the
same for every check (``category_of``):

- **passes** in the verdict run;
- **stated difference**: it fails there, and passes when everything the paper states about the
  surfaces and the cathode is put in at once (STATED_VARIANT). It is not enough that it passes with
  one of them alone, as the paper's model had them all;
- **tested, not demonstrated**: it passes only in a run with something the paper does not state
  (the focus, the window, an aperture's place), or a test outside the checks can make the difference
  (Fig. 5b's lens rims, #100). That shows what could cause it, not what did;
- **unexplained**: no committed full run passes it.

Only full runs count: at quick settings a check near its limit can pass by chance.

It writes ``results/findings.json`` and the block in ``README.md``, which the site reads too::

    uv run python -m reproduction.findings
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass

from phantom_tools.paper import load_digitised
from phantom_tools.zemax.z3_fig5b import APERTURE_38_MM, OUTPUT_FOLDER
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
    STATED: "explained by the paper's text",
    TESTED: "tested, not demonstrated",
    UNEXPLAINED: "unexplained",
}
CATEGORIES = {
    PASSES: "Passes",
    STATED: "Fails; explained by something the paper states and the verdict run leaves out",
    TESTED: "Fails; a possible cause was tested, but it is not demonstrated",
    UNEXPLAINED: "Fails; unexplained",
}


@dataclass(frozen=True)
class Variant:
    """One cathode with one set of surface losses.

    Attributes
    ----------
    key : str
        Its name in the JSON.
    cathode : str
        DISC (the primary designs) or SQUARE (the paper's 5 x 5 mm, #98's H1).
    losses : coating_effects.CoatingSet or None
        The surface losses put in; None for none.
    label : str
        For the tables.
    assumed : bool
        Whether it has something that is our assumption, not in the paper (the PMT's window).
    """

    key: str
    cathode: str
    losses: coating_effects.CoatingSet | None
    label: str
    assumed: bool = False


_WINDOW = coating_effects.SENSITIVITIES[coating_effects.WINDOW]
VERDICT_VARIANT, STATED_VARIANT = "disc", "square_stated"
VARIANTS = (
    Variant(VERDICT_VARIANT, DISC, None, "Disc, no losses"),
    Variant("disc_stated", DISC, coating_effects.STATED, "Disc, stated coatings"),
    Variant("square", SQUARE, None, "Square, no losses"),
    Variant(STATED_VARIANT, SQUARE, coating_effects.STATED, "Square, stated coatings"),
    Variant("disc_window", DISC, _WINDOW, "Disc, stated coatings + window (our assumption)", True),
    Variant(
        "square_window", SQUARE, _WINDOW, "Square, stated coatings + window (our assumption)", True
    ),
)
LOSS_LABELS = (
    (None, "no losses"),
    (coating_effects.STATED, "stated coatings"),
    (_WINDOW, "stated coatings + window (our assumption)"),
)
ALL_STATED = "the stated coatings and the 5 x 5 mm photocathode in"
FIRST_SENSITIVITY_DESIGNS = range(5, 13)  # those of #29, in the committed runs of the primary ones
# What each paper-stated difference is called when it brings a check within tolerance by itself
STATED_ALONE = {
    "disc_stated": ("the stated coatings", 99),
    "square": ("the 5 x 5 mm photocathode", 98),
}


# ---------------------------------------------------------------- the runs


def variant_results(results: dict, variant: Variant) -> dict:
    """A mode's results with the variant's cathode and losses in."""
    if variant.cathode == SQUARE:
        results = sensitivity.with_primaries(results, sensitivity.H1)
    return acceptance.coated_results(results, variant.losses.key) if variant.losses else results


def check_table(results: dict, digitised: dict) -> dict[str, dict]:
    """Every check of ``results`` by name: whether it passes, its worst difference, its detail."""
    return {
        row["check"]: {
            "passed": row["passed"],
            "worst_difference_points": row["worst_difference_points"],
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
                    "fails": sum(not check["passed"] for check in checks.values()),
                    "of": len(checks),
                    "checks": checks,
                }
            )
    return tables


def other_replacements() -> dict[str, dict[str, int]]:
    """Every other design in the place of its curve's primary one: #98's replacements (but not H1,
    which is a variant) and designs 5-12."""
    others = {
        name: replacement
        for name, replacement in sensitivity.REPLACEMENTS.items()
        if replacement not in ({}, sensitivity.H1)
    }
    for number in FIRST_SENSITIVITY_DESIGNS:
        configuration = design.CONFIGURATIONS[number]
        others[configuration.name] = {configuration.paper_curve: number}
    return others


def other_runs(all_results: dict[str, dict], digitised: dict) -> tuple[dict, dict]:
    """For each check, the full runs of the other replacement designs that pass it, under both focus
    settings, with no losses, the stated coatings, and those and the assumed window. A run is left
    out if the check already passes without the replacement (or with only the square of it).

    Also, for each check, the run that comes closest: (worst difference in points, its name).
    """
    passing: dict[str, list[str]] = {}
    closest: dict[str, tuple[float, str]] = {}

    def keep_closest(check: str, row: dict, run_name: str) -> None:
        worst = row["worst_difference_points"]
        if worst is not None and abs(worst) < abs(closest.get(check, (math.inf,))[0]):
            closest[check] = (worst, run_name)

    for focus in sensitivity.FOCUSES:
        results = all_results[reproduce.mode_name(False, focus)]
        for losses, label in LOSS_LABELS:
            run = acceptance.coated_results(results, losses.key) if losses else results
            square = sensitivity.with_primaries(run, sensitivity.H1)
            base = {
                False: check_table(run, digitised),
                True: check_table(square, digitised),
            }
            for has_square, table in base.items():
                cathode = "Square" if has_square else "Disc"
                for check, row in table.items():  # first, so that a run no closer is not named
                    keep_closest(check, row, f"{cathode}, {label}, {FOCUS_LABELS[focus]}")
            for name, replacement in other_replacements().items():
                has_square = replacement.get("No lenses") == sensitivity.H1["No lenses"]
                replaced = sensitivity.with_primaries(run, replacement)
                name = name.replace("H1 + ", "Square photocathode + ")
                run_name = f"{name}, {label}, {FOCUS_LABELS[focus]}"
                for check, row in check_table(replaced, digitised).items():
                    if row["passed"] and not base[has_square][check]["passed"]:
                        passing.setdefault(check, []).append(run_name)
                    keep_closest(check, row, run_name)
    return passing, closest


# ---------------------------------------------------------------- the causes


def fig_5b_rim_test(fig5b: dict) -> dict:
    """#100's test on Z3's saved Zemax rays (l_s 97.9 µm, 1000 µm): the percent of the OBA's light
    inside Ø38 with clear lens rims, with black ones and on the imaging path alone, and whether the
    first is within the check's tolerance of the paper."""
    entry = next(each for each in fig5b["t1"] if each["depth_um"] == 1000)
    index = fig5b["diameters_mm"].index(APERTURE_38_MM)
    paper = next(
        each["share_percent"] for each in entry["paper_digitised"] if each["theta_f_deg"] == 10
    )
    shares = {
        "clear_rims": 100 * entry["curves"]["in_oba"]["share_of_oba"][index],
        "imaging_path": 100 * entry["curves"]["sequential"]["share_of_oba"][index],
        "black_rims": 100 * entry["rim_variants_17_1_23_38"]["no_rims"]["share_of_oba"][2],
    }
    return {
        **shares,
        "paper_digitised": paper,
        "within_tolerance": abs(shares["clear_rims"] - paper) <= acceptance.FIG_5A_6B_TOLERANCE,
    }


def category_of(check: str, in_focus: dict[str, dict], elsewhere: list[str], rims: dict) -> str:
    """The check's category (see the module's description).

    Parameters
    ----------
    check : str
        Its name.
    in_focus : dict
        Every variant's ``check_table`` in the verdict's focus, by key.
    elsewhere : list of str
        The other full runs that pass it.
    rims : dict
        ``fig_5b_rim_test``.
    """
    if in_focus[VERDICT_VARIANT][check]["passed"]:
        return PASSES
    if in_focus[STATED_VARIANT][check]["passed"]:
        return STATED
    if elsewhere or (check.startswith("Fig. 5b") and rims["within_tolerance"]):
        return TESTED
    return UNEXPLAINED


def _worst(row: dict) -> str:
    """A check's worst difference, or its detail if it has none."""
    worst = row["worst_difference_points"]
    return row["detail"] if worst is None else f"{worst:+.1f} points"


def _stated_evidence(check: str, in_focus: dict[str, dict]) -> tuple[str, list[int]]:
    """Which of the stated differences bring the check within tolerance alone, its value with all
    of them in, and the issues."""
    alone = [each for key, each in STATED_ALONE.items() if in_focus[key][check]["passed"]]
    names = " or ".join(name for name, _issue in alone)
    text = f"With {ALL_STATED}: {_worst(in_focus[STATED_VARIANT][check])}. " + (
        f"It passes with {names} alone." if alone else "Neither alone is enough."
    )
    return text, [issue for _name, issue in alone] or [98, 99]


def _rims_evidence(check: str, rims: dict) -> str:
    text = (
        "Clear lens-rim annuli and edges inside the objective can make such a tail: in our Zemax "
        f"model (l_s 100 only) Ø38 holds {rims['clear_rims']:.1f} % with clear rims and "
        f"{rims['black_rims']:.1f} % with black ones (paper {rims['paper_digitised']:g} %). "
        "Whether the paper's model had clear rims is unknown."
    )
    return text if check.endswith("l_s 100 µm") else text + " This l_s was not traced."


def findings(
    tables: list[dict], others: dict[str, list[str]], closest: dict[str, tuple], rims: dict
) -> list[dict]:
    """One entry per check, in the verdict run's order: its category, its evidence and the issues
    that hold it."""
    in_focus = {t["key"]: t["checks"] for t in tables if t["focus"] == "in_focus"}
    entries = []
    for check, row in in_focus[VERDICT_VARIANT].items():
        elsewhere = [
            f"{table['label']}, {FOCUS_LABELS[table['focus']]}"
            for table in sorted(tables, key=lambda table: table["assumed"])
            if table["checks"][check]["passed"]
        ] + others.get(check, [])
        category = category_of(check, in_focus, elsewhere, rims)
        evidence, issues = "", []
        if category == STATED:
            evidence, issues = _stated_evidence(check, in_focus)
        elif check.startswith("Fig. 5b"):
            evidence, issues = _rims_evidence(check, rims), [100]
        elif category == TESTED:
            evidence = (
                f"With {ALL_STATED} it still fails: {_worst(in_focus[STATED_VARIANT][check])}. "
                f"It passes with something the paper does not state, for example: {elsewhere[0]}."
            )
            issues = [98]
        elif category == UNEXPLAINED:
            evidence = (
                f"With {ALL_STATED}: {_worst(in_focus[STATED_VARIANT][check])}. "
                "No committed full run passes it."
            )
            if check in closest:
                worst, name = closest[check]
                evidence += f" The closest is {worst:+.2f} points: {name}."
            issues = [98]
        entries.append(
            {
                "check": check,
                "category": category,
                "worst_difference_points": row["worst_difference_points"],
                "detail": row["detail"],
                "evidence": evidence,
                "issues": issues,
                "passes_in": [] if category == PASSES else elsewhere,
            }
        )
    return entries


def build(all_results: dict[str, dict], fig5b: dict) -> dict:
    """``findings.json``'s content, from every mode's merged results and #100's results."""
    digitised = load_digitised()
    tables = variant_tables(all_results, digitised)
    rims = fig_5b_rim_test(fig5b)
    entries = findings(tables, *other_runs(all_results, digitised), rims)
    full = all_results["full"]
    return {
        "source": "reproduction/findings.py",
        "raycrafter_pins": sorted({r[k] for r in all_results.values()
                                   for k in ("raycrafter_pin", "sensitivity_pin")}
                                  | {fig5b["raycrafter_pin"]}),
        "verdict_run": f"{DISC}, no surface losses, {FOCUS_LABELS['in_focus']}, full run",
        "photons_per_depth": full["runs"][0]["photons"][0],
        "replicates": full["replicates"],
        "categories": CATEGORIES,
        "counts": {key: sum(e["category"] == key for e in entries) for key in CATEGORIES},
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


def cathode_rows(tables: list[dict], focus: str) -> list[list[str]]:
    """The cathode's table under one focus setting: a header row, one row per check, and the count
    of the 30 that fail; one column per variant."""
    chosen = [table for table in tables if table["focus"] == focus]
    verdict = " (the verdict)" if focus == "in_focus" else ""
    labels = [t["label"] + (verdict if t["key"] == VERDICT_VARIANT else "") for t in chosen]
    rows = [["Check", *labels]]
    for check in sorted(shown_checks(tables)):
        rows.append([check, *(variant_cell(table["checks"][check]) for table in chosen)])
    rows.append(["Failing of all 30", *(str(table["fails"]) for table in chosen)])
    return rows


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
        _markdown_table(failing),
        "**The photocathode's shape and the surface losses.** Worst difference in points and "
        "verdict, for the checks on the photocathode's light. Only the first column in focus is "
        "the verdict. The window is **our assumption**: the paper mentions none.",
    ]
    for focus, label in FOCUS_LABELS.items():
        parts += [
            f"{label.capitalize()}:",
            _markdown_table(cathode_rows(content["variants"], focus)),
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
    content = build(sensitivity.every_design_results(), fig5b)
    FINDINGS_FILE.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n")
    print(FINDINGS_FILE)
    reproduce.replace_readme_block(BLOCK_NAME, markdown(content))


if __name__ == "__main__":
    main()
