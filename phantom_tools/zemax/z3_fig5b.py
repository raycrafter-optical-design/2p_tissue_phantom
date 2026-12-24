"""Fig. 5b's wide-angle tail: what Z3's saved Zemax rays say about it (issue #100).

    uv run python -m phantom_tools.zemax.z3_fig5b <.../Zemax_reference_output/full>

At 1000 um the paper still has 7-11 % of the OBA's light beyond theta_f 18 degrees; RayCrafter has
none. Four explanations are tested; only the first needs the ray files, which are in Rob's Dropbox
copy only (``segments.npz``, ``rays.npz``; they are read, never written):

- **T1, light that does not follow the imaging path.** Fig. 5b is worked out from Zemax's rays for
  several ``POPULATIONS``: the rays that pass RayCrafter's sequential rule (``z3_sequence``), and
  every ray that crosses the OBA's plane going up: inside the OBA's circle, inside the largest
  lens's, or anywhere. The first is checked against RayCrafter's own Fig. 5b
  (``scattered_rays_at``) in the same mode (``fresnel=False``) before the others are read.
- **T2, a larger back aperture**: RayCrafter's Fig. 5b with the back aperture widened.
- **T3, another reading** of the x axis or of the normalisation, against the paper's text.
- **T4, the focus**: the three focus settings already in ``reproduction/results``.

**What the ray files hold.** One seed, l_s 97.9 um, 500 000 rays launched per depth. The ZRD filter
``H5|H6`` kept the rays that hit the objective's first two pieces of glass, each with every
segment that ends on the water or on anything behind it. The scene has no barrel and no stops, and
its lens rims (flat annuli and cylinders outside the clear radii) are clear glass:
``z3_fig5b_paths`` finds which rays used them, and ``RIM_VARIANTS`` is T1 without those rays. But
the water's top is absorbing outside the front lens (Ø4.4), which acts as the ring of #34's note:
light can only enter through the front lens, so **the flat annulus around it is not tested**.

Rays are carried straight from the OBA's plane to the dichroic's (58.45 mm), as RayCrafter does.
Results go to ``zemax_runs/z3_end_to_end/comparison/fig5b/`` (``z3_fig5b_report`` writes them).
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.paper import load_digitised, load_setup
from phantom_tools.zemax import compare_stats as stats
from phantom_tools.zemax import z3_fig5b_paths as paths
from phantom_tools.zemax import z3_layout as layout
from phantom_tools.zemax.compare_report import check_not_reference_output
from phantom_tools.zemax.ray_csv import STATUS_BITS
from phantom_tools.zemax.z3_scene import FIRST_LENS, WATER

CONFIGURATION = "optimised"  # nothing in front of the dichroic differs between configurations
DEPTHS_UM = (0, 1000)  # Fig. 5b's
OUTPUT_FOLDER = layout.Z3_FOLDER / "comparison" / "fig5b"
RAY_FILES = ("meta.json", "rays.npz", "segments.npz")
APERTURE_23_MM, APERTURE_38_MM = 23.0, 38.0  # the paper's two apertures
# T2: up to the last lens's clear diameter (17.5), and on until nothing more passes. The aperture is
# at the last face's vertex, 3.7 mm behind that lens's rim, so spreading light needs more than 17.5
BACK_APERTURES_MM = (17.1, 17.3, 17.5, 19.0, 20.0, 22.0)
# T3: the text's gain of Ø38 over Ø23 (section 3.1), percent, by depth and nominal l_s. At depth it
# gives only the range "20% - 32%, depending on scattering length"; the larger gain at the shorter
# l_s is inferred (more scattering spreads the light more), so l_s 75 has no number of its own
TEXT_GAINS_PERCENT = {0: {50: 5.0, 75: 5.0, 100: 5.0}, 1000: {50: 32.0, 100: 20.0}}
SEQUENTIAL = "sequential"
IN_OBA = "in_oba"
IN_LARGEST_LENS = "in_largest_lens"
ANYWHERE = "anywhere"
POPULATIONS = {
    SEQUENTIAL: "rays that follow the imaging path (RayCrafter's sequential rule)",
    IN_OBA: "every ray crossing the OBA's plane inside Ø17.1 (a rear aperture)",
    IN_LARGEST_LENS: "every ray crossing it inside the largest lens (Ø19.8)",
    ANYWHERE: "every ray crossing it, at any radius",
}
# Every ray inside the OBA's circle, less those that ever did what the variant blocks
L8_REAR_SURFACE = 22  # the back of Olympus L8, whose annulus passes the most light
RIM_VARIANTS = {
    "everything": "everything (clear glass rims)",
    "not_beside": "without light beside a lens (a barrel at the rims)",
    "not_l8_rear": "without the flat annulus on the back of L8",
    "no_annuli": "without any flat annulus",
    "no_rims": "without any flat annulus or lens cylinder (black rims)",
    "imaging_path": "imaging path only",
}
# Where the light is cut at the OBA's plane, as a sensitivity (17.1 is the OBA)
CUT_DIAMETERS_MM = (13.0, 15.0, 17.1, 19.0, 21.0, 25.0, 30.0, 40.0)


# --- Zemax's rays (pure functions) ----------------------------------------------------------------


@dataclass
class Crossings:
    """The rays that cross a plane going up, one row per ray (its first crossing)."""

    ray_number: np.ndarray
    x_mm: np.ndarray
    y_mm: np.ndarray
    L: np.ndarray
    M: np.ndarray
    N: np.ndarray
    power_w: np.ndarray
    left_scene: np.ndarray  # the crossing segment never ended on an object
    segment_row: np.ndarray  # the crossing segment's row

    @property
    def radius_mm(self) -> np.ndarray:
        """Distance from the axis at the plane."""
        return np.hypot(self.x_mm, self.y_mm)

    def radius_after_mm(self, distance_mm: float) -> np.ndarray:
        """Distance from the axis ``distance_mm`` further along it, going straight."""
        return np.hypot(
            self.x_mm + distance_mm * self.L / self.N, self.y_mm + distance_mm * self.M / self.N
        )


def plane_crossings(segments: dict[str, np.ndarray], plane_z_mm: float) -> Crossings:
    """Every ray's first upward crossing of a plane behind the water, from ``segments.npz``.

    A segment is stored as its end and direction; it starts where the ray's segment before ends.
    A segment that left the scene (object 0, terminated) has a nominal end, so it crosses if it
    goes up from below the plane. Bulk scatter points are object 0 too, but are not terminated.
    """
    ray, z = segments["ray_number"], segments["z"]
    starts_ray = np.concatenate(([True], ray[1:] != ray[:-1]))
    z_before = np.concatenate(([np.nan], z[:-1]))
    z_before[starts_ray] = np.nan  # a ray starts in the tissue, never at the plane
    left = (segments["hit_object"] < WATER) & ((segments["flags"] & STATUS_BITS["terminated"]) != 0)
    rows = np.flatnonzero(
        (segments["N"] > 0) & (z_before <= plane_z_mm) & ((z > plane_z_mm) | left)
    )
    rows = rows[np.unique(ray[rows], return_index=True)[1]]
    direction = {name: segments[name][rows].astype(float) for name in "LMN"}
    run = (plane_z_mm - z[rows]) / direction["N"]
    return Crossings(
        ray[rows],
        segments["x"][rows] + run * direction["L"],
        segments["y"][rows] + run * direction["M"],
        direction["L"],
        direction["M"],
        direction["N"],
        segments["intensity"][rows],
        left[rows],
        rows,
    )


def populations(
    crossings: Crossings, sequential: np.ndarray, oba_radius_mm: float, lens_radius_mm: float
) -> dict[str, np.ndarray]:
    """Which crossings belong to each of ``POPULATIONS`` (``sequential`` is one bool per row)."""
    return {
        SEQUENTIAL: sequential,
        IN_OBA: crossings.radius_mm <= oba_radius_mm,
        IN_LARGEST_LENS: crossings.radius_mm <= lens_radius_mm,
        ANYWHERE: np.ones(sequential.size, dtype=bool),
    }


def cumulative_shares(
    radius_mm: np.ndarray, power_w: np.ndarray, diameters_mm: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """The share of the power inside each centred circle, and its standard error (the spread of
    the per-ray power about a ratio: binomial when every ray has the same power)."""
    total = power_w.sum()
    if not total > 0:
        return np.full(len(diameters_mm), np.nan), np.full(len(diameters_mm), np.nan)
    shares, errors = [], []
    for diameter in diameters_mm:
        inside = (radius_mm <= diameter / 2.0).astype(float)
        share = float((power_w * inside).sum() / total)
        shares.append(share)
        errors.append(float(np.sqrt(((power_w * (inside - share)) ** 2).sum()) / total))
    return np.array(shares), np.array(errors)


def first_event_shares(
    events: paths.PathEvents, chosen: np.ndarray, power_w: np.ndarray, surfaces: list[dict]
) -> dict[str, Any]:
    """The chosen rays' power by their first event off the imaging path, as shares of their sum,
    and the annuli's part by face."""
    total = float(power_w[chosen].sum())
    kinds = (paths.ANNULUS, paths.EDGE, paths.BESIDE, paths.OTHER)
    by_annulus = {}
    for number in np.unique(events.first_surface[chosen]):
        if number != paths.NO_SURFACE:
            rows = chosen & (events.first_surface == number)
            label = paths.surface_label(int(number), surfaces)
            by_annulus[label] = float(power_w[rows].sum()) / total
    return {
        "rays": int(chosen.sum()),
        "power_w": total,
        "share_by_first_event": {
            kind: float(power_w[chosen & (events.first == kind)].sum()) / total for kind in kinds
        },
        "annulus_share_by_face": by_annulus,
    }


def rim_variants(
    events: paths.PathEvents, sequential: np.ndarray, in_oba: np.ndarray
) -> dict[str, np.ndarray]:
    """Which rays each of ``RIM_VARIANTS`` keeps."""
    l8_rear = events.annulus_passed.get(L8_REAR_SURFACE, np.zeros(in_oba.size, dtype=bool))
    return {
        "everything": in_oba,
        "not_beside": in_oba & ~events.ever_beside,
        "not_l8_rear": in_oba & ~l8_rear,
        "no_annuli": in_oba & ~events.ever_annulus,
        "no_rims": in_oba & ~events.ever_annulus & ~events.ever_cylinder,
        "imaging_path": sequential,
    }


# --- Fig. 5b's axis and the paper -----------------------------------------------------------------


def fig_5b_definition() -> tuple[float, float]:
    """(OBA radius, distance from the OBA to the dichroic), mm, from the set-up file."""
    definition = load_setup()["fig_5b_definition"]
    return (
        definition["oba_radius_offset_mm"]["value"],
        definition["aperture_position_from_oba_mm"]["value"],
    )


def diameter_mm(theta_f_deg: float, edge_radius_mm: float, distance_mm: float) -> float:
    """The circle whose theta_f this is; ``edge_radius_mm`` is the OBA's (the reading in use) or
    0 (theta_f from the axis)."""
    return 2.0 * (edge_radius_mm + distance_mm * math.tan(math.radians(theta_f_deg)))


def paper_curve(depth_um: int, nominal_l_s_um: int) -> list[dict[str, float]]:
    """The digitised Fig. 5b points (percent of the OBA's light) as theta_f and share. A range is
    its middle, except the plateau over 10-18 degrees, whose angle is its far end."""
    for entry in load_digitised()["figures"]:
        lengths = np.atleast_1d(entry.get("l_s_um", []))
        if entry["figure"] != "5b" or entry["z_um"] != depth_um or nominal_l_s_um not in lengths:
            continue
        return [
            {
                "theta_f_deg": float(point["x"] if "x" in point else point["x_high"]),
                "share_percent": float(
                    point["y"] if "y" in point else (point["y_low"] + point["y_high"]) / 2.0
                ),
            }
            for point in entry["points"]
        ]
    raise KeyError(f"no digitised Fig. 5b at {depth_um} um, l_s {nominal_l_s_um}")


def gains(share_inner: float, share_outer: float) -> dict[str, float]:
    """The gain of a wider aperture over a narrower one, both ways the text could mean it."""
    return {
        "points": 100.0 * (share_outer - share_inner),
        "relative_percent": 100.0 * (share_outer / share_inner - 1.0),
    }


# --- T1: Zemax against RayCrafter -----------------------------------------------------------------


def require_ray_files(set_folder: Path) -> None:
    """Stop with a clear message if the ray files are not there (they are not in git)."""
    wanted = [
        set_folder / layout.GridPoint(CONFIGURATION, depth).folder / name
        for depth in DEPTHS_UM
        for name in RAY_FILES
    ]
    missing = [path for path in wanted if not path.is_file()]
    if missing:
        raise SystemExit(
            "Z3's ray files are missing (rays.npz and segments.npz are not in git: they are in "
            "Rob's Dropbox copy only):\n" + "\n".join(f"  {path}" for path in missing)
        )


def load_segments(path: Path) -> dict[str, np.ndarray]:
    """``segments.npz`` without the scatter points inside the tissue (most rows; nothing here
    uses them), one column at a time to spare memory."""
    with np.load(path) as data:
        terminated = (data["flags"] & STATUS_BITS["terminated"]) != 0
        keep = (data["hit_object"] >= WATER) | terminated
        return {name: data[name][keep] for name in data.files if name != "hit_face"}


def zemax_fig_5b(folder: Path, diameters_mm: np.ndarray) -> dict[str, Any]:
    """Fig. 5b from one run's rays, for every population, with what the files hold."""
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    configuration = meta["configuration_at_depth"]
    surfaces, places = configuration["surfaces"], configuration["places"]
    segments = load_segments(folder / "segments.npz")
    with np.load(folder / "rays.npz") as data:
        rays = {name: data[name] for name in ("ray_number", "progress")}
    launched, source_w = meta["rays_launched"], meta["source_power_w"]

    oba, dichroic = surfaces[places["OBA"]], surfaces[places["Dichroic"]]
    oba_radius_mm = oba["semi_aperture_mm"]
    distance_mm = dichroic["z_mm"] - oba["z_mm"]
    objective = [lens for lens in configuration["lenses"] if lens["front_z_mm"] < oba["z_mm"]]
    lens_radius_mm = max(lens["edge_mm"] for lens in objective)

    crossings = plane_crossings(segments, oba["z_mm"])
    progress = rays["progress"][np.searchsorted(rays["ray_number"], crossings.ray_number)]
    sequential = progress > places["OBA"]
    if int(sequential.sum()) != meta["places"]["OBA"]["rays"]:
        raise RuntimeError(
            f"{int(sequential.sum())} sequential rays cross the OBA's plane, but Z3 counted "
            f"{meta['places']['OBA']['rays']}"
        )
    radius = crossings.radius_after_mm(distance_mm)

    def curve(chosen: np.ndarray, circles_mm: np.ndarray) -> dict[str, Any]:
        """The chosen rays' share of the emitted light, and of themselves in each circle."""
        shares, errors = cumulative_shares(radius[chosen], crossings.power_w[chosen], circles_mm)
        emitted = float(crossings.power_w[chosen].sum() / source_w)
        return {
            "rays": int(chosen.sum()),
            "oba_share_of_emitted": emitted,
            "oba_share_se": math.sqrt(emitted * (1.0 - emitted) / launched),
            "share_of_oba": shares.tolist(),
            "se": errors.tolist(),
        }

    chosen_by_name = populations(crossings, sequential, oba_radius_mm, lens_radius_mm)
    in_oba = chosen_by_name[IN_OBA]
    extra = in_oba & ~sequential
    events = paths.classify(
        segments, crossings.ray_number, crossings.segment_row, objective, surfaces, FIRST_LENS
    )
    used_rims = events.ever_annulus | events.ever_cylinder | events.ever_beside
    if (used_rims & sequential).any():
        raise RuntimeError("a ray on the imaging path was found on a rim: the classifier is wrong")
    circles = np.array([2 * oba_radius_mm, APERTURE_23_MM, APERTURE_38_MM])
    on_image_plane = segments["hit_object"] == segments["hit_object"].max()  # the last object
    return {
        "zemax_run": f"{folder.parent.parent.name}/{folder.parent.name}/{folder.name}",
        "depth_um": meta["depth_um"],
        "l_s_um": meta["scattering_length_um"],
        "largest_lens_radius_mm": lens_radius_mm,
        "distance_mm": distance_mm,
        "curves": {name: curve(chosen, diameters_mm) for name, chosen in chosen_by_name.items()},
        "off_path": {
            "source_power_w": source_w,
            "in_oba": first_event_shares(events, extra, crossings.power_w, surfaces),
            "in_oba_beyond_38": first_event_shares(
                events, extra & (radius > APERTURE_38_MM / 2.0), crossings.power_w, surfaces
            ),
        },
        "rim_variants_17_1_23_38": {
            name: curve(chosen, circles)
            for name, chosen in rim_variants(events, sequential, in_oba).items()
        },
        "cut_at_oba_plane": [
            {"cut_diameter_mm": cut, **curve(crossings.radius_mm <= cut / 2.0, circles)}
            for cut in CUT_DIAMETERS_MM
        ],
        "files": {
            "rays_launched": launched,
            "zrd_filter": meta["zrd"]["filter"],
            "water_top": meta["water_top"],
            "rays_saved": int(rays["ray_number"].size),
            "rays_through_front_lens": int((rays["progress"] > 0).sum()),
            "rays_crossing_oba_plane": int(crossings.ray_number.size),
            "of_which_left_the_scene": int(crossings.left_scene.sum()),
            # Zemax's own detector counted every launched ray, whatever the filter
            "image_plane_share_in_files": float(
                segments["intensity"][on_image_plane].sum() / source_w
            ),
            "image_plane_share_on_zemax_detector": meta["photocathode_detector_flux_w"]["pixel_0"]
            / source_w,
        },
    }


# --- RayCrafter ------------------------------------------------------------------------------------


def with_back_aperture(state, diameter: float):
    """The design with its marked back aperture ``diameter`` mm wide."""
    marked = [getattr(element, "is_back_aperture", False) for element in state.elements]
    if sum(marked) != 1:
        raise RuntimeError(f"{sum(marked)} elements are marked as the back aperture, not 1")
    elements = [
        replace(element, diameter_mm=diameter) if is_marked else element
        for element, is_marked in zip(state.elements, marked, strict=True)
    ]
    return replace(state, elements=elements)


def raycrafter_curve(
    l_s_um: float,
    depth_um: float,
    diameters_mm: np.ndarray,
    *,
    fresnel: bool,
    back_aperture_mm: float | None = None,
    angle_edges_deg: tuple[float, ...] | None = None,
) -> dict[str, Any]:
    """RayCrafter's own Fig. 5b (``scattered_rays_at``) of the WP5 Optimised design, in focus on
    the emitter, with WP5's phantom, emitter, photons and replicates."""
    from raycrafter import Bench  # noqa: PLC0415
    from raycrafter.core.scattered_rays_at import scattered_rays_at  # noqa: PLC0415

    from reproduction import reproduce_zinter_levene as reproduce  # noqa: PLC0415
    from reproduction import zinter_levene_design as design  # noqa: PLC0415

    phantom = next(p for p in reproduce.phantoms() if abs(p.scattering_length_um - l_s_um) < 0.01)
    bench = Bench.from_project(design.PROJECT_FILE)
    bench.choose_design(layout.CONFIGURATIONS[CONFIGURATION])
    state = reproduce.state_at(bench.state(), float(depth_um), "in_focus")
    if back_aperture_mm is not None:
        state = with_back_aperture(state, back_aperture_mm)
    dichroic = next(
        index
        for index, element in enumerate(state.elements)
        if element.label.startswith(design.DICHROIC_LABEL)
    )
    result = scattered_rays_at(
        state,
        replace(phantom, fresnel=fresnel),
        reproduce.emitter(),
        float(depth_um),
        element=dichroic,
        aperture_diameters_mm=list(diameters_mm),
        photons=reproduce.PHOTONS_FULL,
        replicates=reproduce.REPLICATES,
        oba_radius_mm_override=fig_5b_definition()[0],
        angle_edges_deg=angle_edges_deg,
    )
    if result.unavailable_reason:
        raise RuntimeError(result.unavailable_reason)
    return {
        "photons": result.photons,
        "replicates": reproduce.REPLICATES,
        "rays_at_oba": result.rays_at_oba,
        "oba_share_of_emitted": result.rays_at_oba / result.photons,
        "share_of_oba": [each.fraction_of_oba for each in result.apertures],
        "se": [each.standard_error for each in result.apertures],
        "angle_histogram": result.angle_histogram.fraction_of_oba.tolist(),
    }


def agreement(
    zemax: dict[str, Any], raycrafter: dict[str, Any], diameters_mm: np.ndarray
) -> dict[str, Any]:
    """The sequential rays' curve against RayCrafter's, circle by circle, with Z3's test
    (``max(4 x combined SE, 0.5 points)``, here of the OBA's light); the worst circle is kept."""
    rows = []
    for number, value in enumerate(raycrafter["share_of_oba"]):
        binomial = math.sqrt(max(value * (1 - value), 0.0) / raycrafter["rays_at_oba"])
        rows.append(
            stats.fraction_verdict(
                zemax["share_of_oba"][number],
                zemax["se"][number],
                value,
                binomial,
                raycrafter["se"][number],
            )
        )
    worst = max(range(len(rows)), key=lambda number: abs(rows[number].difference))
    return {
        "verdict": stats.PASS if all(row.verdict == stats.PASS for row in rows) else "FAIL",
        "circles": len(rows),
        "worst_at_diameter_mm": float(diameters_mm[worst]),
        "worst_difference_points": 100.0 * rows[worst].difference,
        "combined_se_there_points": 100.0 * rows[worst].combined_standard_error,
        "most_sigmas": max(row.sigmas for row in rows),
    }


def t1_not_imaged(
    set_folder: Path, diameters_mm: np.ndarray, kept: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Both depths: Zemax's curves, RayCrafter's (run, or taken from ``kept``, an earlier
    result), and whether the sequential rays agree."""
    found = []
    for number, depth in enumerate(DEPTHS_UM):
        folder = set_folder / layout.GridPoint(CONFIGURATION, depth).folder
        entry = zemax_fig_5b(folder, diameters_mm)
        if kept is not None:
            ours = kept[number]["raycrafter_no_fresnel"]
        else:
            ours = raycrafter_curve(layout.SCATTERING_LENGTH_UM, depth, diameters_mm, fresnel=False)
            del ours["angle_histogram"]  # not used here
        entry["raycrafter_no_fresnel"] = ours
        entry["sequential_against_raycrafter"] = agreement(
            entry["curves"][SEQUENTIAL], ours, diameters_mm
        )
        entry["paper_digitised"] = paper_curve(depth, 100)
        found.append(entry)
    return found


# --- T2 to T4 --------------------------------------------------------------------------------------


def scattering_lengths() -> list[tuple[int, float]]:
    """(the paper's nominal l_s, the l_s used), um."""
    used = load_setup()["monte_carlo"]["emission_scattering_length_um"]["value"]
    return list(zip((50, 75, 100), sorted(used), strict=True))


def t2_back_aperture() -> list[dict[str, Any]]:
    """RayCrafter's Fig. 5b (WP5's mode) with the back aperture at each of BACK_APERTURES_MM."""
    circles = np.array([2 * fig_5b_definition()[0], APERTURE_23_MM, APERTURE_38_MM])
    rows = []
    for nominal, length in scattering_lengths():
        for depth in DEPTHS_UM:
            for diameter in BACK_APERTURES_MM:
                curve = raycrafter_curve(
                    length, depth, circles, fresnel=True, back_aperture_mm=diameter
                )
                rows.append(
                    {
                        "l_s_nominal_um": nominal,
                        "depth_um": depth,
                        "back_aperture_mm": diameter,
                        "oba_share_of_emitted": curve["oba_share_of_emitted"],
                        "share_17_1_23_38": curve["share_of_oba"],
                        "se": curve["se"],
                    }
                )
    return rows


def t3_readings() -> list[dict[str, Any]]:
    """RayCrafter's value at each digitised point for each reading of the x axis, and both
    curves normalised to their light at 18 degrees, for every l_s and both depths."""
    oba_radius, distance = fig_5b_definition()
    rows = []
    for nominal, length in scattering_lengths():
        for depth in DEPTHS_UM:
            paper = paper_curve(depth, nominal)
            angles = [point["theta_f_deg"] for point in paper]
            digitised = [point["share_percent"] for point in paper]
            if angles[0] != 0.0:
                raise RuntimeError("the digitised curve does not start at theta_f 0")
            from_edge = [diameter_mm(angle, oba_radius, distance) for angle in angles]
            from_axis = [diameter_mm(angle, 0.0, distance) for angle in angles[1:]]
            circles = np.array([*from_edge, *from_axis, APERTURE_23_MM, APERTURE_38_MM])
            curve = raycrafter_curve(
                length, depth, circles, fresnel=True, angle_edges_deg=(*angles, 90.0)
            )
            shares = [100.0 * share for share in curve["share_of_oba"]]
            edge = shares[: len(angles)]
            within_angle = 100.0 * np.cumsum(curve["angle_histogram"])[:-1]
            rows.append(
                {
                    "l_s_nominal_um": nominal,
                    "depth_um": depth,
                    "theta_f_deg": angles,
                    "paper_digitised": digitised,
                    "from_oba_edge": edge,
                    # at 0 degrees these two hold nothing: a circle, or a cone, of no size
                    "from_axis": [0.0, *shares[len(angles) : -2]],
                    "ray_angle": [0.0, *within_angle.tolist()],
                    "paper_normalised_to_18": [100 * v / digitised[-1] for v in digitised],
                    "from_oba_edge_normalised_to_18": [100 * v / edge[-1] for v in edge],
                    "raycrafter_23_to_38": gains(*curve["share_of_oba"][-2:]),
                    # the digitised points at 2.9 and 10 degrees are the paper's two apertures
                    "digitised_23_to_38": gains(digitised[1] / 100, digitised[2] / 100),
                    "digitised_oba_to_38": gains(digitised[0] / 100, digitised[2] / 100),
                }
            )
    return rows


def angle_at(share_percent: float, angles_deg: list[float], shares: list[float]) -> float | None:
    """Where a rising curve, straight between its points, has this share (None: outside it)."""
    if not shares[0] <= share_percent <= shares[-1]:
        return None
    return float(np.interp(share_percent, shares, angles_deg))


def text_check(readings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """RayCrafter's and the digitised Ø23 to Ø38 gains (``t3_readings``) against the text's, and
    where on the digitised curve the Ø23 value would have to be read for the two to agree, with
    the text's gain taken as relative or as points. The digitised curve is straight between its
    points here; the real one bends, so the angles are only approximate."""
    distance = fig_5b_definition()[1]
    rows = []
    for reading in readings:
        text = TEXT_GAINS_PERCENT[reading["depth_um"]].get(reading["l_s_nominal_um"])
        if text is None:
            continue
        angles, digitised = reading["theta_f_deg"][:3], reading["paper_digitised"][:3]
        relative = angle_at(digitised[2] / (1.0 + text / 100.0), angles, digitised)
        # the OBA radius that would put the Ø23 aperture at that angle
        radius = (
            None
            if relative is None
            else APERTURE_23_MM / 2.0 - distance * math.tan(math.radians(relative))
        )
        rows.append(
            {
                "l_s_nominal_um": reading["l_s_nominal_um"],
                "depth_um": reading["depth_um"],
                "text_percent": text,
                "raycrafter": reading["raycrafter_23_to_38"],
                "digitised": reading["digitised_23_to_38"],
                "angle_if_relative_deg": relative,
                "angle_if_points_deg": angle_at(digitised[2] - text, angles, digitised),
                "oba_diameter_if_relative_mm": None if radius is None else 2.0 * radius,
            }
        )
    return rows


def t4_focus() -> list[dict[str, Any]]:
    """Fig. 5b at both depths in the three focus settings, from the committed WP5 results."""
    from reproduction import acceptance  # noqa: PLC0415
    from reproduction import reproduce_zinter_levene as reproduce  # noqa: PLC0415

    rows = []
    for focus, quick in (("in_focus", False), ("patent_wd", False), ("fixed", True)):
        path = reproduce.results_path(quick, focus)
        results = json.loads(path.read_text(encoding="utf-8"))
        for nominal, _length in scattering_lengths():
            for depth in DEPTHS_UM:
                curve = acceptance.fig_5b_curve(results, nominal, float(depth))
                diameters = np.asarray(curve["diameters_mm"])
                wanted = [
                    int(np.flatnonzero(np.isclose(diameters, each))[0])
                    for each in (2 * curve["oba_radius_mm"], APERTURE_23_MM, APERTURE_38_MM)
                ]
                rows.append(
                    {
                        "focus": focus,
                        "from": path.name,
                        "l_s_nominal_um": nominal,
                        "depth_um": depth,
                        "share_17_1_23_38": [curve["fraction_of_oba"][i] for i in wanted],
                        "se": [curve["se_of_oba"][i] for i in wanted],
                    }
                )
    return rows


def main(argv: list[str] | None = None) -> int:
    """Command line: see the module's description."""
    from phantom_tools.zemax import z3_fig5b_report  # noqa: PLC0415

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "set_folder", type=Path, nargs="?", help=".../Zemax_reference_output/full, with ray files"
    )
    parser.add_argument("--output", type=Path, default=OUTPUT_FOLDER)
    parser.add_argument(
        "--report-only", action="store_true", help="tables and plot from the kept fig5b.json"
    )
    parser.add_argument(
        "--zemax-only",
        action="store_true",
        help="read the rays again, but keep fig5b.json's RayCrafter results (at the same pin)",
    )
    options = parser.parse_args(argv)
    check_not_reference_output(options.output)
    results_file = options.output / "fig5b.json"

    if options.report_only:
        results = json.loads(results_file.read_text(encoding="utf-8"))
    else:
        if options.set_folder is None:
            parser.error("give the set folder (or --report-only)")
        require_ray_files(options.set_folder)

        from reproduction import reproduce_zinter_levene as reproduce  # noqa: PLC0415

        diameters = np.array(reproduce.FIG_5B_DIAMETERS_MM)
        kept = json.loads(results_file.read_text(encoding="utf-8")) if options.zemax_only else None
        if kept and (
            kept["raycrafter_pin"] != reproduce.raycrafter_pin()
            or kept["diameters_mm"] != diameters.tolist()
        ):
            parser.error("--zemax-only: fig5b.json is from another RayCrafter pin or other circles")
        oba_radius, distance = fig_5b_definition()
        readings = kept["t3"] if kept else t3_readings()
        results = {
            "written_by": "phantom_tools/zemax/z3_fig5b.py",
            "raycrafter_pin": reproduce.raycrafter_pin(),
            "populations": POPULATIONS,
            "rim_variants": RIM_VARIANTS,
            "diameters_mm": diameters.tolist(),
            "theta_f_deg": np.degrees(np.arctan((diameters / 2 - oba_radius) / distance)).tolist(),
            "t1": t1_not_imaged(options.set_folder, diameters, kept["t1"] if kept else None),
            "t2": kept["t2"] if kept else t2_back_aperture(),
            "t3": readings,
            "t3_text": text_check(readings),
            "t4": t4_focus(),
        }
        options.output.mkdir(parents=True, exist_ok=True)
        results_file.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")

    for path in z3_fig5b_report.write(results, options.output):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
