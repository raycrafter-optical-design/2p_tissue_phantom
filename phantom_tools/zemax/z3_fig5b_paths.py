"""How Z3's off-path rays got through the objective (issue #100, review of PR #103).

A ray on the imaging path meets the clear part of every lens face in order. Each piece of glass in
the Z3 scene is a Standard Lens: a face's sphere ends at its clear radius, a **flat glass annulus**
goes on from there to the lens's edge radius, and a **polished cylinder** joins the two faces. All
of it is clear glass. The edge radius (the larger of the two clear radii) and the clear radii are
this repository's choices, not the patent's, so the light that uses them is a property of our model.

``classify`` finds, from each ray's lens hits between the front lens and the OBA's plane, the first
thing it does that an imaged ray does not, and whether it ever does each of them:

- ``annulus``: it meets a flat annulus (and passes it or is reflected there);
- ``edge``: it is totally reflected at a lens's cylinder, from inside;
- ``beside``: it crosses a lens's cylinder, or reaches an element without touching the one between:
  it travels in the air beside a lens, where a barrel would be;
- ``other``: none of these (for example a total reflection at the clear part of a face).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from phantom_tools.zemax.z3_layout import sag_mm

TOLERANCE_MM = 1e-5  # of a hit on a face or rim; every hit in Z3's files is on one within this
ANNULUS, EDGE, BESIDE, OTHER = "annulus", "edge", "beside", "other"
NO_SURFACE = -1


@dataclass
class RimHits:
    """What each lens hit was: one row per hit."""

    annulus_surface: np.ndarray  # the surface whose flat annulus was hit, or NO_SURFACE
    on_edge: np.ndarray  # on the lens's cylinder
    unknown: np.ndarray  # on no part of its lens: the classifier missed something


@dataclass
class PathEvents:
    """One row per ray: its first event, and which it ever had."""

    first: np.ndarray  # ANNULUS, EDGE, BESIDE or OTHER
    first_surface: np.ndarray  # the annulus's surface, or NO_SURFACE
    first_element: np.ndarray  # index of the element of the first event, or NO_SURFACE
    ever_annulus: np.ndarray
    ever_cylinder: np.ndarray  # reflected at a cylinder or through it
    ever_beside: np.ndarray
    annulus_passed: dict[int, np.ndarray]  # surface -> which rays ever met its annulus


def surface_number(surfaces: list[dict], z_mm: float) -> int:
    """The sequential face with this vertex (a cemented face is one surface of two lenses)."""
    return next(
        number
        for number, surface in enumerate(surfaces)
        if surface["kind"] == "face" and abs(surface["z_mm"] - z_mm) < 1e-6
    )


def rim_hits(
    lens_index: np.ndarray,
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    lenses: list[dict],
    surfaces: list[dict],
) -> RimHits:
    """Which hits are on a flat annulus or a cylinder, from their positions (``lens_index`` counts
    ``lenses``). A lens whose edge is at a face's clear radius has no annulus there."""
    radius = np.hypot(x, y)
    annulus = np.full(z.size, NO_SURFACE, dtype=int)
    on_edge = np.zeros(z.size, dtype=bool)
    on_clear = np.zeros(z.size, dtype=bool)
    for index, lens in enumerate(lenses):
        mine = lens_index == index
        front, back = lens["front_z_mm"], lens["front_z_mm"] + lens["thickness_mm"]
        flat = np.zeros(z.size, dtype=bool)
        for vertex, curvature_radius, clear in (
            (front, lens["radius_1_mm"], lens["clear_1_mm"]),
            (back, lens["radius_2_mm"], lens["clear_2_mm"]),
        ):
            plane = vertex + float(sag_mm(curvature_radius, clear))
            here = (
                mine
                & (radius > clear + TOLERANCE_MM)
                & (radius <= lens["edge_mm"] + TOLERANCE_MM)
                & (np.abs(z - plane) <= TOLERANCE_MM)
            )
            annulus[here] = surface_number(surfaces, vertex)
            flat |= here
        clear_face = mine & _on_clear_face(lens, radius, z)
        on_clear |= clear_face
        on_edge |= mine & ~flat & ~clear_face & (np.abs(radius - lens["edge_mm"]) <= TOLERANCE_MM)
    return RimHits(annulus, on_edge, ~on_clear & ~on_edge & (annulus == NO_SURFACE))


def _on_clear_face(lens: dict, radius: np.ndarray, z: np.ndarray) -> np.ndarray:
    """On either face's sphere, inside its clear radius."""
    found = np.zeros(z.size, dtype=bool)
    for vertex, curvature_radius, clear in (
        (lens["front_z_mm"], lens["radius_1_mm"], lens["clear_1_mm"]),
        (lens["front_z_mm"] + lens["thickness_mm"], lens["radius_2_mm"], lens["clear_2_mm"]),
    ):
        inside = radius <= clear + TOLERANCE_MM
        sag = sag_mm(curvature_radius, np.minimum(radius, clear))
        found |= inside & (np.abs(z - vertex - sag) <= TOLERANCE_MM)
    return found


def classify(
    segments: dict[str, np.ndarray],
    ray_number: np.ndarray,
    crossing_row: np.ndarray,
    lenses: list[dict],
    surfaces: list[dict],
    first_lens_object: int,
) -> PathEvents:
    """The events of the rays ``ray_number`` (sorted), each followed up to ``crossing_row``, its
    segment that crosses the OBA's plane. ``lenses`` are the objective's, in the scene's order,
    the first being object ``first_lens_object``."""
    rays = ray_number.size
    last_object = first_lens_object + len(lenses)
    row = np.flatnonzero(
        (segments["hit_object"] >= first_lens_object) & (segments["hit_object"] < last_object)
    )
    place = np.minimum(np.searchsorted(ray_number, segments["ray_number"][row]), rays - 1)
    wanted = (ray_number[place] == segments["ray_number"][row]) & (row < crossing_row[place])
    row, place = row[wanted], place[wanted]

    lens = segments["hit_object"][row] - first_lens_object
    x, y, z = (segments[name][row].astype(float) for name in "xyz")
    hits = rim_hits(lens, x, y, z, lenses, surfaces)
    if hits.unknown.any():
        raise RuntimeError(f"{int(hits.unknown.sum())} lens hits are on no face or rim")

    # at a cylinder: does the ray keep its radial direction (through) or turn back (reflected)?
    before = x * segments["L"][row] + y * segments["M"][row]
    after = x * segments["L"][row + 1] + y * segments["M"][row + 1]
    reflected = before * after < 0

    names = list(dict.fromkeys(each["element"] for each in lenses))
    element = np.array([names.index(each["element"]) for each in lenses])[lens]
    starts_ray = np.concatenate(([True], place[1:] != place[:-1]))
    element_before = np.where(starts_ray, 0, np.concatenate(([0], element[:-1])))
    skipped = np.abs(element - element_before) > 1

    is_beside = skipped | (hits.on_edge & ~reflected)
    is_annulus = hits.annulus_surface != NO_SURFACE
    is_edge = hits.on_edge & reflected

    def ever(which: np.ndarray) -> np.ndarray:
        return np.bincount(place[which], minlength=rays) > 0

    # past the last element without touching it
    last_element = np.zeros(rays, dtype=int)
    ends_ray = np.concatenate((place[1:] != place[:-1], [True]))
    last_element[place[ends_ray]] = element[ends_ray]
    missed_last = last_element < len(names) - 1

    first = np.full(rays, OTHER, dtype=object)
    first_surface = np.full(rays, NO_SURFACE)
    first_element = np.full(rays, NO_SURFACE)
    first[missed_last] = BESIDE
    first_element[missed_last] = len(names) - 1
    event = np.flatnonzero(is_beside | is_annulus | is_edge)
    ray, where = np.unique(place[event], return_index=True)
    event = event[where]
    first[ray] = np.select(
        [is_beside[event], is_annulus[event]], [BESIDE, ANNULUS], default=EDGE
    )  # an element skipped comes before whatever the ray then hits
    first_surface[ray] = np.where(is_beside[event], NO_SURFACE, hits.annulus_surface[event])
    first_element[ray] = element[event]
    return PathEvents(
        first,
        first_surface,
        first_element,
        ever(is_annulus),
        ever(hits.on_edge),
        ever(is_beside) | missed_last,
        {
            int(number): ever(hits.annulus_surface == number)
            for number in np.unique(hits.annulus_surface[is_annulus])
        },
    )


def surface_label(number: int, surfaces: list[dict]) -> str:
    """ "Olympus L8 face 3 of 3", counting the faces of the element from the sample."""
    element = surfaces[number]["element"]
    faces = [n for n, each in enumerate(surfaces) if each["element"] == element]
    return f"{element} face {faces.index(number) + 1} of {len(faces)}"
