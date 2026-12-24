"""Loaders for the Zinter & Levene (2011) values held in ``paper/``.

The figure values are digitised by eye (+-1-2 percentage points); the set-up values are tagged as
stated, derived or assumed. See ``paper/README.md``.
"""

import json
import math
from pathlib import Path

PAPER_DIRECTORY = Path(__file__).resolve().parents[1] / "paper"


def load_digitised() -> dict:
    """Load the digitised figure values.

    Returns
    -------
    dict
        Entries for Figs 5a, 5b, 6b, 6c and 7b under ``"figures"``.
    """
    return json.loads((PAPER_DIRECTORY / "zinter_levene_2011_digitised.json").read_text())


def load_setup() -> dict:
    """Load the Monte Carlo set-up, collection path, configurations and phantom recipe.

    Returns
    -------
    dict
        Values tagged stated, derived or assumed.
    """
    return json.loads((PAPER_DIRECTORY / "zinter_levene_2011_setup.json").read_text())


def load_audit() -> dict:
    """Load the audit of the reproduction against the paper's text (#97).

    Returns
    -------
    dict
        ``rows`` (what the reproduction does about each statement of the set-up file),
        ``not_stated`` and ``text_results`` (numbers the text gives for its figures).
    """
    return json.loads((PAPER_DIRECTORY / "zinter_levene_2011_audit.json").read_text())


def theta_f_deg(aperture_diameter_mm: float) -> float:
    """Angular spread theta_f for a circular aperture behind the OBA (plan section 1.5).

    tan(theta_f) = (D / 2 - 8.55 mm) / 58.45 mm; both constants are read from the set-up file.

    Parameters
    ----------
    aperture_diameter_mm : float
        Aperture diameter D in mm.

    Returns
    -------
    float
        theta_f in degrees.
    """
    definition = load_setup()["fig_5b_definition"]
    distance_mm = definition["aperture_position_from_oba_mm"]["value"]
    oba_radius_mm = definition["oba_radius_offset_mm"]["value"]
    return math.degrees(math.atan((aperture_diameter_mm / 2 - oba_radius_mm) / distance_mm))


def non_scattering_fraction(numerical_aperture: float, medium_index: float) -> float:
    """Fraction of isotropic emission collected by an objective when nothing scatters.

    Parameters
    ----------
    numerical_aperture : float
        Objective NA.
    medium_index : float
        Refractive index of the medium in front of the objective.

    Returns
    -------
    float
        (1 - cos(theta)) / 2 with sin(theta) = NA / n.
    """
    half_angle_rad = math.asin(numerical_aperture / medium_index)
    return (1 - math.cos(half_angle_rad)) / 2


def plano_convex_prescription(
    focal_length_mm: float, back_focal_length_mm: float, glass_index: float
) -> dict:
    """Radius and centre thickness of a plano-convex lens (exact paraxial thick-lens results).

    The power comes from the curved face alone, so R = f (n - 1). With light entering the convex
    face, the rear principal plane lies t_c / n inside the plano face, so f_b = f - t_c / n.

    Parameters
    ----------
    focal_length_mm : float
        Effective focal length f.
    back_focal_length_mm : float
        Distance f_b from the plano vertex to the focus.
    glass_index : float
        Refractive index n of the glass.

    Returns
    -------
    dict
        ``"radius_mm"`` (R = f (n - 1)) and ``"centre_thickness_mm"`` (t_c = (f - f_b) n).
    """
    return {
        "radius_mm": focal_length_mm * (glass_index - 1),
        "centre_thickness_mm": (focal_length_mm - back_focal_length_mm) * glass_index,
    }
