"""Z1 comparison: Zemax non-sequential Monte Carlo against RayCrafter's Stage A (issue #32).

Reads a Z1 output set (``zemax_runs/z1_sample_only/Zemax_reference_output/<set>/``, layout
``<mode>/ls_<l_s>um/depth_<d>um/`` with ``rays.csv.gz`` and ``meta.json``, see ``ray_csv.py``),
runs RayCrafter's Monte Carlo (``raycrafter.core.tissue_scattering.escaping_photons``, pinned in
``pyproject.toml``) on the same phantom, emitter and mode with the same photon count and several
replicate seeds, and compares at each grid point that has been run:

- the **escape fraction** (power reaching the detector over emitted power);
- the **radial distribution** of exit positions at the **tissue top** (z = 0): the Zemax detector
  rows are carried back through the water and the coverslip along their straight rays;
- the **angular distribution** of exit directions in the **water at the detector**, the plane and
  medium Zemax records (the tissue-side angle is a Snell's-law relabelling of it, so it carries no
  other information); RayCrafter's directions are refracted into the water the same way;
- the share inside the NA 0.95 cone, and the **Fig. 5a-style OFA fraction**: the share that
  crosses a O4.4 mm disc at the objective's front vertex, the rays carried straight through the
  water from the detector. The objective is **in focus on the emitter**, as in the WP5
  reproduction (log.md, "focus on the emitter"): the water gap between the coverslip and the front
  vertex is ``water_gap_in_focus_mm`` (read from ``reproduction/results/``, 1.9694 mm) at depth 0,
  less ``depth x n_water / n_tissue`` (the objective moves towards the sample). The reproduction's
  labelled variant "patent WD behind coverslip" (2.05 mm at depth 0, the same shift) is also
  reported, but is not part of the verdict.

Memory is bounded by the number of launched rays, not of detector rows: the CSV is read in chunks,
and each chunk is folded into per-ray power sums and fixed-bin histograms (``compare_stats``).

Fractions are compared as ``|difference| <= max(4 * combined SE, 0.5 points of emitted)``,
distributions by the Kolmogorov-Smirnov distance ``D <= max(D_4sigma, 0.02)`` (``compare_stats``;
tolerances decided in ``log.md``). The report puts failures first: ``comparison.json``,
``comparison.md`` and plots go in ``comparison/<set>/`` beside ``Zemax_reference_output/`` (never
into it: ``reference_guard`` forbids that and this refuses too). A grid point that has not been
run is listed, not skipped silently, and the verdict is then at best INCOMPLETE.

Usage::

    uv run python -m phantom_tools.zemax.compare_sample \\
        zemax_runs/z1_sample_only/Zemax_reference_output/quick
    uv run compare-sample <set folder> [<set folder> ...] --replicates 8

The exit status is 0 for PASS, 1 for FAIL, 2 for ERROR (a run could not be read, or anything
unexpected went wrong) and 3 for INCOMPLETE (grid points missing, nothing failed).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom, escaping_photons

from phantom_tools.zemax import compare_stats as stats
from phantom_tools.zemax import scatter_layout as layout
from phantom_tools.zemax.compare_definitions import (
    ANGLE_EDGES_DEG,
    EDGES,
    EXIT_STATUS,
    FRACTION_METRICS,
    LIMITS,
    NA_CONE,
    OFA_DIAMETER_MM,
    RADIUS_EDGES_UM,
    STATUS_ORDER,
    ZEMAX_SIDE_DIFFERENCES,
)
from phantom_tools.zemax.compare_report import (
    check_not_reference_output,
    markdown_report,
    write_report,
)
from phantom_tools.zemax.ray_csv import load_meta, read_rays_in_chunks

REPLICATES = 8
SEED = 0
CHUNK_ROWS = 250_000
META_ESCAPE_AGREEMENT = 1e-4  # rows against meta.json, in fractions of the emitted power
TRUNCATION_WARNING = 0.01  # share of emitted power in rays cut by Zemax's intersection cap
SCENE_TOLERANCE_MM = 1e-6  # the scene recorded in meta.json against the layout


@dataclass(frozen=True)
class Geometry:
    """The planar stack between the tissue top (z = 0) and the detector, and what is beyond.

    ``front_gaps_mm`` maps each OFA metric to the distance from the coverslip's top to the
    objective's front vertex (the water gap) at this run's depth.
    """

    tissue_index: float
    glass_index: float
    water_index: float
    glass_thickness_mm: float
    water_gap_mm: float  # detector above the coverslip
    front_gaps_mm: dict[str, float] = field(default_factory=dict)
    ofa_diameter_mm: float = OFA_DIAMETER_MM
    na_cone: float = NA_CONE


@dataclass
class Sample:
    """Rays at the detector plane (in the water): positions, direction cosines, weights.

    ``weight`` is each segment's power as a fraction of one launched ray's (1 for a RayCrafter
    photon); ``ray`` is the launched ray's 0-based index. ``launched`` counts every ray emitted.
    """

    x_mm: np.ndarray
    y_mm: np.ndarray
    L: np.ndarray
    M: np.ndarray
    N: np.ndarray
    weight: np.ndarray
    ray: np.ndarray
    launched: int


def in_focus_water_gap_mm() -> float:
    """The water gap at depth 0 when the objective is in focus: the reproduction's result.

    Read from ``reproduction/results/zinter_levene_full.json`` (or the quick one), key
    ``water_gap_in_focus_mm``.
    """
    folder = layout.REPOSITORY_ROOT / "reproduction" / "results"
    for name in ("zinter_levene_full.json", "zinter_levene_quick.json"):
        path = folder / name
        if path.exists():
            return float(json.loads(path.read_text(encoding="utf-8"))["water_gap_in_focus_mm"])
    raise ValueError(f"no reproduction result with water_gap_in_focus_mm in {folder}")


def patent_water_gap_mm() -> float:
    """The patent's working distance (embodiment 4), the variant's water gap at depth 0."""
    path = (
        layout.REPOSITORY_ROOT
        / "objectives"
        / "olympus_xlumplfln20xw"
        / "us6501603_stated_values.json"
    )
    stated = json.loads(path.read_text(encoding="utf-8"))
    return float(stated["embodiments"]["4"]["working_distance_mm"])


def front_gap_mm(baseline_gap_mm: float, depth_um: float, water_index: float, tissue_index: float):
    """The water gap with the objective refocused on an emitter ``depth_um`` below the top.

    It moves towards the sample by ``depth x n_water / n_tissue`` (as ``reproduction/`` does).
    """
    return baseline_gap_mm - depth_um / 1000.0 * water_index / tissue_index


def geometry_from_meta(
    meta: dict[str, Any], *, in_focus_gap_mm: float, patent_gap_mm: float
) -> Geometry:
    """The stack of a Zemax run, from its ``meta.json``, and the OFA planes at its depth.

    Raises
    ------
    ValueError
        If the front vertex would be at or behind the detector (a depth too great for the gap).
    """
    thickness = float(meta["coverslip"]["thickness_mm"])
    water_gap = float(meta["detector_z_mm"]) - thickness
    indices = (float(meta["water_index"]), float(meta["tissue_index"]))
    gaps = {
        "ofa_fraction": front_gap_mm(in_focus_gap_mm, float(meta["depth_um"]), *indices),
        "ofa_patent_wd_fraction": front_gap_mm(patent_gap_mm, float(meta["depth_um"]), *indices),
    }
    if min(gaps.values()) <= water_gap:
        raise ValueError(f"the objective would be at or behind the detector: gaps {gaps}")
    return Geometry(
        tissue_index=float(meta["tissue_index"]),
        glass_index=float(meta["coverslip"]["index"]),
        water_index=float(meta["water_index"]),
        glass_thickness_mm=thickness,
        water_gap_mm=water_gap,
        front_gaps_mm=gaps,
    )


def scene_from_meta(meta: dict[str, Any]) -> dict[str, Any]:
    """The emitter and box of a run as recorded in ``meta.json`` (``scene``), checked.

    Raises
    ------
    ValueError
        If the scene is not recorded or differs from ``scatter_layout`` (the source size, the
        cube, or the source's top face not at the run's depth), so that a run made with another
        scene is not silently compared with this version's.
    """
    try:
        source = meta["scene"]["source"]
        source_half = [float(source["parameters"][f"{axis}halfwidth"]) for axis in "xyz"]
        source_centre_z = float(source["z_centre_mm"])
        tissue = meta["scene"]["tissue"]["parameters"]
        box_mm = (
            2 * float(tissue["x1halfwidth"]),
            2 * float(tissue["y1halfwidth"]),
            float(tissue["zlength"]),
        )
    except (KeyError, TypeError) as problem:
        raise ValueError(f"meta.json does not record the source and tissue ({problem!r})") from None
    source_mm = tuple(2 * half for half in source_half)
    top_face_depth_mm = -source_centre_z - source_half[2]
    problems = []
    if not np.allclose(source_mm, layout.SOURCE_FULL_WIDTH_MM, atol=SCENE_TOLERANCE_MM):
        problems.append(f"source {source_mm} mm, layout {layout.SOURCE_FULL_WIDTH_MM}")
    if not np.allclose(box_mm, (layout.TISSUE_SIZE_MM,) * 3, atol=SCENE_TOLERANCE_MM):
        problems.append(f"tissue {box_mm} mm, layout {layout.TISSUE_SIZE_MM} mm cube")
    if abs(top_face_depth_mm - float(meta["depth_um"]) / 1000.0) > SCENE_TOLERANCE_MM:
        problems.append(f"source top at {top_face_depth_mm} mm, depth_um {meta['depth_um']}")
    if problems:
        raise ValueError("the run's scene differs from the layout: " + "; ".join(problems))
    return {"source_mm": source_mm, "box_mm": box_mm}


def refracted_cosines(
    L: np.ndarray, M: np.ndarray, n_from: float, n_to: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Direction cosines after a flat interface (Snell: the transverse part scales by n_from/n_to).

    Directions that would be totally reflected come back with ``N = nan``.
    """
    scale = n_from / n_to
    transverse_squared = (L * scale) ** 2 + (M * scale) ** 2
    with np.errstate(invalid="ignore"):
        N = np.sqrt(1.0 - transverse_squared)
    return L * scale, M * scale, N


def carry_to_detector(
    x_mm: np.ndarray, y_mm: np.ndarray, L: np.ndarray, M: np.ndarray, geometry: Geometry
) -> tuple[np.ndarray, ...]:
    """Take rays at the tissue top (tissue direction cosines ``L``, ``M``) to the detector plane.

    Returns ``x, y`` at the detector and the direction cosines ``L, M, N`` in the water.
    """
    glass_L, glass_M, glass_N = refracted_cosines(L, M, geometry.tissue_index, geometry.glass_index)
    water_L, water_M, water_N = refracted_cosines(L, M, geometry.tissue_index, geometry.water_index)
    glass_run = geometry.glass_thickness_mm / glass_N
    water_run = geometry.water_gap_mm / water_N
    return (
        x_mm + glass_L * glass_run + water_L * water_run,
        y_mm + glass_M * glass_run + water_M * water_run,
        water_L,
        water_M,
        water_N,
    )


def carry_to_tissue_top(sample: Sample, geometry: Geometry) -> tuple[np.ndarray, np.ndarray]:
    """Carry detector rays back along their straight paths to the tissue top; return ``x, y`` (mm).

    The water ray's direction fixes the glass ray's by Snell's law (n sin(theta) is conserved).
    """
    glass_L, glass_M, glass_N = refracted_cosines(
        sample.L, sample.M, geometry.water_index, geometry.glass_index
    )
    water_run = geometry.water_gap_mm / sample.N
    glass_run = geometry.glass_thickness_mm / glass_N
    return (
        sample.x_mm - sample.L * water_run - glass_L * glass_run,
        sample.y_mm - sample.M * water_run - glass_M * glass_run,
    )


def front_aperture_mask(sample: Sample, geometry: Geometry, front_gap_mm: float) -> np.ndarray:
    """Which rays cross the OFA disc: straight through the water to the front vertex."""
    distance = front_gap_mm - geometry.water_gap_mm
    radius = np.hypot(
        sample.x_mm + sample.L / sample.N * distance, sample.y_mm + sample.M / sample.N * distance
    )
    return radius <= geometry.ofa_diameter_mm / 2.0


def cone_mask(sample: Sample, geometry: Geometry) -> np.ndarray:
    """Which rays travel inside the NA cone in the water (``n sin(theta) <= NA``)."""
    return np.hypot(sample.L, sample.M) * geometry.water_index <= geometry.na_cone


def polar_angle_deg(sample: Sample) -> np.ndarray:
    """The angle from the +z axis (the normal, into the water), in degrees."""
    return np.degrees(np.arctan2(np.hypot(sample.L, sample.M), sample.N))


def fraction_masks(sample: Sample, geometry: Geometry) -> dict[str, np.ndarray]:
    """Which rows count towards each fraction metric."""
    masks = {
        "escape_fraction": np.ones(sample.weight.size, dtype=bool),
        "na_cone_fraction": cone_mask(sample, geometry),
    }
    for name, gap in geometry.front_gaps_mm.items():
        masks[name] = front_aperture_mask(sample, geometry, gap)
    return masks


class Tally:
    """What a comparison needs from rays, accumulated chunk by chunk.

    The power in each fraction metric (and, if ``per_ray``, the power each launched ray
    contributes, for the standard error), histograms of radius at the tissue top and of polar
    angle weighted by power, and the sums for Kish's effective sample size.
    """

    def __init__(self, geometry: Geometry, launched: int, per_ray: bool):
        self.geometry = geometry
        self.launched = launched
        names = [name for name, _, _ in FRACTION_METRICS]
        self.power = dict.fromkeys(names, 0.0)
        self.per_ray = {name: np.zeros(launched) for name in names} if per_ray else None
        self.counts = {key: np.zeros(len(edges) - 1) for key, edges in EDGES.items()}
        self.sum_weights = 0.0
        self.sum_squared_weights = 0.0
        self.rows = 0

    def add(self, sample: Sample) -> None:
        """Fold in a chunk of rays (``sample.launched`` is not used; the tally's is)."""
        weight = sample.weight
        for name, mask in fraction_masks(sample, self.geometry).items():
            self.power[name] += float(weight[mask].sum())
            if self.per_ray is not None:
                self.per_ray[name] += np.bincount(
                    sample.ray[mask], weights=weight[mask], minlength=self.launched
                )
        top_x, top_y = carry_to_tissue_top(sample, self.geometry)
        radius_um = 1000.0 * np.hypot(top_x, top_y)
        self.counts["radius_um"] += stats.histogram(radius_um, weight, RADIUS_EDGES_UM)
        self.counts["polar_angle_deg"] += stats.histogram(
            polar_angle_deg(sample), weight, ANGLE_EDGES_DEG
        )
        self.sum_weights += float(weight.sum())
        self.sum_squared_weights += float((weight**2).sum())
        self.rows += weight.size

    def fraction(self, name: str) -> float:
        """The power in a metric over the emitted power."""
        return self.power[name] / self.launched

    def effective_samples(self) -> float:
        """Kish's effective sample size of the rows added."""
        return stats.effective_sample_size(self.sum_weights, self.sum_squared_weights)


def tally_zemax(
    folder: Path, meta: dict[str, Any], geometry: Geometry, chunk_rows: int = CHUNK_ROWS
) -> tuple[Tally, int]:
    """Read a run's detector rows chunk by chunk into a ``Tally``; also count rows going down.

    Rows with ``N <= 0`` (light coming back through the detector) are not exit rays and are left
    out and counted; Z1 fails a run that has any, so this should be 0.

    Raises
    ------
    ValueError
        If a ray number is outside 1..``rays_launched`` or there is no upward detector row.
    """
    launched = int(meta["rays_launched"])
    detector = meta["object_numbers"]["detector"]
    initial_power = meta["source_power_w"] / launched
    tally = Tally(geometry, launched, per_ray=True)
    downward = 0
    names = ("ray_number", "x_mm", "y_mm", "L", "M", "N", "intensity_w", "hit_object")
    for chunk in read_rays_in_chunks(folder / "rays.csv.gz", names, chunk_rows):
        on_detector = chunk["hit_object"] == detector
        upward = chunk["N"] > 0
        downward += int((on_detector & ~upward).sum())
        keep = on_detector & upward
        index = chunk["ray_number"][keep] - 1
        if index.size and (index.min() < 0 or index.max() >= launched):
            raise ValueError(f"{folder}: ray_number outside 1..{launched}")
        tally.add(
            Sample(
                x_mm=chunk["x_mm"][keep],
                y_mm=chunk["y_mm"][keep],
                L=chunk["L"][keep],
                M=chunk["M"][keep],
                N=chunk["N"][keep],
                weight=chunk["intensity_w"][keep] / initial_power,
                ray=index,
                launched=launched,
            )
        )
    if tally.rows == 0:
        raise ValueError(f"{folder}: no upward detector rows (nothing escaped, or wrong object)")
    return tally, downward


def raycrafter_replicate(
    meta: dict[str, Any], geometry: Geometry, scene: dict[str, Any], photons: int, seed: int
) -> Sample:
    """One Stage A replicate for a Zemax run's phantom, emitter and mode, in the detector plane.

    The emitter and the box are those recorded in the run (``scene_from_meta``): the source
    volume (0.1 x 0.1 x 0.001 mm, isotropic) with its top face at the run's depth, and the 10 mm
    cube. Stage A reflects at both faces of the coverslip (the tissue/glass and the glass/water
    face, and the round trips inside the glass: raycrafter#317), the water being the medium the
    light leaves into. There is no total internal reflection here: the tissue is no denser than
    the water.
    """
    width_mm, height_mm, thickness_mm = scene["source_mm"]
    phantom = TissuePhantom(
        "Z1 sample",
        scattering_length_um=float(meta["scattering_length_um"]),
        anisotropy_g=float(meta["anisotropy_g"]),
        refractive_index=geometry.tissue_index,
        box_mm=tuple(scene["box_mm"]),
        wavelength_nm=1000.0 * float(meta["wavelength_um"]),
        fresnel=layout.MODES[meta["mode"]].raycrafter_fresnel,
    )
    emitter = Emitter(
        "box",
        size_x_um=1000.0 * width_mm,
        size_y_um=1000.0 * height_mm,
        thickness_um=1000.0 * thickness_mm,
        depth_um=float(meta["depth_um"]),
    )
    escaped = escaping_photons(
        phantom,
        emitter,
        photons,
        layers_above=[
            (geometry.glass_index, geometry.glass_thickness_mm),
            (geometry.water_index, math.inf),
        ],
        seed=seed,
    )
    x, y, L, M, N = carry_to_detector(escaped.x_mm, escaped.y_mm, escaped.L, escaped.M, geometry)
    return Sample(x, y, L, M, N, np.ones(x.size), np.arange(x.size), photons)


def data_checks(meta: dict[str, Any], tally: Tally, downward_rows: int) -> tuple[list[dict], list]:
    """Checks that the Zemax data are what the comparison assumes (failures) and warnings."""
    from_rows = tally.fraction("escape_fraction")
    stated = float(meta["escape_fraction"])
    checks = [
        {
            "name": "escape fraction from the rows equals meta.json's",
            "ok": abs(from_rows - stated) <= META_ESCAPE_AGREEMENT,
            "detail": f"rows {from_rows:.6f}, meta {stated:.6f}",
        },
        {
            "name": "no detector row travels downward",
            "ok": downward_rows == 0,
            "detail": f"{downward_rows} rows with N <= 0",
        },
    ]
    warnings = []
    truncation = meta.get("truncation", {}).get("power_fraction_of_emitted", 0.0)
    if truncation > TRUNCATION_WARNING:
        warnings.append(
            f"{truncation:.1%} of the emitted power is in rays cut at OpticStudio's intersection "
            "cap, so Zemax's escape fraction is low by about that much"
        )
    verified = meta.get("mode_mapping_verified")
    if verified is None or (isinstance(verified, dict) and not verified.get("ok", False)):
        warnings.append(
            "the interface probe did not confirm what this mode means in OpticStudio "
            f"(mode_mapping_verified = {verified!r})"
        )
    if meta["rays_read"] != meta["rays_launched"]:
        warnings.append(f"the ZRD holds {meta['rays_read']} of {meta['rays_launched']} rays")
    return checks, warnings


def compare_run(
    folder: Path,
    *,
    relative_folder: str = "",
    replicates: int = REPLICATES,
    photons: int | None = None,
    seed: int = SEED,
    in_focus_gap_mm: float | None = None,
    patent_gap_mm: float | None = None,
    sigma: float = stats.SIGMA,
    fraction_floor: float = stats.FRACTION_FLOOR,
    cdf_floor: float = stats.CDF_FLOOR,
    chunk_rows: int = CHUNK_ROWS,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compare one Z1 run folder with RayCrafter; return the result (JSON-ready) and histograms.

    Raises
    ------
    ValueError, OSError, KeyError
        If the run cannot be read or does not match the layout (the caller reports an ERROR).
    """
    meta = load_meta(folder)
    if meta["mode"] not in layout.MODES:
        raise ValueError(f"{folder}: unknown mode {meta['mode']!r}")
    scene = scene_from_meta(meta)
    geometry = geometry_from_meta(
        meta,
        in_focus_gap_mm=in_focus_water_gap_mm() if in_focus_gap_mm is None else in_focus_gap_mm,
        patent_gap_mm=patent_water_gap_mm() if patent_gap_mm is None else patent_gap_mm,
    )
    photons = int(photons or meta["rays_launched"])
    zemax, downward_rows = tally_zemax(folder, meta, geometry, chunk_rows)

    started = time.monotonic()
    pooled = Tally(replace(geometry), photons, per_ray=False)
    replicate_fractions = {name: [] for name, _, _ in FRACTION_METRICS}
    for index in range(replicates):
        tally = Tally(geometry, photons, per_ray=False)
        tally.add(raycrafter_replicate(meta, geometry, scene, photons, seed + index))
        for name in replicate_fractions:
            replicate_fractions[name].append(tally.fraction(name))
        for key in EDGES:
            pooled.counts[key] += tally.counts[key]
        pooled.sum_weights += tally.sum_weights
        pooled.sum_squared_weights += tally.sum_squared_weights
    seconds = time.monotonic() - started

    checks, warnings = data_checks(meta, zemax, downward_rows)
    fractions = {
        name: stats.compare_fraction(
            zemax.per_ray[name],
            np.array(replicate_fractions[name]),
            photons,
            sigma=sigma,
            floor=fraction_floor,
        )
        for name, _, _ in FRACTION_METRICS
    }
    distributions = {
        key: stats.compare_distribution(
            zemax.counts[key],
            zemax.effective_samples(),
            pooled.counts[key],
            pooled.effective_samples(),
            edges,
            sigma=sigma,
            floor=cdf_floor,
        )
        for key, edges in EDGES.items()
    }
    quantiles = {
        key: {
            f"p{int(100 * quantile)}": {
                "zemax": stats.histogram_quantile(zemax.counts[key], EDGES[key], quantile),
                "raycrafter": stats.histogram_quantile(pooled.counts[key], EDGES[key], quantile),
            }
            for quantile in (0.5, 0.9)
        }
        for key in EDGES
    }

    in_verdict = {name for name, _, counted in FRACTION_METRICS if counted}
    failing = [n for n, item in fractions.items() if item.verdict == stats.FAIL and n in in_verdict]
    failing += [name for name, item in distributions.items() if item.verdict == stats.FAIL]
    failing += [check["name"] for check in checks if not check["ok"]]
    result = {
        "mode": meta["mode"],
        "scattering_length_um": meta["scattering_length_um"],
        "depth_um": meta["depth_um"],
        "folder": str(folder),
        "relative_folder": relative_folder,
        "verdict": "FAIL" if failing else "PASS",
        "failing": failing,
        "zemax_rays_launched": int(meta["rays_launched"]),
        "zemax_detector_rows": zemax.rows,
        "raycrafter_photons_per_replicate": photons,
        "raycrafter_replicates": replicates,
        "raycrafter_seconds": round(seconds, 1),
        "ofa_front_gaps_mm": geometry.front_gaps_mm,
        "emitter_um": [1000.0 * size for size in scene["source_mm"]],
        "box_mm": list(scene["box_mm"]),
        "fractions": {name: item.as_dict() for name, item in fractions.items()},
        "distributions": {name: item.as_dict() for name, item in distributions.items()},
        "quantiles": quantiles,
        "checks": checks,
        "warnings": warnings,
    }
    histograms = {
        key: {"zemax": zemax.counts[key], "raycrafter": pooled.counts[key]} for key in EDGES
    }
    return result, {"histograms": histograms, "comparisons": distributions}


# --- finding the runs ------------------------------------------------------------------------


def expected_folders(set_name: str) -> list[str] | None:
    """The grid-point folders a set should hold (``None`` for a set of unknown extent).

    ``quick`` is the quick grid; ``full`` and ``rays<N>`` (the full grid with fewer rays,
    ``scatter_layout.set_name``) are the whole grid."""
    if set_name == "quick":
        points = layout.grid_points(layout.QUICK_SCATTERING_LENGTHS_UM, layout.QUICK_DEPTHS_UM)
    elif set_name == "full" or re.fullmatch(r"rays\d+", set_name):
        points = layout.grid_points()
    else:
        return None
    return [point.folder for point in points]


def found_folders(set_folder: Path) -> list[str]:
    """Grid-point folders (``<mode>/ls_<..>um/depth_<..>um``) present under a set, sorted."""
    pattern = "*/ls_*um/depth_*um"
    return sorted(
        str(path.relative_to(set_folder).as_posix())
        for path in set_folder.glob(pattern)
        if path.is_dir() and path.parent.parent.name in layout.MODES
    )


def failed_in_zemax(set_folder: Path, relative: str) -> list[Path]:
    """Failed attempts at a grid point (``failed_runs/<set>/<stamp>/<point>`` beside the output)."""
    root = set_folder
    while root.name != layout.OUTPUT_FOLDER and root.parent != root:
        root = root.parent
    if root.name != layout.OUTPUT_FOLDER:
        return []
    return sorted(root.parent.glob(f"failed_runs/{set_folder.name}/*/{relative}"))


def comparison_folder(set_folder: Path) -> Path:
    """Where the report goes: ``comparison/<set>`` beside the ``Zemax_reference_output`` folder."""
    set_folder = set_folder.resolve()
    for parent in set_folder.parents:
        if parent.name == layout.OUTPUT_FOLDER:
            return parent.parent / "comparison" / set_folder.relative_to(parent)
    return set_folder.parent / "comparison" / set_folder.name


def pinned_raycrafter_commit() -> str:
    """The RayCrafter commit pinned in ``pyproject.toml`` (``unknown`` if it cannot be read)."""
    try:
        text = (layout.REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    except OSError:
        return "unknown"
    match = re.search(r"raycrafter\.git@([0-9a-f]{40})", text)
    return match.group(1) if match else "unknown"


def compare_set(set_folder: Path, **options: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compare every grid point present in a set; return the report and the histograms.

    A point that raises anything (an unreadable file, a scene that differs from the layout, a
    crash) is an ERROR in the report and the others are still compared. A point whose run has not
    finished (no ``run.json``, which is written last), failed in Zemax or is absent is listed as
    not done. Only histograms are kept for plotting, so a whole set fits in memory.
    """
    set_folder = set_folder.resolve()
    options = dict(options)
    options["in_focus_gap_mm"] = options.get("in_focus_gap_mm") or in_focus_water_gap_mm()
    options["patent_gap_mm"] = options.get("patent_gap_mm") or patent_water_gap_mm()
    present = found_folders(set_folder)
    expected = expected_folders(set_folder.name)
    wanted = sorted(set(present) | set(expected or ()))
    points, plotting, errors, not_done = [], {}, [], []
    for relative in wanted:
        folder = set_folder / relative
        if relative not in present:
            failed = failed_in_zemax(set_folder, relative)
            reason = f"failed in Zemax, see {failed[-1]}" if failed else "no output yet"
            not_done.append({"folder": relative, "reason": reason})
        elif not (folder / "run.json").exists():
            reason = "run.json missing (still being written?)"
            not_done.append({"folder": relative, "reason": reason})
        else:
            try:
                result, data = compare_run(folder, relative_folder=relative, **options)
                points.append(result)
                plotting[relative] = data
            except Exception as problem:  # noqa: BLE001 - any crash is this point's ERROR
                errors.append({"folder": relative, "error": f"{type(problem).__name__}: {problem}"})

    if any(point["verdict"] == "FAIL" for point in points):
        verdict = "FAIL"
    elif errors:
        verdict = "ERROR"
    elif not_done or not points:
        verdict = "INCOMPLETE"
    else:
        verdict = "PASS"
    report = {
        "set": set_folder.name,
        "set_folder": str(set_folder),
        "verdict": verdict,
        "points_compared": len(points),
        "points_failed": sum(point["verdict"] == "FAIL" for point in points),
        "points_expected": len(expected) if expected is not None else None,
        "not_done": not_done,
        "errors": errors,
        "points": points,
        "settings": {
            "raycrafter_commit": pinned_raycrafter_commit(),
            "replicates": options.get("replicates", REPLICATES),
            "seed": options.get("seed", SEED),
            "sigma": options.get("sigma", stats.SIGMA),
            "fraction_floor": options.get("fraction_floor", stats.FRACTION_FLOOR),
            "cdf_floor": options.get("cdf_floor", stats.CDF_FLOOR),
            "na_cone": NA_CONE,
            "ofa_diameter_mm": OFA_DIAMETER_MM,
            "in_focus_water_gap_at_depth_0_mm": options["in_focus_gap_mm"],
            "patent_water_gap_at_depth_0_mm": options["patent_gap_mm"],
            "radius_bin_um": float(RADIUS_EDGES_UM[1] - RADIUS_EDGES_UM[0]),
            "angle_bin_deg": float(ANGLE_EDGES_DEG[1] - ANGLE_EDGES_DEG[0]),
            "tolerances": "decided, see log.md",
        },
        "zemax_side_differences": list(ZEMAX_SIDE_DIFFERENCES),
        "limits": list(LIMITS),
    }
    return report, plotting


# --- command line ----------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """The command line."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "set_folders", nargs="+", type=Path, help="Z1 set folder(s), e.g. .../quick"
    )
    parser.add_argument("--replicates", type=int, default=REPLICATES, help="RayCrafter replicates")
    parser.add_argument(
        "--photons", type=int, help="photons per replicate (default: the Zemax count)"
    )
    parser.add_argument("--seed", type=int, default=SEED, help="first RayCrafter seed")
    parser.add_argument("--output", type=Path, help="report folder (default: comparison/<set>)")
    parser.add_argument("--sigma", type=float, default=stats.SIGMA)
    parser.add_argument("--fraction-floor", type=float, default=stats.FRACTION_FLOOR)
    parser.add_argument("--cdf-floor", type=float, default=stats.CDF_FLOOR)
    parser.add_argument(
        "--in-focus-gap-mm",
        type=float,
        help="water gap at depth 0 for the OFA (default: water_gap_in_focus_mm of reproduction/)",
    )
    parser.add_argument("--no-plots", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Compare each set; print the verdicts; return the worst exit status."""
    arguments = build_parser().parse_args(argv)
    if arguments.output is not None and len(arguments.set_folders) > 1:
        print("--output works with one set folder", file=sys.stderr)
        return 2
    if arguments.replicates < 1:
        print("--replicates must be at least 1", file=sys.stderr)
        return 2
    options = {
        "replicates": arguments.replicates,
        "photons": arguments.photons,
        "seed": arguments.seed,
        "sigma": arguments.sigma,
        "fraction_floor": arguments.fraction_floor,
        "cdf_floor": arguments.cdf_floor,
        "in_focus_gap_mm": arguments.in_focus_gap_mm,
    }
    verdicts = []
    for set_folder in arguments.set_folders:
        if not set_folder.is_dir():
            print(f"ERROR: {set_folder} is not a folder", file=sys.stderr)
            verdicts.append("ERROR")
            continue
        try:
            destination = arguments.output or comparison_folder(set_folder)
            check_not_reference_output(destination)
            report, plotting = compare_set(set_folder, **options)
            write_report(report, plotting, destination, plots=not arguments.no_plots)
        except Exception as problem:  # noqa: BLE001 - never exit with the FAIL status by accident
            print(f"ERROR: {set_folder}: {type(problem).__name__}: {problem}", file=sys.stderr)
            verdicts.append("ERROR")
            continue
        print(markdown_report(report).split("## Fractions")[0].strip())
        print(f"report: {destination}")
        verdicts.append(report["verdict"])
    # the worst verdict of the sets (a failure is not hidden by an incomplete set)
    return EXIT_STATUS[min(verdicts, key=STATUS_ORDER.index)]


if __name__ == "__main__":
    sys.exit(main())
