"""The virtual objective against the corrected ideal (paraxial) lens (issue #7, item 3).

The ideal lens has the same focal length f and the same NA. It bends a ray as Zemax's Paraxial
surface and Optiland's ideal lens do, in slopes: ``n' tan(theta') = n tan(theta) - h / f``. An
object point at the front focal point (a distance n f in front) therefore sends a ray at angle
theta to the height ``h = n f tan(theta)``, and every ray leaves collimated. RayCrafter adds the
optical path that goes with that bending (``raycrafter/core/ideal_lens_path.py``, evaluation#12):
the line integral of the change in direction cosines. Here that integral is evaluated by
quadrature from the exact fields (a spherical wave in, a plane wave out), so the OPD it gives is
a computed result, not an assumption. Optiland's own path (``f - sqrt(x^2 + y^2 + f^2)``) is
kept as the negative control: it depends only on where a ray crosses the lens.

What is compared:

* **Back aperture.** The aperture the marginal ray needs at the rated NA: virtual
  ``2 f NA``, ideal ``2 n f tan(theta_max)``; and the NA the ideal lens accepts when its
  aperture is the virtual objective's ``2 f NA``.
* **Spread of light across the pupil.** Relative intensity against pupil radius for an isotropic
  emitter: the power per unit area in the pupil, ``dOmega / dA``.
* **PSF and MTF** of the objective followed by an ideal tube lens, in object-plane coordinates,
  scalar, for an on-axis isotropic emitter. With ``q = h / f`` the pupil's own coordinate, the
  focal-plane transverse spatial frequency the imaging uses is ``q / lambda`` (a linear
  pupil-to-image map); the true transverse wave vector of a ray is ``n sin(theta)``, equal to
  ``q`` only for the sine mapping. The MTF cutoff and the PSF width follow from ``q_max``.
* **Coma.** The Zernike coma coefficient of the wavefront of an off-axis point, per mm of field.

Run: ``uv run python -m virtual_objective.validation.ideal_lens``.
"""

from __future__ import annotations

import math

import numpy as np
import optiland.backend as be  # noqa: F401  (Optiland needs its backend imported first)
from optiland.materials import IdealMaterial
from optiland.optic import Optic
from optiland.rays import RealRays

from virtual_objective import AplanaticObjective
from virtual_objective.validation import tolerances
from virtual_objective.validation.common import (
    WAVELENGTH_UM,
    directions_from_sines,
    plane_opd_mm,
    pupil_grid,
    write_result,
)
from virtual_objective.validation.real_objective import OBJECTIVES, RealObjective

COMA_FIELDS_MM = (0.01, 0.1, 0.33)
PSF_GRID = 2048  # pixels across the FFT grid
PSF_PUPIL_RADIUS_PIXELS = 160
QUADRATURE_NODES = 24


# ---------------------------------------------------------------------------------------------
# The ideal lens


def ideal_lens_rays(
    focal_length_mm: float, index: float, field_mm: float, sines: np.ndarray
) -> dict[str, np.ndarray]:
    """Rays of an object point at the front focal point of an ideal lens (the tangent law).

    The point is at (0, ``field_mm``, 0), the lens plane ``n f`` in front... behind it (z = n f).
    The path is that RayCrafter adds (the line integral of the change of direction cosines from
    the lens vertex, by Gauss-Legendre quadrature), plus the path in the object medium.

    Returns
    -------
    dict
        ``positions`` (N, 3) and ``directions`` (N, 3) leaving the lens, ``path`` (N,) mm from the
        object point to the lens plus what the lens adds, and ``optiland_path`` (N,) mm with
        Optiland's own lens path instead.
    """
    distance = index * focal_length_mm
    directions_in = directions_from_sines(sines)
    slope_in = directions_in[:, :2] / directions_in[:, 2:3]
    start_xy = np.array([0.0, field_mm])
    cross = start_xy + slope_in * distance  # where each ray meets the lens plane
    length_in = distance / directions_in[:, 2]
    slope_out = index * slope_in - cross / focal_length_mm  # n' = 1, in tangents
    out = np.column_stack([slope_out, np.ones(len(slope_out))])
    directions_out = out / np.linalg.norm(out, axis=1, keepdims=True)

    # The change in optical direction cosines at a point r of the lens for the spherical wave
    # of the object point (all in the lens plane): n L_in(r) -> L_out(r).
    nodes, weights = np.polynomial.legendre.leggauss(QUADRATURE_NODES)
    nodes, weights = (nodes + 1.0) / 2.0, weights / 2.0

    def change(points_xy: np.ndarray) -> np.ndarray:
        offset = points_xy - start_xy
        radius = np.sqrt(np.sum(offset**2, axis=-1) + distance**2)
        slope_here = offset / distance
        optical_in = index * offset / radius[..., None]
        slope_out_here = index * slope_here - points_xy / focal_length_mm
        out_here = np.concatenate(
            [slope_out_here, np.ones(slope_out_here.shape[:-1] + (1,))], axis=-1
        )
        direction_out = out_here[..., :2] / np.linalg.norm(out_here, axis=-1, keepdims=True)
        return direction_out - optical_in

    added = np.zeros(len(cross))
    for node, weight in zip(nodes, weights):
        added += weight * np.sum(change(node * cross) * cross, axis=1)
    path = index * length_in + added
    optiland_added = focal_length_mm - np.sqrt(np.sum(cross**2, axis=1) + focal_length_mm**2)
    return {
        "positions": np.column_stack([cross, np.full(len(cross), distance)]),
        "directions": directions_out,
        "path": path,
        "optiland_path": index * length_in + optiland_added,
    }


def optiland_ideal_lens_rays(
    focal_length_mm: float, index: float, field_mm: float, sines: np.ndarray
) -> dict[str, np.ndarray]:
    """The same rays through Optiland's own ideal lens (a ``paraxial`` surface), to check the
    tangent law and the path of ``ideal_lens_rays`` against the library."""
    distance = index * focal_length_mm
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=distance, material=IdealMaterial(index))
    optic.surfaces.add(
        index=1,
        surface_type="paraxial",
        f=focal_length_mm,
        thickness=50.0,
        material=IdealMaterial(1.0),
    )
    optic.surfaces.add(index=2)
    directions = directions_from_sines(sines)
    count = len(sines)
    rays = RealRays(
        np.zeros(count),
        np.full(count, field_mm),
        np.full(count, -distance),
        directions[:, 0],
        directions[:, 1],
        directions[:, 2],
        np.ones(count),
        np.full(count, WAVELENGTH_UM),
    )
    optic.surfaces.trace(rays)
    lens = optic.surfaces.surfaces[1]
    return {
        "positions": np.column_stack([np.asarray(lens.x), np.asarray(lens.y), np.asarray(lens.z)]),
        "directions": np.column_stack([np.asarray(lens.L), np.asarray(lens.M), np.asarray(lens.N)]),
        "path": np.asarray(lens.opd, dtype=float),
    }


# ---------------------------------------------------------------------------------------------
# Coma


def coma_waves(opd_mm: np.ndarray, sines: np.ndarray, sine_max: float) -> float:
    """Coefficient (waves) of the Zernike coma term (3 r^2 - 2) v of the wavefront of a point on
    the y axis, fitted on the object-direction disc (u, v) = (L, M) / sine_max, with piston, tilt,
    defocus, astigmatism and coma in the fit."""
    u, v = sines[:, 0] / sine_max, sines[:, 1] / sine_max
    radius_squared = u**2 + v**2
    design = np.column_stack(
        [
            np.ones_like(u),
            u,
            v,
            radius_squared,
            u**2 - v**2,
            2 * u * v,
            (3 * radius_squared - 2) * u,
            (3 * radius_squared - 2) * v,
        ]
    )
    coefficients, *_ = np.linalg.lstsq(design, opd_mm / (WAVELENGTH_UM * 1e-3), rcond=None)
    return float(coefficients[7])


def coma_comparison(focal_length_mm: float, numerical_aperture: float, index: float) -> dict:
    """Coma of the virtual objective and of the ideal lens (correct path, and Optiland's own)."""
    sine_max = numerical_aperture / index
    sines = pupil_grid(sine_max, 24)
    rows = []
    for field in COMA_FIELDS_MM:
        starts = np.column_stack(
            [np.zeros(len(sines)), np.full(len(sines), field), np.zeros(len(sines))]
        )
        directions = directions_from_sines(sines)
        entry = {"field_mm": field}
        for path in ("sphere", "plane"):
            objective = AplanaticObjective(
                focal_length_mm, numerical_aperture, index, field_path=path
            )
            traced = objective.trace(starts, directions)
            entry[f"virtual_{path}_waves"] = coma_waves(
                objective.opd_mm(traced, reference_index=0), sines, sine_max
            )
        ideal = ideal_lens_rays(focal_length_mm, index, field, sines)
        entry["ideal_correct_path_waves"] = coma_waves(
            plane_opd_mm(ideal["path"], ideal["positions"], ideal["directions"], 0),
            sines,
            sine_max,
        )
        entry["ideal_optiland_path_waves"] = coma_waves(
            plane_opd_mm(ideal["optiland_path"], ideal["positions"], ideal["directions"], 0),
            sines,
            sine_max,
        )
        rows.append(entry)
    small = rows[0]
    per_mm = {
        key: abs(value) / small["field_mm"] for key, value in small.items() if key != "field_mm"
    }
    return {"rows": rows, "waves_per_mm_at_smallest_field": per_mm}


def ideal_lens_agrees_with_optiland(focal_length_mm: float, index: float) -> dict:
    """Largest difference in exit position, direction and path between ``ideal_lens_rays`` (the
    analytic tangent law with the RayCrafter path) and Optiland's own ideal lens."""
    sines = pupil_grid(0.3 / index, 12)
    mine = ideal_lens_rays(focal_length_mm, index, 0.2, sines)
    theirs = optiland_ideal_lens_rays(focal_length_mm, index, 0.2, sines)
    return {
        "max_position_difference_mm": float(
            np.max(np.abs(mine["positions"][:, :2] - theirs["positions"][:, :2]))
        ),
        "max_direction_difference": float(
            np.max(np.abs(mine["directions"] - theirs["directions"]))
        ),
        "path_difference_to_optiland_own_path_mm": float(
            np.max(np.abs(mine["optiland_path"] - theirs["path"]))
        ),
    }


# ---------------------------------------------------------------------------------------------
# Back aperture and spread of light


def back_aperture(focal_length_mm: float, numerical_aperture: float, index: float) -> dict:
    """The back aperture each mapping needs at the rated NA, and the NA of the ideal lens at the
    virtual objective's aperture."""
    sine_max = numerical_aperture / index
    tangent_max = sine_max / math.sqrt(1.0 - sine_max**2)
    sine_radius = focal_length_mm * numerical_aperture
    tangent_radius = index * focal_length_mm * tangent_max
    na_at_sine_aperture = index * math.sin(math.atan(sine_radius / (index * focal_length_mm)))
    return {
        "virtual_diameter_mm": 2.0 * sine_radius,
        "ideal_diameter_mm": 2.0 * tangent_radius,
        "ideal_over_virtual": tangent_radius / sine_radius,
        "ideal_na_at_virtual_aperture": na_at_sine_aperture,
        "ideal_na_fraction": na_at_sine_aperture / numerical_aperture,
        "ideal_lens_n_tan_theta_max": index * tangent_max,
    }


def pupil_intensity(index: float, numerical_aperture: float, points: int = 41) -> dict:
    """Power per unit area across the pupil for an isotropic emitter, against pupil radius as a
    fraction of the marginal ray's, each normalised to its own centre (``dOmega / dA``)."""
    sine_max = numerical_aperture / index
    fraction = np.linspace(0.0, 1.0, points)
    sine = fraction * sine_max  # sine mapping: radius proportional to n sin(theta) / n
    cosine = np.sqrt(1.0 - sine**2)
    tangent = np.tan(np.arcsin(sine_max)) * fraction  # tangent mapping: radius ~ tan(theta)
    cosine_ideal = 1.0 / np.sqrt(1.0 + tangent**2)
    return {
        "radius_fraction": fraction,
        "virtual": 1.0 / cosine,
        "ideal": cosine_ideal**3,
        "virtual_edge_over_centre": float(1.0 / math.sqrt(1.0 - sine_max**2)),
        "ideal_edge_over_centre": float((1.0 - sine_max**2) ** 1.5),
    }


# ---------------------------------------------------------------------------------------------
# PSF and MTF


def psf_and_mtf(q_max: float, amplitude, index: float) -> dict:
    """Scalar PSF and MTF of an on-axis point from a rotationally symmetric pupil.

    ``q = h / f`` is the pupil coordinate, in the units of a numerical aperture; the focal-plane
    spatial frequency is ``q / lambda``. ``amplitude(q)`` is the field amplitude per unit pupil
    area. Returns profiles in units of lambda (``x`` in wavelengths of the object medium's
    vacuum wavelength) and cycles per wavelength.
    """
    size = PSF_GRID
    step = q_max / PSF_PUPIL_RADIUS_PIXELS  # q per pixel
    axis = (np.arange(size) - size // 2) * step
    qx, qy = np.meshgrid(axis, axis)
    radius = np.hypot(qx, qy)
    pupil = np.where(radius <= q_max, amplitude(np.minimum(radius, q_max)), 0.0)
    field = np.fft.fftshift(np.fft.fft2(np.fft.ifftshift(pupil)))
    psf = np.abs(field) ** 2
    psf /= psf.max()
    # x in wavelengths: pixel spacing 1 / (size * step)
    spacing = 1.0 / (size * step)
    centre = size // 2
    profile = psf[centre, centre:]
    positions = np.arange(profile.size) * spacing
    below = np.flatnonzero(profile < 0.5)[0]
    fraction = (profile[below - 1] - 0.5) / (profile[below - 1] - profile[below])
    fwhm = 2.0 * (positions[below - 1] + fraction * spacing)
    otf = np.fft.fftshift(np.fft.fft2(np.fft.ifftshift(psf)))
    mtf = np.abs(otf) / np.abs(otf).max()
    mtf_profile = mtf[centre, centre:]
    frequencies = np.arange(mtf_profile.size) * step  # cycles per wavelength (= NA units)
    cutoff_index = np.flatnonzero(mtf_profile < 1e-3)
    cutoff = float(frequencies[cutoff_index[0]]) if cutoff_index.size else None
    keep = int(min(6.0 / spacing, profile.size))
    keep_mtf = int(min(2.2 * q_max / step, mtf_profile.size))
    stride = max(1, keep // 120), max(1, keep_mtf // 120)
    return {
        "fwhm_wavelengths": float(fwhm),
        "mtf_cutoff": cutoff,
        "psf_x_wavelengths": positions[: keep : stride[0]],
        "psf_profile": profile[: keep : stride[0]],
        "mtf_frequency": frequencies[: keep_mtf : stride[1]],
        "mtf_profile": mtf_profile[: keep_mtf : stride[1]],
        "mtf_at_half_cutoff_na": None,
    }


def psf_comparison(numerical_aperture: float, index: float) -> dict:
    """PSF and MTF of the virtual objective and of the ideal lens, isotropic emitter."""
    sine_max = numerical_aperture / index
    tangent_max = sine_max / math.sqrt(1.0 - sine_max**2)
    q_cone = index * tangent_max  # the ideal lens that collects the same NA cone

    def virtual_amplitude(q):
        # sin(theta) = q / n; power per area ~ 1 / cos(theta), amplitude its square root
        return (1.0 - (q / index) ** 2) ** -0.25

    def ideal_amplitude(q):
        # tan(theta) = q / n; power per area ~ cos^3(theta)
        return (1.0 + (q / index) ** 2) ** -0.75

    cases = {
        "virtual": (numerical_aperture, virtual_amplitude),
        "ideal_same_cone": (q_cone, ideal_amplitude),
        "ideal_same_aperture": (numerical_aperture, ideal_amplitude),
        "virtual_uniform_pupil": (numerical_aperture, lambda q: np.ones_like(q)),
    }
    result = {}
    for name, (q_max, amplitude) in cases.items():
        result[name] = psf_and_mtf(q_max, amplitude, index) | {"q_max": q_max}
    reference = result["virtual"]
    for name, entry in result.items():
        entry["fwhm_over_virtual"] = entry["fwhm_wavelengths"] / reference["fwhm_wavelengths"]
        frequency = np.asarray(entry["mtf_frequency"])
        curve = np.asarray(entry["mtf_profile"])
        at = 0.5 * numerical_aperture
        entry["mtf_at_half_na"] = float(np.interp(at, frequency, curve))
        entry["mtf_at_na"] = float(np.interp(numerical_aperture, frequency, curve))
        del entry["mtf_at_half_cutoff_na"]
    return result


# ---------------------------------------------------------------------------------------------


def configurations() -> dict[str, dict]:
    """f, NA, n of the four patent objectives (the Cousa is added by ``cousa.py``'s own comparison)."""
    configs = {}
    for folder, setting in OBJECTIVES.items():
        real = RealObjective(folder, setting["variant"])
        configs[folder] = {
            "label": real.label,
            "focal_length_mm": real.focal_length_mm,
            "numerical_aperture": real.numerical_aperture,
            "object_index": real.object_index,
        }
    return configs


def main() -> None:
    """Write ``results/ideal_lens.json``."""
    configs = configurations()
    result = {
        "tolerance": {"coma_waves_per_mm": tolerances.COMA_WAVES_PER_MM},
        "ideal_lens_checked_against_optiland": ideal_lens_agrees_with_optiland(9.005, 1.333),
        "objectives": {},
    }
    for key, values in configs.items():
        f, na, n = (values[k] for k in ("focal_length_mm", "numerical_aperture", "object_index"))
        result["objectives"][key] = {
            **values,
            "back_aperture": back_aperture(f, na, n),
            "pupil_intensity": pupil_intensity(n, na),
            "psf_mtf": psf_comparison(na, n),
            "coma": coma_comparison(f, na, n),
        }
    print(write_result("ideal_lens", result))


if __name__ == "__main__":
    main()
