"""Write ``zemax_runs/z3_end_to_end/geometry.json``: the WP5 designs as Z3's scene (issue #34).

Run on the Mac (it needs RayCrafter)::

    uv run python -m phantom_tools.zemax.z3_geometry                    # geometry.json
    uv run python -m phantom_tools.zemax.z3_geometry --cathode square   # geometry_square.json (#111)

Z3 must trace the same system as RayCrafter's WP5 reproduction, so nothing here is typed: every
surface, clear semi-diameter, glass index, aperture and the photocathode are read from the named
designs of ``reproduction/zinter_levene_2011.raycrafter`` (``reproduction/zinter_levene_design.py``),
which are in focus on the tissue top. For each configuration the file holds:

- ``lenses``: one OpticStudio Standard Lens per piece of glass (a cemented group is several, touching),
  with RayCrafter's index at 520 nm (the Zemax script gives each a model glass of that index), the
  clear semi-diameter of each face and an edge of the larger of the two;
- ``surfaces``: the sequential design from the objective's front face to the photocathode, in order,
  each with its vertex z, radius and clear semi-diameter (``kind`` "face" for a lens face, "plane"
  for an aperture, the image plane or the detector), and ``places``: which surface each place of
  Figs 6b and 6c ends at;
- ``photocathode``: the image plane and the detector's diameter, or the width (along x) and height
  (along y) of a square one, whose surface has ``half_width_mm`` and ``half_height_mm`` instead of a
  clear semi-diameter. RayCrafter's rectangular detector is centred on the axis with its sides along
  x and y (``raycrafter.core.detector.contains``), and so is this one.

The frame is Z1's: z = 0 at the tissue top (RayCrafter's coverslip front), +z towards the objective.
The refocus with depth (RayCrafter's ``refocus_mm``) is ``refocus_mm_per_mm_depth``.
``check_clearances`` refuses a scene in which two lenses would overlap (OpticStudio cannot trace
overlapping solids), taking each lens as a cylinder of its edge radius with flat rims.
"""

from __future__ import annotations

import argparse
import json
import math
from importlib.metadata import version
from pathlib import Path

import numpy as np

from phantom_tools.zemax import z3_layout as layout

WAVELENGTH_NM = 520.0
MIN_CLEARANCE_MM = 1e-6  # air between two separate lenses, at every radius both have


def _radius(value: float) -> float | None:
    """A radius for JSON: None for a flat face."""
    return None if value is None or math.isinf(value) else float(value)


def _detector(detector, image_z_mm: float) -> tuple[dict, dict]:
    """The detector's opening as the last surface, and the ``photocathode`` entry (from
    RayCrafter's ``Detector``)."""
    surface = {"kind": "plane", "element": "detector", "z_mm": image_z_mm, "radius_mm": None}
    # the shape decides: a rectangle may still carry the diameter of an earlier round detector
    if detector.shape.value == "round":
        surface["semi_aperture_mm"] = detector.diameter_mm / 2.0
        return surface, {"z_mm": image_z_mm, "diameter_mm": detector.diameter_mm}
    surface.update(
        semi_aperture_mm=None,
        half_width_mm=detector.width_mm / 2.0,
        half_height_mm=detector.height_mm / 2.0,
    )
    return surface, {
        "z_mm": image_z_mm,
        "width_mm": detector.width_mm,
        "height_mm": detector.height_mm,
    }


def _configuration(state, design_name: str, medium_index) -> dict:
    """One design as Z3's scene (see the module notes)."""
    from reproduction import reproduce_zinter_levene as reproduce  # noqa: PLC0415

    elements = state.elements
    coverslip = elements[0]
    if coverslip.window is None:
        raise ValueError(f"{design_name}: the first element is not the coverslip")
    offset = coverslip.z  # the tissue top
    lenses: list[dict] = []
    surfaces: list[dict] = []
    places: dict[str, int] = {}
    for index, element in enumerate(elements[1:], start=1):
        label = element.label
        place = next(
            (key for prefix, key in reproduce.PLACE_KEYS if label.startswith(prefix)), None
        )
        if hasattr(element, "diameter_mm"):  # an aperture: a plane, no object
            surfaces.append(
                {
                    "kind": "plane",
                    "element": label,
                    "z_mm": element.z - offset,
                    "radius_mm": None,
                    "semi_aperture_mm": element.diameter_mm / 2.0,
                }
            )
        else:
            if element.flipped:
                raise ValueError(f"{design_name}: {label} is flipped; not supported here")
            in_use = element.surfaces_in_use()
            semis = element.surface_semi_apertures_mm()
            vertex = element.z - offset
            for number, surface in enumerate(in_use):
                surfaces.append(
                    {
                        "kind": "face",
                        "element": label,
                        "z_mm": vertex,
                        "radius_mm": _radius(surface.radius),
                        "semi_aperture_mm": float(semis[number]),
                    }
                )
                if number < len(in_use) - 1:
                    material = surface.material_after
                    following = in_use[number + 1]
                    lenses.append(
                        {
                            "label": f"{label}: {material}",
                            "element": label,
                            "material": material,
                            "index": float(medium_index(material, WAVELENGTH_NM)),
                            "front_z_mm": vertex,
                            "radius_1_mm": _radius(surface.radius),
                            "radius_2_mm": _radius(following.radius),
                            "thickness_mm": float(surface.thickness_after),
                            "clear_1_mm": float(semis[number]),
                            "clear_2_mm": float(semis[number + 1]),
                            "edge_mm": float(max(semis[number], semis[number + 1])),
                        }
                    )
                vertex += surface.thickness_after
        if index == 1:
            places["OFA"] = 0  # the objective's front face
        if label == "Olympus back aperture":
            places["OBA"] = len(surfaces) - 1
        elif place is not None and not label.startswith("Olympus"):
            places[place] = len(surfaces) - 1
    image_z = state.image_z - offset
    surfaces.append(
        {"kind": "plane", "element": "image plane", "z_mm": image_z, "radius_mm": None,
         "semi_aperture_mm": state.image_semi_aperture_mm}
    )  # fmt: skip
    places["Image plane"] = len(surfaces) - 1
    detector_surface, photocathode = _detector(state.detector, image_z)
    surfaces.append(detector_surface)
    places["Detector"] = len(surfaces) - 1
    if "OBA" not in places:
        raise ValueError(f"{design_name}: no back aperture")
    water_gap = elements[1].z - coverslip.back_z
    return {
        "design": design_name,
        "coverslip_thickness_mm": coverslip.back_z - coverslip.z,
        "medium_after_coverslip": coverslip.medium_after,
        "water_gap_mm": water_gap,
        "lenses": lenses,
        "surfaces": surfaces,
        "places": places,
        "photocathode": photocathode,
    }


def build_geometry(cathode: str = layout.DEFAULT_CATHODE) -> dict:
    """Every configuration with this photocathode (``z3_layout``) from the WP5 project file."""
    from raycrafter import Bench  # noqa: PLC0415
    from raycrafter.core.media import medium_index  # noqa: PLC0415

    from reproduction import reproduce_zinter_levene as reproduce  # noqa: PLC0415
    from reproduction import zinter_levene_design as design  # noqa: PLC0415

    bench = Bench.from_project(design.PROJECT_FILE)
    configurations = {}
    refocus = None
    for key, name in layout.configurations_with(cathode).items():
        bench.choose_design(name)
        state = bench.state()
        configurations[key] = _configuration(state, name, medium_index)
        configurations[key]["paper_curve"] = next(
            c.paper_curve for c in design.CONFIGURATIONS if c.name == name
        )
        refocus = design.refocus_mm(state, 1000.0)
        check_clearances(configurations[key]["lenses"], name)
    return {
        "written_by": "phantom_tools/zemax/z3_geometry.py",
        "from_project": str(design.PROJECT_FILE.relative_to(layout.REPOSITORY_ROOT)),
        "raycrafter_version": version("raycrafter"),
        "raycrafter_pin": reproduce.raycrafter_pin(),
        "frame": "mm; z = 0 at the tissue top (RayCrafter's coverslip front), +z towards the "
        "objective; designs in focus on the tissue top",
        "wavelength_nm": WAVELENGTH_NM,
        "water_index": float(medium_index("WATER", WAVELENGTH_NM)),
        "coverslip_index": float(medium_index(design.COVERSLIP_MATERIAL, WAVELENGTH_NM)),
        "refocus_mm_per_mm_depth": refocus,
        "refocus_rule": "depth x n_water / n_tissue towards the sample (in focus on the emitter, "
        "Rob's decision of 2026-12-07)",
        "configurations": configurations,
    }


def _front_boundary(lens: dict, r_mm: np.ndarray) -> np.ndarray:
    """z of a lens's front, out to its edge: the face to its clear radius, then a flat rim."""
    clear = lens["clear_1_mm"]
    return lens["front_z_mm"] + layout.sag_mm(lens["radius_1_mm"], np.minimum(r_mm, clear))


def _back_boundary(lens: dict, r_mm: np.ndarray) -> np.ndarray:
    """z of a lens's back, out to its edge."""
    clear = lens["clear_2_mm"]
    vertex = lens["front_z_mm"] + lens["thickness_mm"]
    return vertex + layout.sag_mm(lens["radius_2_mm"], np.minimum(r_mm, clear))


def check_clearances(lenses: list[dict], name: str = "") -> dict:
    """Refuse lenses that would overlap or have no glass at their edge.

    Each lens is taken as OpticStudio would build it at worst: both faces out to their clear
    radius, flat rims out to the edge radius, and a cylinder at the edge. Two lenses touch where one
    is cemented to the next (the same face); anywhere else the air between them must be at least
    MIN_CLEARANCE_MM at every radius both reach.

    Returns
    -------
    dict
        The thinnest glass and the narrowest air gap found (mm).

    Raises
    ------
    ValueError
        Naming the lens or the pair.
    """
    thinnest, narrowest = math.inf, math.inf
    for lens in lenses:
        r = np.linspace(0.0, lens["edge_mm"], 2001)
        glass = _back_boundary(lens, r) - _front_boundary(lens, r)
        thinnest = min(thinnest, float(glass.min()))
        if glass.min() <= 0:
            raise ValueError(
                f"{name}: {lens['label']} has no glass at r = {r[glass.argmin()]:g} mm"
            )
    ordered = sorted(lenses, key=lambda lens: lens["front_z_mm"])
    for first, second in zip(ordered, ordered[1:]):
        back_vertex = first["front_z_mm"] + first["thickness_mm"]
        cemented = abs(second["front_z_mm"] - back_vertex) < 1e-9 and (
            first["radius_2_mm"] == second["radius_1_mm"]
        )
        if cemented:
            continue
        r = np.linspace(0.0, min(first["edge_mm"], second["edge_mm"]), 2001)
        air = _front_boundary(second, r) - _back_boundary(first, r)
        narrowest = min(narrowest, float(air.min()))
        if air.min() < MIN_CLEARANCE_MM:
            raise ValueError(
                f"{name}: {first['label']} and {second['label']} overlap "
                f"(air {air.min():.4g} mm at r = {r[air.argmin()]:g} mm)"
            )
    return {"thinnest_glass_mm": thinnest, "narrowest_air_mm": narrowest}


def write_geometry(path: Path | None = None, cathode: str = layout.DEFAULT_CATHODE) -> Path:
    """Build and write the geometry of a photocathode; return its path (default: its own file)."""
    path = path or layout.geometry_file(cathode)
    geometry = build_geometry(cathode)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(geometry, indent=1) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cathode", choices=layout.CATHODES, default=layout.DEFAULT_CATHODE)
    print(write_geometry(cathode=parser.parse_args().cathode))
