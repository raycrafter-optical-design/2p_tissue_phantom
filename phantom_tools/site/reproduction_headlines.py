"""The headline findings of the paper reproduction, in plain words: what matches the paper, what
matches only if every glass surface of the objective is coated, and what does not. Shown first on the reproduction
page and, shorter, on the landing page.

The sentences are written here; every number in them is read from the committed results
(``reproduction/results/findings.json``, the transmissions and the Z3 comparison). Each sentence
that states an outcome ("all three pass", "just outside") is checked against the files by
``numbers``: if a rerun makes one untrue, the site does not build until the sentence is rewritten.
"""

from __future__ import annotations

import re

from phantom_tools.site.frame import (
    DIGITISED,
    REPOSITORY_URL,
    callout,
    chip,
    escape,
    issue_link,
    more_detail,
    section,
    table,
    tally,
)
from reproduction import acceptance, findings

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
    LEAVING_LEVEL: "How much light leaves the objective and reaches each part of the best path "
    "(Figs 5a, 6b)",
    ANGLES: "How widely that light spreads behind the objective (Fig. 5b)",
    LAYOUTS: "The five collection layouts, at the photocathode (Fig. 6c)",
}

LAYOUT_CURVES = ("Optimised", "Lens 2 only", "HC125", "Lens 1 only", "No lenses")
OPTIMISED, LENS_2_ONLY, HC125, LENS_1_ONLY = (f"Fig. 6c {name}" for name in LAYOUT_CURVES[:4])
ORDERING = "Fig. 6c ordering of the five configurations"
FALL = "Optimised relative fall over 0-1000 µm matches the digitised fall"
LENS_2_TURNED = "12 Lens 2 only, plano first"  # the primary Lens 2 only with the lens turned
NO_LENSES = "Fig. 6c No lenses"
LAYOUT_LIMIT_POINTS = acceptance.FIG_6C_TOLERANCE
EARLIER_VERDICT = "disc"  # the variant that was the verdict until #110: round, no surface losses
Z3_LAYOUTS = {
    "optimised": "Optimised",
    "lens_2_only": "Lens 2 only",
    "hc125": "HC125",
    "lens_1_only": "Lens 1 only",
    "no_lenses": "No lenses",
}
NUMBER_WORDS = {
    2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
}  # fmt: skip


def group_of(check: str) -> str:
    """The group a check belongs to."""
    return next(key for key, accepts in GROUP_TESTS if accepts(check))


def grouped(content: dict) -> dict[str, list[dict]]:
    """The findings of ``findings.json`` by group, every group present."""
    groups: dict[str, list[dict]] = {key: [] for key, _accepts in GROUP_TESTS}
    for entry in content["findings"]:
        groups[group_of(entry["check"])].append(entry)
    return groups


def _require(holds: bool, sentence: str) -> None:
    """Refuse to build a sentence the files no longer support."""
    if not holds:
        raise ValueError(
            f"The headline text is out of date ({sentence}): rewrite it in "
            "phantom_tools/site/reproduction_headlines.py"
        )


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


def _listed(names: list[str]) -> str:
    """Names as a sentence has them: "A, B and C"."""
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _variant(content: dict, key: str, focus: str = "in_focus") -> dict:
    return next(v for v in content["variants"] if (v["key"], v["focus"]) == (key, focus))


def _all_pass(variant: dict, checks: tuple[str, ...]) -> bool:
    return all(variant["checks"][check]["passed"] for check in checks)


def _wrong_pairs(detail: str) -> dict[str, list[int]]:
    """The ordering check's detail ("0 µm: Optimised / HC125; 200 µm: ...") as each layout that
    is above Optimised in the model, against the paper's order, with the depths (µm) where it is."""
    above: dict[str, list[int]] = {}
    for part in detail.split(";"):
        depth, _, pairs = part.partition(" µm:")
        for layout in re.findall(r"Optimised / ([^,;]+)", pairs):
            above.setdefault(layout.strip(), []).append(int(depth))
    return above


def _real_angle_percent(transmission: dict) -> str:
    """The coated objective's transmission at the rays' real angles, over the depths and the ways s
    and p can mix ("76.6–77.8")."""
    ratios = [
        each[name]
        for each in transmission["real_angle"]
        for name in ("ratio_mean_mixed", "ratio_mean")
    ]
    low, high = (100 * transmission["coated"] * end(ratios) for end in (min, max))
    return f"{low:.1f}–{high:.1f}"


def numbers(
    content: dict,
    transmission: dict,
    manufacturer_percent: float,
    z3: dict,
) -> dict:
    """Every number the headline sentences use, with each stated outcome checked.

    Parameters
    ----------
    content
        ``findings.json``: the 30 checks of the verdict run by cause, and the variants' tables.
    transmission
        The verdict run's ``objective_transmission`` (the coated objective's transmission).
    manufacturer_percent
        The manufacturer's published transmission of the objective at 520 nm, in percent.
    z3
        The Z3 comparison (RayCrafter against Zemax, end to end).

    Raises
    ------
    ValueError
        If the files no longer support a sentence.
    """
    groups = grouped(content)
    total = len(content["findings"])
    verdict = _variant(content, findings.VERDICT_VARIANT)["checks"]

    reaching, shape = groups[REACHING_OBJECTIVE], groups[LEAVING_SHAPE]
    _require(_passing(reaching) == len(reaching), "the light reaching the objective matches")
    _require(_passing(shape) == len(shape), "the shape with depth matches")

    # The checks that need the coatings: they fail with no surface losses and pass in the verdict
    no_losses = _variant(content, "square")["checks"]
    offsets = [
        entry
        for entry in groups[LEAVING_LEVEL]
        if entry["worst_difference_points"] is not None and not no_losses[entry["check"]]["passed"]
    ]
    uncoated = [no_losses[entry["check"]]["worst_difference_points"] for entry in offsets]
    _require(bool(offsets) and _passing(offsets) == len(offsets), "with every face coated all pass")
    _require(all(d > 0 for d in uncoated), "with no surface losses the light leaving is too high")
    _require(
        content["passing_resting_on_every_face_coated"] == len(offsets)
        and not any(
            content["outer_faces"]["checks_square"][entry["check"]]["passed"] for entry in offsets
        ),
        "with only the outer faces coated they fail",
    )

    angles = groups[ANGLES]
    rim = content["fig_5b_rim_test"]
    paper_38 = rim["paper_digitised_by_l_s_um"]
    model_38 = [
        paper_38[re.search(r"l_s (\d+)", entry["check"]).group(1)]
        + entry["worst_difference_points"]
        for entry in angles
    ]
    _require(_passing(angles) == 0, "no Fig. 5b check passes")
    _require(
        abs(rim["clear_rims_23"] - rim["paper_digitised_23"])
        > abs(rim["black_rims_23"] - rim["paper_digitised_23"]),
        "clear rims make the narrower circle worse",
    )
    clear_rims = rim["clear_rims_by_l_s_um"]
    _require(
        set(clear_rims) == set(paper_38)
        and all(
            circles["Ø38"]["within_tolerance"] and not circles["Ø23"]["within_tolerance"]
            for circles in clear_rims.values()
        ),
        "clear rims match the Ø38 circle at every scattering length, but not the narrower one",
    )
    _require(
        all(entry["category"] == findings.UNEXPLAINED for entry in angles),
        "the Fig. 5b checks are unexplained",
    )

    failing_layouts = [name for name in LAYOUT_CURVES if not verdict[f"Fig. 6c {name}"]["passed"]]
    _require(
        set(failing_layouts) == {"Optimised", "Lens 2 only", "HC125", "Lens 1 only"},
        "four of the five layouts fail",
    )
    closest = content["closest_runs"]
    lens_2_closest, hc125_closest = closest[LENS_2_ONLY], closest[HC125]
    _require(
        lens_2_closest["run"].startswith(LENS_2_TURNED)
        and "no surface losses, in focus" in lens_2_closest["run"],
        "Lens 2 only is closest with the lens turned and no surface losses",
    )
    _require(
        not lens_2_closest["passed"]
        and abs(lens_2_closest["worst_difference_points"]) < LAYOUT_LIMIT_POINTS + 0.5,
        "Lens 2 only is then just outside the limit",
    )
    turned = content["lens_2_turned"]
    _require(
        not turned["passed"] and abs(turned["worst_difference_points"]) < LAYOUT_LIMIT_POINTS + 0.5,
        "Lens 2 only with the lens turned is just outside the limit",
    )
    _require("window" in hc125_closest["run"], "HC125 is closest with an assumed window")
    _require(not hc125_closest["passed"], "HC125 fails in every full run")

    above_optimised = _wrong_pairs(verdict[ORDERING]["detail"])
    _require(not verdict[ORDERING]["passed"] and above_optimised, "the ranking differs")
    fall = re.search(
        r"model ([\d.]+) -> ([\d.]+) %.*digitised ([\d.]+) -> ([\d.]+) %", verdict[FALL]["detail"]
    )
    fall_values = [float(value) for value in fall.groups()]
    model_fall, paper_fall = fall_values[0] - fall_values[1], fall_values[2] - fall_values[3]
    _require(
        not verdict[FALL]["passed"] and 0 < model_fall < paper_fall,
        "the model's Optimised falls, but by less than the paper's",
    )

    # The paper's second dichroic, at each distance behind the OBA assumed for it
    three = (OPTIMISED, LENS_1_ONLY, FALL)
    places = sorted(
        (variant for variant in content["variants"] if variant["dichroic_2_mm"] is not None),
        key=lambda variant: variant["fails"],
    )
    in_focus = [variant for variant in places if variant["focus"] == "in_focus"]
    best, others = in_focus[0], in_focus[1:]
    _require(_all_pass(best, three), "all three pass with the second dichroic at its best place")
    _require(
        not any(_all_pass(variant, three) for variant in others),
        "they do not all pass at the other places",
    )
    _require(
        not _all_pass(_variant(content, best["key"], "patent_wd"), three),
        "they do not all pass at the patent working distance",
    )

    categories = {entry["check"]: entry["category"] for entry in content["findings"]}
    _require(
        categories[LENS_2_ONLY] == categories[HC125] == findings.UNEXPLAINED,
        "Lens 2 only and HC125 are unexplained",
    )
    _require(
        all(categories[check] == findings.TESTED for check in three),
        "Optimised, its fall and Lens 1 only are tested, not demonstrated",
    )
    wide_margin = 2 * LAYOUT_LIMIT_POINTS
    _require(
        min(
            verdict[LENS_2_ONLY]["worst_difference_points"],
            verdict[HC125]["worst_difference_points"],
        )
        > wide_margin,
        "Lens 2 only and HC125 are above the paper by a wide margin",
    )
    _require(
        all(
            LAYOUT_LIMIT_POINTS < verdict[check]["worst_difference_points"] < wide_margin
            for check in (OPTIMISED, LENS_1_ONLY)
        ),
        "the paper's best layout and Lens 1 only are too high, by less",
    )
    _require(z3["status"] == "PASS", "Z3 passes")
    z3_layouts = {key.split("/")[0] for key in z3["points"]}
    _require(z3_layouts == set(Z3_LAYOUTS), "Z3 traced all five layouts")

    _require(
        findings.VERDICT_VARIANT == "square_stated",
        "the verdict run has the square photocathode and the stated coatings",
    )

    # What the photocathode's shape changes, and what got worse with the new verdict run (#110)
    disc = _variant(content, "disc_stated")["checks"]
    _require(
        all(disc[check]["worst_difference_points"] < 0 for check in (OPTIMISED, LENS_1_ONLY)),
        "with the round photocathode Optimised and Lens 1 only read below the paper",
    )
    traced = _variant(content, "disc")["checks"]  # as Zemax traced it: round, no surface losses
    _require(
        min(each[LENS_2_ONLY]["worst_difference_points"] for each in (disc, traced)) > wide_margin,
        "Lens 2 only is above the paper by a wide margin with the round photocathode too",
    )
    between = content["between_cathodes"]
    _require(
        between["Optimised"]["between_um"] == between["Optimised"]["depths_um"],
        "for Optimised the paper lies between the two photocathodes at every depth",
    )
    lens_1_between, lens_1_depths = (
        between["Lens 1 only"][key] for key in ("between_um", "depths_um")
    )
    _require(
        bool(lens_1_between)
        and [d for d in lens_1_depths if lens_1_between[0] <= d <= lens_1_between[-1]]
        == lens_1_between
        and lens_1_between != lens_1_depths,
        "for Lens 1 only the paper lies between them over part of the depths",
    )
    patent = _variant(content, findings.VERDICT_VARIANT, "patent_wd")["checks"]
    earlier_patent = _variant(content, EARLIER_VERDICT, "patent_wd")["checks"]
    newly_failing = {
        check
        for check, row in patent.items()
        if not row["passed"] and earlier_patent[check]["passed"]
    }
    _require(
        newly_failing == {OPTIMISED, NO_LENSES},
        "at the patent's working distance Optimised and No lenses go from pass to fail",
    )

    return {
        "total": total,
        "passing": content["counts"][findings.PASSES],
        "failing": total - content["counts"][findings.PASSES],
        "counts": content["counts"],
        "groups": groups,
        "fails_patent_wd": _variant(content, findings.VERDICT_VARIANT, "patent_wd")["fails"],
        "fails_disc": _variant(content, "disc_stated")["fails"],
        "fails_disc_patent_wd": _variant(content, "disc_stated", "patent_wd")["fails"],
        "fails_no_losses": _variant(content, "square")["fails"],
        "fails_outer_faces": content["outer_faces"]["fails_square"],
        "reaching_total": len(reaching),
        "reaching_worst": max(abs(d) for d in _differences(reaching)),
        "shape_total": len(shape),
        "offsets": len(offsets),
        "offsets_worst": max(abs(d) for d in _differences(offsets)),
        "offsets_uncoated_span": _span(uncoated),
        "offsets_span": _span(_differences(offsets), True),
        "coated_percent": 100 * transmission["coated"],
        "glass_factor": transmission["glass"],
        "real_angle_percent": _real_angle_percent(transmission),
        "manufacturer_percent": manufacturer_percent,
        "paper_38": f"{min(paper_38.values()):g}–{max(paper_38.values()):g}",
        "model_38": f"{min(model_38):.0f}"
        if round(min(model_38)) == round(max(model_38))
        else f"{min(model_38):.0f}–{max(model_38):.0f}",
        "failing_layouts": len(failing_layouts),
        "lens_2_only": verdict[LENS_2_ONLY]["worst_difference_points"],
        "hc125": verdict[HC125]["worst_difference_points"],
        "optimised": verdict[OPTIMISED]["worst_difference_points"],
        "lens_1_only": verdict[LENS_1_ONLY]["worst_difference_points"],
        "lens_2_only_closest": lens_2_closest["worst_difference_points"],
        "lens_2_turned": turned["worst_difference_points"],
        "hc125_closest": hc125_closest["worst_difference_points"],
        "above_optimised": above_optimised,
        "fall": fall_values,
        "dichroic_2_mm": best["dichroic_2_mm"],
        "disc_optimised": disc[OPTIMISED]["worst_difference_points"],
        "disc_lens_1_only": disc[LENS_1_ONLY]["worst_difference_points"],
        "lens_1_between_um": (lens_1_between[0], lens_1_between[-1]),
        "patent_wd_change": {
            check: tuple(
                checks[check]["worst_difference_points"] for checks in (earlier_patent, patent)
            )
            for check in (OPTIMISED, NO_LENSES)
        },
    }


# ---------------------------------------------------------------- the sentences


def matching_items(n: dict) -> list[str]:
    """What matches the paper in the verdict run, one HTML list item each."""
    return [
        "<strong>The scattered light reaching the objective.</strong> All "
        f"{n['reaching_total']} checks pass: within {n['reaching_worst']:.1f} points of the paper "
        "at every depth, for all three scattering lengths.",
        "<strong>How the light leaving the objective changes with depth.</strong> It rises to a "
        f"peak and then falls, as the paper's does (all {n['shape_total']} checks pass).",
    ]


def coatings_item(n: dict) -> str:
    """What passes only if every glass surface of the objective is coated, and that reading's limits."""
    return (
        f"With the paper's coatings in, the light leaving the objective matches: {n['offsets']} checks "
        f"pass ({n['offsets_span']} points). They rest on every glass surface in the objective being "
        "coated, which is how the paper is read here. With only the outer surfaces coated they fail, "
        "and with no surface losses each is too high, by "
        f"{n['offsets_uncoated_span']} points at its worst. "
        f"The model's objective passes {n['coated_percent']:.0f} % at normal incidence, absorption in "
        f"its glass included (a factor {n['glass_factor']:.3f}), and {n['real_angle_percent']} % at "
        f"the rays' real angles ({issue_link(540, 'raycrafter')}); the "
        f"manufacturer's curve, read by eye, gives about {n['manufacturer_percent']:.0f} %."
    )


def missing_items(n: dict) -> list[str]:
    """What does not match, one HTML list item each, the largest miss first."""
    above = _listed(
        [
            f"{layout} at {_listed([str(depth) for depth in depths])} µm"
            for layout, depths in sorted(n["above_optimised"].items())
        ]
    )
    model_start, model_end, paper_start, paper_end = n["fall"]
    return [
        "<strong>Two collection layouts, by a wide margin.</strong> Lens 2 only is up to "
        f"{n['lens_2_only']:+.1f} points and HC125 up to {n['hc125']:+.1f} above the paper (limit "
        f"±{LAYOUT_LIMIT_POINTS:g}). Turning Lens 2 round (the paper does not say which way it "
        f"faces) gives {n['lens_2_turned']:+.1f}, or {n['lens_2_only_closest']:+.2f} with no surface "
        "losses, just outside. "
        f"HC125 is {n['hc125_closest']:+.1f} or more in every full run. "
        "<strong>Unexplained.</strong>",
        "<strong>The ranking of the layouts near the surface.</strong> In the paper no layout "
        f"collects more than Optimised. In the model these do: {above}.",
        "<strong>The paper's best layout, and Lens 1 only.</strong> Optimised is "
        f"{n['optimised']:+.1f} points and Lens 1 only {n['lens_1_only']:+.1f} (limit "
        f"±{LAYOUT_LIMIT_POINTS:g}); the model's Optimised falls less with depth ({model_start:.1f} "
        f"to {model_end:.1f} %) than the paper's ({paper_start:g} to {paper_end:g} %). With the "
        f"paper's second dichroic mirror {n['dichroic_2_mm']:g} mm behind the objective, "
        "all three checks pass. The paper gives "
        "neither that distance nor the mirror's aperture; at the other distances tried, and "
        "at the patent's working distance, not all three do. <strong>Tested, not demonstrated."
        "</strong>",
        "<strong>How widely the light spreads behind the objective.</strong> From 1000 µm deep "
        f"the paper has {n['paper_38']} % of the light inside a Ø38 mm circle, over its three "
        f"scattering lengths; the model has {n['model_38']} %. In Zemax, clear rims on the "
        "objective's lenses match that circle at all three, but not the narrower ones, so they "
        "do not explain it. <strong>Unexplained.</strong>",
    ]


def photocathode_detail(n: dict) -> str:
    """What the photocathode's shape changes, and what got worse with the new verdict run (HTML)."""
    first, last = n["lens_1_between_um"]
    changes = " and ".join(
        f"{check.removeprefix('Fig. 6c ')} from {old:+.1f} to {new:+.1f}"
        for check, (old, new) in n["patent_wd_change"].items()
    )
    return (
        "<p>In focus and with the coatings in, the square photocathode gives Optimised "
        f"{n['optimised']:+.1f} and Lens 1 only {n['lens_1_only']:+.1f} points at the worst depth; "
        f"the round one gives {n['disc_optimised']:+.1f} and {n['disc_lens_1_only']:+.1f}. For "
        "Optimised the paper lies between the two at every depth; for Lens 1 only it does so from "
        f"{first:g} to {last:g} µm.</p>"
        "<p>The earlier verdict run had the round photocathode and no surface losses. At the "
        f"patent's working distance the change took {changes} points (limit "
        f"±{LAYOUT_LIMIT_POINTS:g}), from pass to fail.</p>"
    )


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


def headline_section(
    content: dict,
    results: dict,
    manufacturer_percent: float,
    z3: dict,
) -> str:
    """The reproduction page's first section: the result in three sentences, then what matches,
    what matches only with the coatings, and what does not, then the same by part of the light
    path. ``results`` is the verdict run's results file."""
    n = numbers(content, results["objective_transmission"], manufacturer_percent, z3)
    counts = n["counts"]
    summary = (
        f"<p>{chip('FAIL')} <strong>RayCrafter matches the paper for the light reaching the "
        "objective, and for the light leaving it if every glass surface in it is coated, which is "
        "how the paper is read here. It does not match how that light spreads, or "
        f"{NUMBER_WORDS[n['failing_layouts']]} of the paper's five collection layouts."
        f"</strong> {n['passing']} of {n['total']} checks pass and {n['failing']} fail.</p>"
        f"<p>The paper's values are {DIGITISED} by eye (±1–2 points; a point is one percent of "
        "the light). The verdict run has the paper's 5 × 5 mm square photocathode and its "
        "coatings, at normal incidence. The objective is focused on the emitter, which the paper "
        "does not specify. Nothing is tuned to the paper.</p>"
        f"<p>With one thing changed, {n['fails_no_losses']} fail with no surface losses, "
        f"{n['fails_outer_faces']} with only the objective's outer surfaces coated, and "
        f"{n['fails_disc']} with the detector datasheet's round Ø5 mm photocathode. "
        f"The {n['offsets']} passes that need the coatings share one factor for the objective "
        f"({n['coated_percent'] / 100:.3f}), so they are not {NUMBER_WORDS[n['offsets']]} independent "
        f"results. At the patent's working distance {n['fails_patent_wd']} fail "
        f"({n['fails_disc_patent_wd']} with the round photocathode), among them Optimised and No "
        "lenses, which passed there in the earlier verdict run.</p>"
        + more_detail(photocathode_detail(n), "More detail: the photocathode's shape")
    )
    boxes = tally(
        [
            (str(counts[findings.PASSES]), "pass", "ok"),
            (str(counts[findings.STATED]), findings.SHORT_LABELS[findings.STATED], "warn"),
            (str(counts[findings.TESTED]), findings.SHORT_LABELS[findings.TESTED], "bad"),
            (str(counts[findings.UNEXPLAINED]), findings.SHORT_LABELS[findings.UNEXPLAINED], "bad"),
        ]
    )
    matching = callout(
        "Matches the paper",
        "<ul>" + "".join(f"<li>{item}</li>" for item in matching_items(n)) + "</ul>",
        kind="ok",
    )
    coatings = callout(
        "Matches only if every glass surface of the objective is coated",
        f"<p>{coatings_item(n)}</p>",
        kind="warn",
    )
    missing = callout(
        "Does not match",
        "<p>The layouts are the paper's (Fig. 6c). Optimised: two lenses before a small detector. "
        "Lens 2 only: one lens before it. HC125: a large detector with no lens.</p>"
        "<ul>" + "".join(f"<li>{item}</li>" for item in missing_items(n)) + "</ul>",
    )
    reading = (
        "<p><strong>Is it the ray tracing?</strong> Zemax gives the same answers as RayCrafter for "
        "all five layouts "
        f'(<a href="{REPOSITORY_URL}/tree/main/zemax_runs/z3_end_to_end/comparison">Z3</a>: '
        "one scattering length, no loss at the glass surfaces, and the round Ø5 mm photocathode for "
        "all but HC125). Lens 2 only and HC125 miss the paper by as much as traced there, so for "
        "them the set-up differs, not the tracing. The square photocathode was not traced in Zemax, "
        "and Optimised and Lens 1 only read low with the round one. For those two, that the set-up "
        "is the cause is an inference.</p>"
        "<p><strong>Decided by Rob:</strong> the square photocathode is the primary one and the "
        "RayCrafter commit is pinned (24 December 2026); the paper's coatings are in the verdict "
        f"(25 December 2026, {issue_link(110)}).</p>"
    )
    by_part = (
        "<p>The same result by part of the light path, from the tissue to the detector:</p>"
        + table(["Part of the light path", "Result", "Checks passing", "The fails"], group_rows(n))
        + '<p>Each check and its cause is listed under <a href="#details">Every check by cause</a>, '
        "in the tables below. "
        f"RayCrafter commit <code>{escape(results['raycrafter_pin'][:7])}</code>.</p>"
    )
    return section(
        "in-brief",
        "The findings in brief",
        summary + boxes + matching + coatings + missing + reading + by_part,
    )


def landing_items(
    content: dict,
    results: dict,
    manufacturer_percent: float,
    z3: dict,
) -> list[str]:
    """The landing page's sentences: what the model can be used for, then what matches the paper,
    what matches only with the coatings, and what does not."""
    n = numbers(content, results["objective_transmission"], manufacturer_percent, z3)
    return [
        "<strong>What you can use it for now:</strong> comparing collection paths with the "
        "scattered light from up to 1 mm deep. The percentages for "
        "your own designs leave out the loss at the glass surfaces, so they are too high: the "
        f"paper's objective, coated as read here, passes only about {n['coated_percent']:.0f} % "
        "of the light. Differences "
        "between designs are safer, but the model's ranking of the paper's own layouts differs from the "
        "paper's near the surface.",
        "<strong>Matches the paper: the light reaching the objective.</strong> It agrees with the "
        f"paper within {n['reaching_worst']:.1f} points at every depth, and with Zemax at every "
        "test point (Z1). This is the best-supported part.",
        "<strong>Matches only if every glass surface of the objective is coated: the light leaving the "
        f"objective.</strong> That is how the paper is read here, and all {n['offsets']} of those "
        "checks then pass. With no surface losses each is too high, by "
        f"{n['offsets_uncoated_span']} points at its worst, and with only the outer surfaces coated "
        "they fail.",
        "<strong>Does not match: how the light spreads behind the objective, and the paper's "
        "collection layouts.</strong> Two of the five layouts "
        f"(Lens 2 only up to {n['lens_2_only']:+.1f} points, HC125 up to {n['hc125']:+.1f}) are "
        "far above the paper and unexplained; the paper's best layout misses by less "
        f"({n['optimised']:+.1f}). Zemax agrees with RayCrafter on all five layouts, traced with no "
        "coatings and, but for HC125, a round photocathode. So the cause is probably the set-up; for "
        "the best layout that is an inference.",
    ]
