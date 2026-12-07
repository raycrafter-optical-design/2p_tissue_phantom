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
  crosses a O4.4 mm disc at the objective's front-vertex plane (the patent's working distance
  above the coverslip, as ``reproduction/`` places it), the rays carried straight through the
  water from the detector.

Fractions are compared as ``|difference| <= max(4 * combined SE, 0.5 points of emitted)``,
distributions by the Kolmogorov-Smirnov distance ``D <= max(D_4sigma, 0.02)`` (``compare_stats``;
the tolerances are proposed in ``log.md``). The report puts failures first: ``comparison.json``,
``comparison.md`` and plots go in ``comparison/<set>/`` beside ``Zemax_reference_output/`` (never
into it: ``reference_guard`` forbids that and this refuses too). A grid point that has not been
run is listed, not skipped silently, and the verdict is then at best INCOMPLETE.

Usage::

    uv run python -m phantom_tools.zemax.compare_sample \\
        zemax_runs/z1_sample_only/Zemax_reference_output/quick
    uv run compare-sample <set folder> [<set folder> ...] --replicates 8

The exit status is 0 for PASS, 1 for FAIL, 2 for ERROR (a run could not be read) and 3 for
INCOMPLETE (grid points missing, nothing failed).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom, escaping_photons

from phantom_tools.reference_guard import REFERENCE_FOLDER
from phantom_tools.zemax import compare_stats as stats
from phantom_tools.zemax import scatter_layout as layout
from phantom_tools.zemax.ray_csv import RayRun, load_run

REPLICATES = 8
SEED = 0
NA_CONE = 0.95
OFA_DIAMETER_MM = 4.4  # the Olympus front surface's clear diameter (objectives/, surface 1: 2.201)
# The patent's working distance (embodiment 4): the front vertex is this far above the coverslip's
# top, as reproduction/zinter_levene_design.py places the objective.
OBJECTIVE_WORKING_DISTANCE_MM = 2.05
META_ESCAPE_AGREEMENT = 1e-4  # rows against meta.json, in fractions of the emitted power
TRUNCATION_WARNING = 0.01  # share of emitted power in rays cut by Zemax's intersection cap
FRACTION_METRICS = (
    ("escape_fraction", "escape fraction"),
    ("na_cone_fraction", f"inside NA {NA_CONE} cone"),
    ("ofa_fraction", f"OFA (O{OFA_DIAMETER_MM} mm at front vertex)"),
)
DISTRIBUTIONS = (
    ("radius_um", "radius at tissue top (um)"),
    ("polar_angle_deg", "polar angle in water (deg)"),
)
STATUS_ORDER = ("FAIL", "ERROR", "INCOMPLETE", "PASS")
EXIT_STATUS = {"PASS": 0, "FAIL": 1, "ERROR": 2, "INCOMPLETE": 3}

# Zemax-side differences, stated and not copied (RUN_ZEMAX_SCATTERING.md; Rob decides)
ZEMAX_SIDE_DIFFERENCES = (
    "fresnel mode only: OpticStudio also traces the reflection at the coverslip/water face and "
    "repeated reflections inside the coverslip (about 0.4 % each); RayCrafter has one Fresnel at "
    "the tissue top.",
    "fresnel mode only: each Zemax ray has a definite random polarisation, RayCrafter uses the "
    "s/p mean (equal in expectation); N-BK7 absorbs about 2e-4 per mm in OpticStudio, "
    "RayCrafter's Stage A has no coverslip.",
    "OpticStudio cuts a ray at 4000 intersections (a bulk scatter counts as one); the share of "
    "power this affects is in each run's meta.json and shown as a warning when above 1 %.",
)


@dataclass(frozen=True)
class Geometry:
    """The planar stack between the tissue top (z = 0) and the detector, and what is beyond."""

    tissue_index: float
    glass_index: float
    water_index: float
    glass_thickness_mm: float
    water_gap_mm: float  # detector above the coverslip
    front_vertex_above_coverslip_mm: float = OBJECTIVE_WORKING_DISTANCE_MM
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


def geometry_from_meta(meta: dict[str, Any], *, working_distance_mm: float) -> Geometry:
    """The stack of a Zemax run, from its ``meta.json``."""
    thickness = float(meta["coverslip"]["thickness_mm"])
    return Geometry(
        tissue_index=float(meta["tissue_index"]),
        glass_index=float(meta["coverslip"]["index"]),
        water_index=float(meta["water_index"]),
        glass_thickness_mm=thickness,
        water_gap_mm=float(meta["detector_z_mm"]) - thickness,
        front_vertex_above_coverslip_mm=working_distance_mm,
    )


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


def front_aperture_mask(sample: Sample, geometry: Geometry) -> np.ndarray:
    """Which rays cross the OFA disc: straight through the water to the front-vertex plane."""
    distance = geometry.front_vertex_above_coverslip_mm - geometry.water_gap_mm
    radius = np.hypot(
        sample.x_mm + sample.L / sample.N * distance, sample.y_mm + sample.M / sample.N * distance
    )
    return radius <= geometry.ofa_diameter_mm / 2.0


def cone_mask(sample: Sample, geometry: Geometry) -> np.ndarray:
    """Which rays travel inside the NA cone in the water (``n sin(theta) <= NA``)."""
    return np.hypot(sample.L, sample.M) * geometry.water_index <= geometry.na_cone


def polar_angle_deg(sample: Sample) -> np.ndarray:
    """The angle from the +z axis (the normal, into the water), in degrees."""
    return np.degrees(np.arccos(np.clip(sample.N, -1.0, 1.0)))


def power_per_launched_ray(sample: Sample, mask: np.ndarray | None = None) -> np.ndarray:
    """The power each launched ray contributes (zero for those that contribute none)."""
    selected = np.ones(sample.weight.size, bool) if mask is None else mask
    return np.bincount(
        sample.ray[selected], weights=sample.weight[selected], minlength=sample.launched
    )


def zemax_sample(run: RayRun) -> tuple[Sample, int]:
    """The detector rows of a Zemax run as a ``Sample``; also the number of rows that went down.

    Rows with ``N <= 0`` (light coming back through the detector) are not exit rays and are left
    out and counted; Z1 fails a run that has any, so this should be 0.
    """
    rays = run.rays
    on_detector = run.rows_at("detector")
    upward = rays["N"] > 0
    keep = on_detector & upward
    launched = int(run.meta["rays_launched"])
    index = rays["ray_number"][keep] - 1
    if index.size and (index.min() < 0 or index.max() >= launched):
        raise ValueError(f"{run.folder}: ray_number outside 1..{launched}")
    sample = Sample(
        x_mm=rays["x_mm"][keep],
        y_mm=rays["y_mm"][keep],
        L=rays["L"][keep],
        M=rays["M"][keep],
        N=rays["N"][keep],
        weight=run.relative_weights()[keep],
        ray=index,
        launched=launched,
    )
    return sample, int((on_detector & ~upward).sum())


def raycrafter_replicate(
    meta: dict[str, Any], geometry: Geometry, photons: int, seed: int
) -> Sample:
    """One Stage A replicate for a Zemax run's phantom, emitter and mode, in the detector plane.

    The emitter is the source volume of Z1 (0.1 x 0.1 x 0.001 mm, isotropic) with its top face at
    the run's depth; the box is Z1's 10 mm cube. The glass above the tissue sets the Fresnel
    reflection, the water the total internal reflection (none here: the tissue is no denser).
    """
    width_um, height_um, thickness_um = (1000.0 * size for size in layout.SOURCE_FULL_WIDTH_MM)
    phantom = TissuePhantom(
        "Z1 sample",
        scattering_length_um=float(meta["scattering_length_um"]),
        anisotropy_g=float(meta["anisotropy_g"]),
        refractive_index=geometry.tissue_index,
        box_mm=(layout.TISSUE_SIZE_MM,) * 3,
        wavelength_nm=1000.0 * float(meta["wavelength_um"]),
        fresnel=layout.MODES[meta["mode"]].raycrafter_fresnel,
    )
    emitter = Emitter(
        "box",
        size_x_um=width_um,
        size_y_um=height_um,
        thickness_um=thickness_um,
        depth_um=float(meta["depth_um"]),
    )
    escaped = escaping_photons(
        phantom,
        emitter,
        photons,
        medium_above_index=geometry.glass_index,
        lowest_index_above=geometry.water_index,
        seed=seed,
    )
    x, y, L, M, N = carry_to_detector(escaped.x_mm, escaped.y_mm, escaped.L, escaped.M, geometry)
    return Sample(x, y, L, M, N, np.ones(x.size), np.arange(x.size), photons)


def fraction_inputs(
    zemax: Sample, replicates: list[Sample], geometry: Geometry
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Per metric: Zemax's power per launched ray and RayCrafter's fraction per replicate."""
    masks = {
        "escape_fraction": lambda sample: np.ones(sample.weight.size, bool),
        "na_cone_fraction": lambda sample: cone_mask(sample, geometry),
        "ofa_fraction": lambda sample: front_aperture_mask(sample, geometry),
    }
    return {
        name: (
            power_per_launched_ray(zemax, mask(zemax)),
            np.array([mask(sample).sum() / sample.launched for sample in replicates]),
        )
        for name, mask in masks.items()
    }


def distribution_inputs(
    zemax: Sample, replicates: list[Sample], geometry: Geometry
) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
    """Per distribution: Zemax values, Zemax weights, RayCrafter values, RayCrafter weights."""

    def radius_um(x_mm, y_mm):
        return 1000.0 * np.hypot(x_mm, y_mm)

    zemax_top = carry_to_tissue_top(zemax, geometry)
    replicate_tops = [carry_to_tissue_top(sample, geometry) for sample in replicates]
    values = {
        "radius_um": (
            radius_um(*zemax_top),
            np.concatenate([radius_um(*top) for top in replicate_tops]),
        ),
        "polar_angle_deg": (
            polar_angle_deg(zemax),
            np.concatenate([polar_angle_deg(sample) for sample in replicates]),
        ),
    }
    return {
        name: (zemax_values, zemax.weight, rc_values, np.ones(rc_values.size))
        for name, (zemax_values, rc_values) in values.items()
    }


def data_checks(run: RayRun, sample: Sample, downward_rows: int) -> tuple[list[dict], list[str]]:
    """Checks that the Zemax data are what the comparison assumes (failures) and warnings."""
    meta = run.meta
    from_rows = float(sample.weight.sum() / sample.launched)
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
        {
            "name": "the detector saw rays",
            "ok": sample.x_mm.size > 0,
            "detail": f"{sample.x_mm.size} detector rows",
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
    run: RayRun,
    *,
    relative_folder: str = "",
    replicates: int = REPLICATES,
    photons: int | None = None,
    seed: int = SEED,
    working_distance_mm: float = OBJECTIVE_WORKING_DISTANCE_MM,
    sigma: float = stats.SIGMA,
    fraction_floor: float = stats.FRACTION_FLOOR,
    cdf_floor: float = stats.CDF_FLOOR,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compare one Z1 run with RayCrafter; return the result (JSON-ready) and the plotting data."""
    meta = run.meta
    if meta["mode"] not in layout.MODES:
        raise ValueError(f"{run.folder}: unknown mode {meta['mode']!r}")
    geometry = geometry_from_meta(meta, working_distance_mm=working_distance_mm)
    zemax, downward_rows = zemax_sample(run)
    photons = int(photons or meta["rays_launched"])
    started = time.monotonic()
    samples = [
        raycrafter_replicate(meta, geometry, photons, seed + index) for index in range(replicates)
    ]
    seconds = time.monotonic() - started

    checks, warnings = data_checks(run, zemax, downward_rows)
    fractions = {
        name: stats.compare_fraction(
            per_ray, per_replicate, photons, sigma=sigma, floor=fraction_floor
        )
        for name, (per_ray, per_replicate) in fraction_inputs(zemax, samples, geometry).items()
    }
    distribution_data = distribution_inputs(zemax, samples, geometry)
    distributions = {
        name: stats.compare_distribution(*arrays, sigma=sigma, floor=cdf_floor)
        for name, arrays in distribution_data.items()
    }
    quantiles = {
        name: {
            f"p{int(100 * quantile)}": {
                "zemax": stats.weighted_quantile(zv, zw, quantile),
                "raycrafter": stats.weighted_quantile(rv, rw, quantile),
            }
            for quantile in (0.5, 0.9)
        }
        for name, (zv, zw, rv, rw) in distribution_data.items()
    }

    failing = [name for name, item in fractions.items() if item.verdict == stats.FAIL]
    failing += [name for name, item in distributions.items() if item.verdict == stats.FAIL]
    failing += [check["name"] for check in checks if not check["ok"]]
    result = {
        "mode": meta["mode"],
        "scattering_length_um": meta["scattering_length_um"],
        "depth_um": meta["depth_um"],
        "folder": str(run.folder),
        "relative_folder": relative_folder,
        "verdict": "FAIL" if failing else "PASS",
        "failing": failing,
        "zemax_rays_launched": int(meta["rays_launched"]),
        "raycrafter_photons_per_replicate": photons,
        "raycrafter_replicates": replicates,
        "raycrafter_seconds": round(seconds, 1),
        "fractions": {name: item.as_dict() for name, item in fractions.items()},
        "distributions": {name: item.as_dict() for name, item in distributions.items()},
        "quantiles": quantiles,
        "checks": checks,
        "warnings": warnings,
    }
    plotting = {"distributions": distribution_data, "comparisons": distributions}
    return result, plotting


# --- finding the runs ------------------------------------------------------------------------


def expected_folders(set_name: str) -> list[str] | None:
    """The grid-point folders a set should hold (``None`` for a set of unknown extent)."""
    if set_name == "quick":
        points = layout.grid_points(layout.QUICK_SCATTERING_LENGTHS_UM, layout.QUICK_DEPTHS_UM)
    elif set_name == "full":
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


def comparison_folder(set_folder: Path) -> Path:
    """Where the report goes: ``comparison/<set>`` beside the ``Zemax_reference_output`` folder."""
    set_folder = set_folder.resolve()
    for parent in set_folder.parents:
        if parent.name == layout.OUTPUT_FOLDER:
            return parent.parent / "comparison" / set_folder.relative_to(parent)
    return set_folder.parent / "comparison" / set_folder.name


def check_not_reference_output(path: Path) -> None:
    """Refuse a path inside a ``*_reference_output`` folder (ground truth is never written to)."""
    if REFERENCE_FOLDER.search(path.resolve().as_posix() + "/"):
        raise ValueError(f"refusing to write into reference output: {path}")


def pinned_raycrafter_commit() -> str:
    """The RayCrafter commit pinned in ``pyproject.toml`` (``unknown`` if it cannot be read)."""
    try:
        text = (layout.REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    except OSError:
        return "unknown"
    match = re.search(r"raycrafter\.git@([0-9a-f]{40})", text)
    return match.group(1) if match else "unknown"


def compare_set(set_folder: Path, **options: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compare every grid point present in a set; return the report and the plotting data.

    A point whose run cannot be read is an ERROR in the report (the others are still compared);
    a point whose run has not finished (no ``run.json``, which is written last) or is absent is
    listed as not done.
    """
    set_folder = set_folder.resolve()
    present = found_folders(set_folder)
    expected = expected_folders(set_folder.name)
    wanted = sorted(set(present) | set(expected or ()))
    points, plotting, errors, not_done = [], {}, [], []
    for relative in wanted:
        folder = set_folder / relative
        if relative not in present:
            not_done.append({"folder": relative, "reason": "no output yet"})
        elif not (folder / "run.json").exists():
            not_done.append(
                {"folder": relative, "reason": "run.json missing (still being written?)"}
            )
        else:
            try:
                result, data = compare_run(load_run(folder), relative_folder=relative, **options)
                points.append(result)
                plotting[relative] = data
            except (OSError, ValueError, KeyError, json.JSONDecodeError) as problem:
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
            "working_distance_mm": options.get(
                "working_distance_mm", OBJECTIVE_WORKING_DISTANCE_MM
            ),
            "tolerances": "proposed, see log.md",
        },
        "zemax_side_differences": list(ZEMAX_SIDE_DIFFERENCES),
    }
    return report, plotting


# --- the report ------------------------------------------------------------------------------


def _json_safe(value: Any) -> Any:
    """Replace non-finite numbers by strings so that the JSON is standard."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item) for item in value]
    return value


def _point_label(point: dict[str, Any]) -> str:
    return (
        f"{point['mode']}, l_s {point['scattering_length_um']:g} um, depth {point['depth_um']:g} um"
    )


def markdown_report(report: dict[str, Any]) -> str:
    """The report as Markdown: the verdict and every failure first, then the numbers."""
    settings = report["settings"]
    lines = [f"# Z1 comparison, set `{report['set']}`: Zemax NSC against RayCrafter Stage A", ""]
    headline = (
        f"**VERDICT: {report['verdict']}.** {report['points_compared']} grid points compared"
        + (f" of {report['points_expected']} expected" if report["points_expected"] else "")
        + f", {report['points_failed']} failed."
    )
    lines += [headline, ""]
    for point in report["points"]:
        if point["verdict"] == "FAIL":
            lines.append(f"- **FAIL** {_point_label(point)}: {', '.join(point['failing'])}")
    for item in report["errors"]:
        lines.append(f"- **ERROR** `{item['folder']}`: {item['error']}")
    for item in report["not_done"]:
        lines.append(f"- **NOT DONE** `{item['folder']}`: {item['reason']}")
    lines += [""]
    lines += [
        f"RayCrafter commit `{settings['raycrafter_commit'][:10]}`, {settings['replicates']} "
        f"replicates of the Zemax photon count (seeds {settings['seed']} up). Tolerance, "
        f"**proposed** (log.md): fractions {settings['sigma']:g} x combined SE with a floor of "
        f"{settings['fraction_floor'] * 100:g} points of emitted; distributions KS distance "
        f"D at the same tail probability with a floor of {settings['cdf_floor']:g}.",
        "",
    ]

    lines += ["## Fractions of the emitted power", ""]
    lines += [
        "| point | quantity | Zemax | RayCrafter | difference | sigma | tolerance | verdict |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for point in report["points"]:
        for key, label in FRACTION_METRICS:
            item = point["fractions"][key]
            verdict = "FAIL" if item["verdict"] == "FAIL" else "pass"
            mark = f"**{item['verdict']}**" if item["verdict"] == "FAIL" else verdict
            lines.append(
                f"| {_point_label(point)} | {label} | "
                f"{item['zemax']:.4f} +- {item['zemax_standard_error']:.4f} | "
                f"{item['raycrafter']:.4f} +- {item['raycrafter_standard_error']:.4f} | "
                f"{item['difference']:+.4f} | {_sigma_text(item['sigmas'])} | "
                f"{item['tolerance']:.4f} ({item['tolerance_set_by']}) | {mark} |"
            )
    lines += ["", "## Distributions (KS distance D between the CDFs)", ""]
    lines += [
        "| point | quantity | D | tolerance | median Zemax / RayCrafter | p90 Zemax / RayCrafter "
        "| verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for point in report["points"]:
        for key, label in DISTRIBUTIONS:
            item = point["distributions"][key]
            median = point["quantiles"][key]["p50"]
            upper = point["quantiles"][key]["p90"]
            mark = f"**{item['verdict']}**" if item["verdict"] == "FAIL" else "pass"
            lines.append(
                f"| {_point_label(point)} | {label} | {item['max_abs_cdf_difference']:.4f} "
                f"(at {item['at_value']:.4g}) | {item['tolerance']:.4f} "
                f"({item['tolerance_set_by']}) | {median['zemax']:.4g} / {median['raycrafter']:.4g} "
                f"| {upper['zemax']:.4g} / {upper['raycrafter']:.4g} | {mark} |"
            )

    notes = [
        f"- {_point_label(point)}: {text}"
        for point in report["points"]
        for text in point["warnings"]
    ]
    notes += [
        f"- **FAIL** {_point_label(point)}: check `{check['name']}`: {check['detail']}"
        for point in report["points"]
        for check in point["checks"]
        if not check["ok"]
    ]
    if notes:
        lines += ["", "## Warnings and failed data checks", ""] + notes
    lines += ["", "## Zemax-side differences (stated, not copied; Rob decides)", ""]
    lines += [f"- {text}" for text in report["zemax_side_differences"]]
    lines += [
        "",
        "<details><summary>More detail: what is compared</summary>",
        "",
        "Zemax rows are the segments that hit the detector in the water, 0.02 mm above the "
        "coverslip. RayCrafter's escaped photons are carried through the coverslip and water "
        "(Snell's law, straight rays) to the same plane. Radius is taken at the tissue top by "
        "carrying the Zemax rays back the same way. Angles are in the water, where Zemax "
        "records them. The OFA is the share crossing a "
        f"O{settings['ofa_diameter_mm']:g} mm disc at the front-vertex plane, "
        f"{settings['working_distance_mm']:g} mm above the coverslip (the patent's working "
        "distance, as `reproduction/` places the objective), the rays straight through the "
        "water. The plan's NA 0.95 cone is `n sin(theta) <= 0.95` in the water. The error of a "
        "Zemax fraction is the spread of its per-ray power; RayCrafter's is the larger of the "
        "binomial and the replicate error.",
        "",
        "</details>",
        "",
    ]
    return "\n".join(lines)


def _sigma_text(sigmas: Any) -> str:
    return "inf" if sigmas == "inf" or sigmas == math.inf else f"{sigmas:.1f}"


def write_report(
    report: dict[str, Any], plotting: dict[str, Any], folder: Path, plots: bool = True
):
    """Write ``comparison.json``, ``comparison.md`` and the plots into ``folder``."""
    check_not_reference_output(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "comparison.json").write_text(
        json.dumps(_json_safe(report), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    (folder / "comparison.md").write_text(markdown_report(report), encoding="utf-8")
    if plots and report["points"]:
        draw_plots(report, plotting, folder)


# --- the plots -------------------------------------------------------------------------------


def draw_plots(report: dict[str, Any], plotting: dict[str, Any], folder: Path) -> None:
    """One figure per grid point (CDFs and their difference), and a summary of the margins."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for point in report["points"]:
        relative = point["relative_folder"]
        data = plotting[relative]
        figure, axes = plt.subplots(2, 2, figsize=(9, 6), sharex="col", height_ratios=(3, 1.5))
        for column, (key, label) in enumerate(DISTRIBUTIONS):
            zemax_values, zemax_weights, rc_values, rc_weights = data["distributions"][key]
            grid, difference = stats.weighted_cdf_difference(
                zemax_values, zemax_weights, rc_values, rc_weights
            )
            zemax_cdf = _cdf_at(grid, zemax_values, zemax_weights)
            comparison = data["comparisons"][key]
            colour = "tab:red" if comparison.verdict == stats.FAIL else "tab:green"
            axes[0, column].step(grid, zemax_cdf, where="post", label="Zemax")
            axes[0, column].step(
                grid, zemax_cdf + difference, where="post", ls="--", label="RayCrafter"
            )
            axes[0, column].set_ylabel("cumulative fraction")
            axes[0, column].set_title(
                f"{label}\nD = {comparison.max_abs_cdf_difference:.4f}, tolerance "
                f"{comparison.tolerance:.4f}: {comparison.verdict}",
                color=colour,
                fontsize=9,
            )
            axes[0, column].legend()
            axes[1, column].step(grid, difference, where="post", color=colour)
            for sign in (1, -1):
                axes[1, column].axhline(sign * comparison.tolerance, color="k", ls=":", lw=1)
            axes[1, column].set_ylabel("RayCrafter - Zemax")
            axes[1, column].set_xlabel(label)
        figure.suptitle(f"{_point_label(point)}: {point['verdict']}")
        figure.tight_layout()
        figure.savefig(folder / f"{relative.replace('/', '_')}.png", dpi=110)
        plt.close(figure)

    _draw_summary(report, folder, plt)


def _cdf_at(grid: np.ndarray, values: np.ndarray, weights: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="stable")
    cumulative = np.concatenate(([0.0], np.cumsum(weights[order]))) / weights.sum()
    return cumulative[np.searchsorted(values[order], grid, side="right")]


def _draw_summary(report: dict[str, Any], folder: Path, plt: Any) -> None:
    """How close each comparison is to its tolerance (1 is the limit; red is a failure)."""
    rows = []
    for point in report["points"]:
        for key, label in FRACTION_METRICS:
            item = point["fractions"][key]
            rows.append(
                (f"{_point_label(point)}: {label}", abs(item["difference"]) / item["tolerance"])
            )
        for key, label in DISTRIBUTIONS:
            item = point["distributions"][key]
            rows.append((f"{_point_label(point)}: {label}", item["ratio_to_tolerance"]))
    figure, axis = plt.subplots(figsize=(9, 0.3 * len(rows) + 1.5))
    positions = np.arange(len(rows))
    ratios = np.array([ratio for _, ratio in rows])
    axis.barh(positions, ratios, color=np.where(ratios > 1, "tab:red", "tab:green"))
    axis.axvline(1.0, color="k", ls="--")
    axis.set_yticks(positions, [label for label, _ in rows], fontsize=7)
    axis.invert_yaxis()
    axis.set_xlabel("difference / tolerance (above 1 fails)")
    axis.set_title(f"Z1 comparison, set {report['set']}: {report['verdict']}")
    figure.tight_layout()
    figure.savefig(folder / "summary.png", dpi=110)
    plt.close(figure)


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
    parser.add_argument("--working-distance-mm", type=float, default=OBJECTIVE_WORKING_DISTANCE_MM)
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
        "working_distance_mm": arguments.working_distance_mm,
    }
    verdicts = []
    for set_folder in arguments.set_folders:
        if not set_folder.is_dir():
            print(f"ERROR: {set_folder} is not a folder", file=sys.stderr)
            verdicts.append("ERROR")
            continue
        destination = arguments.output or comparison_folder(set_folder)
        check_not_reference_output(destination)
        report, plotting = compare_set(set_folder, **options)
        write_report(report, plotting, destination, plots=not arguments.no_plots)
        print(markdown_report(report).split("## Fractions")[0].strip())
        print(f"report: {destination}")
        verdicts.append(report["verdict"])
    # the worst verdict of the sets (a failure is not hidden by an incomplete set)
    return EXIT_STATUS[min(verdicts, key=STATUS_ORDER.index)]


if __name__ == "__main__":
    sys.exit(main())
