"""The headline findings of the paper reproduction, in plain words: what was reproduced, what was
not, and how sure we are. Shown first on the reproduction page and, shorter, on the landing page.

The sentences are written here; every number in them is read from the committed results
(``reproduction/results/findings.json`` and the acceptance rows), so a rerun changes the numbers
but not the wording. A sentence that says a group passes or fails is chosen from the files too.
"""

from __future__ import annotations

from phantom_tools.site.frame import callout, chip, escape, issue_link, section, table, tally
from reproduction import findings

# The 30 checks, grouped by where along the light path they look. Each check belongs to exactly
# one group: the first whose test accepts its name.
REACHING_OBJECTIVE = "reaching"
LEAVING_SHAPE = "leaving_shape"
LEAVING_LEVEL = "leaving_level"
ANGLES = "angles"
LAYOUTS = "layouts"

GROUP_TESTS = (
    (REACHING_OBJECTIVE, lambda check: "OFA" in check),
    (LEAVING_SHAPE, lambda check: "OBA peaks" in check),
    (LEAVING_LEVEL, lambda check: check.startswith(("Fig. 5a OBA", "Fig. 6b"))),
    (ANGLES, lambda check: check.startswith("Fig. 5b")),
    (LAYOUTS, lambda check: True),
)
GROUP_LABELS = {
    REACHING_OBJECTIVE: "Scattered light reaching the objective (Figs 5a, 6b: OFA)",
    LEAVING_SHAPE: "How the light leaving the objective changes with depth (Fig. 5a: OBA shape)",
    LEAVING_LEVEL: "How much light leaves the objective and reaches each lens (Figs 5a, 6b)",
    ANGLES: "How widely that light spreads behind the objective (Fig. 5b)",
    LAYOUTS: "The five collection layouts, at the photocathode (Fig. 6c)",
}


def group_of(check: str) -> str:
    """The group a check belongs to."""
    return next(key for key, accepts in GROUP_TESTS if accepts(check))


def grouped(content: dict) -> dict[str, list[dict]]:
    """The findings of ``findings.json`` by group, every group present."""
    groups: dict[str, list[dict]] = {key: [] for key, _accepts in GROUP_TESTS}
    for entry in content["findings"]:
        groups[group_of(entry["check"])].append(entry)
    return groups


def _passing(entries: list[dict]) -> int:
    return sum(entry["category"] == findings.PASSES for entry in entries)


def _differences(entries: list[dict]) -> list[float]:
    """The worst differences (points) of the entries that have one."""
    return [
        entry["worst_difference_points"]
        for entry in entries
        if entry["worst_difference_points"] is not None
    ]


def _span(values: list[float], signed: bool = False) -> str:
    """ "5.1–7.1" (or one value), of absolute values unless ``signed``."""
    shown = sorted(values if signed else [abs(value) for value in values])
    form = "{:+.1f}" if signed else "{:.1f}"
    low, high = form.format(shown[0]), form.format(shown[-1])
    return low if low == high else f"{low} to {high}" if signed else f"{low}–{high}"


def _of(passing: int, total: int) -> str:
    """ "all 7" when every one passes, otherwise "5 of the 7"."""
    return f"all {total}" if passing == total else f"{passing} of the {total}"


def _named(entries: list[dict], name: str) -> dict:
    return next(entry for entry in entries if entry["check"] == name)


def _variant_fails(content: dict, key: str, focus: str = "in_focus") -> int:
    return next(v for v in content["variants"] if (v["key"], v["focus"]) == (key, focus))["fails"]


def numbers(content: dict, coated_rows: list[dict]) -> dict:
    """Every number the headline sentences use.

    Parameters
    ----------
    content
        ``findings.json``: the 30 checks of the verdict run by cause, and the variants' counts.
    coated_rows
        The acceptance rows of the verdict run with the paper's stated coatings in.
    """
    groups = grouped(content)
    level = groups[LEAVING_LEVEL]
    offsets = [entry for entry in level if entry["worst_difference_points"] is not None]
    failing_offsets = [e for e in offsets if e["category"] != findings.PASSES]
    failing_offset_names = {entry["check"] for entry in failing_offsets}
    # A coated row is named as its check, with a label after it ("Fig. 6b OBA (coated)")
    coated = [
        row
        for row in coated_rows
        if any(row["check"].startswith(name + " (") for name in failing_offset_names)
    ]
    if len(coated) != len(failing_offsets):
        raise ValueError("the coated rows do not match the failing offset checks")
    layouts = groups[LAYOUTS]
    rim = content["fig_5b_rim_test"]
    total = len(content["findings"])
    closest = content["closest_runs"]
    # The paper's second dichroic, at each place we assumed for it: (mm behind the OBA, fails)
    dichroic_2 = sorted(
        (variant["dichroic_2_mm"], variant["fails"])
        for variant in content["variants"]
        if variant["focus"] == "in_focus" and variant["dichroic_2_mm"] is not None
    )
    return {
        "total": total,
        "passing": content["counts"][findings.PASSES],
        "failing": total - content["counts"][findings.PASSES],
        "counts": content["counts"],
        "groups": groups,
        "fails_stated": _variant_fails(content, "disc_stated"),
        "fails_patent_wd": _variant_fails(content, findings.VERDICT_VARIANT, "patent_wd"),
        "reaching_total": len(groups[REACHING_OBJECTIVE]),
        "reaching_passing": _passing(groups[REACHING_OBJECTIVE]),
        "reaching_worst": max(abs(d) for d in _differences(groups[REACHING_OBJECTIVE])),
        "shape_total": len(groups[LEAVING_SHAPE]),
        "shape_passing": _passing(groups[LEAVING_SHAPE]),
        "offsets_failing": len(failing_offsets),
        "offsets_span": _span(_differences(failing_offsets)),
        "offsets_coated_passing": sum(row["passed"] for row in coated),
        "offsets_coated_span": _span([row["worst_difference_points"] for row in coated], True),
        "angles_total": len(groups[ANGLES]),
        "angles_passing": _passing(groups[ANGLES]),
        "angles_span": _span(_differences(groups[ANGLES])),
        "rim_paper": rim["paper_digitised"],
        "rim_imaging": rim["imaging_path"],
        "rim_clear": rim["clear_rims"],
        "layouts_total": len(layouts),
        "layouts_passing": _passing(layouts),
        "lens_2_only": _named(layouts, "Fig. 6c Lens 2 only")["worst_difference_points"],
        "hc125": _named(layouts, "Fig. 6c HC125")["worst_difference_points"],
        "optimised": _named(layouts, "Fig. 6c Optimised")["worst_difference_points"],
        "lens_1_only": _named(layouts, "Fig. 6c Lens 1 only")["worst_difference_points"],
        "lens_2_only_closest": closest["Fig. 6c Lens 2 only"]["worst_difference_points"],
        "hc125_closest": closest["Fig. 6c HC125"]["worst_difference_points"],
        "rim_clear_23": rim["clear_rims_23"],
        "rim_paper_23": rim["paper_digitised_23"],
        "fails_square_stated": _variant_fails(content, "square_stated"),
        "dichroic_2": dichroic_2,
    }


# ---------------------------------------------------------------- the sentences


def reproduced_items(n: dict) -> list[str]:
    """What the reproduction gets right, one HTML list item each, the surest first."""
    return [
        "<strong>The scattered light reaching the objective.</strong> "
        f"{n['reaching_passing']} of {n['reaching_total']} checks pass: within "
        f"{n['reaching_worst']:.1f} points of the paper at every depth, for all three phantoms.",
        "<strong>How the light leaving the objective changes with depth.</strong> It peaks at 2–3 "
        f"scattering lengths and then falls, as in the paper ({n['shape_passing']} of "
        f"{n['shape_total']} checks pass).",
        "<strong>How much light leaves the objective, once its coatings are in.</strong> With no "
        f"loss at the glass surfaces ours is {n['offsets_span']} points too high, and "
        f"{n['offsets_failing']} checks fail. The paper says the lenses are coated; with those "
        "coatings, taken to be on every glass surface, "
        f"{_of(n['offsets_coated_passing'], n['offsets_failing'])} pass "
        f"({n['offsets_coated_span']} points). With only its outer surfaces coated, the other way "
        "to read the paper, they fail again. The coated rows are extra: they are not in the "
        "verdict.",
    ]


def not_reproduced_items(n: dict) -> list[str]:
    """What it gets wrong, one HTML list item each, the largest miss first."""
    best_mm, best_fails = min(n["dichroic_2"], key=lambda place: place[1])
    other_fails = sorted({fails for mm, fails in n["dichroic_2"] if mm != best_mm})
    return [
        "<strong>Two of the paper's five collection layouts, by a wide margin.</strong> Near the "
        f"surface, Lens 2 only is {n['lens_2_only']:+.1f} points and HC125 {n['hc125']:+.1f} points "
        "from the paper (limit ±6). Turning Lens 2 round, which the paper does not specify, brings "
        f"Lens 2 only to {n['lens_2_only_closest']:+.2f}, just outside the limit. Nothing we tried "
        f"brings HC125 closer than {n['hc125_closest']:+.1f}. <strong>Unexplained.</strong>",
        "<strong>The paper's best layout, and Lens 1 only.</strong> Optimised is "
        f"{n['optimised']:+.1f} points and Lens 1 only {n['lens_1_only']:+.1f} (limit ±6), and our "
        "Optimised stays flat with depth where the paper's falls. With the paper's coatings, its "
        f"square photocathode and its second dichroic {best_mm:g} mm behind the objective, all "
        f"three pass and {best_fails} of {n['total']} checks fail. The paper gives neither that "
        "distance nor the dichroic's clear aperture (both are ours), and at the two other places "
        "we tried they fail "
        f"({' or '.join(map(str, other_fails))} of {n['total']}). <strong>Tested, not "
        "demonstrated.</strong>",
        "<strong>The spread of light behind the objective at depth.</strong> At 1000 µm the paper "
        f"has about {n['rim_paper']:.0f} % of the light inside a Ø38 mm circle; we have "
        f"{n['rim_imaging']:.0f} % ({n['angles_total'] - n['angles_passing']} checks fail, by "
        f"{n['angles_span']} points). Clear rims on the objective's lenses would give "
        f"{n['rim_clear']:.1f} % (a Zemax model, one phantom only), but then Ø23 holds "
        f"{n['rim_clear_23']:.1f} % where the paper has {n['rim_paper_23']:g} %. "
        "<strong>Not demonstrated.</strong>",
    ]


def group_rows(n: dict) -> list[list[str]]:
    """One row per part of the light path: its checks, how many pass, and each fail's cause."""
    rows = []
    for key, entries in n["groups"].items():
        passing = _passing(entries)
        causes = []
        for category in (findings.STATED, findings.TESTED, findings.UNEXPLAINED):
            count = sum(entry["category"] == category for entry in entries)
            if count:
                label = findings.SHORT_LABELS[category].removeprefix("fails: ")
                causes.append(f"{count} {label}")
        rows.append(
            [
                escape(GROUP_LABELS[key]),
                chip("PASS" if passing == len(entries) else "FAIL"),
                f"{passing} of {len(entries)}",
                escape("; ".join(causes)),
            ]
        )
    return rows


def headline_section(content: dict, coated_rows: list[dict], pin: str) -> str:
    """The reproduction page's first section: the result in three sentences, then what was and
    was not reproduced, then the same by part of the light path."""
    n = numbers(content, coated_rows)
    counts = n["counts"]
    summary = (
        f"<p>{chip('FAIL')} <strong>RayCrafter reproduces the paper's light as far as the "
        "objective, and through it once the paper's stated coatings are in. It does not reproduce "
        "the paper's collection layouts behind the objective.</strong> "
        f"{n['passing']} of {n['total']} checks pass and {n['failing']} fail; with the stated "
        f"coatings {n['fails_stated']} fail. Nothing is tuned to the paper, and every miss is "
        "kept as a fail.</p>"
    )
    boxes = tally(
        [
            (str(counts[findings.PASSES]), "pass", "ok"),
            (str(counts[findings.STATED]), findings.SHORT_LABELS[findings.STATED], "warn"),
            (str(counts[findings.TESTED]), findings.SHORT_LABELS[findings.TESTED], "bad"),
            (str(counts[findings.UNEXPLAINED]), findings.SHORT_LABELS[findings.UNEXPLAINED], "bad"),
        ]
    )
    reproduced = callout(
        "What we reproduced",
        "<ul>" + "".join(f"<li>{item}</li>" for item in reproduced_items(n)) + "</ul>",
        kind="ok",
    )
    missed = callout(
        "What we did not reproduce",
        "<ul>" + "".join(f"<li>{item}</li>" for item in not_reproduced_items(n)) + "</ul>",
    )
    reading = (
        "<p><strong>How to read this.</strong> Zemax gives the same answers as RayCrafter for the "
        'same set-up (<a href="z3.html">Z3</a>), so the misses come from differences between our '
        "set-up and the paper's, not from the ray tracing. The rule behind “explained” and “tested” "
        "is proposed and awaits Rob, as does whether the stated coatings enter the verdict "
        f"({issue_link(99)}, {issue_link(101)}).</p>"
    )
    by_part = (
        "<p>The same result by part of the light path, from the tissue to the detector:</p>"
        + table(["Part of the light path", "Result", "Checks passing", "The fails"], group_rows(n))
        + f'<p>Each check and its cause is listed under <a href="#causes">Every check by cause</a>. '
        f"RayCrafter commit <code>{escape(pin[:7])}</code>.</p>"
    )
    return section(
        "in-brief",
        "The findings in brief",
        summary + boxes + reproduced + missed + reading + by_part,
    )


def landing_items(content: dict, coated_rows: list[dict]) -> list[str]:
    """The landing page's three sentences on the paper: reproduced, reproduced with the coatings,
    not reproduced."""
    n = numbers(content, coated_rows)
    return [
        "<strong>Reproduced: the light reaching the objective.</strong> It agrees with the paper "
        f"within {n['reaching_worst']:.1f} points at every depth, and with Zemax at every test "
        "point (Z1). This is the part we are most sure of.",
        "<strong>Reproduced once the coatings are in: the light leaving the objective.</strong> "
        f"With no loss at the glass surfaces it is {n['offsets_span']} points above the paper, with "
        "the right shape. With the coatings the paper states, read as on every glass surface, "
        f"{_of(n['offsets_coated_passing'], n['offsets_failing'])} of those checks pass.",
        "<strong>Not reproduced: the paper's collection layouts.</strong> Two of the five "
        f"(Lens 2 only {n['lens_2_only']:+.1f} points, HC125 {n['hc125']:+.1f}) are far above the "
        "paper near the surface, and nothing we tried explains them. The paper's best layout "
        f"misses by less ({n['optimised']:+.1f}). Zemax agrees with RayCrafter on Lens 2 only, so "
        "the difference is in the set-up, not the ray tracing.",
    ]
