"""The landing page's first section: how far the phantom model can be trusted, in four short
points (Rob, 2026-12-24). RayCrafter's scattering agrees with Zemax; the paper is matched in part;
where it is not, and the likely reasons; what the model is good for.

Every number comes from the committed reports (``pages_showcase.evidence``) and from the findings
(``reproduction_headlines.numbers``). A sentence that a rerun would make untrue stops the build
(``_require``), as the headline text does.
"""

from __future__ import annotations

from phantom_tools.site.frame import REPOSITORY_URL, section
from phantom_tools.site.reproduction_headlines import _require

ZEMAX_RUNS_URL = f"{REPOSITORY_URL}/tree/main/zemax_runs"


def _link(folder: str, text: str) -> str:
    return f'<a href="{ZEMAX_RUNS_URL}/{folder}/comparison">{text}</a>'


def trust_items(evidence: dict, n: dict) -> list[str]:
    """The four points, as HTML.

    Parameters
    ----------
    evidence : dict
        ``pages_showcase.evidence``: the Zemax comparisons' counts and worst differences.
    n : dict
        ``reproduction_headlines.numbers``: the paper comparison's counts and differences.
    """
    _require(evidence["z1_points_passing"] == evidence["z1_points"], "every Z1 point passes")
    _require(evidence["z3_points_passing"] == evidence["z3_points"], "every Z3 point passes")
    _require(evidence["z2_verdict"] == "PASS", "Z2 passes")
    _require(n["failing"] > 0, "some checks against the paper fail")
    _require(n["offsets_failing"] > 0, "checks fail for want of surface losses")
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
        f"{n['failing']} fail. The light entering the objective, and the light on the detector of "
        f"its best layout, are within {n['reaching_worst']:.1f} points of the paper in all "
        f"{n['reaching_total']} checks "
        '(<a href="reproduction.html">the figures</a>).',
        "<strong>Where it differs, and the likely reasons.</strong> "
        f"{n['offsets_failing']} checks behind the objective read {n['offsets_span']} points high "
        "because the model has no loss at the glass surfaces; they pass with the paper's coatings "
        "on every glass face, which is the reading taken here. Two simpler layouts read up to "
        f"{n['lens_2_only']:.0f} and "
        f"{n['hc125']:.0f} points above the paper, and the paper's light spreads wider behind the "
        "objective. Zemax gives RayCrafter's numbers for all five layouts, so these differences "
        "are in the set-up, which the paper does not describe in full, and are not explained.",
        "<strong>Use it to compare designs.</strong> The scattering model behaves as intended. It "
        "is most trustworthy for comparing collection paths behind the same objective. Absolute "
        "percentages are too high, because surface losses are left out.",
    ]


def trust_section(evidence: dict, n: dict) -> str:
    """The section, first on the landing page."""
    items = "".join(f"<li>{item}</li>" for item in trust_items(evidence, n))
    return section("trust", "How far to trust it", f"<ul>{items}</ul>")
