"""Z2 comparison: each ray's fate in Zemax's sequential trace against RayCrafter's (issue #33).

::

    uv run compare-sequential quick          # or full, rays<N>, ..._model_glass

reads, for each design, the inputs (``zemax_runs/z2_sequential/inputs/<design>/``) and Zemax's
raw output (``.../Zemax_reference_output/<set>/<design>/traced_rays.csv.gz``), never Zemax itself,
and writes ``zemax_runs/z2_sequential/comparison/<set>/comparison.json`` and ``README.md``.

**Zemax's place of a ray.** The batch trace's vignetting code is the first surface whose aperture
stopped the ray; Zemax traces on past it, so a vignetted ray may also get an error further on.
The error code is the *kind* of error, not a surface: 2, the ray missed a surface; 3, total
internal reflection (Z2's quick sets, traced to every surface, show this: 2 and 3 are the only
codes, they appear at whichever surface the ray fails, and 3 only where the index falls, with the
direction unchanged). So the first surface that stopped a ray is its vignetting code if it has
one (no ray in the quick sets has an error before its vignetting surface), else, for a ray with
an error, the first surface with an error in ``per_surface.npz``. A ray with an error, no
vignetting and no per-surface trace is ``ERROR_SURFACE_UNKNOWN``, a disagreement. (Up to
2026-12-08 the error code was read as a surface number: 2 and 3 became the coverslip and the
objective's front, and most rays lost inside the objective were put there.) That surface is turned into a
``z2_layout`` place by where it is: in front of the objective's front surface (TIR or window
rim), the front surface itself, inside the objective, an element behind it, or the image
surface. A ray that reaches the image unstopped is on the detector or beside it by RayCrafter's
own test (``raycrafter.core.detector.contains``, and the image's clear opening).

**Verdict** (plan WP6 Z2, decided in issue #33). For a design of real lenses:

- PASS if the place agrees for at least ``AGREEMENT_MIN`` (99.5 %) of the rays and the share on
  the detector differs by at most ``DETECTOR_DIFFERENCE_MAX`` (0.5 points of the rays traced);
- FAIL otherwise; ERROR if Zemax's output cannot be read or does not hold the rays it should.

A design with a surrogate (a black box) would be REPORTED, without a threshold. The set's verdict
is the worst of its designs, INCOMPLETE if a design has no output. Exit status: 0 PASS (or
REPORTED), 1 FAIL, 2 ERROR, 3 INCOMPLETE.

Two diagnostics are reported, not judged: agreement of the first surface each ray is lost at
(RayCrafter's from a surface-by-surface trace), and RayCrafter's own places against those its
surface-by-surface trace gives (a check of this comparison's mapping).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.zemax import z2_layout as layout

AGREEMENT_MIN = 0.995
DETECTOR_DIFFERENCE_MAX = 0.005
VERDICT_ORDER = ("PASS", "REPORTED", "INCOMPLETE", "FAIL", "ERROR")  # worst last
EXIT_STATUS = {"PASS": 0, "REPORTED": 0, "FAIL": 1, "ERROR": 2, "INCOMPLETE": 3}
SHOWN_DISAGREEMENTS = 20
NOT_STOPPED = -1
UNKNOWN_SURFACE = -3  # stopped by an error at a surface the output does not give
MISSED_SURFACE_CODE = 2  # the batch trace's error codes (see the module's description)
TIR_CODE = 3


# --------------------------------------------------------------------------------------------
# Places
# --------------------------------------------------------------------------------------------


def first_stopping_surface(
    error_code: np.ndarray, vignette_code: np.ndarray, error_surface: np.ndarray | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """The first surface that stopped each ray (NOT_STOPPED if none, UNKNOWN_SURFACE if an
    error stopped it at a surface not known), and whether that was a total internal reflection.

    ``error_code`` and ``vignette_code`` are the batch trace's to the image surface;
    ``error_surface`` is the first surface with an error (NOT_STOPPED if none,
    UNKNOWN_SURFACE if not traced surface by surface: ``error_surfaces``)."""
    error_code = np.asarray(error_code, dtype=int)
    vignette_code = np.asarray(vignette_code, dtype=int)
    if error_surface is None:
        error_surface = np.where(error_code != 0, UNKNOWN_SURFACE, NOT_STOPPED)
    error_surface = np.asarray(error_surface, dtype=int)
    big = np.iinfo(int).max
    at_error = np.where(error_surface > 0, error_surface, big)
    at_vignette = np.where(vignette_code > 0, vignette_code, big)
    surface = np.minimum(at_error, at_vignette)
    by_error = (error_code != 0) & (at_error < at_vignette)
    tir = by_error & (error_code == TIR_CODE)
    surface = np.where(surface == big, NOT_STOPPED, surface)
    unknown = (error_code != 0) & (vignette_code <= 0) & (error_surface == UNKNOWN_SURFACE)
    return np.where(unknown, UNKNOWN_SURFACE, surface), tir & ~unknown


def error_surfaces(per_surface: Path, ray_ids: np.ndarray, error_code: np.ndarray) -> np.ndarray:
    """For each ray, the first surface at which ``per_surface.npz`` has an error (NOT_STOPPED if
    none; UNKNOWN_SURFACE for a ray with an error that is not in the file or no file)."""
    error_code = np.asarray(error_code, dtype=int)
    found = np.where(error_code != 0, UNKNOWN_SURFACE, NOT_STOPPED)
    if not per_surface.is_file():
        return found
    with np.load(per_surface, allow_pickle=False) as data:
        traced_ids = np.asarray(data["ray_id"])
        surfaces = np.asarray(data["surface"])
        errors = np.asarray(data["error_code"])  # surfaces x rays
    has_error = (errors != 0).any(axis=0)
    first = np.where(has_error, surfaces[np.argmax(errors != 0, axis=0)], NOT_STOPPED)
    column = {int(ray): number for number, ray in enumerate(traced_ids)}
    for row, ray in enumerate(np.asarray(ray_ids).tolist()):
        if ray in column:
            found[row] = first[column[ray]]
    return found


def on_image_places(
    image_x: np.ndarray, image_y: np.ndarray, manifest: dict[str, Any]
) -> np.ndarray:
    """The place of rays that reach the image surface: outside its opening, beside the detector
    or on it, by RayCrafter's own tests."""
    from raycrafter.core.detector import contains
    from raycrafter.core.state import Detector, DetectorShape

    x, y = np.asarray(image_x, dtype=float), np.asarray(image_y, dtype=float)
    places = np.full(x.shape, layout.DETECTOR, dtype=object)
    semi = manifest.get("image_semi_aperture_mm")
    inside = np.ones(x.shape, bool) if semi is None else np.hypot(x, y) <= semi
    if manifest.get("detector") is not None:
        spec = dict(manifest["detector"])
        spec["shape"] = DetectorShape(spec["shape"])
        places[inside & ~contains(Detector(**spec), x, y)] = layout.BESIDE_DETECTOR
    places[~inside] = layout.IMAGE_PLANE
    return places


def surface_places(
    surface: np.ndarray,
    tir: np.ndarray,
    image_x: np.ndarray,
    image_y: np.ndarray,
    manifest: dict[str, Any],
) -> np.ndarray:
    """``z2_layout`` places from the first surface that stopped each ray (NOT_STOPPED: reached
    the image surface at ``image_x``, ``image_y``)."""
    surface = np.asarray(surface, dtype=int)
    front = manifest["front_surface"]
    last = manifest["objective_last_surface"]
    image = manifest["image_surface"]
    rows = manifest["surfaces"]
    places = np.full(surface.shape, "", dtype=object)
    places[surface == UNKNOWN_SURFACE] = layout.ERROR_SURFACE_UNKNOWN
    stopped = surface > 0
    places[stopped & (surface < front) & tir] = layout.TIR_IN_FRONT
    places[stopped & (surface < front) & ~tir] = layout.WINDOW_RIM
    places[stopped & (surface == front)] = layout.OBJECTIVE_FRONT
    places[stopped & (surface > front) & (surface <= last)] = layout.INSIDE_OBJECTIVE
    places[stopped & (surface >= image)] = layout.IMAGE_PLANE
    for number in np.unique(surface[stopped & (surface > last) & (surface < image)]):
        row = rows[int(number)]
        places[surface == number] = layout.element_place(row["element_index"], row["element_name"])
    reached = surface == NOT_STOPPED
    if reached.any():
        places[reached] = on_image_places(
            np.asarray(image_x)[reached], np.asarray(image_y)[reached], manifest
        )
    return places.astype(str)


# --------------------------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------------------------


def read_traced(path: Path) -> dict[str, np.ndarray]:
    """Zemax's raw output (``z2_sequential_trace.CSV_COLUMNS``) as arrays."""
    with gzip.open(path, "rt", newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        rows = list(reader)
    columns = {name: [row[number] for row in rows] for number, name in enumerate(header)}
    traced = {
        name: np.array(values, dtype=float) for name, values in columns.items() if name != "ok"
    }
    traced["ok"] = np.array([value == "True" for value in columns.get("ok", [])], dtype=bool)
    for name in ("ray_id", "ray_number", "error_code", "vignette_code"):
        traced[name] = traced[name].astype(int)
    return traced


def read_inputs(folder: Path) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    """A design's manifest and RayCrafter's fates."""
    manifest = json.loads((folder / layout.MANIFEST_NAME).read_text(encoding="utf-8"))
    with np.load(folder / layout.RAYCRAFTER_NAME, allow_pickle=False) as data:
        fates = {name: np.asarray(data[name]) for name in data.files}
    return manifest, fates


# --------------------------------------------------------------------------------------------
# Comparing
# --------------------------------------------------------------------------------------------


def data_checks(traced: dict[str, np.ndarray], expected_ids: np.ndarray) -> list[str]:
    """Problems that make Zemax's output unusable ([] if none)."""
    problems = []
    if traced["ray_id"].size != expected_ids.size:
        problems.append(
            f"{traced['ray_id'].size} rays in Zemax's output, {expected_ids.size} expected"
        )
    elif not np.array_equal(traced["ray_id"], expected_ids):
        problems.append("Zemax's rays are not the input rays its ray limit selects, in order")
    if not traced["ok"].all():
        problems.append(f"{int((~traced['ok']).sum())} rays had no result (ok False)")
    return problems


def design_verdict(real_lenses: bool, agreement: float, detector_difference: float) -> str:
    """PASS or FAIL for real lenses; REPORTED for a surrogate."""
    if not real_lenses:
        return "REPORTED"
    passes = agreement >= AGREEMENT_MIN and abs(detector_difference) <= DETECTOR_DIFFERENCE_MAX
    return "PASS" if passes else "FAIL"


def merged_front(places: np.ndarray) -> np.ndarray:
    """Places with TIR and the window rim in front of the objective as one (RayCrafter's
    surface-by-surface trace does not tell them apart)."""
    return np.where(places == layout.TIR_IN_FRONT, layout.WINDOW_RIM, places)


def compare_design(inputs: Path, output: Path, expected_rays: int | None = None) -> dict[str, Any]:
    """One design's comparison (see the module's description).

    ``expected_rays`` is the ray limit Zemax ran with (``z2_layout.selected_rays``; None: all)."""
    manifest, fates = read_inputs(inputs)
    traced = read_traced(output / layout.TRACED_NAME)
    with np.load(inputs / layout.RAYS_NAME, allow_pickle=False) as data:
        input_ids = np.asarray(data["ray_id"])
    expected_ids = input_ids[layout.selected_rays(input_ids.size, expected_rays)]
    report: dict[str, Any] = {
        "design": manifest["design_key"],
        "design_name": manifest["design_name"],
        "real_lenses": manifest["real_lenses"],
        "escaped": manifest["escaped"],
        "not_launched": manifest["escaped"] - manifest["launched"],
    }
    problems = data_checks(traced, expected_ids)
    if problems:
        return {**report, "verdict": "ERROR", "reasons": problems}

    ids = traced["ray_id"]
    error_surface = error_surfaces(output / layout.PER_SURFACE_NAME, ids, traced["error_code"])
    surface, tir = first_stopping_surface(
        traced["error_code"], traced["vignette_code"], error_surface
    )
    unknown = int((surface == UNKNOWN_SURFACE).sum())
    zemax = surface_places(surface, tir, traced["x"], traced["y"], manifest)
    raycrafter = np.asarray(fates["place"])[ids].astype(str)
    rays = ids.size
    agree = raycrafter == zemax
    agreement = float(agree.mean()) if rays else float("nan")
    detector_raycrafter = float((raycrafter == layout.DETECTOR).mean())
    detector_zemax = float((zemax == layout.DETECTOR).mean())
    difference = detector_zemax - detector_raycrafter
    # Reported only: agreement among the rays past the objective's front surface in either tracer
    in_front = (layout.TIR_IN_FRONT, layout.WINDOW_RIM, layout.OBJECTIVE_FRONT)
    past_front = ~np.isin(raycrafter, in_front) | ~np.isin(zemax, in_front)
    agreement_past_front = float(agree[past_front].mean()) if past_front.any() else float("nan")
    relative_difference = difference / detector_raycrafter if detector_raycrafter else float("nan")
    verdict = design_verdict(manifest["real_lenses"], agreement, difference)

    pairs = Counter(zip(raycrafter[~agree].tolist(), zemax[~agree].tolist()))
    names = sorted(set(raycrafter) | set(zemax))
    places = {
        name: {"raycrafter": int((raycrafter == name).sum()), "zemax": int((zemax == name).sum())}
        for name in names
    }

    # Diagnostics: the first surface each ray is lost at, and RayCrafter's own consistency
    raycrafter_surface = np.asarray(fates["first_lost_surface"])[ids]
    surface_agreement = float((raycrafter_surface == surface).mean())
    from_surfaces = surface_places(
        raycrafter_surface,
        np.zeros(rays, bool),
        np.asarray(fates["image_x"])[ids],
        np.asarray(fates["image_y"])[ids],
        manifest,
    )
    self_consistency = float((merged_front(from_surfaces) == merged_front(raycrafter)).mean())
    both = (surface == NOT_STOPPED) & (raycrafter_surface == NOT_STOPPED)
    position = {"rays_reaching_image_in_both": int(both.sum())}
    if both.any():
        for name, column in (
            ("x", "image_x"),
            ("y", "image_y"),
            ("L", "image_L"),
            ("M", "image_M"),
        ):
            gap = np.abs(traced[name][both] - np.asarray(fates[column])[ids][both])
            position[f"{name}_max_difference"] = float(gap.max())
            position[f"{name}_median_difference"] = float(np.median(gap))

    reasons = []
    if verdict == "FAIL":
        if agreement < AGREEMENT_MIN:
            reasons.append(f"place agreement {agreement:.4%} < {AGREEMENT_MIN:.1%}")
        if abs(difference) > DETECTOR_DIFFERENCE_MAX:
            reasons.append(f"detector share differs by {100 * difference:+.2f} points")
    return {
        **report,
        "rays_compared": int(rays),
        "agreement": agreement,
        "agreement_min": AGREEMENT_MIN,
        "detector_fraction_raycrafter": detector_raycrafter,
        "detector_fraction_zemax": detector_zemax,
        "detector_difference_points": 100.0 * difference,
        "detector_difference_max_points": 100.0 * DETECTOR_DIFFERENCE_MAX,
        "rays_error_surface_unknown": unknown,
        "rays_past_front_in_either": int(past_front.sum()),
        "agreement_past_front": agreement_past_front,
        "detector_relative_difference": relative_difference,
        "verdict": verdict,
        "reasons": reasons,
        "places": places,
        "disagreements": [
            {"raycrafter": rc, "zemax": zx, "rays": count}
            for (rc, zx), count in pairs.most_common(SHOWN_DISAGREEMENTS)
        ],
        "diagnostics": {
            "first_lost_surface_agreement": surface_agreement,
            "raycrafter_places_against_its_surface_trace": self_consistency,
            "image_position": position,
        },
    }


def zemax_notes(output: Path) -> dict[str, Any]:
    """Zemax's warnings and index read-back for the report."""
    notes: dict[str, Any] = {}
    run_file = output / "run.json"
    if run_file.is_file():
        run = json.loads(run_file.read_text(encoding="utf-8"))
        notes["warnings"] = run.get("warnings", [])
        notes["ray_limit"] = run.get("settings", {}).get("ray_limit")
    system_file = output / layout.SYSTEM_NAME
    if system_file.is_file():
        system = json.loads(system_file.read_text(encoding="utf-8"))
        differences = [
            abs(row["index_difference"])
            for row in system.get("surfaces", [])
            if isinstance(row.get("index_difference"), float)
        ]
        notes["index_max_difference"] = max(differences, default=None)
        notes["glasses_replaced"] = system.get("glasses_replaced", [])
    return notes


def compare_set(run_set: str, root: Path = layout.Z2_FOLDER) -> dict[str, Any]:
    """Every design of a set; a design that cannot be compared is an ERROR, one with no output
    INCOMPLETE."""
    designs = []
    for key in layout.DESIGN_KEYS:
        output = layout.output_folder(key, run_set, root)
        if not layout.is_done(key, run_set, root):
            failed = sorted((root / "failed_runs" / run_set).glob(f"*/{key}"))
            reason = (
                f"failed in Zemax: see {failed[-1].relative_to(root)}" if failed else "no output"
            )
            designs.append({"design": key, "verdict": "INCOMPLETE", "reasons": [reason]})
            continue
        try:
            notes = zemax_notes(output)
            result = compare_design(layout.inputs_folder(key, root), output, notes.get("ray_limit"))
            designs.append({**result, "zemax": notes})
        except Exception as problem:  # noqa: BLE001 - any crash is this design's ERROR
            designs.append(
                {
                    "design": key,
                    "verdict": "ERROR",
                    "reasons": [f"{type(problem).__name__}: {problem}"],
                }
            )
    verdict = max((each["verdict"] for each in designs), key=VERDICT_ORDER.index)
    return {"set": run_set, "verdict": verdict, "designs": designs}


def markdown(report: dict[str, Any]) -> str:
    """A short report: the verdict, then one row a design, then the disagreements."""
    lines = [
        f"# Z2 sequential trace, set `{report['set']}`: **{report['verdict']}**",
        "",
        f"Each ray's place (where it is stopped, or the detector) in Zemax against RayCrafter. "
        f"Pass: agreement at least {AGREEMENT_MIN:.1%} and the detector share within "
        f"{100 * DETECTOR_DIFFERENCE_MAX:.1f} points (issue #33).",
        "",
        "| Design | Verdict | Rays | Place agreement | Detector RayCrafter | Detector Zemax | Δ (points) |",
        "|---|---|---|---|---|---|---|",
    ]
    for each in report["designs"]:
        if "agreement" not in each:
            lines.append(
                f"| {each['design']} | **{each['verdict']}** | | {'; '.join(each['reasons'])} | | | |"
            )
            continue
        lines.append(
            f"| {each['design']} | **{each['verdict']}** | {each['rays_compared']} | "
            f"{each['agreement']:.4%} | {each['detector_fraction_raycrafter']:.4f} | "
            f"{each['detector_fraction_zemax']:.4f} | {each['detector_difference_points']:+.3f} |"
        )
    lines += ["", "Reported only (not in the verdict):", ""]
    for each in report["designs"]:
        if "agreement" not in each:
            continue
        zemax = each.get("zemax", {})
        replaced = [item["surface"] for item in zemax.get("glasses_replaced", [])]
        largest = zemax.get("index_max_difference")
        lines.append(
            f"- {each['design']}: {each['rays_error_surface_unknown']} rays stopped by an error "
            f"at a surface Zemax's output does not give (no per-surface trace); agreement "
            f"among the {each['rays_past_front_in_either']} rays past "
            f"the objective's front in either tracer {each['agreement_past_front']:.4%}; detector "
            f"relative difference {each['detector_relative_difference']:+.2%}; first lost surface "
            f"agreement {each['diagnostics']['first_lost_surface_agreement']:.4%}; largest index "
            f"difference {'n/a' if largest is None else f'{largest:.2e}'}; model glass on surfaces "
            f"{replaced or 'none'}; Zemax warnings: {'; '.join(zemax.get('warnings', [])) or 'none'}"
        )
    for each in report["designs"]:
        if not each.get("disagreements"):
            continue
        lines += ["", f"## {each['design']}: disagreements (RayCrafter → Zemax)", ""]
        lines += [
            f"- {item['rays']} rays: {item['raycrafter']} → {item['zemax']}"
            for item in each["disagreements"]
        ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Compare each set named; return the worst exit status."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("sets", nargs="*", default=["quick"], help="set names (default quick)")
    options = parser.parse_args(argv)
    worst = "PASS"
    for run_set in options.sets:
        report = compare_set(run_set)
        folder = layout.comparison_folder(run_set)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "comparison.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8"
        )
        (folder / "README.md").write_text(markdown(report), encoding="utf-8")
        print(markdown(report))
        worst = max(worst, report["verdict"], key=VERDICT_ORDER.index)
    return EXIT_STATUS[worst]


if __name__ == "__main__":
    sys.exit(main())
