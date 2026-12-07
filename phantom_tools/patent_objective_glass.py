"""Catalogue glass for the model glasses a patent prints (n_d and v_d only).

A patent defines each glass by n_d and v_d. For the ``.zmx`` and the RayCrafter part we want a real
glass, so each printed pair is matched to the nearest glass of the Ohara, Schott, Hikari and
Sumita catalogues in Optiland's database. "Nearest" is the smallest distance in (n_d, v_d) scaled
by 1e-4 in n_d and 0.1 in v_d (so an exact n_d with v_d off by 0.1 counts the same as n_d off by
1e-4). Glasses within one scaled unit of the best distance are tied; a tie goes to the catalogue earlier in
``CATALOGUE_ORDER`` (the ones Zemax installs by default come first), then to the current glass over
a legacy one (Ohara names without the ``S-`` prefix are the older versions).

``python -m phantom_tools.patent_objective_glass <folder>`` writes the objective's
``glass_substitutions.csv`` for every glass its designs use (it reads the whole database, which
takes a minute).
"""

import csv
import sys
import warnings
from dataclasses import dataclass
from importlib import resources

import numpy as np

from phantom_tools import patent_objective as patent
from phantom_tools.patent_objective import Objective

CATALOGUE_ORDER = ("OHARA", "SCHOTT", "HIKARI", "SUMITA")
N_D_SCALE = 1e-4
ABBE_SCALE = 0.1
TIE_DISTANCE = 1.0  # in scaled units: within this of the best distance counts as tied


@dataclass(frozen=True)
class CatalogueGlass:
    """One glass of a catalogue with its d-line index and Abbe number from Optiland's data."""

    catalogue: str
    name: str
    n_d: float
    abbe_v_d: float


def scaled_distance(n_d: float, abbe_v_d: float, glass: CatalogueGlass) -> float:
    """Distance of a catalogue glass from a printed (n_d, v_d) in the scaled units."""
    return float(np.hypot((glass.n_d - n_d) / N_D_SCALE, (glass.abbe_v_d - abbe_v_d) / ABBE_SCALE))


def _preference(glass: CatalogueGlass) -> tuple:
    """Sort key for tied glasses: catalogue order, then current before legacy, then name."""
    current = glass.name.startswith(("S-", "N-", "E-", "K-")) or glass.catalogue == "SUMITA"
    return (CATALOGUE_ORDER.index(glass.catalogue), not current, glass.name)


def nearest_glass(n_d: float, abbe_v_d: float, glasses: list[CatalogueGlass]) -> CatalogueGlass:
    """The nearest catalogue glass to a printed (n_d, v_d); ties as described in the module doc."""
    distances = [(scaled_distance(n_d, abbe_v_d, glass), glass) for glass in glasses]
    best = min(distance for distance, _ in distances)
    tied = [glass for distance, glass in distances if distance <= best + TIE_DISTANCE]
    return min(tied, key=_preference)


def load_catalogue_glasses() -> list[CatalogueGlass]:
    """n_d and v_d = (n_d - 1)/(n_F - n_C) of every Ohara, Schott, Hikari and Sumita glass in
    Optiland's database (a minute: it evaluates each glass's dispersion formula)."""
    import pandas as pd
    from optiland.materials import Material

    catalog = pd.read_csv(resources.files("optiland.database").joinpath("catalog_nk.csv"))
    names = catalog[catalog.filename.str.match(r"glass/(ohara|schott|hikari|sumita)/")]
    glasses = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for _, row in names.drop_duplicates("filename").iterrows():
            reference = row.filename.split("/")[1].upper()
            try:
                material = Material(row.filename_no_ext, reference=reference)
                n_d, n_f, n_c = (
                    float(np.asarray(material.n(wavelength)).ravel()[0])
                    for wavelength in (
                        patent.D_LINE_UM,
                        patent.F_LINE_UM,
                        patent.C_LINE_UM,
                    )
                )
            except Exception:  # a few catalogue entries have no data at these wavelengths
                continue
            if np.isfinite([n_d, n_f, n_c]).all() and n_f != n_c:
                glasses.append(
                    CatalogueGlass(reference, row.filename_no_ext, n_d, (n_d - 1) / (n_f - n_c))
                )
    return glasses


def printed_glasses(objective: Objective) -> list[tuple[float, float]]:
    """Every distinct printed (n_d, v_d) of the objective's designs, in order of first use."""
    pairs: list[tuple[float, float]] = []
    for design in objective.designs:
        for surface in patent.load_patent_table(objective, design):
            pair = (surface["n_d"], surface["abbe_v_d"])
            if surface["n_d"] and pair not in pairs:
                pairs.append(pair)
    return pairs


def substitution_row(n_d: float, abbe_v_d: float, glass: CatalogueGlass) -> dict:
    """One row of ``glass_substitutions.csv``, with a note on how close the match is."""
    delta_n = round(glass.n_d - n_d, 5) + 0.0  # + 0.0 turns -0.0 into 0.0
    delta_v = round(glass.abbe_v_d - abbe_v_d, 2) + 0.0
    exact = abs(delta_n) < 0.00005 and abs(delta_v) < 0.055
    note = ("exact" if exact else "no exact match") + (
        f" (delta n_d {delta_n:+.5f}, delta v_d {delta_v:+.2f})"
    )
    return {
        "patent_n_d": f"{n_d:.5f}",
        "patent_abbe_v_d": f"{abbe_v_d:.2f}",
        "catalogue": glass.catalogue.lower(),
        "glass": glass.name,
        "catalogue_n_d": f"{glass.n_d:.5f}",
        "catalogue_abbe_v_d": f"{glass.abbe_v_d:.2f}",
        "note": note,
    }


def write_substitutions(objective: Objective) -> list[dict]:
    """Match every printed glass of the objective and write its ``glass_substitutions.csv``."""
    glasses = load_catalogue_glasses()
    rows = [
        substitution_row(n_d, abbe_v_d, nearest_glass(n_d, abbe_v_d, glasses))
        for n_d, abbe_v_d in printed_glasses(objective)
    ]
    with objective.file("glass_substitutions").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    for written in write_substitutions(patent.load_objective(sys.argv[1])):
        print(written)
