"""The landing page, the phantom-model page and the assumptions-and-log page."""

from __future__ import annotations

import math

from raycrafter.core.tissue_scattering import (
    ZINTER_2011_LS50,
    ZINTER_2011_LS75,
    ZINTER_2011_LS100,
)

from phantom_tools.paper import load_digitised
from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import (
    cite,
    find_entry,
    first_sentence,
    markdown_blocks_to_html,
)
from phantom_tools.site.frame import (
    DIGITISED,
    RAYCRAFTER_URL,
    callout,
    chip,
    escape,
    inline_markdown,
    issue_link,
    section,
    source_link,
    table,
)
from phantom_tools.site.pages_paths import (
    DLL_REFERENCE,
    Z2_COMPARISON,
    Z2_REFERENCE_SETS,
    Z3_COMPARISON,
    dll_system_passes,
    load_evaluation_snapshot,
)
from phantom_tools.site.pages_reproduction import RESULTS, count_failures
from phantom_tools.site.pages_sample import Z1_COMPARISON, Z1_REFERENCE_SET, z0_runs
from phantom_tools.site.pages_showcase import showcase_sections
from phantom_tools.site.pages_simple_model import COMPARISON_FILE, WP7_LARGE
from phantom_tools.site.pages_user_designs import RESULTS_FILE, load_results
from reproduction import acceptance

PRESETS = (ZINTER_2011_LS50, ZINTER_2011_LS75, ZINTER_2011_LS100)
PAPER = (
    "Zinter & Levene (2011), Maximizing fluorescence collection efficiency in multiphoton "
    "microscopy, Opt. Express 19(16):15348"
)
PAPER_URL = "https://doi.org/10.1364/OE.19.015348"


# ---------------------------------------------------------------- at a glance


def glance_rows(context: SiteContext) -> list[list[str]]:
    """One row per validation: page link, verdict chip and a one-line result, all from files.
    Failing rows come first."""
    rows = []
    results = context.read_json(RESULTS.format(mode="full"))
    failing, total = count_failures(acceptance.acceptance_rows(results, load_digitised()))
    rows.append(
        [
            '<a href="reproduction.html">Paper reproduction (WP5)</a>',
            chip("FAIL" if failing else "PASS"),
            escape(
                f"{failing} of {total} checks fail against the paper's digitised values. Zemax "
                "(Z3) agrees with RayCrafter on a subset (l_s 97.9 um, Optimised and Lens 2 "
                "only, no Fresnel)."
            ),
        ]
    )
    last_z0 = z0_runs(context)[-1]
    rows.append(
        [
            '<a href="z0.html">Z0: Zemax capability</a>',
            chip("FAIL" if last_z0["failed_steps"] else "PASS"),
            escape(f"Run {last_z0['name']}; four earlier runs failed and were fixed."),
        ]
    )
    z1 = context.read_json(f"{Z1_COMPARISON}/{Z1_REFERENCE_SET}/comparison.json")
    rows.append(
        [
            '<a href="z1.html">Z1: sample against Zemax</a>',
            chip(z1["verdict"]),
            escape(
                f"{z1['points_compared'] - z1['points_failed']} of {z1['points_expected']} "
                f"grid points pass (set {Z1_REFERENCE_SET})."
            ),
        ]
    )
    z2_sets = [context.read_json(f"{Z2_COMPARISON}/{n}/comparison.json") for n in Z2_REFERENCE_SETS]
    z2_verdict = "PASS" if all(s["verdict"] == "PASS" for s in z2_sets) else "FAIL"
    lowest = min(d["agreement"] for s in z2_sets for d in s["designs"])
    rows.append(
        [
            '<a href="z2.html">Z2: same rays, sequential</a>',
            chip(z2_verdict),
            escape(
                f"Lowest place agreement {100 * lowest:.3f} % over 3 designs × 2 glass "
                "settings; first full runs failed (fixed)."
            ),
        ]
    )
    z3 = context.read_json(f"{Z3_COMPARISON}/full/comparison.json")
    rows.append(
        [
            '<a href="z3.html">Z3: end to end</a>',
            chip(z3["status"]),
            escape(
                f"{sum(p['status'] == 'PASS' for p in z3['points'].values())} of "
                f"{len(z3['points'])} points pass at every place."
            ),
        ]
    )
    dll = context.read_json(f"{DLL_REFERENCE}/summary.json")
    passing = sum(dll_system_passes(s) for s in dll["systems"].values())
    rows.append(
        [
            '<a href="objective_dll.html">Objective DLL</a>',
            chip("PASS" if passing == len(dll["systems"]) else "FAIL"),
            escape(f"{passing} of {len(dll['systems'])} systems pass; rays only (no wavefront)."),
        ]
    )
    snapshot = load_evaluation_snapshot()
    failing_rows = [o["tally"].get("failing", 0) for o in snapshot["objectives"].values()]
    rows.append(
        [
            '<a href="patent_objectives.html">Patent objectives (evaluation)</a>',
            chip("FAIL" if any(failing_rows) else "PASS"),
            escape(
                f"Failing rows {', '.join(map(str, failing_rows))} for the three objectives "
                "against Zemax; mirrored pupil, raycrafter#325."
            ),
        ]
    )
    user_results = load_results(context.path(RESULTS_FILE))
    rows.append(
        [
            '<a href="user_designs.html">User designs (WP7)</a>',
            chip("pending" if user_results is None else "done"),
            escape(
                "Not run yet."
                if user_results is None
                else f"{len(user_results['designs'])} designs."
            ),
        ]
    )
    comparison = context.read_json(COMPARISON_FILE)
    spearman = [d["spearman"] for e in comparison["sets"].values() for d in e["per_depth"]]
    large = comparison["sets"][WP7_LARGE]
    rows.append(
        [
            '<a href="simple_model.html">Simple model (#74)</a>',
            chip("done"),
            escape(
                f"Rank correlation with the full model {min(spearman):.2f}–{max(spearman):.2f}; "
                f"it delivers more from 1000 um than from the surface in "
                f"{large['follow_ups']['simple_rises']} of {large['rows_compared']} WP7 rows, the "
                f"full model in {large['follow_ups']['full_rises']}."
            ),
        ]
    )
    return sorted(rows, key=lambda row: "chip bad" not in row[1])  # failures first, order kept


def landing_page(context: SiteContext) -> Page:
    """What the phantom model is and the state of every validation."""
    body = "\n".join(
        [
            showcase_sections(context),
            section(
                "where-we-are",
                "Where we are, in plain terms",
                "<ul>"
                "<li><strong>What you can use it for now:</strong> comparing collection paths "
                "with the scattered light from up to 1 mm deep, as on "
                '<a href="user_designs.html">User designs</a>. Trust the differences between '
                "designs more than the absolute percentages, which are probably a few points "
                "high.</li>"
                "<li><strong>The source is right.</strong> The light leaving the tissue, where "
                "it leaves and in which direction, agrees with Zemax at every test point (Z1) "
                "and with the paper's light reaching the objective's front, within about 2.5 "
                "points. This is the part we are most sure of.</li>"
                "<li><strong>Through the objective: right shape, too high.</strong> The light "
                "leaving the back of the paper's objective is 5–7 points above the paper at "
                "every depth, with the right shape. The likely reason is that our objective "
                "loses no light at its glass surfaces (coatings, absorption); "
                f"{issue_link(73)} will test this with independent transmission data.</li>"
                "<li><strong>The paper's collection layouts: partly.</strong> Two of the five "
                "layouts in Fig. 6c are far too high near the surface. Zemax agrees with us on "
                "Lens 2 only (HC125 was not traced in Zemax), so the likely cause is our reading "
                "of the paper's geometry, not the physics.</li>"
                "<li><strong>Against a simple model:</strong> the ballistic light plus a "
                "uniform glow from the tissue surface picks the same best design for a 2 mm "
                "field and for the paper's layouts, but has more light from 1 mm deep than from "
                "the surface (the full model has less) and, for a 0.25 mm emitter, favours the "
                "wrong detector, so it cannot replace the full model "
                f'(<a href="simple_model.html">Simple model</a>, {issue_link(74)}).</li>'
                "</ul>",
            ),
            section(
                "about",
                "What this is",
                "<p>In deep two-photon imaging most of the collected fluorescence has been "
                "scattered, and leaves the objective spread in position and angle. A collection "
                "path that delivers all the ballistic light can lose much of the scattered "
                f'light. This project rebuilds the Monte Carlo model of <a href="{PAPER_URL}">'
                f"{escape(PAPER)}</a> in "
                f'<a href="{RAYCRAFTER_URL}">RayCrafter</a>, so that collection paths can be '
                "scored with scattered light.</p>"
                "<p>Photons random-walk through a box of tissue with Henyey-Greenstein "
                "scattering; those that leave through the top are traced through the coverslip, "
                'immersion, objective and collection path (<a href="model.html">the model</a>). '
                "It is checked against the paper and against Zemax OpticStudio.</p>",
            ),
            section(
                "zemax-checks",
                "How we checked it against Zemax (Z0–Z3)",
                "<p>Zemax OpticStudio is the standard commercial optics program, and the paper "
                "itself used it. Each check runs the same set-up in both programs. "
                '<a href="z0.html">Z0</a> asks whether Zemax can model a scattering phantom at '
                'all. <a href="z1.html">Z1</a> compares the tissue alone: the light that leaves '
                'it, which is the source for everything else. <a href="z2.html">Z2</a> sends '
                "the same scattered rays through the lenses in both programs and checks that "
                'each ray ends in the same place. <a href="z3.html">Z3</a> runs the whole '
                "experiment, tissue to detector, in both. All four pass: RayCrafter computes "
                "what Zemax computes. They do not show that our set-up matches the paper's; "
                'that is the <a href="reproduction.html">paper reproduction</a>.</p>',
            ),
            section(
                "at-a-glance",
                "Validation at a glance",
                table(["Check", "Verdict", "Result"], glance_rows(context))
                + f"<p>Paper values are {DIGITISED} by eye (±1–2 points) wherever they appear. "
                "Failures are reported, not tuned away; every assumption is on <a "
                'href="assumptions.html">Assumptions and log</a>.</p>',
            ),
        ]
    )
    return Page(
        file_name="index.html",
        title="2p_tissue_phantom: scattering tissue phantoms for two-photon collection",
        eyebrow="RayCrafter · scattering tissue phantom",
        heading="How much of the scattered light does your design collect?",
        lede=(
            "RayCrafter now follows fluorescence through scattering brain tissue and on through "
            "your own optics, and tells you the share that reaches each aperture and the "
            "detector, with error bars. Checked against Zemax and against Zinter &amp; Levene "
            "(2011)."
        ),
        body=body,
    )


# ---------------------------------------------------------------- the model


def preset_rows() -> list[list[str]]:
    """RayCrafter's Zinter & Levene presets, read from RayCrafter itself."""
    rows = []
    for preset in PRESETS:
        absorption = (
            "none"
            if math.isinf(preset.absorption_length_um)
            else f"{preset.absorption_length_um:g}"
        )
        rows.append(
            [
                f"<code>{escape(preset.name)}</code>",
                f"{preset.scattering_length_um:g}",
                f"{preset.anisotropy_g:g}",
                f"{preset.scattering_length_um / (1 - preset.anisotropy_g):.0f}",
                f"{preset.refractive_index:g}",
                escape(absorption),
                escape(" × ".join(f"{size:g}" for size in preset.box_mm)),
                f"{preset.wavelength_nm:g}",
            ]
        )
    return rows


def model_page(context: SiteContext) -> Page:
    """The physics, the presets, and the model's assumptions and limits."""
    entries = context.log_entries
    body = "\n".join(
        [
            section(
                "limits",
                "Limits first",
                callout(
                    "Tissue properties are for 520 nm only",
                    "<p>The presets are the paper's values at 520 nm (fluorescein's emission peak; "
                    "GFP peaks near 510 nm). RayCrafter records the wavelength but does not scale "
                    "with it: another emission band needs l_s, g and n measured or scaled for that "
                    f"band ({issue_link(37)}).</p>",
                    kind="warn",
                )
                + callout(
                    "No coating or Fresnel loss inside the objective",
                    "<p>Shares behind the objective are geometric. RayCrafter cannot coat an "
                    "imported lens (raycrafter#316); a single-layer MgF₂ estimate is shown beside "
                    f"them on the reproduction page, never in a verdict ({issue_link(45)}).</p>"
                    + cite(entries, "WP5 objective transmission"),
                    kind="warn",
                ),
            ),
            section(
                "physics",
                "Physics",
                "<p><strong>Stage A</strong> (non-sequential, "
                "<code>raycrafter/core/tissue_scattering.py</code>): photons start isotropically "
                "in an emitter inside a box of tissue, fly exponential free paths of mean l_s and "
                "scatter by the Henyey-Greenstein phase function of anisotropy g. Photons are "
                "equal-weight (absorption, if any, is an event), so collection counts rays. The "
                "box's sides and bottom absorb, as in the paper; photons leaving through the top "
                "are kept with their position and direction in the tissue.</p>"
                "<p><strong>Stage B</strong> (sequential): the escaping photons become rays at "
                "the tissue top, the design's source plane, and are traced through the coverslip, "
                "immersion, objective and collection path, counting where each is lost. This is "
                "exact for a flat sample, because nothing above sends light back except the "
                "Fresnel reflections Stage A handles.</p>",
            ),
            section(
                "presets",
                "Parameters and presets",
                table(
                    [
                        "Preset",
                        "l_s (um)",
                        "g",
                        "l_t = l_s/(1−g) (um)",
                        "n",
                        "Absorption length (um)",
                        "Box (mm)",
                        "λ (nm)",
                    ],
                    preset_rows(),
                    numeric={1, 2, 3, 4, 7},
                )
                + '<p>The paper\'s "l_s = 50, 75, 100 um". Read from RayCrafter at the pinned '
                "commit. The paper's emitter is a 100 × 100 × 1 um box; for the user's designs "
                "it is a disc of the field radius. Paper set-up values: "
                + source_link("paper/zinter_levene_2011_setup.json")
                + ".</p>",
            ),
            section(
                "fresnel",
                "Fresnel handling",
                "<p>At the tissue top the photon meets the flat layers above (coverslip, "
                "immersion). With <code>fresnel=True</code> it reflects at each face with the "
                "unpolarised Fresnel reflectance (mean of s and p) and reflected photons go back "
                "into the tissue and keep scattering. With <code>fresnel=False</code> only total "
                "internal reflection reflects. These match Zemax NSC with ray splitting and "
                "polarisation both on, or both off.</p>" + cite(entries, "Z1 modes mirror"),
            ),
            section(
                "geometry",
                "Coverslip, detector and focus",
                "<ul>"
                "<li><strong>Coverslip as a window:</strong> a normal window element just after "
                "the source plane, so its front face is the tissue top; rays are not refracted "
                "twice.</li>"
                '<li><strong>H7422 acceptance as geometry:</strong> the paper\'s "22°" is the '
                "on-axis half-angle seen by the photocathode through the Ø7.2 mm bore behind the "
                "window. It is modelled as the bore's two stops and the Ø5 mm photocathode, not "
                f"as one angle ({issue_link(30)}, decided by Rob). The 1 mm window is assumed "
                "fused silica (not stated).</li>"
                "<li><strong>Focus:</strong> the objective is in focus on the emitter at every "
                "depth; the patent's working distance behind the coverslip is a labelled "
                "variant.</li></ul>" + cite(entries, "WP5 reproduction: focus on the emitter"),
            ),
            section(
                "objectives",
                "Objective models",
                "<ul>"
                "<li><strong>Paraxial objective</strong> (user designs): Ø20 mm back aperture by "
                f"default, Ø12 mm (NA 0.3 by the sine condition) for comparison ({issue_link(24)}). "
                "A paraxial lens maps by tangents, so its collection solid angle is not that of a "
                "real objective.</li>"
                "<li><strong>Patent objectives:</strong> Olympus XLUMPLFLN 20XW (the paper's), "
                "Nikon CFI75 LWD 16X W and Olympus LUMPLFLN40XW from their patents, with clear "
                'apertures (<a href="patent_objectives.html">status</a>).</li>'
                "<li><strong>Virtual (aplanatic) objective:</strong> checked against the MRC-LMB "
                "Zemax DLL, using its rays only, because the DLL adds no optical-path term "
                '(<a href="objective_dll.html">DLL page</a>). A field limit is proposed '
                f"({issue_link(6)}).</li></ul>"
                + cite(entries, "Objective DLL: only its rays", "Nikon 16x and Olympus 40x"),
            ),
        ]
    )
    return Page(
        file_name="model.html",
        title="The phantom model",
        eyebrow="Model",
        heading="The tissue-phantom model",
        lede=(
            "A Monte Carlo of fluorescence scattered in brain-like tissue (Stage A), traced "
            "through the optics by RayCrafter's sequential tracer (Stage B)."
        ),
        body=body,
    )


# ---------------------------------------------------------------- assumptions and log

# (short statement, log title fragment or None, extra HTML link): Rob asked for these on #39.
KEY_ASSUMPTIONS = (
    (
        "In focus on the emitter by default; the patent working distance is a labelled variant.",
        "WP5 reproduction: focus on the emitter",
        "",
    ),
    (
        "Objective transmission (× T, MgF₂) is shown as an estimate, never counted in a verdict.",
        "WP5 objective transmission",
        "",
    ),
    (
        "WP5 tolerances: ±3 points (Figs 5a, 5b, 6b), ±6 (Fig. 6c), trends as logged; accepted by Rob.",
        "WP5 acceptance tolerances",
        "",
    ),
    (
        "Z1 tolerances: max(4 × combined SE, 0.5 points); KS D ≤ max(D at 4σ, 0.02).",
        "Z1 comparison tolerances",
        "",
    ),
    (
        "The objective front aperture (OFA) is a Ø4.4 mm disc at the front vertex, a stand-in for "
        "the front surface's clear diameter.",
        "Z1 comparison tolerances",
        "",
    ),
    (
        "The H7422's 22° is a half-angle, modelled as the bore geometry.",
        None,
        f"Issue {issue_link(30)}",
    ),
    (
        "The H7422 window is assumed 1 mm fused silica; the paper does not say.",
        None,
        source_link("reproduction/README.md"),
    ),
    (
        "N-BK7 coverslip absorption (about 2e-4 per mm) is in Zemax, not in RayCrafter's Stage A; "
        "about 4e-5 per pass.",
        "Z0 passed",
        "",
    ),
    (
        "OpticStudio caps a ray at 4000 intersections; no ray reached it in Z0's deepest test.",
        "Z0 third run",
        "",
    ),
    ("Tissue properties are the paper's 520 nm values.", None, f"Issue {issue_link(37)}"),
)


# Opens the collapsed log entry a link points at (on load and when the #anchor changes).
OPEN_TARGET_SCRIPT = """<script>
function openTarget() {
  var target = location.hash && document.getElementById(location.hash.slice(1));
  if (target && target.tagName === "DETAILS") { target.open = true; target.scrollIntoView(); }
}
window.addEventListener("hashchange", openTarget);
openTarget();
</script>"""


def assumptions_page(context: SiteContext) -> Page:
    """Key assumptions and caveats, then every decision-log entry."""
    entries = context.log_entries
    key_items = []
    for statement, fragment, extra in KEY_ASSUMPTIONS:
        links = []
        if fragment:
            entry = find_entry(entries, fragment)
            links.append(
                f'<a href="#{entry.anchor}">Log, {escape(entry.date)}: '
                f"{inline_markdown(entry.display_title, link_issues=False)}</a>"
            )
        if extra:
            links.append(extra)
        key_items.append(
            f'<li>{escape(statement)} <span class="src">{" · ".join(links)}</span></li>'
        )
    status_counts = {}
    for entry in entries:
        status_counts[entry.status] = status_counts.get(entry.status, 0) + 1
    index_rows = [
        [
            escape(entry.date),
            f'<a href="#{entry.anchor}">{inline_markdown(entry.display_title, link_issues=False)}</a>',
            escape(entry.status),
            inline_markdown(first_sentence(entry.body)),
        ]
        for entry in entries
    ]
    # Each entry collapsed (the table above stays open); a link to one opens it (script).
    full_entries = (
        "".join(
            f'<details class="drilldown log-entry" id="{entry.anchor}"><summary>'
            f"{escape(entry.date)}: {inline_markdown(entry.display_title, link_issues=False)} "
            f"({escape(entry.status)})</summary>{markdown_blocks_to_html(entry.body)}</details>"
            for entry in entries
        )
        + OPEN_TARGET_SCRIPT
    )
    body = "\n".join(
        [
            section(
                "key",
                "Key assumptions and caveats",
                "<ul>" + "".join(key_items) + "</ul>",
            ),
            section(
                "index",
                "Decision log",
                f"<p>{len(entries)} entries from {source_link('log.md')}: "
                + ", ".join(f"{count} {escape(status)}" for status, count in status_counts.items())
                + '. "Logged" entries are the agents\' recorded choices and run results; Rob '
                "reviews them.</p>" + table(["Date", "Entry", "Status", "Decision"], index_rows),
            ),
            section("entries", "Every entry in full", full_entries),
        ]
    )
    return Page(
        file_name="assumptions.html",
        title="Assumptions and decision log",
        eyebrow="Assumptions",
        heading="Assumptions, caveats and decisions",
        lede="Every modelling choice and tolerance, with the reason, from the decision log.",
        body=body,
    )
