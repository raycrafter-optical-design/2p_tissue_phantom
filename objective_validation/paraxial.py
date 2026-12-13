"""The aplanatic objective against the corrected ideal (paraxial) lens (section 5 of the page).

The ideal lens has the same focal length f as the aplanatic objective and is given either

* **the same back aperture** (2 f NA across): the lens a user gets by putting a paraxial lens of
  the datasheet's f and the aperture the datasheet implies; it collects a smaller cone than the
  rated NA; or
* **the same cone** (2 n f tan(theta_max) across, a wider aperture): it collects the same solid
  angle but needs a larger back aperture than the objective has.

Compared, for the reference objectives (the four patent objectives and the Cousa's datasheet) and
over a sweep of NA, dry (n = 1) and in water (n = 1.3355, water at 520 nm):

* the back aperture each mapping needs at the rated NA (from a traced marginal ray);
* the NA an ideal lens of the aplanatic aperture really collects;
* the spread of light across the pupil of an isotropic emitter (ray density, from traced rays,
  against ``1 / cos(theta)`` for the sine mapping and ``cos^3(theta)`` for the tangent mapping);
* the light collected from a point source, as a share of all the light emitted;
* PSF and MTF in object space, scalar, for an on-axis isotropic emitter;
* the NA at which each of these differs by 1 %, 5 % and 10 % (the crossover).

The collected light from the scattering phantom is in ``phantom_delivery.py``.

Run: ``uv run python -m objective_validation.paraxial``.
"""

from __future__ import annotations

import math

import numpy as np
from raycrafter.core.media import medium_index
from raycrafter.core.objective import AplanaticObjective

from objective_validation import tolerances
from objective_validation.common import directions_from_sines, write_result
from objective_validation.ideal_lens import (
    ideal_lens_agrees_with_optiland,
    ideal_lens_rays,
    psf_comparison,
)
from objective_validation.model_checks import reference_cases

WATER_INDEX = float(medium_index("WATER", 520.0))
SWEEP_SINE_FRACTIONS = np.concatenate([np.arange(0.02, 0.98, 0.01), [0.98, 0.99]])
PSF_SWEEP_NA = {"dry": (0.2, 0.4, 0.6, 0.8, 0.95), "water": (0.2, 0.4, 0.6, 0.8, 0.95, 1.2)}
PUPIL_DENSITY_RAYS = 400_000
PUPIL_DENSITY_BINS = 20


# ---------------------------------------------------------------------------------------------
# From traced rays


def marginal_heights(focal_length_mm: float, numerical_aperture: float, index: float) -> dict:
    """The height the marginal ray reaches at the back aperture in each model, from rays traced
    through RayCrafter's aplanatic objective and through the ideal lens (``ideal_lens_rays``)."""
    sine_max = numerical_aperture / index
    sines = np.array([[0.0, sine_max * (1.0 - 1e-12)]])
    directions = directions_from_sines(sines)
    aplanatic = AplanaticObjective(focal_length_mm, numerical_aperture, index)
    aplanatic_height = float(aplanatic.trace(np.zeros((1, 3)), directions).pupil_positions_mm[0, 1])
    ideal_height = float(ideal_lens_rays(focal_length_mm, index, 0.0, sines)["positions"][0, 1])
    return {"aplanatic_mm": aplanatic_height, "ideal_mm": ideal_height}


def ideal_numerical_aperture_at(
    aperture_radius_mm: float, focal_length_mm: float, index: float
) -> float:
    """The NA an ideal lens collects when its back aperture has radius ``aperture_radius_mm``:
    the ray that reaches the rim leaves at tan(theta) = radius / (n f)."""
    return index * math.sin(math.atan(aperture_radius_mm / (index * focal_length_mm)))


def closed_forms(numerical_aperture: float, index: float) -> dict:
    """The model's closed forms of each quantity, from NA and n alone."""
    sine_max = numerical_aperture / index
    cosine_aplanatic = math.sqrt(1.0 - sine_max**2)
    cosine_ideal_same_aperture = 1.0 / math.sqrt(1.0 + sine_max**2)
    aplanatic_share = (1.0 - cosine_aplanatic) / 2.0
    ideal_share = (1.0 - cosine_ideal_same_aperture) / 2.0
    ideal_na = index * sine_max / math.sqrt(1.0 + sine_max**2)
    return {
        "aperture_ratio": 1.0 / cosine_aplanatic,
        "ideal_numerical_aperture_at_same_aperture": ideal_na,
        "ideal_na_fraction": ideal_na / numerical_aperture,
        "point_share_aplanatic": aplanatic_share,
        "point_share_ideal_same_aperture": ideal_share,
        "point_share_ratio": ideal_share / aplanatic_share,
        "pupil_edge_over_centre_aplanatic": 1.0 / cosine_aplanatic,
        "pupil_edge_over_centre_ideal": cosine_aplanatic**3,
    }


def pupil_density(focal_length_mm: float, numerical_aperture: float, index: float) -> dict:
    """Light per unit area across the pupil of an isotropic point source, from traced rays.

    Rays even in solid angle inside the NA cone are traced through the aplanatic objective and
    through the ideal lens of the same cone (aperture widened to take it); the number of rays in
    each annulus of equal area, divided by the area, is the density, shown against the radius as
    a fraction of the marginal ray's and normalised at the centre.
    """
    sine_max = numerical_aperture / index
    cosine_limit = math.sqrt(1.0 - sine_max**2)
    # Even in solid angle: cos(theta) even in [cos limit, 1] (stratified, so no sampling noise).
    cosine = cosine_limit + (1.0 - cosine_limit) * (np.arange(PUPIL_DENSITY_RAYS) + 0.5) / (
        PUPIL_DENSITY_RAYS
    )
    azimuth = np.mod(np.arange(PUPIL_DENSITY_RAYS) * 2.399963229728653, 2.0 * np.pi)
    sine = np.sqrt(1.0 - cosine**2)
    sines = np.column_stack([sine * np.cos(azimuth), sine * np.sin(azimuth)])
    directions = directions_from_sines(sines)
    aplanatic = AplanaticObjective(focal_length_mm, numerical_aperture, index)
    traced = aplanatic.trace(np.zeros((len(sines), 3)), directions)
    radius_aplanatic = np.hypot(*traced.pupil_positions_mm.T)
    radius_ideal = np.hypot(
        *ideal_lens_rays(focal_length_mm, index, 0.0, sines)["positions"][:, :2].T
    )
    out = {}
    fine = np.linspace(0.0, 1.0, 101)
    for name, radius in (("aplanatic", radius_aplanatic), ("ideal", radius_ideal)):
        edges = np.sqrt(np.linspace(0.0, 1.0, PUPIL_DENSITY_BINS + 1)) * radius.max() * (1 + 1e-9)
        counts, _ = np.histogram(radius, bins=edges)
        density = counts / (np.pi * np.diff(edges**2))
        fraction = edges / radius.max()
        # The model, exact for each annulus: its solid angle over its area, from the angles at its
        # edges (sine mapping: radius fraction = sin(theta) / sin(theta_max); tangent mapping:
        # tan(theta) / tan(theta_max)).
        if name == "aplanatic":
            sine_edges = np.minimum(fraction * sine_max, 1.0)
            cosine_edges = np.sqrt(1.0 - sine_edges**2)
            area_edges = sine_edges**2
            curve = 1.0 / np.sqrt(1.0 - (fine * sine_max) ** 2)
        else:
            tangent_edges = fraction * sine_max / cosine_limit
            cosine_edges = 1.0 / np.sqrt(1.0 + tangent_edges**2)
            area_edges = tangent_edges**2
            curve = (1.0 + (fine * sine_max / cosine_limit) ** 2) ** -1.5
        model = 2.0 * -np.diff(cosine_edges) / np.diff(area_edges)
        out[name] = {
            # the area-mean radius of each annulus, as a fraction of the marginal ray's
            "radius_fraction": np.sqrt((fraction[1:] ** 2 + fraction[:-1] ** 2) / 2.0),
            "density_over_centre": density / density[0],
            "model_over_centre": model / model[0],
            "curve_radius_fraction": fine,
            "curve": curve,
            "max_relative_difference": float(
                np.max(np.abs((density / density[0]) / (model / model[0]) - 1.0))
            ),
        }
    return out


# ---------------------------------------------------------------------------------------------
# Sweeps and crossovers


def sweep(index: float) -> dict:
    """Every closed-form quantity over NA = n * sin(theta_max), for one immersion index."""
    sine_max = SWEEP_SINE_FRACTIONS
    rows = [closed_forms(float(s) * index, index) for s in sine_max]
    out = {"object_index": index, "numerical_aperture": sine_max * index}
    for key in rows[0]:
        out[key] = np.array([row[key] for row in rows])
    return out


def crossovers(swept: dict) -> dict:
    """The smallest NA at which each quantity differs from the aplanatic one by each level."""
    quantities = {
        "back_aperture": swept["aperture_ratio"] - 1.0,
        "collected_solid_angle_at_same_aperture": 1.0 - swept["point_share_ratio"],
        "numerical_aperture_at_same_aperture": 1.0 - swept["ideal_na_fraction"],
        "pupil_edge_over_centre": np.abs(
            swept["pupil_edge_over_centre_ideal"] / swept["pupil_edge_over_centre_aplanatic"] - 1.0
        ),
    }
    out = {}
    for name, difference in quantities.items():
        out[name] = {}
        for level in tolerances.PARAXIAL_DIFFERENCE_LEVELS:
            above = np.flatnonzero(difference >= level)
            out[name][f"{level:g}"] = (
                float(swept["numerical_aperture"][above[0]]) if above.size else None
            )
    return out


# ---------------------------------------------------------------------------------------------


def reference_objective(case: dict) -> dict:
    """Every comparison for one reference objective."""
    f, na, n = case["f"], case["na"], case["n"]
    heights = marginal_heights(f, na, n)
    forms = closed_forms(na, n)
    marginal = f * na
    return {
        "label": case["label"],
        "focal_length_mm": f,
        "numerical_aperture": na,
        "object_index": n,
        "back_aperture": {
            "aplanatic_diameter_mm": 2.0 * heights["aplanatic_mm"],
            "ideal_diameter_mm": 2.0 * heights["ideal_mm"],
            "ideal_over_aplanatic": heights["ideal_mm"] / heights["aplanatic_mm"],
            "closed_form_ratio": forms["aperture_ratio"],
            "aplanatic_equals_two_f_na": abs(heights["aplanatic_mm"] - marginal) / marginal,
            "ideal_numerical_aperture_at_aplanatic_aperture": ideal_numerical_aperture_at(
                marginal, f, n
            ),
            "ideal_na_fraction": ideal_numerical_aperture_at(marginal, f, n) / na,
        },
        "point_collection": {
            "aplanatic_share_of_all_light": forms["point_share_aplanatic"],
            "ideal_same_aperture_share_of_all_light": forms["point_share_ideal_same_aperture"],
            "ideal_over_aplanatic": forms["point_share_ratio"],
        },
        "pupil_irradiance": pupil_density(f, na, n),
        "pupil_edge_over_centre": {
            "aplanatic": forms["pupil_edge_over_centre_aplanatic"],
            "ideal": forms["pupil_edge_over_centre_ideal"],
        },
        "psf_mtf": psf_comparison(na, n),
    }


def psf_sweep() -> dict:
    """PSF width and MTF at half the NA for the aplanatic and ideal-lens models over NA."""
    out = {}
    for medium, index in (("dry", 1.0), ("water", WATER_INDEX)):
        rows = []
        for na in PSF_SWEEP_NA[medium]:
            if na >= index:
                continue
            result = psf_comparison(na, index)
            rows.append(
                {
                    "numerical_aperture": na,
                    **{
                        f"{name}_{key}": result[name][key]
                        for name in ("aplanatic", "ideal_same_cone", "ideal_same_aperture")
                        for key in ("fwhm_wavelengths", "mtf_at_half_na", "mtf_cutoff")
                    },
                }
            )
        out[medium] = rows
    return out


def main() -> None:
    """Write ``results/paraxial.json``."""
    cases = {key: case for key, case in reference_cases().items() if key in REFERENCE_KEYS}
    swept = {"dry": sweep(1.0), "water": sweep(WATER_INDEX)}
    result = {
        "ideal_lens_checked_against_optiland": ideal_lens_agrees_with_optiland(9.005, 1.333),
        "tolerance_relative_difference": tolerances.PARAXIAL_DIFFERENCE_RELATIVE,
        "reference_objectives": {key: reference_objective(case) for key, case in cases.items()},
        "sweep": swept,
        "crossover": {medium: crossovers(values) for medium, values in swept.items()},
        "psf_sweep": psf_sweep(),
    }
    print(write_result("paraxial", result))


REFERENCE_KEYS = (
    "olympus_xlumplfln20xw",
    "nikon_cfi75_lwd16xw",
    "olympus_lumplfln40xw",
    "olympus_uplsapo10x",
    "cousa",
)

if __name__ == "__main__":
    main()
