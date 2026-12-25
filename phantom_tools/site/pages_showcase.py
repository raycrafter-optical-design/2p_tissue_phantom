"""The showcase at the top of the landing page (#76): the problem, what RayCrafter now does, the
evidence in big numbers, RayCrafter's own window with a phantom, and the angles the scattered
light leaves at. Every number comes from a committed file:

- the Zemax comparisons (``zemax_runs/*/comparison``), the paper checks
  (``reproduction/results``) and the user designs (``user_designs/results.json``);
- ``showcase/screenshots/shots.json`` and its images, written by ``showcase/make_screenshots.py``
  from RayCrafter ``dev``;
- ``showcase/angle_histograms.json``, written by ``showcase/angle_histograms.py``.
"""

from __future__ import annotations

import math
import re

from phantom_tools.paper import load_digitised
from phantom_tools.site.context import SiteContext
from phantom_tools.site.frame import REPOSITORY_URL, escape, issue_link, more_detail, table
from phantom_tools.site.pages_paths import Z2_COMPARISON, Z2_REFERENCE_SETS, Z3_COMPARISON
from phantom_tools.site.pages_reproduction import RESULTS
from phantom_tools.site.pages_sample import Z1_COMPARISON, Z1_REFERENCE_SET
from phantom_tools.site.pages_user_designs import RESULTS_FILE, load_results
from reproduction import acceptance

SCREENSHOTS = "showcase/screenshots"
ANGLES = "showcase/angle_histograms.json"
USER_DESIGN_EMITTER_RADIUS_MM = 2.0  # the user designs' default emitter (field radius)

# A "12.3 ± 0.1%" or "75.0%" value of RayCrafter's phantom panel
_SHARE = re.compile(r"([\d.]+)\s*(?:±\s*([\d.]+))?\s*%")


# ---------------------------------------------------------------- numbers from files


def place_differences(points: list[dict], key: str) -> list[dict]:
    """Every compared share of a Z1 or Z3 report: ``key`` is "fractions" (Z1) or "places"
    (Z3); entries without a difference (not compared) are skipped."""
    return [
        value
        for point in points
        for value in point[key].values()
        if isinstance(value, dict) and "difference" in value
    ]


def showcase_commits(context: SiteContext) -> tuple[str, ...]:
    """The RayCrafter commits of the screenshots and of the histograms."""
    files = (f"{SCREENSHOTS}/shots.json", ANGLES)
    return tuple(context.read_json(each)["raycrafter_commit"] for each in files)


def evidence(context: SiteContext) -> dict:
    """The headline numbers of every validation, read from the committed reports."""
    z1 = context.read_json(f"{Z1_COMPARISON}/{Z1_REFERENCE_SET}/comparison.json")
    z1_shares = place_differences(z1["points"], "fractions")
    z2_sets = [context.read_json(f"{Z2_COMPARISON}/{n}/comparison.json") for n in Z2_REFERENCE_SETS]
    z2_designs = [design for z2 in z2_sets for design in z2["designs"]]
    z3 = context.read_json(f"{Z3_COMPARISON}/full/comparison.json")
    z3_shares = place_differences(list(z3["points"].values()), "places")
    rows = acceptance.acceptance_rows(
        context.read_json(RESULTS.format(mode="full")), load_digitised()
    )
    ofa_rows = [row for row in rows if row["check"].startswith("Fig. 5a OFA, l_s")]
    designs = load_results(context.path(RESULTS_FILE)) or {"designs": []}
    default_rows = [
        design
        for design in designs["designs"]
        if design.get("emitter_radius_mm") == USER_DESIGN_EMITTER_RADIUS_MM
    ]
    # Best over worst delivered at the deepest depth among designs behind the same objective and
    # detector ("objective" names both), so the spread is the collection path's alone
    by_objective: dict[str, list[float]] = {}
    for design in default_rows:
        by_objective.setdefault(design.get("objective", ""), []).append(
            design["delivered_over_emitted"][-1]
        )
    same_objective_spread = max(
        (max(values) / min(values) for values in by_objective.values() if min(values) > 0),
        default=float("nan"),
    )
    worst_z2 = min(z2_designs, key=lambda design: design["agreement"])
    behind_objective = [
        row["worst_difference_points"]
        for row in rows
        if row["check"].startswith("Fig. 5a OBA, l_s") or row["check"].startswith("Fig. 6b OBA")
    ]
    layouts_6c = [
        row
        for row in rows
        if row["check"].startswith("Fig. 6c ")
        and row["worst_difference_points"] is not None
        and "roughly" not in row["check"]
    ]
    return {
        "z1_points_passing": z1["points_compared"] - z1["points_failed"],
        "z1_points": z1["points_expected"],
        "z1_shares": len(z1_shares),
        "z1_worst_points": 100 * max(abs(s["difference"]) for s in z1_shares),
        "z2_designs": len({design["design"] for design in z2_designs}),
        "z2_glass_settings": len(z2_sets),
        "z2_worst_rays": worst_z2["rays_compared"],
        "z2_worst_disagreeing": round((1 - worst_z2["agreement"]) * worst_z2["rays_compared"]),
        "z2_lowest_agreement": worst_z2["agreement"],
        "z2_verdict": "PASS" if all(z2["verdict"] == "PASS" for z2 in z2_sets) else "FAIL",
        "z3_points_passing": sum(p["status"] == "PASS" for p in z3["points"].values()),
        "z3_points": len(z3["points"]),
        "z3_shares": len(z3_shares),
        "z3_worst_points": 100 * max(abs(s["difference"]) for s in z3_shares),
        "z3_worst_sigmas": max(abs(s["sigmas"]) for s in z3_shares),
        "paper_checks": len(rows),
        "paper_failing": sum(not row["passed"] for row in rows),
        "paper_ofa_passing": all(row["passed"] for row in ofa_rows),
        "paper_ofa_worst_points": max(abs(row["worst_difference_points"]) for row in ofa_rows),
        "paper_behind_objective_points": (min(behind_objective), max(behind_objective)),
        "paper_6c_layouts": len(layouts_6c),
        "paper_6c_failing": sum(not row["passed"] for row in layouts_6c),
        "design_rows": len(default_rows),
        "design_same_objective_spread": same_objective_spread,
        "design_deepest_um": default_rows[0]["depths_um"][-1] if default_rows else None,
    }


def parse_share(text: str) -> tuple[float, float | None]:
    """A share of RayCrafter's phantom panel, "15.89 ± 0.08%" -> (15.89, 0.08), in percent."""
    match = _SHARE.search(text)
    if match is None:
        raise ValueError(f"not a share: {text!r}")
    error = match.group(2)
    return float(match.group(1)), None if error is None else float(error)


def kept_behind_objective(shot: dict) -> float:
    """The share of the light leaving the objective's back aperture that reaches the detector
    (percent): the phantom panel's "% of collected light", from one screenshot's live numbers."""
    return parse_share(shot["panel_shares"]["Detector"])[0]


# ---------------------------------------------------------------- pieces


def stat(value: str, label: str, link: str, kind: str = "ok") -> str:
    """A big-number card: value, a one-line label, the page it comes from."""
    return f'<a class="stat {kind}" href="{link}"><b>{value}</b><span>{label}</span></a>'


def hero_stats(numbers: dict) -> str:
    """The headline numbers under the title, a failure among them."""
    return (
        '<div class="stats">'
        + stat(
            f"{numbers['z3_points_passing']}/{numbers['z3_points']}",
            "end-to-end runs agree with Zemax, tissue to detector, worst gap "
            f"{numbers['z3_worst_points']:.2f} points",
            f"{REPOSITORY_URL}/tree/main/zemax_runs/z3_end_to_end/comparison",
        )
        + stat(
            f"{numbers['z1_points_passing']}/{numbers['z1_points']}",
            "tissue set-ups give the same escaping light as Zemax, worst gap "
            f"{numbers['z1_worst_points']:.2f} points",
            f"{REPOSITORY_URL}/tree/main/zemax_runs/z1_sample_only/comparison",
        )
        + stat(
            f"{100 * numbers['z2_lowest_agreement']:.2f}%",
            "of scattered rays end at the same aperture in Zemax as in RayCrafter (worst of "
            f"{numbers['z2_designs']} designs: {numbers['z2_worst_disagreeing']} of "
            f"{numbers['z2_worst_rays']:,} differ)",
            f"{REPOSITORY_URL}/tree/main/zemax_runs/z2_sequential/comparison",
        )
        + stat(
            f"{numbers['design_same_objective_spread']:.1f}×",
            "between the best and worst user collection paths behind the same objective and "
            f"detector, {numbers['design_deepest_um']:g} µm deep",
            f"{REPOSITORY_URL}/tree/main/user_designs",
            "accent",
        )
        + stat(
            f"{numbers['paper_failing']}/{numbers['paper_checks']}",
            f"checks against the paper's figures fail, {numbers['paper_6c_failing']} of its "
            f"{numbers['paper_6c_layouts']} collection layouts among them",
            "reproduction.html",
            "bad",
        )
        + "</div>"
    )


def pipeline() -> str:
    """Three steps: tissue, optics, answer."""
    steps = (
        (
            "1",
            "Scattering tissue",
            "Photons random-walk through brain-like tissue: the validated Monte Carlo of "
            "Zinter &amp; Levene (2011).",
        ),
        (
            "2",
            "Your own optics",
            "Every photon that escapes is ray-traced through your design: coverslip, objective, "
            "dichroic, lenses, detector.",
        ),
        (
            "3",
            "A number you can act on",
            "The share of the emitted light reaching each aperture and the detector, with error "
            "bars, live as you edit.",
        ),
    )
    return (
        '<ol class="steps">'
        + "".join(
            f'<li><span class="n">{number}</span><b>{title}</b><p>{text}</p></li>'
            for number, title, text in steps
        )
        + "</ol>"
    )


# Where the parts of RayCrafter's window are in the 1440 × 790 screenshot (percent of its width
# and height): a marker on each, explained under the picture.
WINDOW_MARKERS = (
    ("1", 50, 21, "<b>Side view:</b> the rose band is where 90 % of the collected scattered "
     "photons go, from the tissue top through the objective to the detector."),
    ("2", 33, 62, "<b>Detector tab:</b> the phantom's photons on the detector (log scale), "
     "against the photocathode's outline."),
    ("3", 64, 62, "<b>Footprint diagram:</b> the same photons at any surface, here the "
     "objective's back aperture."),
    ("4", 80, 88, "<b>Live numbers:</b> how much of the light the objective collects was never "
     "scattered, and how much of it reaches the detector (also in the status bar)."),
)  # fmt: skip


def window_figure(context: SiteContext, shots: dict, shot: dict) -> str:
    """The whole window at one scattering length, with numbered markers on its parts."""
    source = context.copy_figure(f"{SCREENSHOTS}/{shot['images']['window']}")
    markers = "".join(
        f'<span class="marker" style="left:{x}%;top:{y}%">{number}</span>'
        for number, x, y, _ in WINDOW_MARKERS
    )
    keys = "".join(
        f'<li><span class="marker inline">{number}</span>{text}</li>'
        for number, _, _, text in WINDOW_MARKERS
    )
    return (
        '<figure class="window-shot"><div class="shot">'
        f'<a href="{escape(source)}"><img src="{escape(source)}" '
        'alt="RayCrafter with a tissue phantom: side view with the scattered-light band, '
        'Detector tab, footprint diagram and the phantom panel" '
        f'loading="lazy"></a>{markers}</div>'
        f'<figcaption><ul class="keys">{keys}</ul>'
        f"The paper's Optimised path on the Olympus 20×, with its 5 × 5 mm photocathode, l_s "
        f"{shot['scattering_length_um']:g} µm, a Ø{2 * shots['emitter']['radius_um']:g} µm "
        f"emitter {shots['emitter']['depth_um']:g} µm deep; the design as saved, focused at the "
        "tissue top. Native screenshot of RayCrafter "
        f"<code>{escape(shots['raycrafter_branch'])}</code> at "
        f"<code>{escape(shots['raycrafter_commit'])}</code>.</figcaption></figure>"
    )


def halo_strip(context: SiteContext, shots: dict) -> str:
    """The Detector tab at each scattering length, weakest scattering first, with the share
    of the objective's light that reaches the detector."""
    ordered = sorted(shots["shots"], key=lambda shot: -shot["scattering_length_um"])
    cards = []
    for shot in ordered:
        source = context.copy_figure(f"{SCREENSHOTS}/{shot['images']['detector']}")
        detector = shot["detector_of_emitted_percent"]
        error = shot["detector_of_emitted_se_percent"]
        cards.append(
            '<figure class="halo">'
            f'<img src="{escape(source)}" alt="Detector tab at l_s '
            f'{shot["scattering_length_um"]:g} µm" loading="lazy">'
            f'<figcaption><span class="ls">l_s {shot["scattering_length_um"]:g} µm</span>'
            f"<b>{kept_behind_objective(shot):.0f}%</b>"
            "<span>of the light out of the objective reaches the detector</span>"
            f'<span class="small">{detector:.1f} ± {error:.1f} % of all emitted</span>'
            "</figcaption></figure>"
        )
    return '<div class="halos">' + "".join(cards) + "</div>"


def band_strip(context: SiteContext, shots: dict) -> str:
    """The side view at each scattering length (collapsed)."""
    ordered = sorted(shots["shots"], key=lambda shot: -shot["scattering_length_um"])
    figures = "".join(
        f'<figure class="band"><img src="'
        f'{escape(context.copy_figure(SCREENSHOTS + "/" + shot["images"]["side_view"]))}" '
        f'alt="Side view at l_s {shot["scattering_length_um"]:g} µm" loading="lazy">'
        f"<figcaption>l_s {shot['scattering_length_um']:g} µm</figcaption></figure>"
        for shot in ordered
    )
    return more_detail(figures, "The side view's band at each scattering length")


# ---------------------------------------------------------------- angle histograms

# Strongest scattering darkest (one hue, light to dark: a sequential scale); colours in style.css
SERIES_CLASSES = ("s3", "s2", "s1")
PLOT_WIDTH, PLOT_HEIGHT = 460, 250
MARGIN = {"left": 48, "right": 14, "top": 14, "bottom": 40}


def share_within(histogram: dict, angle_deg: float) -> float:
    """The share of a histogram's photons in bins wholly below ``angle_deg``."""
    return sum(
        share
        for share, upper in zip(histogram["share"], histogram["edges_deg"][1:])
        if upper <= angle_deg
    )


def density_percent_per_degree(histogram: dict) -> tuple[list[float], list[float]]:
    """Bin centres (degrees) and the share per degree (percent), so bins of any width compare."""
    edges, shares = histogram["edges_deg"], histogram["share"]
    centres = [(a + b) / 2 for a, b in zip(edges[:-1], edges[1:])]
    densities = [100 * share / (b - a) for share, a, b in zip(shares, edges[:-1], edges[1:])]
    return centres, densities


def nice_ticks(top: float, count: int = 4) -> list[float]:
    """About ``count`` round ticks from 0 to at least ``top``."""
    if not top > 0:
        return [0.0, 1.0]
    raw = top / count
    magnitude = 10 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    return [step * i for i in range(math.ceil(top / step - 1e-9) + 1)]


def angle_panel(
    runs: list[dict], key: str, x_max_deg: float, title: str, marker_deg: float | None = None
) -> str:
    """One SVG panel: share per degree against angle, one line per scattering length."""
    inner_width = PLOT_WIDTH - MARGIN["left"] - MARGIN["right"]
    inner_height = PLOT_HEIGHT - MARGIN["top"] - MARGIN["bottom"]
    series = [density_percent_per_degree(run[key]) for run in runs]
    y_top = max(max(d for c, d in zip(*s) if c <= x_max_deg) for s in series)
    y_ticks = nice_ticks(y_top)
    y_max = y_ticks[-1]

    def x_of(angle: float) -> float:
        return MARGIN["left"] + inner_width * angle / x_max_deg

    def y_of(value: float) -> float:
        return MARGIN["top"] + inner_height * (1 - value / y_max)

    parts = [
        f'<svg viewBox="0 0 {PLOT_WIDTH} {PLOT_HEIGHT}" role="img" aria-label="{escape(title)}">'
    ]
    for tick in y_ticks:
        y = y_of(tick)
        parts.append(
            f'<line class="grid" x1="{MARGIN["left"]}" x2="{PLOT_WIDTH - MARGIN["right"]}" '
            f'y1="{y:.1f}" y2="{y:.1f}"/><text class="tick" x="{MARGIN["left"] - 6}" '
            f'y="{y + 4:.1f}" text-anchor="end">{tick:g}</text>'
        )
    x_step = 15 if x_max_deg > 30 else 2.5 if x_max_deg <= 15 else 5
    angle = 0.0
    while angle <= x_max_deg + 1e-9:
        parts.append(
            f'<text class="tick" x="{x_of(angle):.1f}" y="{PLOT_HEIGHT - MARGIN["bottom"] + 16}" '
            f'text-anchor="middle">{angle:g}°</text>'
        )
        angle += x_step
    parts.append(
        f'<text class="axl" x="{MARGIN["left"] + inner_width / 2}" y="{PLOT_HEIGHT - 4}" '
        'text-anchor="middle">angle to the axis</text>'
        f'<text class="axl" transform="translate(12 {MARGIN["top"] + inner_height / 2}) '
        'rotate(-90)" text-anchor="middle">% per degree</text>'
    )
    if marker_deg is not None:
        x = x_of(marker_deg)
        parts.append(
            f'<line class="accept" x1="{x:.1f}" x2="{x:.1f}" y1="{MARGIN["top"]}" '
            f'y2="{MARGIN["top"] + inner_height}"/><text class="tick" x="{x - 6:.1f}" '
            f'y="{MARGIN["top"] + 28}" text-anchor="end">objective ≤ {marker_deg:.0f}° (on axis)'
            "</text>"
        )
    for run, (centres, densities), css in zip(runs, series, SERIES_CLASSES):
        points = " ".join(
            f"{x_of(c):.1f},{y_of(d):.1f}" for c, d in zip(centres, densities) if c <= x_max_deg
        )
        held = run[key]["angle_holding_90_percent_deg"]
        parts.append(
            f'<polyline class="line {css}" points="{points}"><title>l_s '
            f"{run['scattering_length_um']:g} µm: 90 % within {held:g}°</title></polyline>"
        )
    parts.append(
        f'<line class="axis" x1="{MARGIN["left"]}" x2="{PLOT_WIDTH - MARGIN["right"]}" '
        f'y1="{y_of(0):.1f}" y2="{y_of(0):.1f}"/></svg>'
    )
    return (
        f'<figure class="chart"><figcaption class="chart-title">{escape(title)}</figcaption>'
        f"{''.join(parts)}</figure>"
    )


def angle_section(context: SiteContext) -> str:
    """Two panels (leaving the tissue, leaving the objective), the legend and a data table."""
    data = context.read_json(ANGLES)
    runs = sorted(data["runs"], key=lambda run: -run["scattering_length_um"])
    legend = (
        '<div class="legend">'
        + "".join(
            f'<span><i class="{css}"></i>l_s {run["scattering_length_um"]:g} µm</span>'
            for run, css in zip(runs, SERIES_CLASSES)
        )
        + "</div>"
    )
    acceptance_deg = runs[0]["acceptance_deg"]
    panels = (
        '<div class="pair">'
        + angle_panel(
            runs, "leaving_tissue", 90, "Leaving the tissue (in the tissue)", acceptance_deg
        )
        + angle_panel(runs, "leaving_objective", 15, "Leaving the objective (collected light)")
        + "</div>"
    )
    rows = [
        [
            f"{run['scattering_length_um']:g}",
            f"{run['photons_emitted']:,}",
            f"{run['photons_escaped']:,}",
            f"{run['photons_collected']:,}",
            f"{run['leaving_tissue']['angle_holding_90_percent_deg']:g}",
            f"{run['leaving_objective']['angle_holding_90_percent_deg']:g}",
        ]
        for run in runs
    ]
    data_table = table(
        ["l_s (µm)", "Emitted", "Escaped", "Collected", "90 % within, tissue (°)",
         "90 % within, objective (°)"],
        rows,
        numeric={0, 1, 2, 3, 4, 5},
    )  # fmt: skip
    first, last = runs[0], runs[-1]
    within_first, within_last = (
        100 * share_within(run["leaving_tissue"], acceptance_deg) for run in (first, last)
    )
    return (
        f"<p>Strong scattering puts more of the escaping light inside the {acceptance_deg:.0f}° "
        f"the objective accepts on axis (l_s {last['scattering_length_um']:g} µm: "
        f"{within_last:.0f} %; l_s {first['scattering_length_um']:g} µm: {within_first:.0f} %). "
        "But that light comes from a wider area of the tissue, and the objective turns position "
        "into angle: 90 % of the collected light leaves it within "
        f"{first['leaving_objective']['angle_holding_90_percent_deg']:g}° at l_s "
        f"{first['scattering_length_um']:g} µm and "
        f"{last['leaving_objective']['angle_holding_90_percent_deg']:g}° at l_s "
        f"{last['scattering_length_um']:g} µm. That wider cone is what the collection path has "
        "to catch.</p>"
        + legend
        + panels
        + more_detail(
            data_table + f"<p>Same set-up as the screenshots. From RayCrafter's "
            f"<code>{escape(data['function'])}</code> at <code>{escape(data['raycrafter_commit'])}"
            "</code>, written by <code>showcase/angle_histograms.py</code>. The paper's Fig. 5b "
            'view of the same light is on <a href="reproduction.html">Paper reproduction</a>.</p>',
            "The numbers",
        )
    )


# ---------------------------------------------------------------- the showcase


def evidence_cards(numbers: dict) -> str:
    """One card per kind of evidence, failures included."""
    paper_kind = "bad" if numbers["paper_failing"] else "ok"
    cards = (
        (
            "ok" if numbers["z3_points_passing"] == numbers["z3_points"] else "bad",
            "Zemax, end to end",
            f"{numbers['z3_points_passing']} of {numbers['z3_points']} pass",
            f"Every place of {numbers['z3_points']} runs, tissue to detector; the worst differs "
            f"by {numbers['z3_worst_points']:.2f} points ({numbers['z3_worst_sigmas']:.1f} standard "
            "errors).",
            f"{REPOSITORY_URL}/tree/main/zemax_runs/z3_end_to_end/comparison",
        ),
        (
            "ok" if numbers["z1_points_passing"] == numbers["z1_points"] else "bad",
            "Zemax, the tissue alone",
            f"{numbers['z1_points_passing']} of {numbers['z1_points']} pass",
            f"{numbers['z1_shares']} shares of the escaping light; worst "
            f"{numbers['z1_worst_points']:.2f} points.",
            f"{REPOSITORY_URL}/tree/main/zemax_runs/z1_sample_only/comparison",
        ),
        (
            "ok" if numbers["z2_verdict"] == "PASS" else "bad",
            "Zemax, ray by ray",
            f"{100 * numbers['z2_lowest_agreement']:.2f}% agree",
            f"Every scattered ray of {numbers['z2_designs']} designs, {numbers['z2_glass_settings']} "
            f"glass settings; in the worst, {numbers['z2_worst_disagreeing']} of "
            f"{numbers['z2_worst_rays']:,} rays end elsewhere.",
            f"{REPOSITORY_URL}/tree/main/zemax_runs/z2_sequential/comparison",
        ),
        (
            "ok" if numbers["paper_ofa_passing"] else "bad",
            "The paper: light reaching the objective",
            "passes" if numbers["paper_ofa_passing"] else "fails",
            f"Within {numbers['paper_ofa_worst_points']:.1f} points of Zinter &amp; Levene's "
            "Fig. 5a at every scattering length.",
            "reproduction.html",
        ),
        (
            paper_kind,
            "The paper: the whole collection path",
            f"{numbers['paper_failing']} of {numbers['paper_checks']} checks fail",
            "The light leaving the objective reads {:.1f}–{:.1f} points high, within ±{:g}, if all "
            "its glass is coated, as the paper is read here; {} of {} Fig. 6c layouts are "
            "outside ±{:g} points. Zemax agrees with RayCrafter on all five layouts, traced with no "
            "coatings and, but for HC125, a round photocathode.".format(
                *numbers["paper_behind_objective_points"],
                acceptance.FIG_5A_6B_TOLERANCE,
                numbers["paper_6c_failing"],
                numbers["paper_6c_layouts"],
                acceptance.FIG_6C_TOLERANCE,
            ),
            "reproduction.html",
        ),
    )
    return (
        '<div class="evidence">'
        + "".join(
            f'<a class="card {kind}" href="{link}"><span class="what">{what}</span>'
            f"<b>{headline}</b><p>{text}</p></a>"
            for kind, what, headline, text, link in sorted(cards, key=lambda c: c[0] != "bad")
        )
        + "</div>"
    )


# Written by #74's work; until it is on main, the simple model is listed as not yet compared
SIMPLE_MODEL_COMPARISON = "simple_model/results/comparison.json"


def limits_strip(context: SiteContext) -> str:
    """What the model does not yet do, in a few words each."""
    if context.path(SIMPLE_MODEL_COMPARISON).exists():
        simple_model = (
            "How a simple model of the scattered light (ballistic light plus a uniform glow) "
            f'compares: <a href="simple_model.html">Simple model</a> ({issue_link(74)}).'
        )
    else:
        simple_model = (
            f"Not yet compared with a simple model of scattered light ({issue_link(74)})."
        )
    items = (
        "The user-design ratio is for a 2 mm emitter; the screenshots are focused at the tissue "
        "top, as saved.",
        "No coating or glass loss inside the objective in the screenshots and the user designs: "
        f"shares behind it read a few points high ({issue_link(45)}, {issue_link(73)}).",
        f"Tissue properties are for 520 nm only ({issue_link(37)}).",
        "Trust differences between designs more than absolute percentages.",
        simple_model,
        "In RayCrafter the phantom is a beta, on the <code>dev</code> branch.",
    )
    return (
        '<div class="limits"><strong>Limits</strong><ul>'
        + "".join(f"<li>{item}</li>" for item in items)
        + '</ul><a href="#where-we-are">Where we are, in plain terms ↓</a></div>'
    )


def showcase_sections(context: SiteContext) -> str:
    """The showcase: the numbers, the problem, RayCrafter's window, the halo, the angles, the
    evidence and the limits."""
    numbers = evidence(context)
    shots = context.read_json(f"{SCREENSHOTS}/shots.json")
    strongest = min(shots["shots"], key=lambda shot: shot["scattering_length_um"])
    return "\n".join(
        [
            hero_stats(numbers),
            '<section id="problem" class="showcase">'
            "<h2>The light you lose is the light that scattered</h2>"
            '<p class="wide">In deep two-photon imaging most of the fluorescence is scattered '
            "on its way out of the tissue. It leaves the objective spread in position and angle, "
            "and a collection path that delivers every ballistic photon can still lose much of "
            "it. A sequential ray tracer starts its rays at a point; it cannot say how much of this "
            "light your design keeps.</p>" + pipeline() + "</section>",
            '<section id="in-raycrafter" class="showcase">'
            "<h2>In RayCrafter, live</h2>"
            '<p class="wide">Choose <em>Tissue phantom</em> as the light and every view follows '
            "the scattered photons.</p>" + window_figure(context, shots, strongest) + "</section>",
            '<section id="halo" class="showcase">'
            "<h2>The more it scatters, the bigger the share the path loses</h2>"
            '<p class="wide">The same design at three scattering lengths (each panel scales its '
            "own axes). Strong scattering turns more downward light back up, so more reaches the "
            "detector in all; but the halo spills past the photocathode, and the share of the "
            "objective's light that arrives falls. The path images the back aperture onto the "
            "photocathode, so even unscattered light fills a disc.</p>"
            + halo_strip(context, shots)
            + band_strip(context, shots)
            + "</section>",
            '<section id="angles" class="showcase">'
            "<h2>Why: scattered light comes from a wider area, so it leaves the objective at wider "
            "angles</h2>" + angle_section(context) + "</section>",
            '<section id="evidence" class="showcase">'
            "<h2>The evidence</h2>"
            '<p class="wide">RayCrafter computes what Zemax OpticStudio computes, in every scene '
            "compared (Z1–Z3). Against the paper itself the light reaching the objective matches; the "
            "whole path behind it does not yet (red card).</p>"
            + evidence_cards(numbers)
            + limits_strip(context)
            + "</section>",
        ]
    )
