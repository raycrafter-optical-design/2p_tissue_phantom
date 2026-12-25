"""The landing page's first section: how far the phantom model can be trusted, in four short
points (Rob, 2026-12-24). RayCrafter's scattering agrees with Zemax; the paper is matched in part;
where it is not, and the likely reasons; what the model is good for.

Every number comes from the committed reports (``pages_showcase.evidence``,
``zemax_square.square_numbers``) and from the findings (``reproduction_headlines.numbers``). A
sentence that a rerun would make untrue stops the build (``_require``), as the headline text does.
"""

from __future__ import annotations

from phantom_tools.site.frame import REPOSITORY_URL, section
from phantom_tools.site.reproduction_headlines import _require
from phantom_tools.site.zemax_square import own_detector_link, saved_rays_link

ZEMAX_RUNS_URL = f"{REPOSITORY_URL}/tree/main/zemax_runs"


def _link(folder: str, text: str) -> str:
    return f'<a href="{ZEMAX_RUNS_URL}/{folder}/comparison">{text}</a>'


def trust_items(evidence: dict, n: dict, square: dict) -> list[str]:
    """The four points, as HTML.

    Parameters
    ----------
    evidence : dict
        ``pages_showcase.evidence``: the Zemax comparisons' counts and worst differences.
    n : dict
        ``reproduction_headlines.numbers``: the paper comparison's counts and differences.
    square : dict
        ``zemax_square.square_numbers``: the square photocathode in Zemax (checked there).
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
        "emitted light.",
        "<strong>The paper is matched in part.</strong> Its set-ups were rebuilt as closely as its "
        f"text allows. {n['passing']} of {n['total']} checks against its figures pass and "
        f"{n['failing']} fail. The light entering the objective is within {n['reaching_worst']:.1f} "
        "points of the paper. So is the light leaving it and passing along the paper's best layout "
        f"({n['offsets']} checks, within {n['offsets_worst']:.1f} points; they share one factor for "
        "the objective, so they are not independent results), but only if every glass surface of the "
        "objective is coated, as the paper is read here "
        '(<a href="reproduction.html">the figures</a>).',
        "<strong>Where it differs, and the likely reasons.</strong> The paper's best layout reads "
        f"up to {n['optimised']:.0f} points high as a share of the light leaving the objective, two "
        f"simpler layouts up to {n['lens_2_only']:.0f} and {n['hc125']:.0f}, and the paper's light "
        "spreads wider behind the objective. These differences are not explained. Zemax gives "
        "RayCrafter's numbers for all five layouts with a round photocathode, and for the paper's "
        f"square one at {square['passing']} of {square['points']} points when the square is applied "
        "to "
        + saved_rays_link("the rays Zemax saved")
        + " ("
        + own_detector_link("Zemax's own square detector")
        + f" was run at {square['own_points']} of them and agrees). So the tracing is not the "
        "cause: the difference is in the set-up, which the paper does not describe in full. Zemax "
        "traced no coatings; in the model they are one factor on the light leaving the objective.",
        "<strong>Use it to compare designs.</strong> The scattering model behaves as intended. It "
        "is most trustworthy for comparing collection paths behind the same objective. Absolute "
        "percentages for your own designs are too high, because surface losses are left out of them.",
    ]


def trust_section(evidence: dict, n: dict, square: dict) -> str:
    """The section, first on the landing page, with where to read more."""
    items = "".join(f"<li>{item}</li>" for item in trust_items(evidence, n, square))
    read_more = (
        '<p>The figures and every check: <a href="reproduction.html">Paper reproduction</a>. A '
        'simpler estimate compared with the full model: <a href="simple_model.html">Simple model'
        "</a>.</p>"
    )
    return section("trust", "How far to trust it", f"<ul>{items}</ul>{read_more}")
