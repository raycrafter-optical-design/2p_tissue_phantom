"""Shared helpers of the validation comparisons: ray grids, wavefront figures, JSON files."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
WAVELENGTH_UM = 0.52  # as the patent objectives' checks and the site (log.md, #37)


def pupil_grid(sine_max: float, rings: int = 30) -> np.ndarray:
    """Direction components (L, M) on a disc of radius ``sine_max``, every point of the same weight.

    The rays are even in the sine of the object-space angle, which for an aplanatic objective is
    even in area across the back aperture: the sampling of a wavefront map. The annulus of ring
    ``i`` (radius ``i / rings`` to ``(i + 1) / rings`` of the disc) holds ``3 (2 i + 1)`` rays,
    proportional to its area, each at the area-mean radius of the annulus and spread evenly in
    azimuth, so a mean over the points is a mean over the disc (a fit or an integral over the
    pupil needs this).

    Returns
    -------
    numpy.ndarray
        Shape (N, 2).
    """
    points = []
    for index in range(rings):
        radius = sine_max * math.sqrt((index**2 + (index + 1) ** 2) / 2.0) / rings
        count = 3 * (2 * index + 1)
        angles = 2.0 * np.pi * (np.arange(count) + 0.5 * (index % 2)) / count
        points.extend(zip(radius * np.cos(angles), radius * np.sin(angles)))
    return np.array(points)


def directions_from_sines(sines: np.ndarray) -> np.ndarray:
    """Unit directions (N, 3) from direction components (N, 2) (L, M)."""
    third = np.sqrt(1.0 - np.sum(sines**2, axis=1))
    return np.column_stack([sines, third])


def plane_opd_mm(
    path_mm: np.ndarray,
    positions_mm: np.ndarray,
    directions: np.ndarray,
    reference_index: int,
) -> np.ndarray:
    """Optical path difference of rays leaving a collimated beam, against a plane wave.

    The plane is normal to the reference ray (the chief ray) and passes through its exit point;
    each ray's path is carried on, along its own line, to that plane. The OPD is the path to the
    plane minus the reference ray's (mm). It is the same formula as
    ``AplanaticObjective.opd_mm`` for the infinite conjugate, so a real objective and the
    virtual one are measured alike.

    Parameters
    ----------
    path_mm : numpy.ndarray
        (N,) optical path from each ray's start to its exit point.
    positions_mm, directions : numpy.ndarray
        (N, 3) exit points and unit directions.
    reference_index : int
        Index of the reference ray.
    """
    origin, reference = positions_mm[reference_index], directions[reference_index]
    to_plane = ((origin - positions_mm) @ reference) / (directions @ reference)
    return path_mm + to_plane - (path_mm[reference_index])


def rms_waves_after_fit(
    opd_mm: np.ndarray, positions_mm: np.ndarray, wavelength_um: float, remove_defocus: bool = False
) -> float:
    """RMS wavefront (waves) after a least-squares fit of piston and tilt (and defocus).

    Piston and tilt only move the image; defocus (``x^2 + y^2``) is removed to give the figure at
    best focus. The rays are an even-area grid, so each counts the same.

    Parameters
    ----------
    opd_mm : numpy.ndarray
        (N,) OPD of the accepted rays only.
    positions_mm : numpy.ndarray
        (N, 2 or 3) their exit positions (the first two columns are used).
    wavelength_um : float
    remove_defocus : bool
    """
    x, y = positions_mm[:, 0], positions_mm[:, 1]
    columns = [np.ones_like(x), x, y]
    if remove_defocus:
        columns.append(x**2 + y**2)
    design = np.column_stack(columns)
    coefficients, *_ = np.linalg.lstsq(design, opd_mm, rcond=None)
    residual = opd_mm - design @ coefficients
    return float(np.sqrt(np.mean(residual**2)) / (wavelength_um * 1e-3))


def write_result(name: str, data: dict) -> Path:
    """Write ``results/<name>.json`` (sorted keys, indented). No date or revision is stored, so
    that running again gives the same bytes when nothing changed; the commit history dates it."""
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{name}.json"
    path.write_text(json.dumps(_plain(data), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return path


def read_result(name: str) -> dict:
    """Read ``results/<name>.json``."""
    return json.loads((RESULTS_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _plain(value):
    """Plain JSON data from numpy values (NaN and infinity become None)."""
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, np.ndarray):
        return _plain(value.tolist())
    if isinstance(value, (np.floating, float)):
        value = float(value)
        return value if math.isfinite(value) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value
