"""Compare the reproduction and the digitised figures with the paper's own text (#97).

The statements are quoted in ``paper/zinter_levene_2011_setup.json``. The audit file beside it has
what the reproduction does about each, what is not stated, and the numbers the text gives for its
figures (``text_results``). Nothing here enters a WP5 verdict.
"""

from __future__ import annotations

from collections.abc import Callable

from phantom_tools.paper import theta_f_deg

# In the order the table shows them
AUDIT_STATUSES = ("different", "ambiguous", "same")
OUTCOMES = ("conflict", "within reading error", "agrees")

# The digitised Fig. 5b points nearest the paper's Ø23 and Ø38 lines (theta_f, degrees)
THETA_D23_DEG = 2.9
THETA_D38_DEG = 10


def entry_at(setup: dict, path: str) -> tuple[object, str | None, str | None]:
    """The set-up entry at a dotted path, with its quote and section.

    Parameters
    ----------
    setup : dict
        ``phantom_tools.paper.load_setup()``.
    path : str
        Keys and list indices joined by dots, e.g. ``"collection_path.lens_1.part"``. The last key
        may be the stem of an ``X_quote`` and ``X_section`` pair.

    Returns
    -------
    tuple
        (entry, quote, section); the entry is ``None`` for a stem.
    """
    *parents, last = path.split(".")
    parent = setup
    for key in parents:
        parent = parent[int(key)] if isinstance(parent, list) else parent[key]

    if isinstance(parent, dict) and f"{last}_quote" in parent:
        return None, parent[f"{last}_quote"], parent[f"{last}_section"]
    entry = parent[int(last)] if isinstance(parent, list) else parent[last]
    return entry, entry.get("quote"), entry.get("section")


def stated_entries(node: object, path: str = "") -> list[tuple[str, str | None, str | None]]:
    """Every value tagged ``stated`` below ``node``, as (path, quote, section).

    An ``X_provenance`` tag goes with ``X_quote`` and ``X_section``.
    """
    found = []
    if isinstance(node, dict):
        for key, child in node.items():
            here = f"{path}.{key}" if path else key
            if child == "stated" and key == "provenance":
                found.append((path, node.get("quote"), node.get("section")))
            elif child == "stated" and key.endswith("_provenance"):
                name = key.removesuffix("_provenance")
                found.append(
                    (
                        here.removesuffix("_provenance"),
                        node.get(f"{name}_quote"),
                        node.get(f"{name}_section"),
                    )
                )
            else:
                found += stated_entries(child, here)
    elif isinstance(node, list):
        for index, child in enumerate(node):
            found += stated_entries(child, f"{path}.{index}")
    return found


def audit_rows(setup: dict, audit: dict, values: dict[str, str]) -> list[dict]:
    """The audit table: each statement of the paper beside what the reproduction does.

    Parameters
    ----------
    setup, audit : dict
        ``phantom_tools.paper.load_setup()`` and ``load_audit()``.
    values : dict
        The reproduction's own values, for the names in braces in ``reproduction``.

    Returns
    -------
    list of dict
        ``topic``, ``entry``, ``quote``, ``section``, ``reproduction`` and ``status``, differences
        first.
    """
    rows = []
    for row in audit["rows"]:
        _, quote, section = entry_at(setup, row["entry"])
        reproduction = row["reproduction"].format(**values)
        rows.append({**row, "reproduction": reproduction, "quote": quote, "section": section})
    return sorted(rows, key=lambda row: AUDIT_STATUSES.index(row["status"]))


# ---------------------------------------------------------------- the text against the figures


def _figure(digitised: dict, **wanted: object) -> dict[float, tuple[float, float]]:
    """One digitised curve as {x: (lowest, highest)}, each point widened by its reading error."""
    [entry] = [
        entry
        for entry in digitised["figures"]
        if all(entry.get(key) == value for key, value in wanted.items())
    ]
    error = entry["uncertainty_points"]
    return {
        point["x"]: (
            point.get("y", point.get("y_low")) - error,
            point.get("y", point.get("y_high")) + error,
        )
        for point in entry["points"]
        if "x" in point
    }


def _middle(limits: tuple[float, float]) -> float:
    return sum(limits) / 2


def _estimate(
    function: Callable[[float, float], float],
    rising: tuple[float, float],
    falling: tuple[float, float],
) -> tuple[float, float, float]:
    """(value, lowest, highest) of a function that rises with its first argument and falls with
    its second, over the two arguments' limits (the worst case, not a standard error)."""
    return (
        function(_middle(rising), _middle(falling)),
        function(rising[0], falling[1]),
        function(rising[1], falling[0]),
    )


def _relative_gain_percent(after: float, before: float) -> float:
    return 100 * (after / before - 1)


def _difference(rising: float, falling: float) -> float:
    return rising - falling


def _relative_fall_percent(start: float, end: float) -> float:
    return 100 * (1 - end / start)


def digitised_estimates(digitised: dict) -> dict[str, tuple[float, float, float]]:
    """What the digitised figures give for each of the audit file's ``text_results``.

    Parameters
    ----------
    digitised : dict
        ``phantom_tools.paper.load_digitised()``.

    Returns
    -------
    dict
        (value, lowest, highest) by ``text_results`` id. The limits move every reading by its
        uncertainty, in the directions that change the result most.
    """
    optimised = _figure(digitised, figure="6c", curve="Optimised")
    lens_1_only = _figure(digitised, figure="6c", curve="Lens 1 only")
    surface = _figure(digitised, figure="5b", z_um=0)
    deep_gains, deep_gains_points = [], []
    for length_um in (50, 75, 100):
        curve = _figure(digitised, figure="5b", z_um=1000, l_s_um=length_um)
        apertures = (curve[THETA_D38_DEG], curve[THETA_D23_DEG])
        deep_gains.append(_estimate(_relative_gain_percent, *apertures))
        deep_gains_points.append(_estimate(_difference, *apertures))
    ratios = [
        _estimate(lambda one, both: one / both, lens_1_only[depth], optimised[depth])
        for depth in optimised
    ]
    simulated = _figure(digitised, figure="7b", data_source="simulated")[1000]
    design_angle_deg = theta_f_deg(38)

    return {
        "optimised_near_surface": (_middle(optimised[0]), *optimised[0]),
        "optimised_fall_relative": _estimate(_relative_fall_percent, optimised[0], optimised[1000]),
        "optimised_fall_points": _estimate(_difference, optimised[0], optimised[1000]),
        "gain_23_to_38_surface": _estimate(
            _relative_gain_percent, surface[THETA_D38_DEG], surface[THETA_D23_DEG]
        ),
        "gain_23_to_38_deep_lowest": min(deep_gains),
        "gain_23_to_38_deep_highest": max(deep_gains),
        "gain_23_to_38_deep_lowest_points": min(deep_gains_points),
        "gain_23_to_38_deep_highest_points": max(deep_gains_points),
        "lens_1_only_over_optimised": tuple(
            sum(ratio[part] for ratio in ratios) / len(ratios) for part in range(3)
        ),
        "improvement_1000_simulated": (_middle(simulated), *simulated),
        "design_theta_f": (design_angle_deg, design_angle_deg, design_angle_deg),
    }


def text_against_figures(audit: dict, digitised: dict) -> list[dict]:
    """The numbers the paper's text gives, against its own figures as digitised.

    Returns
    -------
    list of dict
        Each ``text_results`` entry with ``figure_value``, ``figure_low``, ``figure_high`` and
        ``outcome``: "agrees" (the value is in the text's range), "within reading error" (only
        its limits reach the range) or "conflict". Conflicts first.
    """
    estimates = digitised_estimates(digitised)
    rows = []
    for result in audit["text_results"]:
        value, low, high = estimates[result["id"]]
        if result["text_low"] <= value <= result["text_high"]:
            outcome = "agrees"
        elif low <= result["text_high"] and high >= result["text_low"]:
            outcome = "within reading error"
        else:
            outcome = "conflict"
        rows.append(
            {
                **result,
                "figure_value": value,
                "figure_low": low,
                "figure_high": high,
                "outcome": outcome,
            }
        )
    return sorted(rows, key=lambda row: OUTCOMES.index(row["outcome"]))


def gains_23_to_38(results: dict, depth_um: float, in_points: bool = False) -> list[float]:
    """The reproduction's own gain from Ø23 to Ø38 at the dichroic's plane, one per scattering
    length, from ``reproduction/results/zinter_levene_<mode>.json``: relative to Ø23 (percent),
    or in points of the OBA's light."""
    gains = []
    for curve in results["fig_5b"]:
        if curve["depth_um"] == depth_um:
            shares = dict(zip(curve["diameters_mm"], curve["fraction_of_oba"]))
            gain = _difference if in_points else _relative_gain_percent
            scale = 100 if in_points else 1
            gains.append(scale * gain(shares[38.0], shares[23.0]))
    return gains
