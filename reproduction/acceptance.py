"""WP5 acceptance: the reproduction's results against the paper's digitised values (#29).

The checks are those of the plan's WP5, computed from the results JSON
(``reproduce_zinter_levene``) and ``paper/zinter_levene_2011_digitised.json``, never typed in:

- Figs 5a and 6b: every digitised point within +-FIG_5A_6B_TOLERANCE percentage points;
- Fig. 6c: every point within +-FIG_6C_TOLERANCE points, and the five configurations in the
  paper's order at every digitised depth (pairs the paper puts within ORDER_TIE_POINTS of each
  other count as tied and are not checked: each digitised value is uncertain by about 2 points);
- Fig. 5b at 1000 um: the share of the OBA's light inside Ø38 (theta_f 10.1 degrees) within
  +-FIG_5A_6B_TOLERANCE points of the digitised value at 10 degrees, for each l_s;
- the Optimised path falls from 0 to 1000 um, by less than OPTIMISED_FALL_LIMIT (relative): the
  paper's "falling by less than 10 %". A rise fails (the trend differs).

A digitised point given as a range (``x_low``/``x_high`` or ``y_low``/``y_high``) is met if every
model value over the x range is within the tolerance of the y range. Model values between grid
depths are interpolated linearly. Disagreements are reported, failures first; nothing is tuned.
"""

from __future__ import annotations

import itertools
import math

import numpy as np

FIG_5A_6B_TOLERANCE = 3.0
FIG_6C_TOLERANCE = 6.0
ORDER_TIE_POINTS = 4.0
OPTIMISED_FALL_LIMIT = 0.10
FALL_DEPTHS_UM = (0.0, 1000.0)

FIG_5A_PLACES = ("OFA", "OBA")
FIG_6B_PLACES = ("OFA", "OBA", "Dichroic", "Lens 1", "Lens 2", "Detector")
FIG_6C_CURVES = ("Optimised", "Lens 2 only", "HC125", "Lens 1 only", "No lenses")
PRIMARY_DESIGN = "0 Optimised (paper)"
EXTRA_OBA_KEY = "OBA x T (MgF2)"  # the OBA times the objective's estimated transmission


# ---------------------------------------------------------------- the results


def find_run(results: dict, design: str, scattering_length_um: float) -> dict:
    """The run of ``design`` at the scattering length nearest ``scattering_length_um``."""
    runs = [run for run in results["runs"] if run["design"] == design]
    if not runs:
        raise KeyError(f"No run of {design!r}")
    return min(runs, key=lambda run: abs(run["l_s_um"] - scattering_length_um))


def curve(run: dict, place: str, normalisation: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(depths um, values %, standard errors %) at a place.

    ``normalisation`` is "emitted" (share of all light emitted) or "oba" (of the OBA's light).
    ``EXTRA_OBA_KEY`` gives the OBA times the objective's MgF2 transmission (``run`` must hold
    ``objective_transmission_mgf2``).
    """
    depths = np.asarray(run["depths_um"], dtype=float)
    if place == EXTRA_OBA_KEY:
        factor = run["objective_transmission_mgf2"]
        values, errors = curve(run, "OBA", normalisation)[1:]
        return depths, values * factor, errors * factor
    entry = run["places"][place]
    values = 100.0 * np.asarray(entry[f"fraction_of_{normalisation}"], dtype=float)
    errors = 100.0 * np.asarray(entry[f"se_of_{normalisation}"], dtype=float)
    return depths, values, errors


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


def _row(check: str, tolerance: str, result: dict, detail: str = "", extra: bool = False) -> dict:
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


def fig_5a_rows(results: dict, digitised: dict, oba_place: str = "OBA", extra=False) -> list[dict]:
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
                f"Fig. 5a {place}, l_s {entry['l_s_um']} um",
                f"±{FIG_5A_6B_TOLERANCE:g} points",
                result,
                extra=extra,
            )
        )
    return rows


def fig_6b_rows(results: dict, digitised: dict, oba_place: str = "OBA", extra=False) -> list[dict]:
    """Fig. 6b: each place, share of all light emitted, l_s 100 um, the Optimised path."""
    rows = []
    for entry in _figure(digitised, "6b"):
        place = oba_place if entry["place"] == "OBA" else entry["place"]
        if extra and entry["place"] != "OBA":
            continue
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
        "; ".join(f"{depth:g} um: {', '.join(pairs)}" for depth, pairs in wrong_by_depth.items())
        or "same order at every depth"
    )
    return _row(
        "Fig. 6c ordering of the five configurations",
        f"same order (paper gaps < {ORDER_TIE_POINTS:g} points tied)",
        {"passed": not wrong_by_depth},
        detail=detail,
    )


def optimised_fall_row(results: dict, digitised: dict) -> dict:
    """The Optimised path's relative fall in photocathode / OBA from 0 to 1000 um."""
    entry = next(e for e in _figure(digitised, "6c") if e["configuration"] == "Optimised")
    run = find_run(results, design_for_curve(results, "Optimised"), entry["l_s_um"])
    depths, values, _ = curve(run, "Detector", "oba")
    start, end = (float(np.interp(depth, depths, values)) for depth in FALL_DEPTHS_UM)
    fall = (start - end) / start
    paper = {point["x"]: point["y"] for point in entry["points"] if "y" in point}
    paper_fall = (paper[FALL_DEPTHS_UM[0]] - paper[FALL_DEPTHS_UM[1]]) / paper[FALL_DEPTHS_UM[0]]
    return _row(
        "Optimised falls by < 10 % (relative) over 0-1000 um",
        f"0 <= fall < {100 * OPTIMISED_FALL_LIMIT:g} %",
        {"passed": 0.0 <= fall < OPTIMISED_FALL_LIMIT},
        detail=(
            f"model {start:.1f} -> {end:.1f} % ({100 * fall:+.1f} % fall); digitised "
            f"{paper[FALL_DEPTHS_UM[0]]:g} -> {paper[FALL_DEPTHS_UM[1]]:g} % "
            f"({100 * paper_fall:+.1f} %)"
        ),
    )


def fig_5b_curve(results: dict, scattering_length_um: float, depth_um: float) -> dict:
    """The Fig. 5b curve nearest ``scattering_length_um`` at ``depth_um``."""
    curves = [each for each in results["fig_5b"] if each["depth_um"] == depth_um]
    return min(curves, key=lambda each: abs(each["l_s_um"] - scattering_length_um))


def fig_5b_rows(results: dict, digitised: dict, whole_curves: bool = False) -> list[dict]:
    """Fig. 5b: the Ø38 point at 1000 um for each l_s (the verdict), or with ``whole_curves``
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
                check = f"Fig. 5b z {entry['z_um']:g} um, l_s {length} um, every point"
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
                check = f"Fig. 5b Ø38 at {entry['z_um']:g} um, l_s {length} um"
            rows.append(_row(check, f"±{FIG_5A_6B_TOLERANCE:g} points", result, extra=whole_curves))
    return rows


def acceptance_rows(results: dict, digitised: dict) -> list[dict]:
    """Every WP5 check, failures first (then in figure order)."""
    rows = (
        fig_5a_rows(results, digitised)
        + fig_5b_rows(results, digitised)
        + fig_6b_rows(results, digitised)
        + fig_6c_rows(results, digitised)
        + [fig_6c_ordering_row(results, digitised), optimised_fall_row(results, digitised)]
    )
    return sorted(rows, key=lambda row: row["passed"])  # stable: figure order kept


def extra_rows(results: dict, digitised: dict) -> list[dict]:
    """Not verdicts: the OBA times the objective's estimated MgF2 transmission (#45)."""
    return (
        fig_5a_rows(results, digitised, EXTRA_OBA_KEY, extra=True)
        + fig_6b_rows(results, digitised, EXTRA_OBA_KEY, extra=True)
        + fig_5b_rows(results, digitised, whole_curves=True)
    )


def sensitivity_rows(results: dict, digitised: dict) -> list[dict]:
    """Every design against its Fig. 6c curve: worst and RMS difference (points)."""
    entries = {entry["configuration"]: entry for entry in _figure(digitised, "6c")}
    rows = []
    for run in results["runs"]:
        entry = entries.get(run.get("paper_curve", ""))
        if entry is None or abs(run["l_s_um"] - entry["l_s_um"]) > 5:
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


# ---------------------------------------------------------------- tables


def _number(value) -> str:
    return "" if value is None else f"{value:+.1f}"


def markdown_table(rows: list[dict]) -> str:
    """The rows as a Markdown table."""
    lines = [
        "| Verdict | Check | Tolerance | Worst difference (points) | at depth (um) | Model SE "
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
        lines.append(
            f"| {'PASS' if row['passed'] else '**FAIL**'} | {row['check']} | {row['tolerance']} | "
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
