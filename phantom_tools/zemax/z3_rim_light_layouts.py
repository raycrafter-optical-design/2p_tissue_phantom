"""Figs 6b and 6c with the light Zemax carries through the objective's lens rims (issue #123).

    uv run z3-rim-light <.../Zemax_reference_output/full>      # needs the Dropbox-only ray files
    uv run z3-rim-light --report-only                          # from the kept rim_light.json

Z3 compares only the rays that meet every surface in order, RayCrafter's own rule. Zemax also
carries light through the clear glass rims of the objective's lenses. Here that light is kept, for
all five layouts and six depths, and followed to the photocathode:

- **At the back aperture (OBA)** a ray belongs to one of ``z3_fig5b.RIM_VARIANTS`` (#100's, not
  defined again here): "everything" that crosses inside Ø17.1, or less what a barrel, or black
  rims, would stop, or the imaging path alone.
- **Behind the OBA** every variant is followed alike: the ray must pass each later opening in order
  (``z3_sequence.follow``, from its crossing of the OBA's plane). So "everything" adds rim light of
  the **objective** only. The scene has no mounts or detector housing, so the light that lands on
  the photocathode by any route behind the OBA is only given beside it (``any_route``).
- **The photocathode** is the paper's 5 x 5 mm square (its opening applied to the disc scene's rays,
  as ``z3_square_from_disc``), and the Ø5 disc beside it. HC125 has its own round Ø21 one in both.

The imaging path must give the committed Z3 ray counts at every place, or the run stops.
``z3_rim_light_checks`` puts the shares through the verdict's own checks, and
``z3_rim_light_report`` writes the tables.

**Limits.** One seed, l_s 97.9 um, no Fresnel or coating loss in the trace. The errors are binomial
(500 000 rays launched per run); all variants and layouts share one seed, so differences between
them are known better than the errors suggest. The rims' shape and clear glass are this project's.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.zemax import z3_fig5b, z3_scene, z3_sequence
from phantom_tools.zemax import z3_fig5b_paths as paths
from phantom_tools.zemax import z3_layout as layout
from phantom_tools.zemax import z3_square_from_disc as square_from_disc
from phantom_tools.zemax.compare_report import check_not_reference_output

OUTPUT_FOLDER = layout.Z3_FOLDER / "comparison" / "rim_light"
RESULTS_NAME = "rim_light.json"
SQUARE_RESULTS = square_from_disc.OUTPUT_FOLDER / "square.json"
IMAGING_PATH, EVERYTHING = "imaging_path", "everything"
SQUARE, DISC = "square", "disc"
PATH_COLUMNS = ("x", "y", "z", "L", "M", "N", "intensity")


def require_ray_files(set_folder: Path) -> None:
    """Stop with a clear message if any run's files are missing (the rays are not in git)."""
    missing = [
        set_folder / point.folder / name
        for point in layout.grid_points(tuple(layout.CONFIGURATIONS))
        for name in z3_fig5b.RAY_FILES
        if not (set_folder / point.folder / name).is_file()
    ]
    if missing:
        raise SystemExit(
            "Z3's ray files are missing (they are in Rob's Dropbox copy only):\n"
            + "\n".join(f"  {path}" for path in missing)
        )


# --- following the rays behind the back aperture ---------------------------------------------------


def follow_behind(
    segments: dict[str, np.ndarray],
    crossings: z3_fig5b.Crossings,
    chosen: np.ndarray,
    surfaces: list[z3_sequence.Surface],
    oba_surface: int,
) -> np.ndarray:
    """How far each chosen ray gets by the sequential rule applied from the OBA's plane on.

    Parameters
    ----------
    segments : dict of ndarray
        ``z3_fig5b.load_segments``: every kept segment, in ray order.
    crossings : Crossings
        Where each ray first crosses the OBA's plane going up, one row per ray.
    chosen : ndarray of bool
        The rays inside the OBA, one per crossing.
    surfaces : list of Surface
        The whole sequential design.
    oba_surface : int
        The OBA's number in ``surfaces``.

    Returns
    -------
    ndarray of int
        One per crossing: the number of surfaces met, counting the OBA and all before it as met
        (so it compares with a place's surface as ``rays.npz``'s ``progress`` does); 0 for a ray
        that was not chosen.
    """
    columns = {name: segments[name].astype(float) for name in PATH_COLUMNS}
    columns["z"][segments["hit_object"] == 0] = np.inf  # left the scene: crosses every plane ahead
    ends = np.searchsorted(segments["ray_number"], crossings.ray_number, side="right")
    plane_z_mm = surfaces[oba_surface].z_mm
    # The last lens's vertex is on the OBA's plane, so a segment inside the glass that ends there can
    # be found to cross it by the rounding of the saved z. The ray's way on is then its next segment.
    ends_on_plane = columns["z"][crossings.segment_row] - plane_z_mm <= z3_sequence.Z_TOLERANCE_MM
    first_rows = crossings.segment_row + ends_on_plane
    # the crossing is given to ``follow`` as a point on an unlimited flat face
    chain = [z3_sequence.Surface("face", plane_z_mm, None, None), *surfaces[oba_surface + 1 :]]

    progress = np.zeros(chosen.size, dtype=int)
    for row in np.flatnonzero(chosen):
        start = (
            crossings.x_mm[row],
            crossings.y_mm[row],
            plane_z_mm,
            crossings.L[row],
            crossings.M[row],
            crossings.N[row],
            crossings.power_w[row],
        )
        rest = slice(first_rows[row], ends[row])  # from the segment that goes on from the plane
        path = z3_sequence.RayPath(
            *(
                np.concatenate(([value], columns[name][rest]))
                for value, name in zip(start, PATH_COLUMNS, strict=True)
            )
        )
        progress[row] = oba_surface + z3_sequence.follow(path, chain).progress
    return progress


def share_of_oba(
    reached: np.ndarray, in_variant: np.ndarray, power_w: np.ndarray
) -> dict[str, float]:
    """The part of a variant's own OBA light that reaches a place, and its standard error."""
    total = float(power_w[in_variant].sum())
    if not total > 0:
        return {"fraction_of_oba": math.nan, "se_of_oba": math.nan}
    inside = (reached & in_variant).astype(float)
    share = float((power_w * inside).sum()) / total
    spread = power_w[in_variant] * (inside[in_variant] - share)
    return {"fraction_of_oba": share, "se_of_oba": float(np.sqrt((spread**2).sum())) / total}


def place_shares(
    progress: np.ndarray,
    in_variant: np.ndarray,
    power_w: np.ndarray,
    places: dict[str, int],
    launched: int,
    source_w: float,
) -> dict[str, dict[str, float]]:
    """A variant's share of the emitted light and of its own OBA light at each place."""
    found = {}
    for place, emitted in z3_sequence.place_fractions(
        np.where(in_variant, progress, 0), power_w, places, launched, source_w
    ).items():
        found[place] = {
            "rays": emitted["rays"],
            "fraction_of_emitted": emitted["fraction_of_emitted"],
            "se_of_emitted": emitted["standard_error"],
            **share_of_oba(progress > places[place], in_variant, power_w),
        }
    return found


def lands_on_photocathode(
    segments: dict[str, np.ndarray],
    ray_number: np.ndarray,
    detector_object: int,
    opening: z3_sequence.Surface,
) -> np.ndarray:
    """Which rays end on the image plane inside the photocathode, by whatever route."""
    last = np.searchsorted(segments["ray_number"], ray_number, side="right") - 1
    x, y = segments["x"][last], segments["y"][last]
    if opening.half_width_mm is not None:
        inside = (np.abs(x) <= opening.half_width_mm) & (np.abs(y) <= opening.half_height_mm)
    else:
        inside = np.hypot(x, y) <= opening.semi_aperture_mm
    return inside & (segments["hit_object"][last] == detector_object)


def leaving_shares(
    first_missed: np.ndarray, power_w: np.ndarray, surfaces: list[z3_sequence.Surface]
) -> dict[str, float]:
    """Of rays that missed the sequence at ``first_missed``: the share of their power by element."""
    total = float(power_w.sum())
    found: dict[str, float] = {}
    for number in np.unique(first_missed):
        element = surfaces[int(number)].element
        found[element] = found.get(element, 0.0) + float(power_w[first_missed == number].sum())
    return {element: power / total for element, power in found.items()}


# --- one run ----------------------------------------------------------------------------------------


def check_imaging_path(
    folder: Path, places: dict[str, dict[str, float]], expected: dict[str, int]
) -> None:
    """Stop unless the imaging path has the committed number of rays at every place."""
    wrong = {
        place: (places[place]["rays"], rays)
        for place, rays in expected.items()
        if places[place]["rays"] != rays
    }
    if wrong:
        raise RuntimeError(f"{folder}: imaging-path rays (found, committed) differ: {wrong}")


def rim_light_point(
    folder: Path, point: layout.GridPoint, square_geometry: dict, square_rays: int | None
) -> dict[str, Any]:
    """One run: every variant's shares at every place, for both photocathodes.

    Parameters
    ----------
    folder : Path
        The run's folder, with its ray files.
    point : GridPoint
        Its layout and depth.
    square_geometry : dict
        ``geometry_square.json``.
    square_rays : int or None
        The committed number of imaging-path rays in the square; None for HC125, which has none.
    """
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    disc = meta["configuration_at_depth"]
    places, oba_surface = disc["places"], disc["places"]["OBA"]
    launched, source_w = meta["rays_launched"], meta["source_power_w"]
    surfaces = z3_sequence.surfaces_from(disc)
    oba = surfaces[oba_surface]

    segments = z3_fig5b.load_segments(folder / "segments.npz")
    with np.load(folder / "rays.npz") as data:
        rays = {name: data[name] for name in ("ray_number", "progress", "power_w")}
    crossings = z3_fig5b.plane_crossings(segments, oba.z_mm)
    saved_progress = rays["progress"][np.searchsorted(rays["ray_number"], crossings.ray_number)]
    sequential = saved_progress > oba_surface
    in_oba = crossings.radius_mm <= oba.semi_aperture_mm
    objective = [lens for lens in disc["lenses"] if lens["front_z_mm"] < oba.z_mm]
    events = paths.classify(
        segments,
        crossings.ray_number,
        crossings.segment_row,
        objective,
        disc["surfaces"],
        z3_scene.FIRST_LENS,
    )
    variants = z3_fig5b.rim_variants(events, sequential, in_oba)

    detector_object = z3_scene.photocathode_object(disc)
    progress = {DISC: follow_behind(segments, crossings, in_oba, surfaces, oba_surface)}
    openings = {DISC: surfaces[-1]}
    if square_rays is not None:
        square = z3_sequence.surfaces_from(
            square_from_disc.square_configuration(
                square_geometry, point.configuration, disc, point.depth_um
            )
        )
        # only the last opening differs, so only rays at the image plane are followed again
        at_image = progress[DISC] > places["Image plane"]
        again = follow_behind(segments, crossings, at_image, square, oba_surface)
        progress[SQUARE] = np.where(at_image, again, progress[DISC])
        openings[SQUARE] = square[-1]

    # nothing in the objective changes the light entering it
    entering = z3_sequence.place_fractions(
        rays["progress"], rays["power_w"], {"OFA": places["OFA"]}, launched, source_w
    )["OFA"]
    front = {
        "rays": entering["rays"],
        "fraction_of_emitted": entering["fraction_of_emitted"],
        "se_of_emitted": entering["standard_error"],
    }
    behind = {name: number for name, number in places.items() if name != "OFA"}
    shares: dict[str, Any] = {}
    for cathode, reached in progress.items():
        shares[cathode] = {}
        landing = lands_on_photocathode(
            segments, crossings.ray_number, detector_object, openings[cathode]
        )
        for name, kept in variants.items():
            found = place_shares(reached, kept, crossings.power_w, behind, launched, source_w)
            shares[cathode][name] = {
                "places": {"OFA": front, **found},
                "any_route": share_of_oba(landing, kept, crossings.power_w),
            }
        committed = {name: entry["rays"] for name, entry in meta["places"].items()}
        if cathode == SQUARE:
            committed["Detector"] = square_rays
        check_imaging_path(folder, shares[cathode][IMAGING_PATH]["places"], committed)

    off_path = in_oba & ~sequential
    main = SQUARE if SQUARE in progress else DISC
    at_detector = off_path & (progress[main] > places["Detector"])
    power = crossings.power_w
    angles = np.degrees(np.arccos(np.clip(crossings.N, -1.0, 1.0)))
    lost = off_path & (progress[main] < len(surfaces))
    # past black rims without a barrel: beside an element, touching no rim
    past_black_rims = variants["no_rims"] & ~sequential
    past_both = past_black_rims & ~events.ever_beside
    return {
        "configuration": point.configuration,
        "depth_um": point.depth_um,
        "rays_launched": launched,
        "shares": shares,
        "off_path": {
            "at_oba": paths_summary(events, off_path, power, disc["surfaces"]),
            "at_detector": paths_summary(events, at_detector, power, disc["surfaces"]),
            "first_missed_element": leaving_shares(
                saved_progress[off_path], power[off_path], surfaces
            ),
            "stopped_behind_oba_at": leaving_shares(progress[main][lost], power[lost], surfaces),
            "past_black_rims_rays": int(past_black_rims.sum()),
            "past_black_rims_and_barrel_rays": int(past_both.sum()),
            "median_angle_deg": float(np.median(angles[off_path])),
            "imaging_path_median_angle_deg": float(np.median(angles[sequential])),
        },
    }


def paths_summary(
    events: paths.PathEvents, chosen: np.ndarray, power_w: np.ndarray, surfaces: list[dict]
) -> dict[str, Any]:
    """``z3_fig5b.first_event_shares``, or only the count if no ray was chosen."""
    if not chosen.any():
        return {"rays": 0}
    return z3_fig5b.first_event_shares(events, chosen, power_w, surfaces)


def narrow_rim_gaps(lenses: list[dict]) -> list[dict[str, Any]]:
    """The air between the flat rims of neighbouring elements where both have one (mm): where a
    mounted objective has its spacer or seat."""
    gaps = []
    for first, second in zip(lenses[:-1], lenses[1:], strict=True):
        if first["element"] == second["element"]:
            continue
        inner = max(first["clear_2_mm"], second["clear_1_mm"])
        outer = min(first["edge_mm"], second["edge_mm"])
        if outer <= inner:
            continue
        back = first["front_z_mm"] + first["thickness_mm"]
        back += float(layout.sag_mm(first["radius_2_mm"], first["clear_2_mm"]))
        front = second["front_z_mm"] + float(
            layout.sag_mm(second["radius_1_mm"], second["clear_1_mm"])
        )
        gaps.append(
            {
                "between": f"{first['element']} / {second['element']}",
                "gap_mm": front - back,
                "inner_diameter_mm": 2.0 * inner,
                "outer_diameter_mm": 2.0 * outer,
            }
        )
    return gaps


# --- every run --------------------------------------------------------------------------------------


def collect(set_folder: Path) -> dict[str, Any]:
    """Every layout and depth, one run's rays in memory at a time."""
    square_geometry = layout.load_geometry(layout.geometry_file(SQUARE))
    committed = json.loads(SQUARE_RESULTS.read_text(encoding="utf-8"))["points"]
    points = {}
    for point in layout.grid_points(tuple(layout.CONFIGURATIONS)):
        key = f"{point.configuration}/{point.depth_um}"
        square_rays = committed[key]["rays_in_the_square"] if key in committed else None
        points[key] = rim_light_point(
            set_folder / point.folder, point, square_geometry, square_rays
        )
        print(f"{key}: done", flush=True)
    optimised = layout.load_geometry()["configurations"]["optimised"]
    oba_z_mm = optimised["surfaces"][optimised["places"]["OBA"]]["z_mm"]
    return {
        "written_by": "phantom_tools/zemax/z3_rim_light_layouts.py",
        "zemax_set": set_folder.name,
        "l_s_um": layout.SCATTERING_LENGTH_UM,
        "rim_variants": z3_fig5b.RIM_VARIANTS,
        "rim_gaps": narrow_rim_gaps(
            [lens for lens in optimised["lenses"] if lens["front_z_mm"] < oba_z_mm]
        ),
        "points": points,
    }


def main(argv: list[str] | None = None) -> int:
    """Command line: see the module's description."""
    from phantom_tools.zemax import z3_rim_light_report  # noqa: PLC0415

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "set_folder", type=Path, nargs="?", help=".../Zemax_reference_output/full, with ray files"
    )
    parser.add_argument("--output", type=Path, default=OUTPUT_FOLDER)
    parser.add_argument(
        "--report-only", action="store_true", help="checks and tables from the kept shares"
    )
    options = parser.parse_args(argv)
    check_not_reference_output(options.output)
    results_file = options.output / RESULTS_NAME
    if options.report_only:
        results = json.loads(results_file.read_text(encoding="utf-8"))
    else:
        if options.set_folder is None:
            parser.error("give the set folder (or --report-only)")
        require_ray_files(options.set_folder)
        results = collect(options.set_folder)
        options.output.mkdir(parents=True, exist_ok=True)
        results_file.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    for path in z3_rim_light_report.write(results, options.output):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
