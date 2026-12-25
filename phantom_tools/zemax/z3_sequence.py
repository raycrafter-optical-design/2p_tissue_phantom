"""Which place of the collection path each Z3 ray reaches: the sequential test, on NSC ray paths.

RayCrafter traces the objective and the collection path sequentially: a ray reaches a place if it
meets every surface up to the place's last one, in order, each inside its clear semi-diameter
(``scattered_collection``: "still going after" each element). OpticStudio's non-sequential trace has
no such rule: a ray that misses a lens goes on through the air beside it. So the Z3 scene has no
stops at all, and the rule is applied here to each ray's path, read from the ZRD:

1. The ray starts at its first segment that ends on the objective's front face (surface 0), going
   up, inside its clear semi-diameter: the OFA. Everything before (the tissue, the coverslip, the
   water) is Stage A's business and is not looked at.
2. Each following **face** must be the end of the ray's next segment: on the face's sphere (within
   ``Z_TOLERANCE_MM``) and inside its clear semi-diameter. A segment that still ends on the face
   before, within ``Z_TOLERANCE_MM`` of the point where the ray met it (a touching face recorded
   twice; the ZRD may store the two ends in single precision), is skipped.
3. A **plane** (an aperture, the image plane, the detector) has no object: the ray's crossing is
   found from the segment that spans it (its end must be at or beyond the plane), and its radius
   there is tested (x and y separately, for the square photocathode). If that segment ends on the
   plane (the photocathode), it is used up, unless the next surface is another plane at the same z
   (the detector's opening on the image plane).
4. The first surface that fails stops the ray: it is "lost at" that surface.

A ray's ``progress`` is the number of surfaces it met; it reaches the place that ends at surface
``i`` if ``progress > i``. Its power is that of its segment at the OFA (no_fresnel mode: nothing is
split or absorbed after that). Total internal reflection, a lens edge or a ray going back down all
break the sequence, as they stop a ray in RayCrafter.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from phantom_tools.zemax.z3_layout import sag_mm

Z_TOLERANCE_MM = 1e-4  # a segment end within this of a face's sphere is on the face
RADIUS_TOLERANCE_MM = 1e-6  # on the edge of a clear semi-diameter counts as inside


@dataclass(frozen=True)
class Surface:
    """One surface of the sequential design (from ``geometry.json``)."""

    kind: str  # "face" or "plane"
    z_mm: float  # the vertex
    radius_mm: float | None  # None: flat
    semi_aperture_mm: float | None  # None: no limit
    element: str = ""
    half_width_mm: float | None = None  # a rectangular opening instead: along x
    half_height_mm: float | None = None  # and along y

    @classmethod
    def from_dict(cls, entry: dict) -> Surface:
        """From a ``geometry.json`` surface."""
        return cls(
            entry["kind"],
            float(entry["z_mm"]),
            entry["radius_mm"],
            entry["semi_aperture_mm"],
            entry.get("element", ""),
            entry.get("half_width_mm"),
            entry.get("half_height_mm"),
        )


def surfaces_from(configuration: dict) -> list[Surface]:
    """A configuration's surfaces (``z3_layout.at_depth`` has already moved them)."""
    return [Surface.from_dict(entry) for entry in configuration["surfaces"]]


def _inside(surface: Surface, x: float, y: float) -> bool:
    if surface.half_width_mm is not None and surface.half_height_mm is not None:
        return (
            abs(x) <= surface.half_width_mm + RADIUS_TOLERANCE_MM
            and abs(y) <= surface.half_height_mm + RADIUS_TOLERANCE_MM
        )
    radius = math.hypot(x, y)
    return surface.semi_aperture_mm is None or radius <= surface.semi_aperture_mm + (
        RADIUS_TOLERANCE_MM
    )


def on_face(surface: Surface, x: float, y: float, z: float) -> bool:
    """Whether the point is on the face, inside its clear semi-diameter."""
    radius = math.hypot(x, y)
    if not _inside(surface, x, y):
        return False
    if surface.radius_mm is not None and radius > abs(surface.radius_mm):
        return False
    return abs(z - (surface.z_mm + float(sag_mm(surface.radius_mm, radius)))) <= Z_TOLERANCE_MM


@dataclass
class RayPath:
    """One ray's segments after the sample, in order (each segment's end and direction)."""

    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    L: np.ndarray
    M: np.ndarray
    N: np.ndarray
    intensity: np.ndarray


@dataclass
class Progress:
    """How far one ray got, its power, and where it crossed the OFA and the OBA."""

    progress: int = 0
    power: float = 0.0
    crossings: dict[int, tuple[float, float, float, float, float]] = field(default_factory=dict)


def follow(path: RayPath, surfaces: list[Surface], record: tuple[int, ...] = ()) -> Progress:
    """Apply the sequential test to one ray (see the module notes).

    Parameters
    ----------
    record : tuple of int
        Surfaces whose crossing (x, y, L, M, N) is kept, e.g. the OFA and the OBA.
    """
    count = path.z.size
    first = surfaces[0]
    k = 0
    while k < count:
        if path.N[k] > 0 and on_face(first, path.x[k], path.y[k], path.z[k]):
            break
        k += 1
    if k == count:
        return Progress()
    result = Progress(progress=1, power=float(path.intensity[k]))
    if 0 in record:
        result.crossings[0] = (path.x[k], path.y[k], path.L[k], path.M[k], path.N[k])
    position = (path.x[k], path.y[k], path.z[k])
    last_face = first
    k += 1
    for number in range(1, len(surfaces)):
        surface = surfaces[number]
        # a touching face recorded twice: still on the face before, at the same point within the
        # tolerance (a plane keeps its segment)
        while (
            surface.kind == "face"
            and k < count
            and abs(path.x[k] - position[0]) <= Z_TOLERANCE_MM
            and abs(path.y[k] - position[1]) <= Z_TOLERANCE_MM
            and abs(path.z[k] - position[2]) <= Z_TOLERANCE_MM
            and on_face(last_face, path.x[k], path.y[k], path.z[k])
        ):
            k += 1
        if k >= count:
            return result
        if surface.kind == "face":
            if not on_face(surface, path.x[k], path.y[k], path.z[k]):
                return result
            position = (path.x[k], path.y[k], path.z[k])
            last_face = surface
            if number in record:  # the direction after the face is the next segment's
                after = k + 1 < count
                result.crossings[number] = (
                    path.x[k],
                    path.y[k],
                    path.L[k + 1] if after else math.nan,
                    path.M[k + 1] if after else math.nan,
                    path.N[k + 1] if after else math.nan,
                )
            k += 1
        else:
            direction_z = path.N[k]
            if direction_z <= 0 or path.z[k] < surface.z_mm - Z_TOLERANCE_MM:
                return result  # going back, or the segment ends before the plane
            run = (surface.z_mm - position[2]) / direction_z
            x = position[0] + run * path.L[k]
            y = position[1] + run * path.M[k]
            if not _inside(surface, x, y):
                return result
            if number in record:
                result.crossings[number] = (x, y, path.L[k], path.M[k], path.N[k])
            following = surfaces[number + 1] if number + 1 < len(surfaces) else None
            ends_here = abs(path.z[k] - surface.z_mm) <= Z_TOLERANCE_MM
            same_plane_next = (
                following is not None
                and following.kind == "plane"
                and abs(following.z_mm - surface.z_mm) <= Z_TOLERANCE_MM
            )
            position = (x, y, surface.z_mm)
            if ends_here and not same_plane_next:
                k += 1
        result.progress = number + 1
    return result


def split_rays(ray_index: np.ndarray) -> list[slice]:
    """The slices of consecutive rows that belong to one ray (rows are in ray order)."""
    if ray_index.size == 0:
        return []
    starts = np.flatnonzero(np.diff(ray_index)) + 1
    edges = np.concatenate(([0], starts, [ray_index.size]))
    return [slice(int(a), int(b)) for a, b in zip(edges[:-1], edges[1:])]


def square_detector_check(
    segment_ray: np.ndarray,
    hit_object: np.ndarray,
    progress: np.ndarray,
    surface_count: int,
    detector_object: int,
) -> dict[str, int]:
    """Whether Zemax's own square detector agrees, ray by ray, with the test on the paths.

    Only rays that reach the image plane in sequence are looked at (others may reach the detector
    beside the lenses, as the scene has no stops): those inside the square must end on the detector
    object, and those outside it must not.

    Parameters
    ----------
    segment_ray, hit_object : ndarray
        Every kept segment's ray number and the object it ends on, in ray order.
    progress : ndarray
        Each ray's progress (``follow_all``), in the same order.
    surface_count : int
        The number of surfaces; the last two are the image plane and the detector's opening.
    detector_object : int
        The square detector's number in the editor.
    """
    last_segments = [part.stop - 1 for part in split_rays(segment_ray)]
    on_object = np.asarray(hit_object)[last_segments] == detector_object
    in_square = progress == surface_count
    beside = progress == surface_count - 1
    return {
        "rays_in_the_square": int(in_square.sum()),
        "in_the_square_but_not_on_the_detector_object": int((in_square & ~on_object).sum()),
        "on_the_detector_object_but_not_in_the_square": int((beside & on_object).sum()),
    }


@dataclass
class SequenceResult:
    """Every saved ray's progress, power and crossings, as arrays (one row per ray)."""

    ray_index: np.ndarray
    progress: np.ndarray
    power: np.ndarray
    crossings: dict[int, np.ndarray]  # surface -> (rays, 5): x, y, L, M, N (NaN if not reached)


def follow_all(
    ray_index: np.ndarray,
    columns: dict[str, np.ndarray],
    surfaces: list[Surface],
    record: tuple[int, ...] = (),
) -> SequenceResult:
    """``follow`` every ray of a table of kept segments (columns x, y, z, L, M, N, intensity and,
    optionally, hit_object: a segment that left the scene (object 0) has no end, so it is taken to
    cross every plane ahead of it and to meet no face)."""
    slices = split_rays(ray_index)
    progress = np.zeros(len(slices), dtype=np.int32)
    power = np.zeros(len(slices))
    crossings = {number: np.full((len(slices), 5), np.nan) for number in record}
    names = ("x", "y", "z", "L", "M", "N", "intensity")
    arrays = [np.array(columns[name], dtype=float) for name in names]
    if "hit_object" in columns:
        arrays[2][np.asarray(columns["hit_object"]) == 0] = np.inf
    for row, part in enumerate(slices):
        path = RayPath(*(array[part] for array in arrays))
        found = follow(path, surfaces, record)
        progress[row], power[row] = found.progress, found.power
        for number, values in found.crossings.items():
            crossings[number][row] = values
    rays = np.asarray([ray_index[part.start] for part in slices], dtype=np.int64)
    return SequenceResult(rays, progress, power, crossings)


def place_fractions(
    progress: np.ndarray,
    power: np.ndarray,
    places: dict[str, int],
    launched_rays: int,
    source_power_w: float,
) -> dict[str, dict[str, float]]:
    """Each place's share of the emitted power, with its standard error.

    Every launched ray counts, including those not saved (they reached nothing). The error is
    that of the mean of the per-ray power over all ``launched_rays`` rays.
    """
    found = {}
    for place, last in places.items():
        reached = progress > last
        contribution = power[reached] / source_power_w * launched_rays  # per ray, in rays
        total = float(contribution.sum())
        squares = float((contribution**2).sum())
        mean = total / launched_rays
        variance = max(squares / launched_rays - mean**2, 0.0)
        found[place] = {
            "fraction_of_emitted": mean,
            "standard_error": math.sqrt(variance / max(launched_rays - 1, 1)),
            "rays": int(reached.sum()),
            "surface": int(last),
        }
    return found


def losses(progress: np.ndarray, power: np.ndarray, surfaces: list[Surface]) -> dict[str, float]:
    """Power lost at each surface after the OFA (by element name and surface number), in W."""
    found: dict[str, float] = {}
    started = progress > 0
    for number in np.unique(progress[started]):
        if number >= len(surfaces):
            continue
        surface = surfaces[int(number)]
        key = f"{int(number)}: {surface.element} ({surface.kind})"
        found[key] = float(power[started & (progress == number)].sum())
    return found
