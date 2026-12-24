"""The direct beam's footprint at the photocathode, by hand (#98): a paraxial cross-check of the
Monte Carlo, and the share of a round beam that a disc or a square takes.

The direct (unscattered) light of an on-axis point leaves the back aperture (OBA) as a round beam
of its full diameter, collimated when the objective is in focus. Its marginal ray is followed
through each lens as a pair of principal planes and through the H7422's window as a shorter air
path. This is first-order optics only: Lens 1 and Lens 2 have spherical aberration, which the Monte
Carlo has and this has not.

The beam is not uniform. Light emitted evenly in solid angle and collimated by an objective that
obeys the sine condition is brighter towards the edge, by 1 / cos(theta) (theta: the ray's angle in
the tissue), so a disc takes less of it than its share of the area.
"""

from __future__ import annotations

import math

import numpy as np
from raycrafter.core.media import medium_index

from phantom_tools.paper import load_setup
from reproduction import zinter_levene_design as design

NUMERICAL_APERTURE = 0.95
TISSUE_INDEX = 1.335
OBA_RADIUS_MM = 17.1 / 2
RADIAL_STEPS = 20_000


def lens_planes(configuration: design.Configuration) -> list[tuple[float, float, float]]:
    """(front principal plane, rear principal plane, focal length) of each lens, mm from the OBA.

    A plano-convex lens has one principal plane at its convex vertex and the other f - f_b inside
    its plano face (f_b: the back focal length behind the plano face).
    """
    path, positions = load_setup()["collection_path"], design.positions_for(configuration)
    planes = []
    if configuration.lens_1:
        focal = path["lens_1"]["focal_length_mm"]["value"]
        inset = focal - path["lens_1"]["back_focal_length_mm"]["value"]
        planes.append((positions["lens_1_plano"] + inset, positions["lens_1_convex"], focal))
    if configuration.lens_2:
        focal = path["lens_2"]["focal_length_mm"]["value"]
        inset = focal - path["lens_2"]["back_focal_length_mm"]["value"]
        front, back = (positions[key] for key in design.LENS_2_PLACES[configuration.lens_2])
        if configuration.lens_2.endswith("plano_first"):
            planes.append((front + inset, back, focal))
        else:
            planes.append((front, back - inset, focal))
    return planes


def direct_beam(configuration: design.Configuration, vergence_per_m: float = 0.0) -> dict:
    """The direct beam's marginal ray at the photocathode.

    Parameters
    ----------
    configuration : Configuration
        The design.
    vergence_per_m : float
        Of the light leaving the OBA (positive: converging), ``design.oba_vergence_per_m``.

    Returns
    -------
    dict
        ``diameter_mm`` at the photocathode; ``focus_from_oba_mm``, where the beam crosses the axis
        after its last lens (inf if collimated, in front of the lens if diverging); and
        ``passed_radius_fraction``, the largest fraction of the beam's radius that the recess's bore
        stops let through (1: all).
    """
    positions = design.positions_for(configuration)
    height, slope, z = OBA_RADIUS_MM, -OBA_RADIUS_MM * vergence_per_m / 1000.0, 0.0
    for front, rear, focal in lens_planes(configuration):
        height += slope * (front - z)
        slope -= height / focal
        z = rear
    focus = z - height / slope if slope else math.inf

    passed = 1.0
    photocathode = positions["photocathode"]
    if configuration.recess:
        # The window (n) shortens the path in air by t (1 - 1/n), for every plane behind it
        thickness = design.H7422_RECESS["window_thickness_mm"]
        index = medium_index(design.H7422_RECESS["window_material"], design.WAVELENGTH_NM)
        shift = thickness * (1.0 - 1.0 / index)
        recess = design.recess_positions(photocathode)
        for stop in (recess["bore_front"], recess["bore_back"]):
            radius = abs(height + slope * (stop - shift - z))
            passed = min(passed, design.H7422_RECESS["bore_diameter_mm"] / 2 / max(radius, 1e-9))
        photocathode -= shift
    return {
        "diameter_mm": 2.0 * abs(height + slope * (photocathode - z)),
        "focus_from_oba_mm": focus,
        "passed_radius_fraction": passed,
    }


def share_on_cathode(
    beam_diameter_mm: float,
    disc_diameter_mm: float | None = None,
    square_side_mm: float | None = None,
    passed_radius_fraction: float = 1.0,
    uniform: bool = False,
) -> float:
    """The share of a centred round beam that falls on a centred disc or square.

    Parameters
    ----------
    beam_diameter_mm : float
        The beam's full diameter at the photocathode.
    disc_diameter_mm, square_side_mm : float
        The photocathode: give one.
    passed_radius_fraction : float
        Rays further out in the beam than this fraction of its radius are stopped before.
    uniform : bool
        An evenly lit beam; else one brighter at the edge by the sine condition (see the module).
    """
    if (disc_diameter_mm is None) == (square_side_mm is None):
        raise ValueError("Give either a disc or a square")
    edges = np.linspace(0.0, 1.0, RADIAL_STEPS + 1)  # fractions of the beam's radius
    if uniform:
        cumulative = edges**2
    else:
        cosine = np.sqrt(1.0 - (edges * NUMERICAL_APERTURE / TISSUE_INDEX) ** 2)
        cumulative = (1.0 - cosine) / (1.0 - cosine[-1])
    middles = (edges[1:] + edges[:-1]) / 2
    radius_mm = middles * beam_diameter_mm / 2

    if disc_diameter_mm is not None:
        inside = (radius_mm <= disc_diameter_mm / 2).astype(float)
    else:
        # A ring wider than the square's half side loses an arc of 2 acos(half / r) at each side
        half = square_side_mm / 2
        lost_arc = 2 * np.arccos(np.minimum(half / np.maximum(radius_mm, 1e-12), 1.0))
        inside = np.clip(1.0 - 4 * lost_arc / (2 * math.pi), 0.0, 1.0)
    inside = np.where(middles <= passed_radius_fraction, inside, 0.0)
    return float(np.sum(np.diff(cumulative) * inside))
