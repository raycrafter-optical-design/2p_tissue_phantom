"""Z2 inputs: RayCrafter's scattered rays, each design's ``.zmx``, and RayCrafter's fate of each ray.

Run on the Mac with RayCrafter pinned as in ``pyproject.toml`` (issue #33)::

    uv run python -m phantom_tools.zemax.z2_make_inputs \\
        --project paraxial_design1=<path to>/paraxial_collection.raycrafter

For each design of ``z2_layout.DESIGNS`` it writes, in ``zemax_runs/z2_sequential/inputs/<key>/``:

- ``design.zmx``: RayCrafter's ``save_zmx`` of the design, unchanged. Its surfaces are numbered as
  RayCrafter's optical system (checked: the same count and the same gaps);
- ``rays.npz``: the rays Zemax traces, on the source plane (Zemax's object surface, surface 0):
  ``ray_id``, ``x``, ``y``, ``z`` (0: on that surface), ``L``, ``M``, ``N``, in mm, in the source
  gap's medium. They are RayCrafter's own launched rays (``scattered_collection._launched``):
  Stage A's escaped photons refracted into the source gap and stepped back to the source plane;
- ``raycrafter_fates.npz``: for every escaped photon, RayCrafter's place (``z2_layout``) from
  ``scattered_collection.objective_trace`` and ``collection._behind_objective`` (its
  ``lost_at``), and as a diagnostic the first surface each ray is lost at and where it meets the
  image surface, from a surface-by-surface trace of the whole design;
- ``manifest.json``: the settings, the surface-to-element map, each surface's index at the
  wavelength (for Zemax to read back), the detector and the counts by place.

The places are RayCrafter's analysis composed from its own functions, some of them private
(``_launched``, ``_numbered``, ``_behind_objective``, ``_ObjectiveRays``): nothing is
reimplemented here. If RayCrafter renames them, this script fails loudly.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import re
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
from optiland.rays import RealRays
from raycrafter import Bench
from raycrafter.core import collection
from raycrafter.core import scattered_collection as scattered
from raycrafter.core.field_launch import local_z, transmitted
from raycrafter.core.model_glass import model_glass_index
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom
from raycrafter.core.zmx_export import save_zmx

from phantom_tools.paper import load_setup
from phantom_tools.zemax import z2_layout as layout

PHOTONS = 65_536  # emitted per design (one Stage A run, a power of two for Sobol)
SEED = 17  # RayCrafter's own first seed (scattered_collection.SEED)
DEPTH_UM = 400.0  # emitter's top face; deep enough that most light has scattered
SCATTERING_LENGTH_UM = 97.90  # the paper's "100 µm"
GAP_TOLERANCE_MM = 1e-9  # .zmx gaps against RayCrafter's optical system
NOT_LAUNCHED = -2  # first_lost_surface of a photon with no refracted ray into the source gap
REACHED = -1  # first_lost_surface of a ray still going at the image surface
PIN_PATTERN = r"raycrafter\.git@([0-9a-f]{40})"
# A model glass that Zemax can stand in for a glass it lacks (``z2_sequential_trace --glass``):
# its nd is solved so that the model-glass formula gives RayCrafter's index at the wavelength.
FALLBACK_ABBE = 64.0  # any value: only the index at the one wavelength matters
FALLBACK_INDEX_TOLERANCE = 1e-12


def phantom_at(wavelength_nm: float) -> TissuePhantom:
    """The paper's l_s 97.90 µm phantom (``paper/zinter_levene_2011_setup.json``), at the design's
    wavelength, so that the rays are traced at the wavelength the ``.zmx`` has."""
    carlo = load_setup()["monte_carlo"]
    return TissuePhantom(
        f"Zinter 2011 l_s {SCATTERING_LENGTH_UM:g}",
        SCATTERING_LENGTH_UM,
        carlo["emission_anisotropy_g"]["value"],
        carlo["medium_index"]["value"],
        box_mm=tuple(carlo["scattering_volume_mm"]["value"]),
        wavelength_nm=wavelength_nm,
    )


def emitter_for(design: layout.Z2Design, state: Any) -> Emitter:
    """The paper's 100 x 100 x 1 µm box, or a 1 µm disc of the design's field radius."""
    if design.emitter_shape == "box":
        size = load_setup()["monte_carlo"]["emitter_size_um"]["value"]
        return Emitter(
            "box", size_x_um=size[0], size_y_um=size[1], thickness_um=size[2], depth_um=DEPTH_UM
        )
    radius_mm = collection.object_radius_mm(state)
    return Emitter("disc", radius_um=1000.0 * radius_mm, thickness_um=1.0, depth_um=DEPTH_UM)


def design_wavelength_nm(state: Any) -> float:
    """The one wavelength of the design's fields (the ``.zmx``'s primary wavelength)."""
    wavelengths = {field.wavelength_nm for field in state.fields}
    if len(wavelengths) != 1:
        raise ValueError(f"expected one field wavelength, found {sorted(wavelengths)}")
    return float(wavelengths.pop())


def zmx_gaps_mm(text: str) -> list[float]:
    """Each surface's ``DISZ`` in a ``.zmx`` (mm; INFINITY as inf), in surface order."""
    gaps: list[float] = []
    for line in text.split("\n"):
        if line.startswith("SURF "):
            gaps.append(math.nan)
        elif line.strip().startswith("DISZ ") and gaps:
            value = line.split()[1]
            gaps[-1] = math.inf if value.upper() == "INFINITY" else float(value)
    return gaps


def check_zmx_numbering(text: str, optic: Any) -> None:
    """Stop unless the ``.zmx`` has RayCrafter's surfaces, numbered the same, with the same gaps.

    ``save_zmx`` adds a stop surface at the source plane for beams; Z2's designs have object
    points, so it must not have.
    """
    surfaces = optic.surfaces.surfaces
    gaps = zmx_gaps_mm(text)
    if len(gaps) != len(surfaces):
        raise ValueError(f".zmx has {len(gaps)} surfaces, RayCrafter's system {len(surfaces)}")
    positions = [float(surface.geometry.cs.z) for surface in surfaces]
    for number in range(len(surfaces) - 1):
        ours = positions[number + 1] - positions[number]
        if abs(gaps[number] - ours) > GAP_TOLERANCE_MM * max(1.0, abs(ours)):
            raise ValueError(f"surface {number}: .zmx gap {gaps[number]} mm, RayCrafter {ours} mm")


def matched_model_glass(index: float, wavelength_um: float) -> dict[str, float]:
    """The model glass (nd, Vd FALLBACK_ABBE, dPgF 0) whose index at ``wavelength_um`` is
    ``index``, by Zemax's model-glass formula as RayCrafter has it (``model_glass_index``)."""
    nd = index
    for _ in range(50):
        at_wavelength = float(np.ravel(model_glass_index(nd, FALLBACK_ABBE, 0.0, wavelength_um))[0])
        slope = (
            float(np.ravel(model_glass_index(nd + 1e-6, FALLBACK_ABBE, 0.0, wavelength_um))[0])
            - at_wavelength
        ) / 1e-6
        if abs(at_wavelength - index) < FALLBACK_INDEX_TOLERANCE:
            break
        nd -= (at_wavelength - index) / slope
    return {"nd": nd, "vd": FALLBACK_ABBE, "dpgf": 0.0}


def surface_owners(state: Any) -> dict[int, int]:
    """The index of the element each surface belongs to, by surface number."""
    owners = {}
    for index in range(len(state.elements)):
        first, last = state.surface_range(index)
        owners.update({number: index for number in range(first, last + 1)})
    return owners


def behind_place(lost_at: str, delivered: bool, state: Any) -> str:
    """A ``collection._behind_objective`` ``lost_at`` as a Z2 place."""
    if lost_at == "":
        return layout.DETECTOR if delivered else "unexplained (not lost, not delivered)"
    if lost_at in (collection.MISSED_IMAGE, collection.OUTSIDE_IMAGE_OPENING):
        return layout.IMAGE_PLANE
    if lost_at == collection.BESIDE_DETECTOR:
        return layout.BESIDE_DETECTOR
    label = scattered._LABEL_PREFIX
    if lost_at.startswith(label):
        number, _, rest = lost_at[len(label) :].partition(" ")
        place = layout.element_place(int(number), state.elements[int(number)].name)
        return f"{place} {rest}" if rest else place
    raise ValueError(f"unknown lost_at {lost_at!r}")


def raycrafter_places(
    state: Any, phantom: TissuePhantom, emitter: Emitter, photons: int, seed: int
):
    """RayCrafter's place of every escaped photon, and the run it came from.

    Returns
    -------
    (places, trace) : (ndarray of str, scattered_collection.ObjectiveTrace)
    """
    trace = scattered.objective_trace(state, phantom, emitter, photons, seed)
    count = trace.escaped.x_mm.size
    places = np.full(count, "", dtype=object)
    places[trace.totally_reflected] = layout.TIR_IN_FRONT
    places[(places == "") & trace.stopped] = layout.WINDOW_RIM
    places[(places == "") & ~trace.at_front] = layout.OBJECTIVE_FRONT
    places[(places == "") & ~trace.collected] = layout.INSIDE_OBJECTIVE

    # The collected rays, on behind the objective, as ``scattered_collection._traced_replicate``
    # and ``_depth_collection`` do it (their frame: the objective's system, shifted to the design's)
    objective = collection.objective_only(state)
    objective_optic = build_optic(objective)
    collected = trace.collected
    z_shift_mm = local_z(objective, objective_optic, 0.0)
    leaving = collection._ObjectiveRays(
        point_x_mm=np.empty(0),
        point_y_mm=np.empty(0),
        rays={
            name: np.array(getattr(trace.rays, name), dtype=float)[collected]
            - (z_shift_mm if name == "z" else 0.0)
            for name in collection.RAY_NAMES
        },
        collected=np.ones(int(collected.sum()), dtype=bool),
        angle_deg=np.zeros(int(collected.sum())),
    )
    behind = collection._behind_objective(scattered._numbered(state), build_optic(state), leaving)
    places[collected] = [
        behind_place(str(lost), bool(delivered), state)
        for lost, delivered in zip(behind.lost_at, behind.delivered)
    ]
    return places.astype(str), trace


def launched_rays(state: Any, optic: Any, phantom: TissuePhantom, escaped: Any) -> RealRays:
    """RayCrafter's rays on the source plane for the escaped photons, in ``optic``'s frame."""
    top = scattered.tissue_top(state, optic, phantom.wavelength_nm, phantom.refractive_index)
    return scattered._launched(
        state, optic, escaped, top, phantom.refractive_index, phantom.wavelength_nm / 1000.0
    )


def surface_by_surface(optic: Any, rays: RealRays) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Trace through every surface; the first surface each ray is lost at (REACHED if none,
    NOT_LAUNCHED if it had no intensity to start with) and its x, y, L, M at the image surface."""
    first_lost = np.where(transmitted(rays), REACHED, NOT_LAUNCHED)
    going = first_lost == REACHED
    for number, surface in enumerate(optic.surfaces.surfaces):
        surface.trace(rays, record=False)
        still = going & transmitted(rays)
        first_lost[going & ~still] = number
        going = still
    at_image = {
        name: np.where(going, np.asarray(getattr(rays, name), dtype=float), np.nan)
        for name in ("x", "y", "L", "M")
    }
    return first_lost, at_image


def file_hash(path: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raycrafter_pin() -> str:
    """The RayCrafter commit ``pyproject.toml`` pins."""
    text = (layout.REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    found = re.search(PIN_PATTERN, text)
    return found.group(1) if found else "unknown"


def make_design_inputs(
    design: layout.Z2Design,
    project: Path,
    photons: int = PHOTONS,
    seed: int = SEED,
    root: Path = layout.Z2_FOLDER,
) -> dict[str, Any]:
    """Write a design's input files; return its manifest."""
    bench = Bench.from_project(str(project))
    bench.choose_design(design.design_name)
    state = bench.state()
    if not any(element.is_back_aperture for element in state.elements):
        raise ValueError(f"{design.key}: no back aperture is marked")
    if any(getattr(element, "is_black_box", False) for element in state.elements):
        raise ValueError(f"{design.key}: has a black box (Cousa is not in Z2 yet)")
    wavelength_nm = design_wavelength_nm(state)
    phantom = phantom_at(wavelength_nm)
    reason = scattered.phantom_unavailable_reason(state, phantom)
    if reason:
        raise ValueError(f"{design.key}: {reason}")
    emitter = emitter_for(design, state)

    folder = layout.inputs_folder(design.key, root)
    folder.mkdir(parents=True, exist_ok=True)
    zmx_path = folder / layout.ZMX_NAME
    save_zmx(state, str(zmx_path))
    optic = build_optic(state)
    check_zmx_numbering(zmx_path.read_text(encoding="utf-8"), optic)

    places, trace = raycrafter_places(state, phantom, emitter, photons, seed)
    rays = launched_rays(state, optic, phantom, trace.escaped)
    launched = transmitted(rays)
    object_z_mm = float(optic.surfaces.surfaces[0].geometry.cs.z)
    values = {
        name: np.array(getattr(rays, name), dtype=float) for name in ("x", "y", "z", "L", "M", "N")
    }
    ray_id = np.flatnonzero(launched)
    np.savez_compressed(
        folder / layout.RAYS_NAME,
        ray_id=ray_id,
        x=values["x"][launched],
        y=values["y"][launched],
        z=values["z"][launched] - object_z_mm,  # in Zemax's object surface's own frame
        L=values["L"][launched],
        M=values["M"][launched],
        N=values["N"][launched],
    )
    first_lost, at_image = surface_by_surface(optic, rays)
    np.savez_compressed(
        folder / layout.RAYCRAFTER_NAME,
        ray_id=np.arange(places.size),
        place=places,
        first_lost_surface=first_lost,
        image_x=at_image["x"],
        image_y=at_image["y"],
        image_L=at_image["L"],
        image_M=at_image["M"],
    )

    owners = surface_owners(state)
    surfaces = optic.surfaces.surfaces
    wavelength_um = wavelength_nm / 1000.0
    surface_rows = []
    for number, surface in enumerate(surfaces):
        index = owners.get(number)
        index_after = float(np.ravel(surface.material_post.n(wavelength_um))[0])
        surface_rows.append(
            {
                "number": number,
                "element_index": index,
                "element_name": None if index is None else state.elements[index].name,
                "index_after": index_after,
                "model_glass_fallback": None
                if index_after == 1.0
                else matched_model_glass(index_after, wavelength_um),
            }
        )
    front_element = scattered.objective_front_element(state)
    names, counts = np.unique(places, return_counts=True)
    manifest = {
        "design_key": design.key,
        "design_name": design.design_name,
        "project_file": project.name,
        "project_sha256": file_hash(project),
        "raycrafter_version": version("raycrafter"),
        "raycrafter_pin": raycrafter_pin(),
        "real_lenses": design.real_lenses,
        "phantom": dataclasses.asdict(phantom),
        "emitter": dataclasses.asdict(emitter),
        "photons_emitted": int(trace.escaped.emitted),
        "seed": seed,
        "escaped": int(places.size),
        "launched": int(ray_id.size),
        "wavelength_um": wavelength_um,
        "start_surface": 0,
        "object_gap_mm": float(surfaces[1].geometry.cs.z) - object_z_mm,
        "front_surface": state.surface_range(front_element)[0],
        "objective_last_surface": collection.objective_last_surface(state),
        "image_surface": len(surfaces) - 1,
        "surfaces": surface_rows,
        "elements": [element.name for element in state.elements],
        "detector": None if state.detector is None else dataclasses.asdict(state.detector),
        "image_semi_aperture_mm": state.image_semi_aperture_mm,
        "raycrafter_places": dict(zip(names.tolist(), counts.tolist())),
        "sha256": {
            name: file_hash(folder / name)
            for name in (layout.ZMX_NAME, layout.RAYS_NAME, layout.RAYCRAFTER_NAME)
        },
    }
    (folder / layout.MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=1, default=str) + "\n", encoding="utf-8"
    )
    return manifest


def project_paths(given: list[str]) -> dict[str, Path]:
    """``key=path`` options as a dictionary, the repository's own projects filled in."""
    paths = {
        design.key: layout.REPOSITORY_ROOT / design.project
        for design in layout.DESIGNS
        if design.project is not None
    }
    for item in given:
        key, _, path = item.partition("=")
        layout.design_by_key(key)
        paths[key] = Path(path).expanduser()
    return paths


def main(argv: list[str] | None = None) -> int:
    """Write the inputs of the designs asked for (all by default)."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--designs", help="comma-separated keys (default: all)")
    parser.add_argument(
        "--project", action="append", default=[], help="KEY=PATH of a project outside the repo"
    )
    parser.add_argument("--photons", type=int, default=PHOTONS)
    options = parser.parse_args(argv)
    keys = options.designs.split(",") if options.designs else list(layout.DESIGN_KEYS)
    paths = project_paths(options.project)
    for key in keys:
        if key not in paths:
            raise SystemExit(f"{key}: give its project with --project {key}=<path>")
        manifest = make_design_inputs(layout.design_by_key(key), paths[key], options.photons)
        print(f"{key}: {manifest['launched']} rays launched of {manifest['escaped']} escaped")
        for place, count in sorted(manifest["raycrafter_places"].items(), key=lambda kv: -kv[1]):
            print(f"   {count:7d}  {place}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
