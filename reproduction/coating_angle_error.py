"""How wrong the normal-incidence transmission of the objective is, from the real angles (#99).

RayCrafter's transmission (``core.transmission.compute_transmission``) takes every face at normal
incidence; the loss at the real angle is raycrafter#540, open. A single MgF2 layer reflects more at
the 20-50 degree angles inside an NA 0.95 objective, so the normal-incidence figure is too high.
This module says by how much, for the light the objective collects. It corrects nothing: the rows
"as the paper states (coated)" use RayCrafter's own figure, and this is stated beside it.

- The rays are RayCrafter's photons leaving the tissue (``scattered_collection.objective_trace``),
  launched by RayCrafter's own function (``z2_make_inputs.launched_rays``) and traced one face at a
  time through the objective RayCrafter builds (``optic_builder``). The rays that get through must
  be the ones RayCrafter collects, ray for ray, or this stops.
- At each face the angle of incidence comes from the directions before and after it: by Snell's
  law, n_after x direction_after - n_before x direction_before lies along the face's normal.
- The reflectance is averaged over s and p: one quarter-wave MgF2 layer (RayCrafter's index and
  thickness) on the faces against air, bare Fresnel on the cemented and water faces.
- The light is unpolarised. s and p are followed separately through all the faces, then averaged:
  exact for a ray in a plane through the axis. For the others the plane of incidence turns from face
  to face, which mixes s and p; the other extreme, mixed completely at every face, is given too.
"""

from __future__ import annotations

import numpy as np
from optiland.optic import Optic
from optiland.rays import RealRays
from raycrafter.core.collection import objective_only
from raycrafter.core.field_launch import transmitted
from raycrafter.core.lens_coating import mgf2_index, quarter_wave_thickness_nm
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.scattered_collection import objective_front_element, objective_trace
from raycrafter.core.state import OpticalState
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom

from phantom_tools.zemax.z2_make_inputs import launched_rays

PHOTONS = 131_072
SEED = 5
AIR_INDEX_TOLERANCE = 1e-3  # a medium within this of 1 is air


def film_reflectance(
    index_before: float,
    film_index: float,
    index_after: float,
    cosine: np.ndarray,
    phase_thickness: float,
) -> tuple[np.ndarray, np.ndarray]:
    """(s, p) reflectance of a face with one non-absorbing film, at an angle.

    Parameters
    ----------
    index_before, film_index, index_after : float
        Refractive indices in the order the light meets them.
    cosine : ndarray
        Cosine of the angle of incidence, in the first medium.
    phase_thickness : float
        2 pi x film thickness / wavelength (0 for no film: the bare face's Fresnel reflectance).
    """
    sine_term = index_before * np.sqrt(1.0 - cosine**2)  # n sin(angle), the same in every layer
    film_cosine = np.sqrt(1.0 - (sine_term / film_index) ** 2)
    after_cosine = np.sqrt(1.0 - (sine_term / index_after) ** 2)
    phase = 2.0 * phase_thickness * film_index * film_cosine  # crossing the film twice

    reflectances = []
    for s_polarised in (True, False):
        # Each layer's effective index: n cos(angle) for s, n / cos(angle) for p
        first, film, last = (
            index * layer_cosine if s_polarised else index / layer_cosine
            for index, layer_cosine in (
                (index_before, cosine),
                (film_index, film_cosine),
                (index_after, after_cosine),
            )
        )
        front = (first - film) / (first + film)
        back = (film - last) / (film + last)
        both = 2.0 * front * back * np.cos(phase)
        reflectances.append((front**2 + back**2 + both) / (1.0 + (front * back) ** 2 + both))
    return reflectances[0], reflectances[1]


def surface_transmission(
    objective: OpticalState, optic: Optic, rays: RealRays, design_wavelength_nm: float
) -> dict:
    """What the objective's surfaces pass of each launched ray, at its real angles.

    Parameters
    ----------
    objective : OpticalState
        The design cut off behind the objective (``collection.objective_only``).
    optic : Optic
        Its optical system (``build_optic``).
    rays : RealRays
        The rays on the source plane; traced in place.
    design_wavelength_nm : float
        Where the MgF2 layer is a quarter wave thick; the rays have this wavelength too.

    Returns
    -------
    dict
        ``collected`` (mask of the rays leaving the objective), ``transmission`` (each ray's, s and
        p averaged; surfaces only, no glass absorption), ``transmission_mixed`` (the same, s and p
        mixed at every face), ``at_normal_incidence`` (one number, the
        same faces at normal incidence) and ``largest_angle_deg`` (per ray, over the faces).
    """
    count = np.size(rays.x)
    wavelength_um = design_wavelength_nm / 1000.0
    film_index = float(mgf2_index(np.array([design_wavelength_nm]))[0])
    quarter_wave = 2.0 * np.pi * quarter_wave_thickness_nm(design_wavelength_nm)
    front = objective.surface_range(objective_front_element(objective))[0]

    passed_s, passed_p, passed_mixed = np.ones(count), np.ones(count), np.ones(count)
    at_normal_incidence = 1.0
    largest_angle_deg = np.zeros(count)
    for number, surface in enumerate(optic.surfaces.surfaces):
        if number == 0:
            continue  # the source plane
        index_before, index_after = (
            float(np.ravel(material.n(wavelength_um))[0])
            for material in (surface.material_pre, surface.material_post)
        )
        before = np.array([rays.L, rays.M, rays.N], dtype=float)
        surface.trace(rays, record=False)
        after = np.array([rays.L, rays.M, rays.N], dtype=float)
        if number < front or abs(index_before - index_after) < 1e-9:
            continue  # the coverslip, or no face (an aperture)

        normal = index_after * after - index_before * before
        normal /= np.linalg.norm(normal, axis=0)
        cosine = np.clip(np.abs((normal * before).sum(axis=0)), 0.0, 1.0)
        against_air = min(abs(index_before - 1.0), abs(index_after - 1.0)) < AIR_INDEX_TOLERANCE
        phase_thickness = quarter_wave / design_wavelength_nm if against_air else 0.0
        reflected_s, reflected_p = film_reflectance(
            index_before, film_index, index_after, cosine, phase_thickness
        )
        passed_s *= 1.0 - reflected_s
        passed_p *= 1.0 - reflected_p
        passed_mixed *= 1.0 - (reflected_s + reflected_p) / 2.0
        straight_on = film_reflectance(
            index_before, film_index, index_after, np.array([1.0]), phase_thickness
        )[0]
        at_normal_incidence *= 1.0 - float(straight_on[0])
        largest_angle_deg = np.fmax(largest_angle_deg, np.degrees(np.arccos(cosine)))
    return {
        "collected": transmitted(rays),
        "transmission": (passed_s + passed_p) / 2.0,
        "transmission_mixed": passed_mixed,
        "at_normal_incidence": at_normal_incidence,
        "largest_angle_deg": largest_angle_deg,
    }


def angle_error(
    state: OpticalState,
    phantom: TissuePhantom,
    emitter: Emitter,
    design_wavelength_nm: float,
    photons: int = PHOTONS,
) -> dict:
    """The surfaces' transmission at the real angles over that at normal incidence, for the
    phantom's light that the objective collects.

    Parameters
    ----------
    state : OpticalState
        The design, focused for the emitter's depth.
    phantom, emitter : TissuePhantom, Emitter
        The scattering tissue and the source in it (its depth included).
    design_wavelength_nm : float
        The MgF2 layer's design wavelength.

    Returns
    -------
    dict
        ``ratio_mean``, ``ratio_mean_mixed`` (s and p mixed at every face) and
        ``ratio_lowest_ray``: multiply the normal-incidence transmission by
        these; with ``rays`` (collected) and ``largest_angle_deg`` (over those rays and faces).
    """
    trace = objective_trace(state, phantom, emitter, photons, seed=SEED)
    objective = objective_only(state)
    optic = build_optic(objective)
    rays = launched_rays(objective, optic, phantom, trace.escaped)
    result = surface_transmission(objective, optic, rays, design_wavelength_nm)
    collected = result["collected"]
    if not np.array_equal(collected, trace.collected):
        raise RuntimeError(
            f"{int(collected.sum())} rays pass the objective here, {int(trace.collected.sum())} "
            "in RayCrafter: the two traces differ"
        )
    ratio = result["transmission"][collected] / result["at_normal_incidence"]
    return {
        "depth_um": emitter.depth_um,
        "l_s_um": phantom.scattering_length_um,
        "rays": int(collected.sum()),
        "ratio_mean": float(ratio.mean()),
        "ratio_mean_mixed": float(
            result["transmission_mixed"][collected].mean() / result["at_normal_incidence"]
        ),
        "ratio_lowest_ray": float(ratio.min()),
        "largest_angle_deg": float(result["largest_angle_deg"][collected].max()),
    }
