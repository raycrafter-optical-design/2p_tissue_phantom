"""What the pages say about light that does not follow the imaging path (#100, #123).

Zemax's non-sequential trace also carries light through the clear rims of the objective's lenses.
RayCrafter traces only the rays that pass every lens in order, and the Zemax comparisons count only
those. The numbers come from ``fig5b.json`` (Z3's saved rays); if they no longer support a sentence,
the site does not build (``_require``).
"""

from __future__ import annotations

from phantom_tools.site.context import SiteContext
from phantom_tools.site.reproduction_headlines import _require
from reproduction import acceptance

FIG_5B = "zemax_runs/z3_end_to_end/comparison/fig5b/fig5b.json"
DEPTH_UM = 1000
RIM_SHARE = 0.9  # of the light off the imaging path: "through the rims" must be nearly all of it
BACK_APERTURE_MM = 17.1
CIRCLE_MM = 38.0
NOMINAL_L_S_UM = (50, 75, 100)


def rim_light_numbers(fig_5b: dict) -> dict:
    """The light leaving the back aperture from 1000 µm deep, percent of all emitted, neither
    program with surface losses: in Zemax with every ray counted, and in RayCrafter.

    Parameters
    ----------
    fig_5b
        ``fig5b.json``: every Zemax ray through the back aperture, and those on the imaging path.

    Raises
    ------
    ValueError
        If the files no longer support the pages' sentences.
    """
    runs = [run for run in fig_5b["t1"] if run["depth_um"] == DEPTH_UM]
    _require(len(runs) == 1, "one run from 1000 µm deep has the light through the lens rims")
    run = runs[0]
    zemax = run["curves"]["in_oba"]["oba_share_of_emitted"]
    raycrafter = run["raycrafter_no_fresnel"]["oba_share_of_emitted"]
    _require(zemax > raycrafter, "Zemax has more light through the back aperture than RayCrafter")
    _require(
        run["sequential_against_raycrafter"]["verdict"] == "PASS",
        "on the imaging path Zemax and RayCrafter agree there, so the extra light is off it",
    )
    kinds = run["off_path"]["in_oba"]["share_by_first_event"]
    rims = kinds["annulus"] + kinds["edge"]  # flat rims and polished cylinders of the lenses
    _require(rims > RIM_SHARE, "the extra light goes through the lens rims")
    return {"zemax_oba": 100 * zemax, "raycrafter_oba": 100 * raycrafter}


def read_rim_light_numbers(context: SiteContext) -> dict:
    """``rim_light_numbers`` of the committed file."""
    return rim_light_numbers(context.read_json(FIG_5B))


def require_core_and_tail(results: dict, digitised: dict) -> None:
    """Stop the build unless, from 1000 µm deep, the paper has more light than the model inside the
    back aperture's own circle and less inside Ø38, by more than Fig. 5b's tolerance, at every
    scattering length: "a tighter core and a wider tail"."""
    tolerance = acceptance.FIG_5A_6B_TOLERANCE
    for nominal in NOMINAL_L_S_UM:
        entry = next(
            each
            for each in digitised["figures"]
            if (each["figure"], each.get("z_um"), each["l_s_um"]) == ("5b", DEPTH_UM, nominal)
        )
        paper = {point["x"]: point["y"] for point in entry["points"]}  # by theta_f, degrees
        curve = acceptance.fig_5b_curve(results, nominal, float(DEPTH_UM))
        model = {
            diameter: 100 * share
            for diameter, share in zip(curve["diameters_mm"], curve["fraction_of_oba"])
        }
        _require(paper[0] - model[BACK_APERTURE_MM] > tolerance, "the paper has a tighter core")
        _require(model[CIRCLE_MM] - paper[10] > tolerance, "the paper has a wider tail")
