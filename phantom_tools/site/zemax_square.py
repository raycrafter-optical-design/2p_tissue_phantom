"""What Zemax says about the paper's 5 x 5 mm square photocathode (#111), for the landing page and
the reproduction page: the square applied to the rays Zemax saved with the round-photocathode scene,
and Zemax's own square detector in the runs made with it.

Every number comes from the committed comparisons and runs. If one no longer supports the pages'
sentences, the site does not build (``_require``), as for the headline text.
"""

from __future__ import annotations

import re

from phantom_tools.site.context import SiteContext
from phantom_tools.site.frame import REPOSITORY_URL
from phantom_tools.site.reproduction_headlines import _require
from phantom_tools.zemax.z3_layout import GridPoint
from phantom_tools.zemax.z3_square_from_disc import telling_points

COMPARISONS = "zemax_runs/z3_end_to_end/comparison"
SAVED_RAYS = f"{COMPARISONS}/square_on_disc_rays"
OWN_DETECTOR = f"{COMPARISONS}/full_square"
OWN_DETECTOR_RUNS = "zemax_runs/z3_end_to_end/Zemax_reference_output/full_square"

# The layouts that the square moves by more than the tolerance: the pages draw a conclusion on these
TELLING_LAYOUTS = {"optimised", "lens_1_only"}


def square_numbers(
    saved_rays: dict, saved_rays_report: str, own_detector: dict, own_checks: list[dict]
) -> dict:
    """The counts the pages quote, with each stated outcome checked.

    Parameters
    ----------
    saved_rays
        ``square.json``: the square applied to the rays Zemax saved, against RayCrafter.
    saved_rays_report
        ``square.md``, whose count of telling points must be the one computed here.
    own_detector
        ``comparison.json`` of the runs with Zemax's own square detector.
    own_checks
        Those runs' ``square_detector_check``: Zemax's detector against the test on the ray paths.

    Raises
    ------
    ValueError
        If the files no longer support a sentence.
    """
    points = saved_rays["points"]
    passing = sum(point["detector"]["verdict"] == "PASS" for point in points.values())
    _require(
        saved_rays["status"] == "PASS" and passing == len(points) > 0,
        "the square on Zemax's saved rays agrees with RayCrafter at every point",
    )

    telling = telling_points(saved_rays)
    stated = re.search(r"At (\d+) of the points the square's share is above", saved_rays_report)
    _require(
        stated is not None and int(stated.group(1)) == telling,
        "square.md states the number of points that can tell the square from the round one",
    )
    telling_layouts = {
        point["configuration"]
        for point in points.values()
        if telling_points({"points": {"this one": point}})
    }
    _require(
        telling_layouts == TELLING_LAYOUTS,
        "the points that can tell the two apart are those of Optimised and Lens 1 only",
    )

    own_points = own_detector["points"]
    _require(
        own_detector["status"] == "PASS"
        and all(point["status"] == "PASS" for point in own_points.values()),
        "the runs with Zemax's own square detector agree with RayCrafter",
    )
    _require(
        bool(own_points) and set(own_points) <= set(points),
        "Zemax's own square detector was run at some of the same points",
    )
    _require(
        len(own_checks) == len(own_points)
        and all(
            check["rays_in_the_square"] > 0
            and check["in_the_square_but_not_on_the_detector_object"] == 0
            and check["on_the_detector_object_but_not_in_the_square"] == 0
            for check in own_checks
        ),
        "Zemax's own square detector catches the same rays as the test on their paths",
    )

    return {
        "points": len(points),
        "passing": passing,
        "telling": telling,
        "own_points": len(own_points),
    }


def read_square_numbers(context: SiteContext) -> dict:
    """``square_numbers`` of the committed files."""
    own_detector = context.read_json(f"{OWN_DETECTOR}/comparison.json")
    folders = [
        GridPoint(point["configuration"], point["depth_um"]).folder
        for point in own_detector["points"].values()
    ]
    return square_numbers(
        context.read_json(f"{SAVED_RAYS}/square.json"),
        context.path(f"{SAVED_RAYS}/square.md").read_text(encoding="utf-8"),
        own_detector,
        [
            context.read_json(f"{OWN_DETECTOR_RUNS}/{folder}/meta.json")["square_detector_check"]
            for folder in folders
        ],
    )


def square_comparison_commits(context: SiteContext) -> tuple[str, ...]:
    """The RayCrafter commits compared with Zemax in the two comparisons, for the footers."""
    return (
        context.read_json(f"{SAVED_RAYS}/square.json")["raycrafter_pin"],
        context.read_json(f"{OWN_DETECTOR}/comparison.json")["raycrafter"]["raycrafter_pin"],
    )


def saved_rays_link(text: str) -> str:
    """A link to the comparison of the square on Zemax's saved rays."""
    return f'<a href="{REPOSITORY_URL}/tree/main/{SAVED_RAYS}">{text}</a>'


def own_detector_link(text: str) -> str:
    """A link to the comparison of the runs with Zemax's own square detector."""
    return f'<a href="{REPOSITORY_URL}/tree/main/{OWN_DETECTOR}">{text}</a>'
