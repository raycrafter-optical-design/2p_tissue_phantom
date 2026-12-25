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

# What the pages name: every point of the square's grid, and the runs with Zemax's own detector
LAYOUTS = ("optimised", "lens_2_only", "lens_1_only", "no_lenses")
DEPTHS_UM = (0, 200, 400, 600, 800, 1000)
OWN_RUNS = ("optimised/0", "optimised/1000")

JUST_OUTSIDE = 1.2  # times the tolerance: beyond this a difference is plainly "outside"

# The layouts that the square moves by more than the tolerance: the pages draw a conclusion on these
TELLING_LAYOUTS = {"optimised", "lens_1_only"}


def _place_passes(place: dict) -> bool:
    """Whether a place's verdict is PASS and its difference really is within its tolerance."""
    return place["verdict"] == "PASS" and abs(place["difference"]) <= place["tolerance"]


def _against_tolerance(gap: float, tolerance: float) -> str:
    """Where a difference is against its tolerance, in words that go before "the ... tolerance"."""
    if gap <= tolerance:
        return "within"
    return "just outside" if gap <= JUST_OUTSIDE * tolerance else "outside"


def square_numbers(
    saved_rays: dict, saved_rays_report: str, own_detector: dict, own_runs: dict[str, dict]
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
    own_runs
        Those runs' ``meta.json`` by point: what Zemax's detector read, and the check of it against
        the test on the ray paths.

    Raises
    ------
    ValueError
        If the files no longer support a sentence.
    """
    points = saved_rays["points"]
    _require(
        set(points) == {f"{layout}/{depth}" for layout in LAYOUTS for depth in DEPTHS_UM},
        "the square was applied to four layouts at six depths",
    )
    passing = sum(_place_passes(point["detector"]) for point in points.values())
    _require(
        saved_rays["status"] == "PASS" and passing == len(points),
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
        and all(
            point["status"] == "PASS" and all(map(_place_passes, point["places"].values()))
            for point in own_points.values()
        ),
        "the runs with Zemax's own square detector agree with RayCrafter",
    )
    _require(
        set(own_points) == set(own_runs) == set(OWN_RUNS),
        "Zemax's own square detector was run for Optimised at 0 and 1000 µm",
    )
    checks = [own_runs[key]["square_detector_check"] for key in OWN_RUNS]
    _require(
        all(
            check["rays_in_the_square"] > 0
            and check["in_the_square_but_not_on_the_detector_object"] == 0
            and check["on_the_detector_object_but_not_in_the_square"] == 0
            for check in checks
        ),
        "Zemax's own square detector catches the same rays as the test on their paths",
    )

    # What the detector itself read: every ray landing on it, on the imaging path or not
    flux = [
        own_runs[key]["photocathode_detector_flux_w"]["pixel_0"] / own_runs[key]["source_power_w"]
        for key in OWN_RUNS
    ]
    detectors = [own_points[key]["places"]["Detector"] for key in OWN_RUNS]
    tolerance = detectors[1]["tolerance"]
    gaps = [abs(read - place["raycrafter"]) for read, place in zip(flux, detectors)]
    _require(
        gaps[0] <= detectors[0]["tolerance"], "the detector's reading at 0 µm is within tolerance"
    )
    _require(
        flux[1] - detectors[1]["zemax"] > detectors[1]["combined_standard_error"],
        "the detector's reading from 1000 µm is above the count on the imaging path",
    )

    return {
        "points": len(points),
        "passing": passing,
        "telling": telling,
        "own_points": len(own_points),
        "own_flux": [100 * read for read in flux],
        "own_raycrafter": [100 * place["raycrafter"] for place in detectors],
        "own_tolerance": 100 * tolerance,
        "own_deep_reading": _against_tolerance(gaps[1], tolerance),
    }


def read_square_numbers(context: SiteContext) -> dict:
    """``square_numbers`` of the committed files."""
    own_detector = context.read_json(f"{OWN_DETECTOR}/comparison.json")
    own_runs = {
        key: context.read_json(
            f"{OWN_DETECTOR_RUNS}/"
            f"{GridPoint(point['configuration'], point['depth_um']).folder}/meta.json"
        )
        for key, point in own_detector["points"].items()
    }
    return square_numbers(
        context.read_json(f"{SAVED_RAYS}/square.json"),
        context.path(f"{SAVED_RAYS}/square.md").read_text(encoding="utf-8"),
        own_detector,
        own_runs,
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
