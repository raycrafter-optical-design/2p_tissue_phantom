"""What the coatings change, check by check, and how much it rests on our choices (#99).

The set "as the paper states (coated)" has only what the paper states: MgF2 on the objective, and
anti-reflective coatings on Lens 1 and Lens 2. It is the primary model's
(``acceptance.COATED_IS_PRIMARY``). The others here are sensitivities, each with one thing changed
(``SENSITIVITIES``). The bare
window in front of the photocathode is one of them: the paper does not mention a window.

Every run's results file holds the transmission up to each place for each set
(``reproduce_zinter_levene.add_transmission``); the rows and tables here only read them.
"""

from __future__ import annotations

from dataclasses import dataclass

from reproduction import acceptance

WINDOW = "window"
LENS_1_CURVE = "lens_1_curve"
OUTER_FACES = "outer_faces"
DESIGN_550_NM = "design_550_nm"
ORDERING_CHECK = "Fig. 6c ordering of the five configurations"


@dataclass(frozen=True)
class CoatingSet:
    """One set of surface losses.

    Attributes
    ----------
    key : str
        Its transmissions' key in a run of the results file.
    label : str
        What it is, for the tables.
    suffix : str
        Added to a check's name, so that its rows cannot be taken for another set's.
    """

    key: str
    label: str
    suffix: str


STATED = CoatingSet(acceptance.TRANSMISSION_KEY, "Stated coatings only", acceptance.COATED_SUFFIX)
SENSITIVITIES = {
    WINDOW: CoatingSet(
        f"{acceptance.TRANSMISSION_KEY}_{WINDOW}",
        "+ a bare window at every PMT (assumed here, not stated)",
        " (coated + assumed window)",
    ),
    LENS_1_CURVE: CoatingSet(
        f"{acceptance.TRANSMISSION_KEY}_{LENS_1_CURVE}",
        "Lens 1 at its vendor's theoretical curve, not the limit",
        " (coated, Lens 1 curve)",
    ),
    DESIGN_550_NM: CoatingSet(
        f"{acceptance.TRANSMISSION_KEY}_{DESIGN_550_NM}",
        "MgF₂ a quarter wave thick at 550 nm, not 520 nm",
        " (coated, 550 nm)",
    ),
    OUTER_FACES: CoatingSet(
        f"{acceptance.TRANSMISSION_KEY}_{OUTER_FACES}",
        "MgF₂ on the objective's outer faces only (the front one is in water, so on one face)",
        " (coated, outer faces only)",
    ),
}
ALL_SETS = (STATED, *SENSITIVITIES.values())


@dataclass(frozen=True)
class Effect:
    """What one set of losses does to the 30 checks of a run.

    Attributes
    ----------
    coating_set : CoatingSet
        The set.
    failing : int
        Checks that fail with it.
    fixed, broken : tuple of dict
        The rows (with it) of the checks that go from FAIL to PASS, and from PASS to FAIL.
    fig_6c : dict of str to (dict, dict)
        For each Fig. 6c curve, its row without and with the losses.
    new_wrong_pairs : tuple of str
        Pairs in the Fig. 6c ordering check that are in the wrong order only with the losses.
    """

    coating_set: CoatingSet
    failing: int
    fixed: tuple[dict, ...]
    broken: tuple[dict, ...]
    fig_6c: dict[str, tuple[dict, dict]]
    new_wrong_pairs: tuple[str, ...]

    @property
    def fig_6c_worse(self) -> list[str]:
        """The Fig. 6c curves whose worst difference grows."""
        return [
            curve
            for curve, (before, after) in self.fig_6c.items()
            if abs(after["worst_difference_points"])
            > abs(before["worst_difference_points"]) + 0.05  # as shown, to 0.1 point
        ]

    @property
    def fig_6c_fixed(self) -> list[str]:
        """The Fig. 6c checks (the ordering and trends too) that go from FAIL to PASS."""
        return [row["check"] for row in self.fixed if is_fig_6c(row["check"])]


def is_fig_6c(check: str) -> bool:
    """Whether a check is on the detector's share of the OBA's light (Fig. 6c)."""
    return check.startswith(("Fig. 6c", "Optimised relative fall"))


def wrong_pairs(ordering: dict) -> list[str]:
    """The ordering check's wrong pairs, one text for each pair and depth ("A / B at 0 µm"), read
    from its row's detail ("0 µm: A / B, C / D; 200 µm: A / B"); none if it passes."""
    pairs = []
    for part in [] if ordering["passed"] else ordering["detail"].split("; "):
        depth, names = part.split(": ")
        pairs += [f"{name} at {depth}" for name in names.split(", ")]
    return pairs


def geometric_failing(results: dict, digitised: dict) -> int:
    """How many of the 30 checks fail with no coatings."""
    return sum(not row["passed"] for row in acceptance.every_check(results, digitised))


def effect(results: dict, digitised: dict, coating_set: CoatingSet) -> Effect:
    """The checks with ``coating_set``'s losses in, against the geometric ones."""
    before = {row["check"]: row for row in acceptance.every_check(results, digitised)}
    coated = acceptance.coated_results(results, coating_set.key)
    after = {row["check"]: row for row in acceptance.every_check(coated, digitised)}
    changed = [row for check, row in after.items() if row["passed"] != before[check]["passed"]]
    known = wrong_pairs(before[ORDERING_CHECK])
    pairs = wrong_pairs(after[ORDERING_CHECK])
    curves = {name: f"Fig. 6c {name}" for name in acceptance.FIG_6C_CURVES}
    return Effect(
        coating_set,
        sum(not row["passed"] for row in after.values()),
        tuple(row for row in changed if row["passed"]),
        tuple(row for row in changed if not row["passed"]),
        {name: (before[check], after[check]) for name, check in curves.items()},
        tuple(pair for pair in pairs if pair not in known),
    )


def _names(rows: tuple[dict, ...]) -> str:
    """The checks' names; those with a worst difference also give it."""
    parts = []
    for row in rows:
        worst = row["worst_difference_points"]
        parts.append(row["check"] + ("" if worst is None else f" ({worst:+.1f})"))
    return "; ".join(parts) or "none"


def effect_cells(results: dict, digitised: dict) -> list[tuple[str, str, str, str]]:
    """(set, failing, FAIL to PASS, PASS to FAIL) for no losses and then every set, each against no
    losses."""
    cells = [("No surface losses", str(geometric_failing(results, digitised)), "", "")]
    for coating_set in ALL_SETS:
        found = effect(results, digitised, coating_set)
        label = coating_set.label + (" (the verdict's)" if coating_set is STATED else "")
        cells.append((label, str(found.failing), _names(found.fixed), _names(found.broken)))
    return cells


def fig_6c_cells(results: dict, digitised: dict) -> list[tuple[str, str, str, str]]:
    """(curve, no coatings, stated coatings, with the assumed window): each worst difference and
    verdict."""
    stated = effect(results, digitised, STATED).fig_6c
    window = effect(results, digitised, SENSITIVITIES[WINDOW]).fig_6c

    def cell(row: dict) -> str:
        verdict = "PASS" if row["passed"] else "FAIL"
        return f"{row['worst_difference_points']:+.1f} {verdict}"

    return [
        (name, cell(before), cell(after), cell(window[name][1]))
        for name, (before, after) in stated.items()
    ]


def pair_text(found: Effect) -> str:
    """The new wrong pairs of the ordering check, or "none"."""
    return ", ".join(found.new_wrong_pairs) or "none"


def markdown_tables(results: dict, digitised: dict) -> str:
    """Both tables, in Markdown."""
    effects = [
        "| Losses in | Failing of 30 | FAIL → PASS, against none | PASS → FAIL, against none |",
        "|---|---|---|---|",
        *("| " + " | ".join(cells) + " |" for cells in effect_cells(results, digitised)),
    ]
    fig_6c = [
        "| Fig. 6c, worst difference (points, ±6) | No surface losses | Stated coatings only (primary) | "
        "+ bare window (assumed here) |",
        "|---|---|---|---|",
        *("| " + " | ".join(cells) + " |" for cells in fig_6c_cells(results, digitised)),
    ]
    pairs = " ".join(
        f"{coating_set.label}: {pair_text(effect(results, digitised, coating_set))}."
        for coating_set in (STATED, SENSITIVITIES[WINDOW])
    )
    return "\n\n".join(
        [
            "\n".join(effects),
            "\n".join(fig_6c),
            f"Pairs in the wrong order only with the losses in. {pairs}",
        ]
    )
