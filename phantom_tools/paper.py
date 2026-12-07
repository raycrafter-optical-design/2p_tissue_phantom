"""Loaders for the Zinter & Levene (2011) values held in ``paper/``.

The figure values are digitised by eye (+-1-2 percentage points); the set-up values are tagged as
stated, derived or assumed. See ``paper/README.md``.
"""

import json
import math
from pathlib import Path

PAPER_DIRECTORY = Path(__file__).resolve().parents[1] / "paper"

# Fig. 5b geometry (inferred from the paper and checked against its dashed lines).
APERTURE_DISTANCE_FROM_OBA_MM = 58.45
OBA_RADIUS_MM = 8.55


def load_digitised() -> dict:
    """Return the digitised figure values (Figs 5a, 5b, 6b, 6c, 7b) as a dict."""
    return json.loads((PAPER_DIRECTORY / "zinter_levene_2011_digitised.json").read_text())


def load_setup() -> dict:
    """Return the Monte Carlo set-up, collection path, configurations and phantom recipe."""
    return json.loads((PAPER_DIRECTORY / "zinter_levene_2011_setup.json").read_text())


def theta_f_deg(aperture_diameter_mm: float) -> float:
    """Angular spread theta_f (degrees) for a circular aperture placed 58.45 mm behind the OBA.

    tan(theta_f) = (D / 2 - 8.55 mm) / 58.45 mm (plan section 1.5).
    """
    return math.degrees(
        math.atan((aperture_diameter_mm / 2 - OBA_RADIUS_MM) / APERTURE_DISTANCE_FROM_OBA_MM)
    )


def non_scattering_fraction(numerical_aperture: float, medium_index: float) -> float:
    """Fraction of isotropic emission collected by an objective with no scattering."""
    half_angle_rad = math.asin(numerical_aperture / medium_index)
    return (1 - math.cos(half_angle_rad)) / 2


def plano_convex_prescription(
    focal_length_mm: float, back_focal_length_mm: float, glass_index: float
) -> dict:
    """Thin-lens-derived radius and centre thickness of a plano-convex lens.

    R = f (n - 1); t_c = (f - f_b) n (principal plane lies t_c / n inside the convex face).
    """
    return {
        "radius_mm": focal_length_mm * (glass_index - 1),
        "centre_thickness_mm": (focal_length_mm - back_focal_length_mm) * glass_index,
    }
