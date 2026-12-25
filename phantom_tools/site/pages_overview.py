"""The landing page and the phantom-model page."""

from __future__ import annotations

import math

from raycrafter.core.tissue_scattering import (
    ZINTER_2011_LS50,
    ZINTER_2011_LS75,
    ZINTER_2011_LS100,
)

from phantom_tools.site.context import Page, SiteContext
from phantom_tools.site.decision_log import (
    cite,
)
from phantom_tools.site.frame import (
    RAYCRAFTER_URL,
    REPOSITORY_URL,
    callout,
    escape,
    issue_link,
    section,
    source_link,
    table,
)
from phantom_tools.site.landing_trust import trust_section
from phantom_tools.site.pages_paths import zemax_comparison_commits
from phantom_tools.site.pages_reproduction import RESULTS, Z3_FULL_COMPARISON
from phantom_tools.site.pages_showcase import evidence, showcase_commits, showcase_sections
from phantom_tools.site.pages_simple_model import COMPARISON_FILE, overview_sentence
from phantom_tools.site.reproduction_findings import FINDINGS
from phantom_tools.site.reproduction_headlines import landing_items, numbers
from reproduction import acceptance
from reproduction.reproduce_zinter_levene import raycrafter_pin

PRESETS = (ZINTER_2011_LS50, ZINTER_2011_LS75, ZINTER_2011_LS100)
PAPER = (
    "Zinter & Levene (2011), Maximizing fluorescence collection efficiency in multiphoton "
    "microscopy, Opt. Express 19(16):15348"
)
PAPER_URL = "https://doi.org/10.1364/OE.19.015348"


# ---------------------------------------------------------------- at a glance


def landing_page(context: SiteContext) -> Page:
    """What the phantom model is and the state of every validation."""
    in_focus = context.read_json(RESULTS.format(mode="full"))
    content = context.read_json(FINDINGS)
    manufacturer_percent = acceptance.independent_transmission()["transmittance_percent"]
    z3 = context.read_json(Z3_FULL_COMPARISON)
    paper_items = landing_items(content, in_focus, manufacturer_percent, z3)
    paper_numbers = numbers(content, in_focus["objective_transmission"], manufacturer_percent, z3)
    body = "\n".join(
        [
            trust_section(evidence(context), paper_numbers),
            section(
                "where-we-are",
                "Where we are, in plain terms",
                "<ul>"
                + "".join(f"<li>{item}</li>" for item in paper_items)
                + '<li>The full account, with what was tried: <a href="reproduction.html">Paper '
                "reproduction</a>.</li>"
                "<li><strong>Against a simple model:</strong> "
                + overview_sentence(context.read_json(COMPARISON_FILE))
                + f' (<a href="simple_model.html">Simple model</a>, {issue_link(74)}).</li>'
                "</ul>",
            ),
            showcase_sections(context),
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
                "How it was checked against Zemax",
                "<p>Zemax OpticStudio is the standard commercial optics program, and the paper "
                "itself used it. Each check runs the same set-up in both programs. "
                "Z0 asks whether Zemax can model a scattering phantom at "
                "all. Z1 compares the tissue alone: the light that leaves "
                "it, which is the source for everything else. Z2 sends "
                "the same scattered rays through the lenses in both programs and checks that "
                "each ray ends in the same place. Z3 runs the whole "
                "experiment, tissue to detector, in both. All four pass: RayCrafter computes "
                "what Zemax computes. They do not show that the set-up matches the paper's; "
                'that is the <a href="reproduction.html">paper reproduction</a>. The '
                f'comparisons are in <a href="{REPOSITORY_URL}/tree/main/zemax_runs">'
                "<code>zemax_runs</code></a> in the repository.</p>",
            ),
        ]
    )
    return Page(
        file_name="index.html",
        raycrafter_commits=(in_focus["raycrafter_pin"], *showcase_commits(context)),
        zemax_comparison_commits=zemax_comparison_commits(context),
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
                    "GFP peaks near 510 nm). RayCrafter can scale the presets to another band with a "
                    "brain power law (an estimate, not measured; for 400-1300 nm, the range the "
                    "review recommends), but this site "
                    f"uses the 520 nm values ({issue_link(37)}).</p>",
                    kind="warn",
                )
                + callout(
                    "No coating or Fresnel loss inside the objective",
                    "<p>RayCrafter's traced shares behind the objective are geometric. For the "
                    "paper reproduction each is multiplied by the transmission of the coatings the "
                    "paper states, up to that place, at normal incidence. Your own designs get no "
                    f"such factor ({issue_link(99)}, {issue_link(110)}).</p>"
                    + cite(entries, "WP5: the paper's stated coatings"),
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
                        "l_s (µm)",
                        "g",
                        "l_t = l_s/(1−g) (µm)",
                        "n",
                        "Absorption length (µm)",
                        "Box (mm)",
                        "λ (nm)",
                    ],
                    preset_rows(),
                    numeric={1, 2, 3, 4, 7},
                )
                + '<p>The paper\'s "l_s = 50, 75, 100 µm". Read from RayCrafter at the pinned '
                "commit. The paper's emitter is a 100 × 100 × 1 µm box; for the user's designs "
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
                "window. It is modelled as the bore's two stops and the photocathode, not as one "
                f"angle ({issue_link(30)}, decided by Rob). The photocathode is the paper's "
                "5 × 5 mm square; the datasheet's Ø5 mm disc is a sensitivity run "
                f"({issue_link(110)}). The 1 mm window is assumed "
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
        raycrafter_commits=(raycrafter_pin(),),  # the presets are read from it
        title="The phantom model",
        eyebrow="Model",
        heading="The tissue-phantom model",
        lede=(
            "A Monte Carlo of fluorescence scattered in brain-like tissue (Stage A), traced "
            "through the optics by RayCrafter's sequential tracer (Stage B)."
        ),
        body=body,
    )
