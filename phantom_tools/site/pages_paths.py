"""Pages for the Zemax runs of whole collection paths and objectives: Z2 (sequential trace of
the same rays), Z3 (end to end in NSC), the objective DLL and the patent objectives."""

from __future__ import annotations

import json
from pathlib import Path

from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import cite
from phantom_tools.site.evaluation_snapshot import SNAPSHOT_PATH
from phantom_tools.site.frame import (
    DIGITISED,
    EVALUATION_PAGES_URL,
    callout,
    chip,
    drilldown,
    escape,
    figure,
    issue_link,
    more_detail,
    points,
    section,
    source_link,
    table,
    tally,
)
from phantom_tools.site.pages_sample import Z1_COMPARISON, Z1_REFERENCE_SET
from phantom_tools.site.zemax_square import square_comparison_commits

Z2_COMPARISON = "zemax_runs/z2_sequential/comparison"
Z2_INPUTS = "zemax_runs/z2_sequential/inputs"
Z2_REFERENCE_SETS = ("rays50000", "rays50000_model_glass")
Z2_FIRST_FULL_SETS = ("full", "full_model_glass")
Z2_QUICK_SETS = ("quick", "quick_model_glass")
DISC_NOTE = (
    "<p><strong>The paper's designs here have the round Ø5 mm photocathode</strong>, which was the "
    "primary one when Zemax was run. Since 24 December 2026 the primary one is the paper's 5 × 5 mm "
    "square, which Zemax has traced since (#111: comparison/square_on_disc_rays and full_square); "
)
Z3_COMPARISON = "zemax_runs/z3_end_to_end/comparison"
DLL_REFERENCE = "zemax_runs/objective_dll/Zemax_reference_output/20261208_174139"
DLL_FAILED = "zemax_runs/objective_dll/failed_runs/20261208_150126"


# ---------------------------------------------------------------- Z2


def z2_set_rows(comparison: dict) -> list[list[str]]:
    """One row per design of a Z2 set: verdict, rays, place agreement, detector shares."""
    rows = []
    for design in comparison["designs"]:
        rows.append(
            [
                escape(design["design_name"]),
                chip(design["verdict"]),
                f"{design['rays_compared']:,}",
                f"{100 * design['agreement']:.4f} %",
                f"{design['rays_error_surface_unknown']:,}",
                points(design["detector_fraction_raycrafter"]),
                points(design["detector_fraction_zemax"]),
                points(
                    design["detector_fraction_zemax"] - design["detector_fraction_raycrafter"],
                    signed=True,
                    digits=3,
                ),
            ]
        )
    return rows


Z2_HEADERS = [
    "Design",
    "Verdict",
    "Rays",
    "Same place",
    "Rays, Zemax surface unknown",
    "Detector RayCrafter %",
    "Detector Zemax %",
    "Δ points",
]


def z2_disagreements(comparison: dict) -> list[str]:
    """Every disagreement of a set as text: design, count, RayCrafter's place -> Zemax's."""
    lines = []
    for design in comparison["designs"]:
        for disagreement in design["disagreements"]:
            lines.append(
                f"{design['design_name']}: {disagreement['rays']} rays, RayCrafter "
                f"'{disagreement['raycrafter']}', Zemax '{disagreement['zemax']}'"
            )
    return lines


def z2_raycrafter_commit(context: SiteContext, comparison: dict) -> str:
    """The RayCrafter commit that traced a set's rays, from the inputs' manifests."""
    commits = {
        context.read_json(f"{Z2_INPUTS}/{design['design']}/manifest.json")["raycrafter_pin"]
        for design in comparison["designs"]
    }
    if len(commits) != 1:
        raise ValueError(f"Z2's designs were traced at different RayCrafter commits: {commits}")
    return commits.pop()


def zemax_comparison_commits(context: SiteContext) -> tuple[str, ...]:
    """The RayCrafter commits compared with Zemax in the Z1, Z2 and Z3 results that the landing and
    reproduction pages quote."""
    z1 = context.read_json(f"{Z1_COMPARISON}/{Z1_REFERENCE_SET}/comparison.json")
    z2 = [
        context.read_json(f"{Z2_COMPARISON}/{name}/comparison.json") for name in Z2_REFERENCE_SETS
    ]
    z3 = context.read_json(f"{Z3_COMPARISON}/full/comparison.json")
    return (
        z1["settings"]["raycrafter_commit"],
        *(z2_raycrafter_commit(context, each) for each in z2),
        z3["raycrafter"]["raycrafter_pin"],
        *square_comparison_commits(context),
    )


def z2_page(context: SiteContext) -> Page:
    """Z2: every escaping ray of three designs traced by both tracers, place by place."""
    entries = context.log_entries
    sets = {
        name: context.read_json(f"{Z2_COMPARISON}/{name}/comparison.json")
        for name in Z2_REFERENCE_SETS + Z2_FIRST_FULL_SETS + Z2_QUICK_SETS
    }
    first = sets[Z2_FIRST_FULL_SETS[0]]
    commit = z2_raycrafter_commit(context, sets[Z2_REFERENCE_SETS[0]])
    unknown = ", ".join(f"{d['rays_error_surface_unknown']:,}" for d in first["designs"])
    first_failure = callout(
        "First full runs: FAIL (superseded)",
        "<p>The first full sets failed the 99.5 % place test: "
        + ", ".join(
            f"{escape(d['design_name'])} {100 * d['agreement']:.1f} %" for d in first["designs"]
        )
        + ". Two causes. A bug read Zemax's error code (a kind of error: 2 missed surface, 3 total "
        "internal reflection) as a surface number; fixed in PR #64. With that fixed, the remaining "
        f"disagreements ({unknown} rays) were all rays lost in both tracers whose Zemax surface "
        "the first runs had not recorded.</p><p>The rerun traces every lost ray surface by "
        "surface and passes (below). The failed sets are kept in "
        + source_link(Z2_COMPARISON)
        + ".</p>"
        + more_detail(
            "".join(
                f"<h3><code>{escape(name)}</code> {chip(sets[name]['verdict'])}</h3>"
                + table(Z2_HEADERS, z2_set_rows(sets[name]), numeric={2, 3, 4, 5, 6, 7})
                for name in Z2_FIRST_FULL_SETS
            )
        )
        + cite(entries, "Z2 first runs"),
    )
    reference_html = ""
    for name in Z2_REFERENCE_SETS:
        comparison = sets[name]
        glass = (
            "model glass of RayCrafter's index on every surface"
            if "model" in name
            else ("Zemax's catalogue glasses")
        )
        disagreements = z2_disagreements(comparison)
        reference_html += (
            f"<h3>Set <code>{escape(name)}</code> ({glass}) {chip(comparison['verdict'])}</h3>"
            + table(Z2_HEADERS, z2_set_rows(comparison), numeric={2, 3, 4, 5, 6, 7})
            + (
                "<p>Disagreements: " + "; ".join(escape(line) for line in disagreements) + ".</p>"
                if disagreements
                else "<p>No disagreements.</p>"
            )
        )
    quick_html = "".join(
        f"<p>Set <code>{escape(name)}</code> (2000 rays a design): {chip(sets[name]['verdict'])}</p>"
        for name in Z2_QUICK_SETS
    )
    body = "\n".join(
        [
            section(
                "verdict",
                "Verdict",
                "<p>RayCrafter's own escaping rays (Stage A, l_s 97.9 µm, 400 µm deep; commit "
                f"<code>{escape(commit[:7])}</code>) are traced "
                "through each design by RayCrafter and by Zemax's sequential batch trace, and each "
                "ray's place (the element that stops it, or the detector) is compared. The rays are "
                "identical on both sides, so there is no sampling error. Pass: at least 99.5 % in "
                "the same place and the detector share within 0.5 points.</p>"
                + DISC_NOTE
                + "“0 Optimised (paper)” and “1 Lens 2 only” in the tables are now designs 13 and 14 "
                f"({issue_link(110)}).</p>" + first_failure,
            ),
            section(
                "reference",
                "Reference runs: every ray",
                reference_html + cite(entries, "Z2 rerun with every ray", "Z2 (#33): scope"),
            ),
            section(
                "scope",
                "Scope and caveats",
                callout(
                    "Cousa designs not run",
                    "<p>The Cousa designs are left out: RayCrafter cannot export a black box at the "
                    "front of the bench to <code>.zmx</code>, and that could not be built before "
                    "the Zemax licence ends (14 December).</p>",
                    kind="warn",
                )
                + "<p>Designs: Zinter & Levene's Optimised path and Lens 2 only, and the user's "
                "paraxial collection design 1. Earlier quick sets:</p>"
                + quick_html
                + more_detail(
                    "<p>RayCrafter's 'missed image' and 'outside image opening' are one place "
                    "(Zemax tells them apart only as error against vignetting). Inputs (rays, "
                    "<code>.zmx</code>, RayCrafter's per-ray fates) are in "
                    + source_link(Z2_INPUTS)
                    + ".</p>"
                ),
            ),
        ]
    )
    return Page(
        file_name="z2.html",
        raycrafter_commits=(commit,),
        title="Z2: sequential trace of the same rays",
        eyebrow="Zemax run Z2",
        heading="Z2: the same rays through the collection path",
        lede=f"Issue {issue_link(33)}. Does RayCrafter stop each scattered ray where Zemax does?",
        body=body,
    )


# ---------------------------------------------------------------- Z3


def z3_place_rows(point_key: str, point: dict) -> list[list]:
    """Rows of one Z3 point: place, Zemax, RayCrafter, difference, tolerance, verdict, WP5 and
    the paper's digitised value (shown, not tested)."""
    rows = []
    for place, values in point["places"].items():
        paper = point["paper_digitised"].get(place)
        rows.append(
            [
                escape(point["depth_um"]),
                escape(place),
                f"{points(values['zemax'])} ± {points(values['zemax_standard_error'])}",
                points(values["raycrafter"]),
                points(values["difference"], signed=True),
                points(values["tolerance"]),
                chip(values["verdict"]),
                points(point["wp5_fresnel"][place]) if place in point["wp5_fresnel"] else "—",
                points(paper, digits=1) if paper is not None else "—",
            ]
        )
    return rows


def z3_worst(comparison: dict) -> tuple[float, str]:
    """The largest |difference| / tolerance over every place and point, and where."""
    worst = (0.0, "")
    for key, point in comparison["points"].items():
        for place, values in point["places"].items():
            ratio = abs(values["difference"]) / values["tolerance"]
            worst = max(worst, (ratio, f"{key}, {place}"))
    return worst


def z3_page(context: SiteContext) -> Page:
    """Z3: the whole Zinter & Levene set-up (sample, objective, path) in Zemax NSC."""
    entries = context.log_entries
    full = context.read_json(f"{Z3_COMPARISON}/full/comparison.json")
    quick = context.read_json(f"{Z3_COMPARISON}/quick/comparison.json")
    failed = [key for key, point in full["points"].items() if point["status"] != "PASS"]
    worst_ratio, worst_where = z3_worst(full)
    commit = full["raycrafter"]["raycrafter_pin"]
    configurations = sorted(
        {point["configuration"] for point in full["points"].values()},
        key=lambda name: name != "optimised",
    )
    rays = next(iter(full["points"].values()))["rays_launched"]

    if failed:
        status = callout(f"{len(failed)} points fail", "<p>" + escape(", ".join(failed)) + "</p>")
    else:
        status = callout(
            "No failures",
            f"<p>Every place passes at every depth ({len(full['points'])} points, "
            f"{rays:,} Zemax rays each). The closest to its tolerance is {escape(worst_where)}, "
            f"at {worst_ratio:.2f} of it.</p>",
            kind="ok",
        )
    caveats = callout(
        "What Z3 does not cover",
        "<p>Only l_s 97.9 µm, the Optimised and Lens 2 only paths, and the <code>no_fresnel</code> "
        "mode (RayCrafter's objective and path have no Fresnel or coating loss). No glass "
        "absorption, no MgF₂ coatings, no 'patent WD' focus. A ray totally reflected at the last "
        "face of Lens 1, Lens 2 or the window counts as reaching it (negligible here). The "
        "H7422 window is assumed fused silica, the OFA is a Ø4.4 mm stand-in disc, and "
        "OpticStudio's 4000-intersection cap per ray did not bite in Z0 for this mode.</p>"
        + cite(
            entries,
            "Z3 cuts",
            "Z3 end to end: how the scene",
            "Z1 comparison tolerances",
            "Z0 passed",
            "H7422 window glass",
        ),
        kind="warn",
    )
    sections_html = [
        section(
            "verdict",
            "Verdict",
            f"<p>{chip(full['status'])} Set <code>full</code>. Each place's share of the emitted "
            "light in Zemax NSC against RayCrafter's WP5 set-up run with "
            f"<code>fresnel=False</code> at commit <code>{escape(commit[:7])}</code>. "
            f"Test: {escape(full['test'])}. The paper's values are "
            f"shown beside them, {DIGITISED}, not tested.</p>"
            + DISC_NOTE
            + f"the designs compared are now 13 and 14 ({issue_link(110)}). The WP5 columns are of "
            "the disc designs too.</p>"
            + status
            + caveats
            + cite(entries, "Z3 end-to-end runs: PASS"),
        )
    ]
    for configuration in configurations:
        keys = [k for k, p in full["points"].items() if p["configuration"] == configuration]
        rows = [row for key in keys for row in z3_place_rows(key, full["points"][key])]
        ratio_rows = [
            [
                escape(full["points"][key]["depth_um"]),
                points(full["points"][key]["detector_over_oba"]["zemax"], digits=1),
                points(full["points"][key]["detector_over_oba"]["raycrafter_no_fresnel"], digits=1),
                points(full["points"][key]["detector_over_oba"]["paper_digitised"], digits=1),
            ]
            for key in keys
        ]
        label = configuration.replace("_", " ").capitalize()
        sections_html.append(
            section(
                f"config-{configuration}",
                f"{label}",
                figure(
                    context.copy_figure(f"{Z3_COMPARISON}/full/z3_{configuration}.png"),
                    f"{escape(label)}: Zemax dots (±2 SE), RayCrafter lines, paper crosses "
                    f"({DIGITISED}).",
                    f"Z3 {label}: share of emitted light at each place against depth",
                )
                + "<h3>Detector / OBA (Fig. 6c), not tested</h3>"
                + table(
                    ["Depth (µm)", "Zemax %", "RayCrafter %", "Paper % (digitised)"],
                    ratio_rows,
                    numeric={0, 1, 2, 3},
                )
                + drilldown(
                    table(
                        [
                            "Depth (µm)",
                            "Place",
                            "Zemax % ± SE",
                            "RayCrafter %",
                            "Δ points",
                            "Tolerance",
                            "Verdict",
                            "WP5 fresnel % (not tested)",
                            "Paper % (digitised)",
                        ],
                        rows,
                        numeric={0, 2, 3, 4, 5, 7, 8},
                    ),
                    "Every place at every depth",
                ),
            )
        )
    sections_html.append(
        section(
            "other",
            "Other sets",
            f"<p>Set <code>quick</code> ({len(quick['points'])} points, 50 000 rays): "
            f"{chip(quick['status'])}. Reports: {source_link(Z3_COMPARISON)}.</p>",
        )
    )
    return Page(
        file_name="z3.html",
        raycrafter_commits=(commit,),
        title="Z3: end to end in Zemax NSC",
        eyebrow="Zemax run Z3",
        heading="Z3: sample to photocathode, end to end",
        lede=(
            f"Issue {issue_link(34)}. The paper's whole set-up (phantom, coverslip, water, the "
            "Olympus objective, dichroic aperture, lenses and the H7422 recess) in Zemax's "
            "non-sequential mode, against RayCrafter."
        ),
        body="\n".join(sections_html),
    )


# ---------------------------------------------------------------- objective DLL

DLL_CHECKS = (
    ("consistency_ok", "h = f n sin θ (set-up check)"),
    ("near_axis_coma_ok", "Near-axis coma (aplanatic)"),
    ("reads_f", "Reads f"),
    ("reads_n", "Reads n"),
    ("focus_at_n_f", "Focus at n f"),
)


def dll_system_passes(system: dict) -> bool:
    """Whether a DLL system passes every geometric check."""
    return all(system[key] for key, _ in DLL_CHECKS)


def _dll_rows(summary: dict) -> list[list[str]]:
    rows = []
    for name, system in summary["systems"].items():
        objective, medium = name.split("/")
        cells = [escape(objective), f"<code>{escape(medium)}</code>"]
        cells += [chip("PASS" if system[key] else "FAIL") for key, _ in DLL_CHECKS]
        cells += [f"{system['near_axis_osc']:.1e}", f"{system['edge_ray_na']:.3f}"]
        rows.append(cells)
    return rows


def dll_page(context: SiteContext) -> Page:
    """The MRC-LMB immersion-objective DLL as a Zemax reference for virtual objectives."""
    entries = context.log_entries
    reference = context.read_json(f"{DLL_REFERENCE}/summary.json")
    failed_run = context.read_json(f"{DLL_FAILED}/summary.json")
    passing = sum(dll_system_passes(s) for s in reference["systems"].values())
    failed_systems = [n for n, s in failed_run["systems"].items() if not dll_system_passes(s)]
    headers = (
        ["Objective", "Image medium"]
        + [label for _, label in DLL_CHECKS]
        + [
            "Near-axis OSC",
            "Edge-ray NA",
        ]
    )
    body = "\n".join(
        [
            section(
                "purpose",
                "What this is for",
                "<p>When no lens design is available, RayCrafter can use a perfect (ideal) "
                "objective given only its focal length, NA and immersion; the paraxial "
                "objective in the user designs is one. To check such designs in Zemax, Zemax "
                "needs the same perfect objective, and it has none built in. A free plug-in "
                "from MRC-LMB (a DLL) provides one. This page checks that the plug-in really "
                "behaves as a perfect objective for each objective used here. It does for where "
                "rays go, which is all the phantom work needs; its wavefront output is not "
                "usable, so it is ignored.</p>",
            ),
            section(
                "verdict",
                "Verdict",
                f"<p>{chip('PASS' if passing == len(reference['systems']) else 'FAIL')} "
                f"{passing} of {len(reference['systems'])} systems pass every ray check (run "
                f"<code>{escape(Path(DLL_REFERENCE).name)}</code>).</p>"
                + callout(
                    "Only the DLL's rays are used",
                    "<p>Zemax's OPD for this DLL equals the surface's sag / λ (589 to 1983 waves "
                    "RMS on axis): the DLL adds no path term. Its wavefront, Zernike, PSF and "
                    "Strehl exports are kept as raw data but never compared or quoted.</p>"
                    + cite(entries, "Objective DLL: only its rays"),
                    kind="warn",
                )
                + callout(
                    f"First run failed: {len(failed_systems)} systems",
                    "<p>In run <code>"
                    + escape(Path(DLL_FAILED).name)
                    + "</code> every <code>immersion</code> system failed the set-up check: the "
                    "image surface had no glass, so Zemax refracted the rays into air there. "
                    "Fixed by giving the image surface the immersion index; the run is kept in "
                    + source_link("zemax_runs/objective_dll/failed_runs")
                    + ".</p>"
                    + more_detail(escape(", ".join(failed_systems)))
                    + cite(entries, "First DLL run"),
                ),
            ),
            section(
                "systems",
                "Every system",
                table(headers, _dll_rows(reference), numeric={7, 8})
                + "<p>The h = f n sin θ check holds by geometry for any ray reaching the focus, "
                "so it checks the set-up; the near-axis coma and the parameter response are what "
                "test the DLL. Pass: |OSC| ≤ 1e-3 at 1 % of the rated field.</p>"
                + more_detail(
                    "<ul>" + "".join(f"<li>{escape(n)}</li>" for n in reference["notes"]) + "</ul>"
                )
                + cite(entries, "Virtual objective in Zemax", "Review of PR #60"),
            ),
        ]
    )
    return Page(
        file_name="objective_dll.html",
        title="Objective DLL: Zemax reference for virtual objectives",
        eyebrow="Zemax run: objective DLL",
        heading="A virtual objective in Zemax",
        lede=(
            f"Issue {issue_link(5)}. The MRC-LMB <code>ImmersionObjective.dll</code> (Hwang and "
            "Lee 2008 model) set up with each objective's f, NA and immersion index, as a Zemax "
            "reference for RayCrafter's ideal objectives."
        ),
        body=body,
    )


# ---------------------------------------------------------------- patent objectives

OBJECTIVE_NOTES = {
    "olympus_xlumplfln20xw": "US 6,501,603 B2 embodiment 4; the paper's objective",
    "nikon_cfi75_lwd16xw": "JP 2005-189732 A example 1",
    "olympus_lumplfln40xw": "JP H08-292374 A example 1 (match to the product not confirmed)",
    "olympus_uplsapo10x": (
        "Dry 10x/0.4, US 7,158,310 B2 embodiment 4, with its cover glass "
        "(match to the product not confirmed)"
    ),
}


def load_evaluation_snapshot(path: Path = SNAPSHOT_PATH) -> dict:
    """The committed snapshot of the evaluation pages (``evaluation_snapshot.py``)."""
    return json.loads(path.read_text(encoding="utf-8"))


def patent_objectives_page(context: SiteContext) -> Page:
    """The four patent objectives: built here, checked against Zemax on the evaluation pages."""
    entries = context.log_entries
    snapshot = load_evaluation_snapshot()
    commit = snapshot["evaluation_commit"]
    blocks = []
    for key, objective in snapshot["objectives"].items():
        counts = objective["tally"]
        page_url = EVALUATION_PAGES_URL + objective["page"]
        blocks.append(
            f"<h3>{escape(objective['heading'].split(' at infinity')[0])}</h3>"
            f"<p>{escape(OBJECTIVE_NOTES.get(key, ''))}. "
            f'<a href="{page_url}">Evaluation page</a> · '
            + source_link(f"objectives/{key}", "objectives/" + key)
            + "</p>"
            + tally(
                [
                    (str(counts.get("matching", 0)), "matching", "ok"),
                    (str(counts.get("partial", 0)), "partial", "warn"),
                    (str(counts.get("failing", 0)), "failing", "bad"),
                ]
            )
            + callout(
                "Not working on the evaluation page",
                "<ul>"
                + "".join(f"<li>{escape(item)}</li>" for item in objective["not_working"])
                + "</ul>",
            )
        )
    body = "\n".join(
        [
            section(
                "purpose",
                "What this is for",
                "<p>The paper used a real objective, the Olympus 20× water-dipping lens. Its "
                "maker does not publish the lens design, but its patent does, so it was built "
                "from the patent. The paper reproduction therefore traces the scattered light "
                "through the real lenses, not an idealised one. The Nikon 16× and Olympus 40× "
                "were built the same way, for comparing designs. The lens-by-lens check against "
                "Zemax below fails because of a RayCrafter bug in how it aims its test rays "
                f"through these lenses ({issue_link(325, 'raycrafter')}). Light from the phantom "
                "does not use that aiming, and Z2 and Z3, which trace it through the 20×, "
                "pass on the rays that go through every lens in order.</p>",
            ),
            section(
                "status",
                "Status against Zemax",
                "<p>Each objective is checked against Zemax (sequential) by the "
                f'<a href="{EVALUATION_PAGES_URL}">evaluation pages</a>, which own that check. '
                f"The counts and failures below are a snapshot of evaluation commit "
                f"<code>{escape(commit[:8])}</code> ({escape(snapshot['evaluation_date'])}); "
                "the live pages may be newer.</p>"
                + callout(
                    "Known cause: mirrored pupil (raycrafter#325, open)",
                    "<p>For an object whose entrance pupil lies behind it, as in the three water "
                    "objectives, RayCrafter launches the pupil grid mirrored "
                    "(the dry objective fails the same ray-by-ray rows) "
                    f"({issue_link(325, 'raycrafter')}). This accounts for the ray-by-ray rows "
                    "(position, slope, stopped rays, rim rays); totals such as RMS spot are "
                    "unaffected. Whether it also explains the footprint-limit and surface rows "
                    'is not established here. The "3 warnings" settings rows come from Zemax\'s '
                    "RMSField analysis aborting, not from #325.</p>",
                    kind="warn",
                )
                + "".join(blocks)
                + cite(entries, "Nikon 16x and Olympus 40x"),
            ),
            section(
                "others",
                "Other reference objectives",
                "<p>The <b>Olympus UPLSAPO10X</b> (10×/0.4, dry, US 7,158,310 embodiment 4; "
                "the match to the product is not confirmed) is the dry patent objective, built "
                "from its prescription; its evaluation result is above. "
                + source_link("objectives/olympus_uplsapo10x", "objectives/olympus_uplsapo10x")
                + "</p><p>The <b>Pacific Optica Cousa</b> (10×/0.5, air) is the black-box tier: "
                "the vendor publishes a Zemax black box and no prescription, so RayCrafter "
                "traces it through a surrogate fitted to the box. What exists and where is in "
                + source_link("objectives/pacific_optica_cousa", "objectives/pacific_optica_cousa")
                + ". It is the case a datasheet-only virtual objective is for: the "
                '<a href="aplanatic_objective.html#patents">Aplanatic objective</a> page compares the '
                f"two ({issue_link(7)}).</p>",
            ),
            section(
                "use",
                "How they are used here",
                "<p>The Olympus 20× is the objective of the paper reproduction and of Z3, which "
                "passes against Zemax NSC end to end (scattered light through the whole "
                "objective, on the rays that pass every lens in order). The Nikon 16× and Olympus 40× "
                "are available for the user designs. "
                "Rebuild the snapshot with <code>python -m phantom_tools.site.evaluation_snapshot "
                "&lt;evaluation checkout&gt;</code>.</p>",
            ),
        ]
    )
    return Page(
        file_name="patent_objectives.html",
        title="Patent objectives",
        eyebrow="Objectives in RayCrafter",
        heading="Patent objectives (three water, one dry)",
        lede=(
            "Four objectives (three water, one dry) built from their patent prescriptions, with "
            "clear apertures, as "
            "RayCrafter user parts. Their Zemax check lives on the evaluation pages."
        ),
        body=body,
    )
