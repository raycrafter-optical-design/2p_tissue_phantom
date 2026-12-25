"""WP5 acceptance: the reproduction's results against the paper's digitised values (#29).

The checks are those of the plan's WP5, computed from the results JSON
(``reproduce_zinter_levene``) and ``paper/zinter_levene_2011_digitised.json``, never typed in:

- Figs 5a and 6b: every digitised point within +-FIG_5A_6B_TOLERANCE percentage points;
- Fig. 6c: every point within +-FIG_6C_TOLERANCE points, and the five configurations in the
  paper's order at every digitised depth (pairs the paper puts within ORDER_TIE_POINTS of each
  other count as tied and are not checked: each digitised value is uncertain by about 2 points);
- Fig. 5b at 1000 µm: the share of the OBA's light inside Ø38 (theta_f 10.1 degrees) within
  +-FIG_5A_6B_TOLERANCE points of the digitised value at 10 degrees, for each l_s;
- the Optimised path's relative fall from 0 to 1000 µm is within FALL_TOLERANCE_POINTS percentage
  points of the digitised curve's own fall (13.4 %) (Rob, 2026-12-07: the paper's "falling by less
  than 10 %" does not discriminate, as its own curve falls 13 %);
- the plan's trends (``trend_rows``; tolerances logged in log.md): the OFA rises by at least
  OFA_RISE_POINTS to 2 l_s and stays within PLATEAU_RANGE_POINTS from 2 to 10 l_s; the OBA peaks at
  OBA_PEAK_RANGE_L_S and falls by at least OBA_FALL_POINTS by 10 l_s; the detector runs parallel
  to the OBA (OBA - detector changes by at most PARALLEL_RANGE_POINTS over 0-1000 µm); Lens 2 only
  keeps HALVING_RANGE of its 0 µm value at 1000 µm ("roughly halves").

A digitised point given as a range (``x_low``/``x_high`` or ``y_low``/``y_high``) is met if every
model value over the x range is within the tolerance of the y range. Model values between grid
depths are interpolated linearly. Disagreements are reported, failures first; nothing is tuned.
"""

from __future__ import annotations

import itertools
import json
import math
from pathlib import Path

import numpy as np

FIG_5A_6B_TOLERANCE = 3.0
FIG_6C_TOLERANCE = 6.0
ORDER_TIE_POINTS = 4.0
FALL_TOLERANCE_POINTS = 5.0  # Rob, 2026-12-07
FALL_DEPTHS_UM = (0.0, 1000.0)
OFA_RISE_POINTS = 1.0  # paper: +7, +4, +2 points from 0 to 2 l_s
PLATEAU_RANGE_POINTS = 3.0  # paper: within 2 points from 2 to 10 l_s
OBA_PEAK_RANGE_L_S = (1.0, 4.0)  # paper: 2-3 l_s, +-1 for the grid and digitising
OBA_FALL_POINTS = 1.0  # paper: 4-6 points from the peak to 10 l_s
PARALLEL_RANGE_POINTS = 3.0  # paper: OBA - detector within 4-4.5 points
HALVING_RANGE = (0.35, 0.65)  # paper: 28 / 67 = 0.42
# The paper's "50, 75, 100" (digitised values) are these l_s (paper/zinter_levene_2011_setup.json)
NOMINAL_L_S_UM = {50: 48.95, 75: 73.43, 100: 97.9}

FIG_5A_PLACES = ("OFA", "OBA")
FIG_6B_PLACES = ("OFA", "OBA", "Dichroic", "Lens 1", "Lens 2", "Detector")
FIG_6C_CURVES = ("Optimised", "Lens 2 only", "HC125", "Lens 1 only", "No lenses")
PRIMARY_DESIGN = "0 Optimised (paper)"
# The set-up with the coatings the paper states (#99): each place times the transmission up to it.
# Other sets (an assumed window, ...) are sensitivities, in coating_effects.py.
COATED_SUFFIX = " (coated)"
TRANSMISSION_KEY = "transmission_to_place"
# The verdict (``acceptance_rows``) is computed from the coated shares: the primary model has what the
# paper states, its coatings included, and no window. (Decided by the coordinating agent, Rob having
# no opinion: log.md, 2026-12-24.) False computes it from the geometric shares.
COATED_IS_PRIMARY = True
NO_LOSS_SUFFIX = " (no surface losses)"  # the geometric share, a sensitivity
# The manufacturer's transmission of the objective (#73): a place's light times its value at the
# reading, or at the low / high end of its uncertainty.
INDEPENDENT_FILE = Path(__file__).with_name("objective_transmission_independent.json")
INDEPENDENT_SUFFIX = " x T (Evident)"
INDEPENDENT_END_SUFFIXES = {"low": " x T (Evident low)", "high": " x T (Evident high)"}


# ---------------------------------------------------------------- the results


def actual_l_s_um(scattering_length_um: float) -> float:
    """The l_s a nominal value ("50, 75, 100") stands for; any other value is itself."""
    return NOMINAL_L_S_UM.get(scattering_length_um, scattering_length_um)


def find_run(results: dict, design: str, scattering_length_um: float) -> dict:
    """The run of ``design`` at ``scattering_length_um`` (or the l_s its nominal value stands
    for); KeyError if there is none."""
    wanted = actual_l_s_um(scattering_length_um)
    runs = [
        run
        for run in results["runs"]
        if run["design"] == design and math.isclose(run["l_s_um"], wanted, abs_tol=1e-6)
    ]
    if len(runs) != 1:
        raise KeyError(f"{len(runs)} runs of {design!r} at l_s {wanted:g} µm")
    return runs[0]


def curve(run: dict, place: str, normalisation: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(depths um, values %, standard errors %) at a place.

    ``normalisation`` is "emitted" (share of all light emitted) or "oba" (of the OBA's light).
    A place ending in COATED_SUFFIX is that place times the transmission up to it, and one ending
    in INDEPENDENT_SUFFIX times the manufacturer's transmission of the objective; both start from
    the geometric share, also in a run of ``coated_results``. NO_LOSS_SUFFIX is that share itself.
    """
    depths = np.asarray(run["depths_um"], dtype=float)
    if place.endswith(NO_LOSS_SUFFIX):
        return curve(run.get("geometric", run), place[: -len(NO_LOSS_SUFFIX)], normalisation)
    for suffix in (INDEPENDENT_SUFFIX, *INDEPENDENT_END_SUFFIXES.values()):
        if place.endswith(suffix):
            factor = independent_transmission_factor(suffix)
            geometric = run.get("geometric", run)
            values, errors = curve(geometric, place[: -len(suffix)], normalisation)[1:]
            return depths, values * factor, errors * factor
    if place.endswith(COATED_SUFFIX):
        return curve(
            _coated_run(run, TRANSMISSION_KEY), place[: -len(COATED_SUFFIX)], normalisation
        )
    entry = run["places"][place]
    values = 100.0 * np.asarray(entry[f"fraction_of_{normalisation}"], dtype=float)
    errors = 100.0 * np.asarray(entry[f"se_of_{normalisation}"], dtype=float)
    return depths, values, errors


def _coated_run(run: dict, transmission_key: str) -> dict:
    """A run with every share times the transmission up to its place (the run itself if that is
    already done); the geometric one is kept as ``geometric``."""
    if "geometric" in run:
        return run
    transmission = run[transmission_key]
    places = {}
    for place, entry in run["places"].items():
        behind_oba = transmission[place] / transmission.get("OBA", 1.0)
        factors = {"emitted": transmission[place], "oba": behind_oba}
        places[place] = {
            **entry,
            **{
                f"{quantity}_of_{name}": [
                    factor * value for value in entry[f"{quantity}_of_{name}"]
                ]
                for name, factor in factors.items()
                for quantity in ("fraction", "se")
            },
        }
    return {**run, "places": places, "geometric": run}


def coated_results(results: dict, transmission_key: str = TRANSMISSION_KEY) -> dict:
    """The results as the paper states its set-up: with the coatings' losses in (#99).

    A share of all light emitted is multiplied by the transmission from the objective's front face
    up to the place; a share of the OBA's light (Fig. 6c) by the part of it behind the OBA. Fig. 5b,
    a ratio at a plane with no glass behind the OBA, does not change.
    """
    runs = [_coated_run(run, transmission_key) for run in results["runs"]]
    return {**results, "runs": runs}


def primary_label() -> str:
    """What to say after a count of the verdict's checks: "" for the geometric shares, or that
    they are coated."""
    return " (coated as the paper states)" if COATED_IS_PRIMARY else ""


def primary_results(results: dict) -> dict:
    """The results the verdict is computed from: geometric, or coated if COATED_IS_PRIMARY."""
    return coated_results(results) if COATED_IS_PRIMARY else results


def independent_transmission() -> dict:
    """The manufacturer's transmission record (``objective_transmission_independent.json``):
    its source, the value at 520 nm and its uncertainty, both in percent."""
    return json.loads(INDEPENDENT_FILE.read_text())


def independent_transmission_factor(suffix: str = INDEPENDENT_SUFFIX) -> float:
    """The transmission as a fraction (0-1): the reading for ``INDEPENDENT_SUFFIX``, or the
    reading minus / plus its uncertainty for the "low" / "high" suffix."""
    record = independent_transmission()
    percent = record["transmittance_percent"]
    if suffix == INDEPENDENT_END_SUFFIXES["low"]:
        percent -= record["uncertainty_percent"]
    elif suffix == INDEPENDENT_END_SUFFIXES["high"]:
        percent += record["uncertainty_percent"]
    return percent / 100.0


# ---------------------------------------------------------------- one digitised point


def _x_range(point: dict, x_scale: float) -> tuple[float, float]:
    if "x" in point:
        return point["x"] * x_scale, point["x"] * x_scale
    return point["x_low"] * x_scale, point["x_high"] * x_scale


def _y_range(point: dict) -> tuple[float, float]:
    if "y" in point:
        return point["y"], point["y"]
    return point["y_low"], point["y_high"]


def compare_point(
    depths_um: np.ndarray,
    values: np.ndarray,
    errors: np.ndarray,
    point: dict,
    x_scale: float = 1.0,
) -> dict:
    """The model against one digitised point.

    Parameters
    ----------
    depths_um, values, errors : ndarray
        The model curve (values and standard errors in percent).
    point : dict
        A digitised point (``x`` or ``x_low``/``x_high``; ``y`` or ``y_low``/``y_high``).
    x_scale : float
        Depth in um per unit of the point's x (l_s for Fig. 5a, 1 for depths in um).

    Returns
    -------
    dict
        ``depth_um`` (the x range), ``digitised`` (the y range), ``model`` (the model values
        compared), ``difference_points`` (the model's largest signed distance from the y range;
        0 inside it), ``standard_error_points`` (largest) and ``covered`` (False if the range
        lies outside the model's depths).
    """
    low, high = _x_range(point, x_scale)
    inside = (depths_um > low) & (depths_um < high)
    compared_depths = np.concatenate([[low], depths_um[inside], [high]]) if high > low else [low]
    compared_depths = np.asarray(compared_depths, dtype=float)
    covered = bool(depths_um.min() <= low and high <= depths_um.max())
    model = np.interp(compared_depths, depths_um, values)
    model_errors = np.interp(compared_depths, depths_um, errors)
    y_low, y_high = _y_range(point)
    distances = np.where(
        model > y_high, model - y_high, np.where(model < y_low, model - y_low, 0.0)
    )
    worst = int(np.argmax(np.abs(distances)))
    return {
        "depth_um": [float(low), float(high)],
        "digitised": [float(y_low), float(y_high)],
        "model": model.tolist(),
        "difference_points": float(distances[worst]),
        "standard_error_points": float(np.max(model_errors)),
        "covered": covered,
    }


def compare_curve(
    depths_um: np.ndarray,
    values: np.ndarray,
    errors: np.ndarray,
    points: list[dict],
    tolerance_points: float,
    x_scale: float = 1.0,
) -> dict:
    """Every digitised point of a curve; it passes if each is within ``tolerance_points``."""
    compared = [compare_point(depths_um, values, errors, point, x_scale) for point in points]
    worst = max(compared, key=lambda each: abs(each["difference_points"]))
    uncovered = [each for each in compared if not each["covered"]]
    return {
        "points": compared,
        "worst_difference_points": worst["difference_points"],
        "worst_at_depth_um": worst["depth_um"],
        "standard_error_points": max(each["standard_error_points"] for each in compared),
        "passed": not uncovered
        and all(abs(each["difference_points"]) <= tolerance_points for each in compared),
        "uncovered": len(uncovered),
    }


# ---------------------------------------------------------------- the checks


def _figure(digitised: dict, figure: str) -> list[dict]:
    return [entry for entry in digitised["figures"] if entry["figure"] == figure]


def _row(
    check: str,
    tolerance: str,
    result: dict,
    detail: str = "",
    extra: bool = False,
) -> dict:
    return {
        "check": check,
        "tolerance": tolerance,
        "worst_difference_points": result.get("worst_difference_points"),
        "worst_at_depth_um": result.get("worst_at_depth_um"),
        "standard_error_points": result.get("standard_error_points"),
        "passed": bool(result["passed"]),
        "detail": detail,
        "extra": extra,
    }


def fig_5a_rows(
    results: dict, digitised: dict, oba_place: str = "OBA", extra: bool = False
) -> list[dict]:
    """Fig. 5a: OFA and OBA, share of all light emitted, against depth / l_s."""
    rows = []
    for entry in _figure(digitised, "5a"):
        place = entry["place"] if entry["place"] == "OFA" else oba_place
        if extra and entry["place"] == "OFA":
            continue
        run = find_run(results, PRIMARY_DESIGN, entry["l_s_um"])
        depths, values, errors = curve(run, place, "emitted")
        result = compare_curve(
            depths, values, errors, entry["points"], FIG_5A_6B_TOLERANCE, run["l_s_um"]
        )
        rows.append(
            _row(
                f"Fig. 5a {place}, l_s {entry['l_s_um']} µm",
                f"±{FIG_5A_6B_TOLERANCE:g} points",
                result,
                extra=extra,
            )
        )
    return rows


def fig_6b_rows(
    results: dict, digitised: dict, extra: bool = False, suffix: str = ""
) -> list[dict]:
    """Fig. 6b: each place, share of all light emitted, l_s 100 µm, the Optimised path; with
    ``extra`` only the places behind the OFA, times a transmission (``suffix``)."""
    rows = []
    for entry in _figure(digitised, "6b"):
        place = entry["place"]
        if extra and place == "OFA":
            continue
        if extra:
            place += suffix
        run = find_run(results, PRIMARY_DESIGN, entry["l_s_um"])
        depths, values, errors = curve(run, place, "emitted")
        result = compare_curve(depths, values, errors, entry["points"], FIG_5A_6B_TOLERANCE)
        rows.append(
            _row(f"Fig. 6b {place}", f"±{FIG_5A_6B_TOLERANCE:g} points", result, extra=extra)
        )
    return rows


def design_for_curve(results: dict, paper_curve: str) -> str:
    """The primary design (lowest number) that reproduces a Fig. 6c curve."""
    designs = [run["design"] for run in results["runs"] if run.get("paper_curve") == paper_curve]
    return min(designs, key=lambda name: int(name.split()[0]))


def fig_6c_rows(results: dict, digitised: dict) -> list[dict]:
    """Fig. 6c: photocathode / OBA for the five configurations (primary designs)."""
    rows = []
    for entry in _figure(digitised, "6c"):
        design = design_for_curve(results, entry["configuration"])
        run = find_run(results, design, entry["l_s_um"])
        depths, values, errors = curve(run, "Detector", "oba")
        result = compare_curve(depths, values, errors, entry["points"], FIG_6C_TOLERANCE)
        rows.append(
            _row(
                f"Fig. 6c {entry['configuration']}",
                f"±{FIG_6C_TOLERANCE:g} points",
                result,
                detail=design,
            )
        )
    return rows


def ordering(values_by_curve: dict[str, float], paper_by_curve: dict[str, float]) -> list[str]:
    """The pairs the model puts in the other order from the paper (ties within
    ORDER_TIE_POINTS in the paper are not checked)."""
    wrong = []
    for first, second in itertools.combinations(values_by_curve, 2):
        paper_gap = paper_by_curve[first] - paper_by_curve[second]
        if abs(paper_gap) < ORDER_TIE_POINTS:
            continue
        if math.copysign(1.0, paper_gap) != math.copysign(
            1.0, values_by_curve[first] - values_by_curve[second]
        ):
            wrong.append(f"{first} / {second}")
    return wrong


def fig_6c_ordering_row(results: dict, digitised: dict) -> dict:
    """The five configurations in the paper's order at every digitised depth."""
    entries = {entry["configuration"]: entry for entry in _figure(digitised, "6c")}
    depths = sorted({point["x"] for entry in entries.values() for point in entry["points"]})
    wrong_by_depth = {}
    for depth in depths:
        paper, model = {}, {}
        for name, entry in entries.items():
            point = next((p for p in entry["points"] if p.get("x") == depth), None)
            if point is None:
                continue
            paper[name] = point["y"]
            run = find_run(results, design_for_curve(results, name), entry["l_s_um"])
            model_depths, values, _ = curve(run, "Detector", "oba")
            model[name] = float(np.interp(depth, model_depths, values))
        wrong = ordering(model, paper)
        if wrong:
            wrong_by_depth[depth] = wrong
    detail = (
        "; ".join(f"{depth:g} µm: {', '.join(pairs)}" for depth, pairs in wrong_by_depth.items())
        or "same order at every depth"
    )
    return _row(
        "Fig. 6c ordering of the five configurations",
        f"same order (paper gaps < {ORDER_TIE_POINTS:g} points tied)",
        {"passed": not wrong_by_depth},
        detail=detail,
    )


def optimised_fall_row(results: dict, digitised: dict) -> dict:
    """The Optimised path's relative fall in photocathode / OBA from 0 to 1000 µm."""
    entry = next(e for e in _figure(digitised, "6c") if e["configuration"] == "Optimised")
    run = find_run(results, design_for_curve(results, "Optimised"), entry["l_s_um"])
    depths, values, errors = curve(run, "Detector", "oba")
    (start, end), (start_error, end_error) = (
        [float(np.interp(depth, depths, array)) for depth in FALL_DEPTHS_UM]
        for array in (values, errors)
    )
    fall = (start - end) / start
    fall_error = (end / start) * math.hypot(start_error / start, end_error / end)
    paper = {point["x"]: point["y"] for point in entry["points"] if "y" in point}
    paper_fall = (paper[FALL_DEPTHS_UM[0]] - paper[FALL_DEPTHS_UM[1]]) / paper[FALL_DEPTHS_UM[0]]
    difference = 100 * (fall - paper_fall)
    return _row(
        "Optimised relative fall over 0-1000 µm matches the digitised fall",
        f"±{FALL_TOLERANCE_POINTS:g} points of the digitised fall",
        {
            "passed": abs(difference) <= FALL_TOLERANCE_POINTS,
            "worst_difference_points": difference,
            "worst_at_depth_um": list(FALL_DEPTHS_UM),
            "standard_error_points": 100 * fall_error,
        },
        detail=(
            f"model {start:.1f} -> {end:.1f} %, fall {100 * fall:.1f} ± {100 * fall_error:.1f} %; "
            f"digitised {paper[FALL_DEPTHS_UM[0]]:g} -> {paper[FALL_DEPTHS_UM[1]]:g} %, fall "
            f"{100 * paper_fall:.1f} %"
        ),
    )


def fig_5b_curve(results: dict, scattering_length_um: float, depth_um: float) -> dict:
    """The Fig. 5b curve at ``scattering_length_um`` (or the l_s its nominal value stands for)
    and ``depth_um``; KeyError if there is none."""
    wanted = actual_l_s_um(scattering_length_um)
    curves = [
        each
        for each in results["fig_5b"]
        if each["depth_um"] == depth_um and math.isclose(each["l_s_um"], wanted, abs_tol=1e-6)
    ]
    if len(curves) != 1:
        raise KeyError(f"{len(curves)} Fig. 5b curves at l_s {wanted:g} µm, {depth_um:g} µm")
    return curves[0]


def fig_5b_rows(results: dict, digitised: dict, whole_curves: bool = False) -> list[dict]:
    """Fig. 5b: the Ø38 point at 1000 µm for each l_s (the verdict), or with ``whole_curves``
    every digitised point at both depths (extra, not a verdict)."""
    rows = []
    for entry in _figure(digitised, "5b"):
        lengths = entry["l_s_um"] if isinstance(entry["l_s_um"], list) else [entry["l_s_um"]]
        if not whole_curves and entry["z_um"] != FALL_DEPTHS_UM[1]:
            continue
        for length in lengths:
            model = fig_5b_curve(results, length, entry["z_um"])
            diameters = np.asarray(model["diameters_mm"], dtype=float)
            values = 100.0 * np.asarray(model["fraction_of_oba"], dtype=float)
            errors = 100.0 * np.asarray(model["se_of_oba"], dtype=float)
            if whole_curves:
                theta = np.asarray(model["theta_f_deg"], dtype=float)
                result = compare_curve(theta, values, errors, entry["points"], FIG_5A_6B_TOLERANCE)
                check = f"Fig. 5b z {entry['z_um']:g} µm, l_s {length} µm, every point"
            else:
                point = next(p for p in entry["points"] if p.get("x") == 10)
                at_38 = np.isclose(diameters, 38.0)
                result = compare_curve(
                    np.array([0.0]),
                    values[at_38],
                    errors[at_38],
                    [{**point, "x": 0}],
                    FIG_5A_6B_TOLERANCE,
                )
                result["worst_at_depth_um"] = [entry["z_um"], entry["z_um"]]
                check = f"Fig. 5b Ø38 at {entry['z_um']:g} µm, l_s {length} µm"
            rows.append(_row(check, f"±{FIG_5A_6B_TOLERANCE:g} points", result, extra=whole_curves))
    return rows


def acceptance_rows(results: dict, digitised: dict) -> list[dict]:
    """The verdict: every WP5 check on ``primary_results``, failures first (then in figure
    order)."""
    return every_check(primary_results(results), digitised)


def every_check(results: dict, digitised: dict) -> list[dict]:
    """The 30 checks on these results as they are, failures first."""
    rows = (
        fig_5a_rows(results, digitised)
        + fig_5b_rows(results, digitised)
        + fig_6b_rows(results, digitised)
        + fig_6c_rows(results, digitised)
        + [fig_6c_ordering_row(results, digitised), optimised_fall_row(results, digitised)]
        + trend_rows(results, digitised)
    )
    return sorted(rows, key=lambda row: row["passed"])  # stable: figure order kept


def _untouched_by_losses(check: str) -> bool:
    """Whether no surface loss changes a check: the OFA's, and Fig. 5b (a ratio behind the OBA)."""
    return " OFA" in check or check.startswith("Fig. 5b")


def no_loss_rows(results: dict, digitised: dict) -> list[dict]:
    """Extra, labelled rows: the checks with no surface loss behind the coverslip (the geometric
    shares), a sensitivity. The ones the losses do not touch are left out.

    Parameters
    ----------
    results : dict
        A run's results, as in its file (not ``coated_results``).
    digitised : dict
        The paper's digitised values.
    """
    return [
        {**row, "check": row["check"] + NO_LOSS_SUFFIX, "extra": True}
        for row in every_check(results, digitised)
        if not _untouched_by_losses(row["check"])
    ]


def coated_rows(
    results: dict, digitised: dict, transmission_key: str = TRANSMISSION_KEY
) -> list[dict]:
    """Extra, labelled rows: the checks with the paper's stated coatings in (#99), failures first.

    The same checks and tolerances as the verdict, on ``coated_results`` with any set of
    losses. The ones the coatings do not touch (the OFA's, and Fig. 5b) are left out: they are the same in both.
    """
    rows = every_check(coated_results(results, transmission_key), digitised)
    return [
        {**row, "check": row["check"] + COATED_SUFFIX, "extra": True}
        for row in rows
        if not _untouched_by_losses(row["check"])
    ]


def extra_rows(results: dict, digitised: dict) -> list[dict]:
    """Not verdicts: every digitised Fig. 5b point."""
    return fig_5b_rows(results, digitised, whole_curves=True)


def independent_rows(results: dict, digitised: dict) -> list[dict]:
    """Extra, labelled rows: the eight OBA-offset checks (Fig. 5a OBA at each l_s; Fig. 6b OBA,
    Dichroic, Lens 1, Lens 2, Detector) with the places times the manufacturer's transmission
    of the objective (#73) in the place of the model's own. Not the verdict.

    Each check is evaluated at the transmission's reading and at its low and high ends
    (reading minus / plus its uncertainty). It passes only if it passes at all three; the row's
    worst difference is the largest of the three, and its detail says when the outcome depends
    on where in the uncertainty the true value lies.
    """
    record = independent_transmission()
    suffixes = {
        "low": INDEPENDENT_END_SUFFIXES["low"],
        "nominal": INDEPENDENT_SUFFIX,
        "high": INDEPENDENT_END_SUFFIXES["high"],
    }
    by_end = {
        end: fig_5a_rows(results, digitised, "OBA" + suffix, extra=True)
        + fig_6b_rows(results, digitised, extra=True, suffix=suffix)
        for end, suffix in suffixes.items()
    }
    rows = []
    for index, nominal_row in enumerate(by_end["nominal"]):
        variants = {end: by_end[end][index] for end in suffixes}
        worst = max(variants.values(), key=lambda each: abs(each["worst_difference_points"]))
        passes = [each["passed"] for each in variants.values()]
        if all(passes):
            outcome = "passes across the uncertainty"
        elif not any(passes):
            outcome = "fails across the uncertainty"
        else:
            outcome = "depends on T within its uncertainty (counted as FAIL)"
        differences = " / ".join(
            f"{each['worst_difference_points']:+.1f}" for each in variants.values()
        )
        check = nominal_row["check"]  # already names the transmission (the place's suffix)
        rows.append(
            {
                **worst,
                "check": check,
                "passed": all(passes),
                "detail": f"{outcome}. T = {record['transmittance_percent']:g} ± "
                f"{record['uncertainty_percent']:g} %; worst difference (points) at T low / "
                f"reading / high: {differences}",
                "extra": True,
            }
        )
    return rows


def sensitivity_rows(results: dict, digitised: dict) -> list[dict]:
    """Every design against its Fig. 6c curve: worst and RMS difference (points), on these results
    as they are (``primary_results`` for the verdict's losses)."""
    entries = {entry["configuration"]: entry for entry in _figure(digitised, "6c")}
    rows = []
    for run in results["runs"]:
        entry = entries.get(run.get("paper_curve", ""))
        if entry is None or not math.isclose(run["l_s_um"], actual_l_s_um(entry["l_s_um"])):
            continue
        depths, values, errors = curve(run, "Detector", "oba")
        result = compare_curve(depths, values, errors, entry["points"], FIG_6C_TOLERANCE)
        differences = [point["difference_points"] for point in result["points"]]
        rows.append(
            {
                "design": run["design"],
                "paper_curve": entry["configuration"],
                "worst_difference_points": result["worst_difference_points"],
                "rms_difference_points": float(np.sqrt(np.mean(np.square(differences)))),
                "passed": result["passed"],
            }
        )
    return rows


# ---------------------------------------------------------------- trends (plan WP5)


def _midpoint_curve(points: list[dict], x_scale: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """The digitised points as a curve through their middles (for the paper's own trends)."""
    pairs = sorted(
        (
            (point["x"] if "x" in point else (point["x_low"] + point["x_high"]) / 2) * x_scale,
            point["y"] if "y" in point else (point["y_low"] + point["y_high"]) / 2,
        )
        for point in points
    )
    return np.array([x for x, _ in pairs]), np.array([y for _, y in pairs])


def _ofa_rise_and_plateau(depths, values, l_s_um: float) -> tuple[float, float]:
    """(rise from 0 to 2 l_s, range from 2 to 10 l_s), points."""
    at = lambda depth: float(np.interp(depth, depths, values))  # noqa: E731
    inside = (depths >= 2 * l_s_um) & (depths <= 10 * l_s_um)
    plateau = np.concatenate([[at(2 * l_s_um), at(10 * l_s_um)], values[inside]])
    return at(2 * l_s_um) - at(0.0), float(plateau.max() - plateau.min())


def _oba_peak_and_fall(depths, values, l_s_um: float) -> tuple[float, float]:
    """(depth of the peak in l_s, fall from the peak to 10 l_s in points), up to 10 l_s."""
    inside = depths <= 10 * l_s_um
    peak = int(np.argmax(values[inside]))
    return depths[inside][peak] / l_s_um, float(
        values[inside][peak] - np.interp(10 * l_s_um, depths, values)
    )


def _trend(check: str, tolerance: str, passed: bool, detail: str) -> dict:
    return _row(check, tolerance, {"passed": passed}, detail=detail)


def trend_rows(results: dict, digitised: dict) -> list[dict]:
    """The plan's trend checks, each with the same statistic of the digitised curve beside it."""
    rows = []
    for entry in _figure(digitised, "5a"):
        run = find_run(results, PRIMARY_DESIGN, entry["l_s_um"])
        l_s_um = run["l_s_um"]
        depths, values, _ = curve(run, entry["place"], "emitted")
        paper_x, paper_y = _midpoint_curve(entry["points"], l_s_um)
        if entry["place"] == "OFA":
            rise, spread = _ofa_rise_and_plateau(depths, values, l_s_um)
            paper_rise, paper_spread = _ofa_rise_and_plateau(paper_x, paper_y, l_s_um)
            rows.append(
                _trend(
                    f"Fig. 5a OFA rises, then plateaus after 2 l_s, l_s {entry['l_s_um']} µm",
                    f"rise >= {OFA_RISE_POINTS:g}, plateau range <= {PLATEAU_RANGE_POINTS:g} points",
                    rise >= OFA_RISE_POINTS and spread <= PLATEAU_RANGE_POINTS,
                    f"model rise {rise:+.1f}, range {spread:.1f}; digitised rise "
                    f"{paper_rise:+.1f}, range {paper_spread:.1f}",
                )
            )
        else:
            peak, fall = _oba_peak_and_fall(depths, values, l_s_um)
            paper_peak, paper_fall = _oba_peak_and_fall(paper_x, paper_y, l_s_um)
            low, high = OBA_PEAK_RANGE_L_S
            rows.append(
                _trend(
                    f"Fig. 5a OBA peaks near 2-3 l_s, then falls, l_s {entry['l_s_um']} µm",
                    f"peak at {low:g}-{high:g} l_s, fall to 10 l_s >= {OBA_FALL_POINTS:g} points",
                    low <= peak <= high and fall >= OBA_FALL_POINTS,
                    f"model peak at {peak:.1f} l_s, falls {fall:.1f}; digitised peak at "
                    f"{paper_peak:.1f} l_s, falls {paper_fall:.1f}",
                )
            )

    six_b = {entry["place"]: entry for entry in _figure(digitised, "6b")}
    run = find_run(results, PRIMARY_DESIGN, six_b["OBA"]["l_s_um"])
    depths = np.array([point["x"] for point in six_b["Detector"]["points"]], dtype=float)
    model_gap = np.interp(depths, *curve(run, "OBA", "emitted")[:2]) - np.interp(
        depths, *curve(run, "Detector", "emitted")[:2]
    )
    paper_gap = np.interp(depths, *_midpoint_curve(six_b["OBA"]["points"])) - np.interp(
        depths, *_midpoint_curve(six_b["Detector"]["points"])
    )
    model_range = float(model_gap.max() - model_gap.min())
    rows.append(
        _trend(
            "Fig. 6b detector parallel to the OBA",
            f"OBA - detector varies <= {PARALLEL_RANGE_POINTS:g} points",
            model_range <= PARALLEL_RANGE_POINTS,
            f"model OBA - detector {model_gap.min():.1f} to {model_gap.max():.1f}; digitised "
            f"{paper_gap.min():.1f} to {paper_gap.max():.1f}",
        )
    )

    entry = next(e for e in _figure(digitised, "6c") if e["configuration"] == "Lens 2 only")
    run = find_run(results, design_for_curve(results, "Lens 2 only"), entry["l_s_um"])
    depths, values, _ = curve(run, "Detector", "oba")
    ratio = float(np.interp(FALL_DEPTHS_UM[1], depths, values) / np.interp(0.0, depths, values))
    paper_x, paper_y = _midpoint_curve(entry["points"])
    paper_ratio = float(np.interp(FALL_DEPTHS_UM[1], paper_x, paper_y) / paper_y[0])
    low, high = HALVING_RANGE
    rows.append(
        _trend(
            "Fig. 6c Lens 2 only roughly halves over 0-1000 µm",
            f"1000 µm / 0 µm in {low:g}-{high:g}",
            low <= ratio <= high,
            f"model {ratio:.2f}; digitised {paper_ratio:.2f}",
        )
    )
    return rows


# ---------------------------------------------------------------- tables


def _number(value) -> str:
    return "" if value is None else f"{value:+.1f}"


def markdown_table(rows: list[dict]) -> str:
    """The rows as a Markdown table."""
    lines = [
        "| Verdict | Check | Tolerance | Worst difference (points) | at depth (µm) | Model SE "
        "(points) | Detail |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        at = row["worst_at_depth_um"]
        at_text = (
            ""
            if at is None
            else ("{:g}".format(at[0]) if at[0] == at[1] else "{:g}-{:g}".format(*at))
        )
        error = row["standard_error_points"]
        verdict = "PASS" if row["passed"] else "**FAIL**"
        lines.append(
            f"| {verdict} | {row['check']} | {row['tolerance']} | "
            f"{_number(row['worst_difference_points'])} | {at_text} | "
            f"{'' if error is None else f'{error:.2f}'} | {row['detail']} |"
        )
    return "\n".join(lines)


def sensitivity_table(rows: list[dict]) -> str:
    """The sensitivity rows as a Markdown table."""
    lines = [
        "| Design | Fig. 6c curve | Worst difference (points) | RMS difference (points) | Within ±6 |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['design']} | {row['paper_curve']} | {row['worst_difference_points']:+.1f} | "
            f"{row['rms_difference_points']:.1f} | {'yes' if row['passed'] else '**no**'} |"
        )
    return "\n".join(lines)
