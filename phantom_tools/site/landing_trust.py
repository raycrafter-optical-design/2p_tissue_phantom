"""The landing page's first section: how far the phantom model can be trusted, in four short
points (Rob, 2026-12-24). RayCrafter's scattering agrees with Zemax; the paper is matched in part;
where it is not, and what is not known about why; what the model is for.

Every number comes from the committed reports (``pages_showcase.evidence``,
``zemax_square.square_numbers``) and from the findings (``reproduction_headlines.numbers``). A
sentence that a rerun would make untrue stops the build (``_require``), as the headline text does.
"""

from __future__ import annotations

from phantom_tools.site.frame import REPOSITORY_URL, issue_link, more_detail, section
from phantom_tools.site.reproduction_headlines import _require, ranking_text
from phantom_tools.site.zemax_square import saved_rays_link

ZEMAX_RUNS_URL = f"{REPOSITORY_URL}/tree/main/zemax_runs"


def _link(folder: str, text: str) -> str:
    return f'<a href="{ZEMAX_RUNS_URL}/{folder}/comparison">{text}</a>'


def trust_items(evidence: dict, n: dict, square: dict, rim_light: dict) -> list[str]:
    """The four points, as HTML.

    Parameters
    ----------
    evidence : dict
        ``pages_showcase.evidence``: the Zemax comparisons' counts and worst differences.
    n : dict
        ``reproduction_headlines.numbers``: the paper comparison's counts and differences.
    square : dict
        ``zemax_square.square_numbers``: the square photocathode in Zemax (checked there).
    rim_light : dict
        ``rim_light.rim_light_numbers``: the light RayCrafter does not trace (checked there).
    """
    _require(evidence["z1_points_passing"] == evidence["z1_points"], "every Z1 point passes")
    _require(evidence["z3_points_passing"] == evidence["z3_points"], "every Z3 point passes")
    _require(evidence["z2_verdict"] == "PASS", "Z2 passes")
    _require(n["failing"] > 0, "some checks against the paper fail")
    _require(n["optimised"] > 0, "the paper's best layout reads above the paper")
    _require(n["lens_2_only"] > 0 and n["hc125"] > 0, "Lens 2 only and HC125 read above the paper")

    return [
        "<strong>The scattering matches Zemax.</strong> The same tissue, lenses and detectors were "
        "traced in RayCrafter and in Zemax OpticStudio, the program the paper used. All "
        f"{evidence['z1_points']} "
        + _link("z1_sample_only", "runs of the tissue alone")
        + f" and all {evidence['z3_points']} "
        + _link("z3_end_to_end", "runs from tissue to detector")
        + " agree: the worst differ by "
        f"{evidence['z1_worst_points']:.2f} and {evidence['z3_worst_points']:.2f} points of the "
        "emitted light. The runs to the detector count the rays that pass every lens in order, as "
        "RayCrafter traces them.",
        "<strong>The paper is matched in part.</strong> Its set-ups were rebuilt as closely as its "
        f"text allows. {n['passing']} of {n['total']} checks against its figures pass and "
        f"{n['failing']} fail. The light entering the objective is within {n['reaching_worst']:.1f} "
        "points of the paper. So is the light leaving it and passing along the paper's best layout "
        f"({n['offsets']} checks, within {n['offsets_worst']:.1f} points; they share one factor for "
        "the objective, so they are not independent results), but only if every glass surface of the "
        "objective is coated, as the paper is read here "
        '(<a href="reproduction.html">the figures</a>).',
        "<strong>Where it differs.</strong> The paper's best layout reads "
        f"up to {n['optimised']:.0f} points high as a share of the light leaving the objective, two "
        f"simpler layouts up to {n['lens_2_only']:.0f} and {n['hc125']:.0f}, and behind the "
        "objective the paper's light has a tighter core and a wider tail. These differences are not "
        "explained. On the rays that pass every lens in order, Zemax and RayCrafter agree for all "
        "five layouts with a round photocathode. In the Zemax scene used here the rims of the "
        "objective's lenses are clear glass (a choice made here; the paper does not say), so Zemax "
        "also carries light through them, which RayCrafter does not trace: from 1000 µm, "
        f"{rim_light['zemax_oba']:.2f} % of the emitted light leaves the back aperture in Zemax "
        f"against {rim_light['raycrafter_oba']:.2f} % in RayCrafter, both with no surface losses. "
        f"With black rims Zemax gives {rim_light['black_rims_oba']:.2f} %. Whether "
        f"the paper's model had that light is not known ({issue_link(123)}). Zemax traced no "
        "coatings."
        + more_detail(
            "<p>On the rays that pass every lens in order, Zemax and RayCrafter also agree for the "
            "four layouts with the paper's square photocathode, on "
            + saved_rays_link("the rays Zemax saved")
            + f" ({square['passing']} of {square['points']} points; {square['telling']} of them can "
            "tell the square from the round one).</p>",
            "More detail: the square photocathode",
        ),
        "<strong>Use it to compare designs.</strong> The model is meant for comparing collection "
        "paths behind the same objective. Even there it is not proven: its ranking of the paper's own "
        f"layouts differs from the paper's near the surface ({ranking_text(n)} read above the paper's "
        "best layout). Absolute percentages for your own designs are too high, because surface losses "
        "are left out of them.",
    ]


def trust_section(evidence: dict, n: dict, square: dict, rim_light: dict) -> str:
    """The section, first on the landing page, with where to read more."""
    items = "".join(f"<li>{item}</li>" for item in trust_items(evidence, n, square, rim_light))
    read_more = (
        '<p>The figures and every check: <a href="reproduction.html">Paper reproduction</a>. A '
        'simpler estimate compared with the full model: <a href="simple_model.html">Simple model'
        "</a>.</p>"
    )
    return section("trust", "How far to trust it", f"<ul>{items}</ul>{read_more}")
