"""Sensitivity runs for Fig. 6c and the focus (#98). Nothing here is fitted, and nothing here is a
verdict: the primary designs 0-4 and ``acceptance`` are used as they are.

Hypotheses (designs 13-36 of ``zinter_levene_design``):

- **H1** the photocathode is the paper's 5 x 5 mm square, not the datasheet's Ø5 disc. These runs
  have no surface loss behind the OBA (the paper's lenses are AR coated, and the H7422 has a
  window); the summary's ``with_losses`` applies those of #99 to every replacement afterwards;
- **H2** "f1" is Lens 1's focal length, 80 mm: "Lens 2 only" has its lens there, either way round;
- **H3** HC125 has further Ø23 apertures along its path;
- **H4** each of them under both focus settings (in focus, patent WD behind the coverslip);
- **H5** a focus offset makes the direct beam diverge: a scan, never a chosen value;
- **H6** Dichroic 2 is one of the system's apertures: Ø23 between Lens 1 and Lens 2 (inferred from
  the paper's Fig. 3b; three places, as its own is not stated);
- **H7** HC125 and Lens 2 only "placed as close as possible to the OBA" (section 3.1), against the
  same section's equal distance from OBA to photocathode, which the primary designs follow;
- **H8** the H7422's "low angular acceptance of 22 degrees" (section 2.2) is a cut on the angle at
  the photocathode, besides the recess: 22 degrees as a half-angle, or 11 (22 as the full angle).

Designs 0-12, the other two scattering lengths and Fig. 5b come from the committed runs of
``reproduce_zinter_levene`` (same seeds). Only the new designs are run here, with design 0 again to
check that the committed runs still hold: all of them at quick settings, and FULL_DESIGNS, those
that decide a hypothesis, at full settings. The footprint and the focus scan are at quick settings.

It writes, in ``results/``, ``sensitivity_fig6c_<name>.json``:

- ``quick``, ``full`` and the same with ``_patent_wd``: the runs;
- ``footprint``: the light at the photocathode, with ``cathode_geometry``'s hand calculation;
- ``focus_scan`` and ``dichroic_plane``: H5, at the photocathode and, as Fig. 5b, at the dichroic;
- ``acceptance_angle``: H8;
- ``pin_check``: PIN_CHECK_DESIGNS run again at the RayCrafter commit now pinned, to compare with
  the runs above if those were made at an earlier one;
- ``summary``: the tables;

and the plots ``plots/sensitivity_fig6c_*.png``.
The tables are printed as Markdown.

Usage::

    uv run python -m reproduction.sensitivity_fig6c                 # every step, 2 processes
    uv run python -m reproduction.sensitivity_fig6c --steps full    # one step, then the report
    uv run python -m reproduction.sensitivity_fig6c --steps         # tables and plots only
"""

from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

import numpy as np
from raycrafter import Bench
from raycrafter.core.detector import changed_detector
from raycrafter.core.scattered_collection import (
    DETECTOR,
    IMAGE_PLANE,
    compute_scattered_collection,
)
from raycrafter.core.scattered_rays_at import scattered_rays_at
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom

from phantom_tools.paper import load_digitised
from reproduction import acceptance, cathode_geometry, coating_effects
from reproduction import reproduce_zinter_levene as reproduce
from reproduction import zinter_levene_design as design

FOCUSES = ("in_focus", "patent_wd")
CURVES = acceptance.FIG_6C_CURVES
# The surface losses of #99, applied to the runs afterwards (extra rows, no verdict)
LOSSES = {
    "stated": coating_effects.STATED,
    "stated_and_assumed_window": coating_effects.SENSITIVITIES[coating_effects.WINDOW],
}
H1 = {"Optimised": 13, "Lens 2 only": 14, "Lens 1 only": 15, "No lenses": 16}
# The primary design of a Fig. 6c curve replaced by another design, for the count of the 30 checks
REPLACEMENTS = {
    "Primary designs (as committed)": {},
    "H1: 5 x 5 mm cathode": H1,
    "H1 + Lens 2 only plano first": {**H1, "Lens 2 only": 19},
    "H2: Lens 2 only at f1 = 80 mm": {"Lens 2 only": 17},
    "H2: the same, plano first": {"Lens 2 only": 18},
    "H3a: HC125, second Ø23 at Lens 2's place": {"HC125": 20},
    "H3b: HC125, second Ø23 at the cathode": {"HC125": 21},
    "H3a + H3b: HC125, three Ø23": {"HC125": 22},
    "H1 + H3a + H3b": {**H1, "HC125": 22},
}
for _index, _place in enumerate(design.DICHROIC_2_PLACES_MM):
    REPLACEMENTS[f"H6: Dichroic 2 at {_place:g} mm"] = {
        "Optimised": 23 + _index,
        "Lens 1 only": 26 + _index,
    }
for _index, _place in enumerate(design.DICHROIC_2_PLACES_MM):
    REPLACEMENTS[f"H1 + H6: Dichroic 2 at {_place:g} mm"] = {
        **H1,
        "Optimised": 29 + _index,
        "Lens 1 only": 32 + _index,
    }
REPLACEMENTS["H7: HC125 close to the OBA"] = {"HC125": 35}
REPLACEMENTS["H7: Lens 2 only close to the OBA"] = {"Lens 2 only": 36}
REPLACEMENTS["H7: both close to the OBA"] = {"HC125": 35, "Lens 2 only": 36}
QUICK_DESIGNS = (0, *range(13, len(design.CONFIGURATIONS)))
# The square cathode (H1), and the runs within a point of the tolerance; the other hypotheses miss
# by tens of points, or change nothing, at quick settings already
FULL_DESIGNS = (0, 13, 14, 15, 16, 19, 29, 32)
STEPS = (
    "footprint", "focus_scan", "dichroic_plane", "acceptance_angle", "quick", "full", "pin_check",
)  # fmt: skip
# Design 0, and those a change in how rays are lost at a lens or a stop would show in first: Lens 2
# only plano first (rays totally reflected at its convex back face) and HC125 close to the OBA
PIN_CHECK_DESIGNS = (0, 19, 35)
MAX_WORKERS = 2  # each holds a few hundred MB of rays
FOOTPRINT_DESIGNS = (0, 1, 2, 3, 4, 12, 17, 18, 35, 36)
FOOTPRINT_DEPTHS_UM = (0.0, 1000.0)
FOOTPRINT_DIAMETERS_MM = tuple(np.arange(0.5, 10.01, 0.5)) + tuple(np.arange(11.0, 40.1, 1.0))
DISC_MM = 5.0
FOCUS_OFFSETS_UM = tuple(float(offset) for offset in range(-200, 201, 50))
FOCUS_SCAN_DESIGNS = (0, 1, 2, 3, 4, 13, 14, 15, 16)
# H5: the paper's Fig. 5b at 0 µm, inside the OBA's own Ø17.1 and the two clear apertures
DICHROIC_PLANE_DIAMETERS_MM = (17.1, 23.0, 38.0)
# H8: the paper's 22 degrees as a half-angle and as a full angle; None: the recess alone
ACCEPTANCE_HALF_ANGLES_DEG = (None, 22.0, 11.0)
ACCEPTANCE_DESIGNS = (0, 13, 1, 3)
ACCEPTANCE_DEPTHS_UM = (0.0, 200.0, 400.0, 600.0, 800.0, 1000.0)  # Fig. 6c's digitised depths
CONVENTIONAL_CURVES = ("Lens 2 only", "HC125")
POINT = Emitter("box", size_x_um=1e-3, size_y_um=1e-3, thickness_um=1e-3)
RECESS_LABELS = (design.WINDOW_LABEL, design.BORE_FRONT_LABEL, design.BORE_BACK_LABEL)


def results_file(name: str):
    """``results/sensitivity_fig6c_<name>.json``."""
    return reproduce.RESULTS_DIRECTORY / f"sensitivity_fig6c_{name}.json"


def _write(name: str, content: dict, indent: int | None = 1) -> None:
    results_file(name).write_text(json.dumps(content, indent=indent) + "\n")
    print(results_file(name))


def _states(numbers) -> dict[int, object]:
    """The designs with these numbers, from the project file."""
    bench = Bench.from_project(design.PROJECT_FILE)
    states = {}
    for number in numbers:
        bench.choose_design(design.CONFIGURATIONS[number].name)
        states[number] = bench.state()
    return states


def main_phantom() -> TissuePhantom:
    """Fig. 6's phantom (l_s 97.9 µm)."""
    return max(reproduce.phantoms(), key=lambda phantom: phantom.scattering_length_um)


# ---------------------------------------------------------------- the footprint


def _shares(state, phantom, emitter, depth_um: float, photons: int) -> dict:
    """Shares of the OBA's light on the image plane, inside each FOOTPRINT_DIAMETERS_MM circle, on
    the Ø5 disc and on the 5 x 5 mm square, each with its standard error."""

    def arrivals(**detector) -> dict[str, list[float]]:
        aimed = replace(state, detector=changed_detector(state.detector, **detector))
        result = compute_scattered_collection(
            aimed, phantom, emitter, [depth_um], photons, reproduce.REPLICATES
        )
        if result.unavailable_reason:
            raise RuntimeError(result.unavailable_reason)
        places = {
            each.place: [each.fraction_of_oba, each.standard_error_of_oba]
            for each in result.depths[0].places
        }
        return {
            "plane": next(v for k, v in places.items() if k.startswith(IMAGE_PLANE)),
            "detector": next(v for k, v in places.items() if k.startswith(DETECTOR)),
        }

    circles = [
        arrivals(shape="round", diameter_mm=float(diameter)) for diameter in FOOTPRINT_DIAMETERS_MM
    ]
    side = design.PAPER_CATHODE_SIDE_MM
    return {
        "image_plane": circles[0]["plane"],
        "circles": [each["detector"] for each in circles],
        "disc": arrivals(shape="round", diameter_mm=DISC_MM)["detector"],
        "square": arrivals(shape="rectangle", width_mm=side, height_mm=side)["detector"],
    }


def holding_diameter_mm(footprint: dict, share: float) -> float | None:
    """The circle holding ``share`` of the light on the image plane (None beyond the largest)."""
    inside = np.array([0.0] + [value for value, _ in footprint["circles"]])
    wanted = share * footprint["image_plane"][0]
    if inside[-1] < wanted:
        return None
    first = int(np.argmax(inside >= wanted))
    diameters = np.array((0.0, *FOOTPRINT_DIAMETERS_MM))
    return float(np.interp(wanted, inside[first - 1 : first + 1], diameters[first - 1 : first + 1]))


def footprint(number: int, focus: str, photons: int) -> dict:
    """One design's light at the photocathode: the hand calculation, the Monte Carlo's direct light
    (a point in clear tissue), and the phantom's light at each FOOTPRINT_DEPTHS_UM; with the H7422's
    recess and, for the bare footprint, without."""
    configuration = design.CONFIGURATIONS[number]
    bare_configuration = replace(configuration, recess=False)
    state = _states([number])[number]
    bare_state = replace(
        state, elements=[each for each in state.elements if each.label not in RECESS_LABELS]
    )
    phantom, emitter = main_phantom(), reproduce.emitter()
    clear = replace(phantom, name="Non-scattering", scattering_length_um=math.inf)
    vergence = design.oba_vergence_per_m(reproduce.state_at(state, 0.0, focus))
    beam = cathode_geometry.direct_beam(configuration, vergence)
    passed = beam["passed_radius_fraction"]
    entry = {
        "design": configuration.name,
        "focus": focus,
        "photons": photons,
        "vergence_per_m": vergence,
        "hand": {
            **beam,
            "bare_diameter_mm": cathode_geometry.direct_beam(bare_configuration, vergence)[
                "diameter_mm"
            ],
            "disc": cathode_geometry.share_on_cathode(
                beam["diameter_mm"], disc_diameter_mm=DISC_MM, passed_radius_fraction=passed
            ),
            "square": cathode_geometry.share_on_cathode(
                beam["diameter_mm"],
                square_side_mm=design.PAPER_CATHODE_SIDE_MM,
                passed_radius_fraction=passed,
            ),
        },
    }
    for name, each in (("recess", state), ("bare", bare_state)):
        entry[name] = {
            "direct": _shares(reproduce.state_at(each, 0.0, focus), clear, POINT, 0.0, photons)
        }
        for depth in FOOTPRINT_DEPTHS_UM:
            focused = reproduce.state_at(each, depth, focus)
            entry[name][f"{depth:g}"] = _shares(focused, phantom, emitter, depth, photons)
        for shares in entry[name].values():
            shares["diameter_90_mm"] = holding_diameter_mm(shares, 0.90)
            shares["diameter_99_mm"] = holding_diameter_mm(shares, 0.99)
    return entry


# ---------------------------------------------------------------- H5: the focus scan


def focus_scan_point(offset_um: float, photons: int) -> dict:
    """FOCUS_SCAN_DESIGNS at depths 0 and 1000 µm, the focal plane ``offset_um`` below the emitter
    (negative: above it)."""
    states = _states(FOCUS_SCAN_DESIGNS)
    phantom = main_phantom()
    # The objective moves by the offset x n_water / n_tissue, as when it refocuses
    shift_mm = design.refocus_mm(states[0], offset_um)
    point = {
        "offset_um": offset_um,
        "vergence_per_m": design.oba_vergence_per_m(design.focused_on(states[0], 0.0, shift_mm)),
        "photocathode_of_oba": {},
    }
    for number, state in states.items():
        values = []
        for depth in FOOTPRINT_DEPTHS_UM:
            result = compute_scattered_collection(
                design.focused_on(state, depth, shift_mm),
                phantom,
                reproduce.emitter(),
                [depth],
                photons,
                reproduce.REPLICATES,
            )
            detector = next(
                each for each in result.depths[0].places if each.place.startswith(DETECTOR)
            )
            values.append([detector.fraction_of_oba, detector.standard_error_of_oba])
        point["photocathode_of_oba"][design.CONFIGURATIONS[number].name] = values
    return point


def dichroic_plane_point(offset_um: float, photons: int) -> dict:
    """The share of the OBA's light inside each of DICHROIC_PLANE_DIAMETERS_MM at the dichroic's
    plane, from the tissue top, with the focal plane ``offset_um`` below it (Fig. 5b's quantity)."""
    state = _states([0])[0]
    result = scattered_rays_at(
        design.focused_on(state, 0.0, design.refocus_mm(state, offset_um)),
        main_phantom(),
        reproduce.emitter(),
        0.0,
        element=next(
            index
            for index, element in enumerate(state.elements)
            if element.label.startswith(design.DICHROIC_LABEL)
        ),
        aperture_diameters_mm=DICHROIC_PLANE_DIAMETERS_MM,
        photons=photons,
        replicates=reproduce.REPLICATES,
    )
    if result.unavailable_reason:
        raise RuntimeError(result.unavailable_reason)
    return {
        "offset_um": offset_um,
        "inside": [[each.fraction_of_oba, each.standard_error] for each in result.apertures],
    }


# ---------------------------------------------------------------- H8: the acceptance angle


def acceptance_angle_runs(focus: str, photons: int) -> list[dict]:
    """ACCEPTANCE_DESIGNS with each of ACCEPTANCE_HALF_ANGLES_DEG on the detector (RayCrafter's own
    ``acceptance_half_angle_deg``), at Fig. 6c's digitised depths."""
    runs = []
    for number, state in _states(ACCEPTANCE_DESIGNS).items():
        for half_angle in ACCEPTANCE_HALF_ANGLES_DEG:
            # 0 is RayCrafter's "no cut"
            detector = changed_detector(state.detector, acceptance_half_angle_deg=half_angle or 0.0)
            values = []
            for depth in ACCEPTANCE_DEPTHS_UM:
                result = compute_scattered_collection(
                    reproduce.state_at(replace(state, detector=detector), depth, focus),
                    main_phantom(),
                    reproduce.emitter(),
                    [depth],
                    photons,
                    reproduce.REPLICATES,
                )
                arrival = next(
                    each for each in result.depths[0].places if each.place.startswith(DETECTOR)
                )
                values.append([arrival.fraction_of_oba, arrival.standard_error_of_oba])
            runs.append(
                {
                    "design": design.CONFIGURATIONS[number].name,
                    "paper_curve": design.CONFIGURATIONS[number].paper_curve,
                    "focus": focus,
                    "acceptance_half_angle_deg": half_angle,
                    "photocathode_of_oba": values,
                }
            )
    return runs


# ---------------------------------------------------------------- the tables


def _digitised_curve(digitised: dict, curve: str) -> dict:
    """The digitised Fig. 6c entry of a curve."""
    return next(
        entry
        for entry in digitised["figures"]
        if entry["figure"] == "6c" and entry["configuration"] == curve
    )


def acceptance_angle_rows(content: dict, digitised: dict) -> list[dict]:
    """H8's runs against their Fig. 6c curves."""
    rows = []
    for run in content["runs"]:
        values, errors = 100 * np.array(run["photocathode_of_oba"]).T
        points = _digitised_curve(digitised, run["paper_curve"])["points"]
        result = acceptance.compare_curve(
            np.array(content["depths_um"]), values, errors, points, acceptance.FIG_6C_TOLERANCE
        )
        differences = [point["difference_points"] for point in result["points"]]
        rows.append(
            {
                **{key: run[key] for key in ("design", "focus", "acceptance_half_angle_deg")},
                "at_0_um": [float(values[0]), float(errors[0])],
                "at_1000_um": [float(values[-1]), float(errors[-1])],
                "worst": result["worst_difference_points"],
                "rms": float(np.sqrt(np.mean(np.square(differences)))),
                "passed": result["passed"],
            }
        )
    return rows


def constant_factor_range(results: dict, digitised: dict, curves=CONVENTIONAL_CURVES) -> list:
    """The range of one constant factor that would bring these curves' primary designs within
    Fig. 6c's tolerance at every digitised depth; None if there is none.

    A clue noticed after the results were seen (review of PR #104), not evidence and not a model.
    """
    lowest, highest = 0.0, math.inf
    for curve in curves:
        run = acceptance.find_run(results, acceptance.design_for_curve(results, curve), 100)
        depths, values, _ = acceptance.curve(run, "Detector", "oba")
        for point in _digitised_curve(digitised, curve)["points"]:
            model = float(np.interp(point["x"], depths, values))
            lowest = max(lowest, (point["y"] - acceptance.FIG_6C_TOLERANCE) / model)
            highest = min(highest, (point["y"] + acceptance.FIG_6C_TOLERANCE) / model)
    return [lowest, highest] if lowest <= highest else None


def fig_5b_surface(results: dict) -> list[list[float]]:
    """Ours at the dichroic's plane from the committed run (0 µm, l_s 97.9 µm): [share, standard
    error] in percent inside each of DICHROIC_PLANE_DIAMETERS_MM."""
    committed = acceptance.fig_5b_curve(results, 100, 0.0)
    rows = []
    for diameter in DICHROIC_PLANE_DIAMETERS_MM:
        index = committed["diameters_mm"].index(diameter)
        rows.append([100 * committed[key][index] for key in ("fraction_of_oba", "se_of_oba")])
    return rows


def fig_5b_surface_digitised(digitised: dict) -> list[list[float]]:
    """The paper's Fig. 5b at 0 µm at theta_f 0, 2.9 and 10 degrees (Ø17.1, 23 and 38), as ranges."""
    entry = next(e for e in digitised["figures"] if e["figure"] == "5b" and e["z_um"] == 0)
    points = {point["x"]: point for point in entry["points"] if "x" in point}
    return [
        [points[x].get("y_low", points[x].get("y")), points[x].get("y_high", points[x].get("y"))]
        for x in (0, 2.9, 10)
    ]


def with_primaries(results: dict, replacement: dict[str, int]) -> dict:
    """``results`` with the primary design of each curve in ``replacement`` played by another design.

    Only what is behind the OBA changes, so the Optimised path's runs at the other two scattering
    lengths (which the checks read at the OFA and OBA only) and Fig. 5b stay as they are.
    """
    runs = list(results["runs"])
    for curve, number in replacement.items():
        primary = acceptance.design_for_curve(results, curve)
        substitute = design.CONFIGURATIONS[number]
        if substitute.paper_curve != curve:
            raise ValueError(f"{substitute.name} is not a {curve} design")
        run = next(each for each in results["runs"] if each["design"] == substitute.name)
        index = next(
            i
            for i, each in enumerate(runs)
            if each["design"] == primary and each["l_s_um"] == run["l_s_um"]
        )
        runs[index] = {**run, "design": primary}
    return {**results, "runs": runs}


def _with_losses(results: dict, digitised: dict, coating_set: coating_effects.CoatingSet) -> dict:
    """The 30 checks with one set of surface losses in (#99): the count, what changes verdict
    against no losses, and the worst differences of Fig. 6c's curves and Fig. 6b's detector."""
    found = coating_effects.effect(results, digitised, coating_set)
    detector = next(
        row
        for row in acceptance.coated_rows(results, digitised, coating_set.key)
        if row["check"] == f"Fig. 6b Detector{acceptance.COATED_SUFFIX}"
    )
    return {
        "label": coating_set.label,
        "fails": found.failing,
        "now_pass": [row["check"] for row in found.fixed],
        "now_fail": [row["check"] for row in found.broken],
        "fig_6c": {
            curve: {"worst": after["worst_difference_points"], "passed": after["passed"]}
            for curve, (_before, after) in found.fig_6c.items()
        },
        "fig_6b_detector": detector["worst_difference_points"],
    }


def replacement_rows(results: dict, digitised: dict) -> list[dict]:
    """For each of REPLACEMENTS: the 30 checks' count, which change verdict, and Fig. 6c's rows."""
    base = {row["check"]: row["passed"] for row in acceptance.acceptance_rows(results, digitised)}
    rows = []
    present = {run["design"] for run in results["runs"]}
    for name, replacement in REPLACEMENTS.items():
        if any(design.CONFIGURATIONS[n].name not in present for n in replacement.values()):
            continue  # not run in this mode
        replaced = with_primaries(results, replacement)
        checks = acceptance.acceptance_rows(replaced, digitised)
        differences = {
            row["paper_curve"]: row
            for row in acceptance.sensitivity_rows(replaced, digitised)
            if row["design"] == acceptance.design_for_curve(replaced, row["paper_curve"])
        }
        rows.append(
            {
                "name": name,
                "designs": {c: design.CONFIGURATIONS[n].name for c, n in replacement.items()},
                "fails": sum(not row["passed"] for row in checks),
                "checks": len(checks),
                # Extra, in no verdict (#99): the same checks with the surface losses in
                "with_losses": {
                    key: _with_losses(replaced, digitised, coating_set)
                    for key, coating_set in LOSSES.items()
                },
                "now_pass": [r["check"] for r in checks if r["passed"] and not base[r["check"]]],
                "now_fail": [r["check"] for r in checks if not r["passed"] and base[r["check"]]],
                "failing": [row["check"] for row in checks if not row["passed"]],
                "details": {row["check"]: row["detail"] for row in checks if row["detail"]},
                "worst_differences": {
                    row["check"]: row["worst_difference_points"]
                    for row in checks
                    if row["worst_difference_points"] is not None
                },
                "fig_6c": {
                    curve: {
                        "worst": differences[curve]["worst_difference_points"],
                        "rms": differences[curve]["rms_difference_points"],
                        "passed": differences[curve]["passed"],
                    }
                    for curve in CURVES
                },
            }
        )
    return rows


def design_rows(results: dict, digitised: dict) -> list[dict]:
    """Every design against its Fig. 6c curve, with its values at 0 and 1000 µm (percent)."""
    paper = {
        entry["configuration"]: {point["x"]: point["y"] for point in entry["points"]}
        for entry in digitised["figures"]
        if entry["figure"] == "6c"
    }
    rows = []
    for row in acceptance.sensitivity_rows(results, digitised):
        depths, values, errors = acceptance.curve(
            acceptance.find_run(results, row["design"], 100), "Detector", "oba"
        )
        at = {}
        for depth in FOOTPRINT_DEPTHS_UM:
            index = int(np.flatnonzero(depths == depth)[0])
            at[f"{depth:g}"] = {
                "model": float(values[index]),
                "standard_error": float(errors[index]),
                "digitised": paper[row["paper_curve"]][depth],
            }
        rows.append({**row, "at_depth_um": at})
    return rows


def design_errors(results: dict) -> list[dict]:
    """Each design's largest standard error of photocathode / OBA over 0-1000 µm (points)."""
    rows = []
    for run in results["runs"]:
        if run["l_s_um"] != main_phantom().scattering_length_um:
            continue
        depths, _, errors = acceptance.curve(run, "Detector", "oba")
        rows.append(
            {"design": run["design"], "standard_error": float(np.max(errors[depths <= 1000.0]))}
        )
    return rows


def committed_results(mode: str) -> dict:
    """The committed run of ``reproduce_zinter_levene`` in this mode."""
    return json.loads((reproduce.RESULTS_DIRECTORY / f"zinter_levene_{mode}.json").read_text())


def merged(committed: dict, new: dict) -> dict:
    """The committed results with the new designs' runs added.

    Design 0 is in both: the committed one is kept, and the largest change of its photocathode / OBA
    (points) is ``design_0_change_points``, a check that the committed runs still hold at this
    RayCrafter pin.
    """
    extra = [run for run in new["runs"] if run["design"] != acceptance.PRIMARY_DESIGN]
    again = acceptance.find_run(new, acceptance.PRIMARY_DESIGN, 100)
    before = acceptance.find_run(committed, acceptance.PRIMARY_DESIGN, 100)
    if again["depths_um"] != before["depths_um"] or again["photons"] != before["photons"]:
        raise ValueError("The new runs and the committed ones have other depths or photons")
    change = np.subtract(*(run["places"]["Detector"]["fraction_of_oba"] for run in (again, before)))
    return {
        **committed,
        "runs": committed["runs"] + extra,
        "design_0_change_points": 100 * float(np.max(np.abs(change))),
        "sensitivity_pin": new["raycrafter_pin"],
    }


def pin_check_rows(again: dict, before: dict[str, dict]) -> list[dict]:
    """The pin check's runs against the same designs' quick runs (``before``, by mode; design 0's is
    ``reproduce_zinter_levene``'s): the largest change of photocathode / OBA over the depths, in
    points and in standard errors. The seeds are the same, so an unchanged RayCrafter gives 0."""
    rows = []
    for mode, runs in again["runs_by_mode"].items():
        for run in runs:
            old = acceptance.find_run(before[mode], run["design"], 100)
            if old["depths_um"] != run["depths_um"] or old["photons"] != run["photons"]:
                raise ValueError("The pin check and the quick runs have other depths or photons")
            new_values, old_values, errors = (
                100 * np.array(each["places"]["Detector"][key])
                for each, key in (
                    (run, "fraction_of_oba"), (old, "fraction_of_oba"), (old, "se_of_oba"),
                )
            )  # fmt: skip
            change = np.abs(new_values - old_values)
            is_primary = run["design"] == acceptance.PRIMARY_DESIGN
            rows.append(
                {
                    "design": run["design"],
                    "mode": mode,
                    "before_pin": before[mode][
                        "raycrafter_pin" if is_primary else "sensitivity_pin"
                    ],
                    "now_pin": again["raycrafter_pin"],
                    "largest_change_points": float(np.max(change)),
                    "largest_change_in_standard_errors": float(np.max(change / errors)),
                    "at_0_um": [float(old_values[0]), float(new_values[0])],
                    "at_1000_um": [
                        float(values[run["depths_um"].index(1000.0)])
                        for values in (old_values, new_values)
                    ],
                }
            )
    return rows


def summarise(all_results: dict[str, dict], acceptance_angle: dict, dichroic_plane: dict) -> dict:
    """The tables of every mode, from the merged runs, and those of H5 and H8."""
    digitised = load_digitised()
    return {
        "acceptance_angle": acceptance_angle_rows(acceptance_angle, digitised),
        "dichroic_plane": {
            "diameters_mm": list(DICHROIC_PLANE_DIAMETERS_MM),
            "digitised": fig_5b_surface_digitised(digitised),
            "committed_runs": {m: fig_5b_surface(results) for m, results in all_results.items()},
            "focus_scan": dichroic_plane["points"],
        },
        "source": "reproduction/sensitivity_fig6c.py",
        "modes": {
            mode: {
                "committed_run_raycrafter_pin": results["raycrafter_pin"],
                "new_runs_raycrafter_pin": results["sensitivity_pin"],
                "design_0_change_points": results["design_0_change_points"],
                "photons_per_depth": results["runs"][0]["photons"][0],
                "replicates": results["replicates"],
                "largest_standard_error_points": {
                    row["design"]: row["standard_error"] for row in design_errors(results)
                },
                "constant_factor_clue": constant_factor_range(results, digitised),
                "designs": design_rows(results, digitised),
                "replacements": replacement_rows(results, digitised),
            }
            for mode, results in all_results.items()
        },
    }


def _losses_table(replacements: list[dict]) -> list[str]:
    """The replacements with the surface losses in: worst differences, and what changes verdict
    against the same runs without them."""
    lines = [
        "",
        "| If it were primary, with losses in (extra) | Losses | Fails | "
        + " | ".join(CURVES)
        + " | Fig. 6b detector | FAIL to PASS | PASS to FAIL |",
        "|---|---|---|" + "---|" * (len(CURVES) + 3),
    ]
    for row in replacements:
        for losses in row["with_losses"].values():
            cells = [
                f"{each['worst']:+.1f}{'' if each['passed'] else ' **no**'}"
                for each in losses["fig_6c"].values()
            ]
            lines.append(
                f"| {row['name']} | {losses['label']} | {losses['fails']} of {row['checks']} | "
                f"{' | '.join(cells)} | {losses['fig_6b_detector']:+.1f} | "
                f"{'; '.join(losses['now_pass'])} | {'; '.join(losses['now_fail'])} |"
            )
    return lines


def markdown(summary: dict, footprints: list[dict], scan: dict) -> str:
    """The tables as Markdown."""
    lines = [
        "The runs have no surface loss behind the OBA. The second table of each mode applies the "
        "losses of #99 to them afterwards: the coatings the paper states, and with them a bare window "
        "at every PMT, which is our assumption. Neither is a verdict.",
        "",
        "RayCrafter commits: "
        + "; ".join(f"{name} {pin[:8]}" for name, pin in summary["raycrafter_pins"].items())
        + "; the runs' own are given with each table.",
        "",
    ]
    for mode, block in summary["modes"].items():
        clue = block["constant_factor_clue"]
        lines += [
            f"### {mode} ({block['photons_per_depth']} photons a depth, {block['replicates']} "
            "replicates)",
            "",
            f"Designs 0-12: RayCrafter {block['committed_run_raycrafter_pin'][:8]} (committed "
            f"runs); 13-36: {block['new_runs_raycrafter_pin'][:8]}. Largest standard error "
            f"{max(block['largest_standard_error_points'].values()):.2f} points.",
            "",
            "Clue noticed after the fact, not evidence: one constant factor that brings both "
            "Lens 2 only and HC125 within tolerance: "
            + (f"{clue[0]:.3f} to {clue[1]:.3f}." if clue else "none."),
            "",
            "| Design | Curve | at 0 µm (paper) | at 1000 µm (paper) | Worst | RMS | Within ±6 |",
            "|---|---|---|---|---|---|---|",
        ]
        for row in block["designs"]:
            cells = [
                f"{each['model']:.1f} ± {each['standard_error']:.1f} ({each['digitised']:g})"
                for each in row["at_depth_um"].values()
            ]
            lines.append(
                f"| {row['design']} | {row['paper_curve']} | {cells[0]} | {cells[1]} | "
                f"{row['worst_difference_points']:+.1f} | {row['rms_difference_points']:.1f} | "
                f"{'yes' if row['passed'] else '**no**'} |"
            )
        lines += [
            "",
            "| If it were primary | Fails | " + " | ".join(CURVES) + " | Fig. 6b detector "
            "| Now pass | Now fail |",
            "|---|---|" + "---|" * (len(CURVES) + 3),
        ]
        for row in block["replacements"]:
            cells = [f"{each['worst']:+.1f} / {each['rms']:.1f}" for each in row["fig_6c"].values()]
            lines.append(
                f"| {row['name']} | {row['fails']} of {row['checks']} | {' | '.join(cells)} | "
                f"{row['worst_differences']['Fig. 6b Detector']:+.1f} | "
                f"{'; '.join(row['now_pass'])} | {'; '.join(row['now_fail'])} |"
            )
        lines += _losses_table(block["replacements"])
        lines.append("")
    lines += [
        "### Footprint at the photocathode (percent of the OBA's light; Ø in mm)",
        "",
        "| Design | Focus | Direct beam Ø by hand, bare | Ø holding 99 % of it, MC, bare | Direct on Ø5: "
        "hand / MC | on 5 x 5: hand / MC | Phantom 0 µm: Ø90 bare | Ø5 / 5 x 5 | 1000 µm: Ø90 bare "
        "| Ø5 / 5 x 5 |",
        "|" + "---|" * 10,
    ]

    def size(value: float | None) -> str:
        return f"{value:.1f}" if value is not None else f"> {FOOTPRINT_DIAMETERS_MM[-1]:g}"

    for each in footprints:
        hand, recess, bare = each["hand"], each["recess"], each["bare"]
        cells = [
            each["design"],
            each["focus"],
            f"{hand['bare_diameter_mm']:.1f}",
            size(bare["direct"]["diameter_99_mm"]),
        ]
        cells += [
            f"{100 * hand[shape]:.0f} / {100 * recess['direct'][shape][0]:.0f}"
            for shape in ("disc", "square")
        ]
        for depth in ("0", "1000"):
            cells.append(size(bare[depth]["diameter_90_mm"]))
            cells.append(
                " / ".join(f"{100 * recess[depth][shape][0]:.1f}" for shape in ("disc", "square"))
            )
        lines.append("| " + " | ".join(cells) + " |")
    lines += [
        "",
        f"### H5: focus offset scan ({scan['photons_requested_per_depth']} photons a depth, "
        f"{reproduce.REPLICATES} replicates; at 0 / 1000 µm, percent of the OBA's light)",
        "",
        "| Focal plane below the emitter (µm) | OBA vergence (1/m) | "
        + " | ".join(design.CONFIGURATIONS[n].name.split(" (")[0] for n in FOCUS_SCAN_DESIGNS)
        + " |",
        "|" + "---|" * (len(FOCUS_SCAN_DESIGNS) + 2),
    ]
    for point in scan["points"]:
        cells = [
            f"{100 * at_0[0]:.1f} / {100 * at_1000[0]:.1f}"
            for at_0, at_1000 in point["photocathode_of_oba"].values()
        ]
        lines.append(
            f"| {point['offset_um']:+g} | {point['vergence_per_m']:+.2f} | {' | '.join(cells)} |"
        )
    plane = summary["dichroic_plane"]
    names = [f"Ø{diameter:g}" for diameter in plane["diameters_mm"]]
    lines += [
        "",
        "### H5: the light at the dichroic's plane, 0 µm (Fig. 5b; percent of the OBA's light)",
        "",
        f"| | {' | '.join(names)} |",
        "|---|" + "---|" * len(names),
        "| Paper, digitised | "
        + " | ".join(f"{a:g}" if a == b else f"{a:g}-{b:g}" for a, b in plane["digitised"])
        + " |",
    ]
    for mode, shares in plane["committed_runs"].items():
        cells = [f"{value:.1f} ± {error:.1f}" for value, error in shares]
        lines.append(f"| Ours, {mode} | {' | '.join(cells)} |")
    for point in plane["focus_scan"]:
        cells = [f"{100 * value:.1f} ± {100 * error:.1f}" for value, error in point["inside"]]
        lines.append(f"| Focal plane {point['offset_um']:+g} µm | {' | '.join(cells)} |")
    lines += [
        "",
        "### The RayCrafter commit now pinned against that of the runs above (quick)",
        "",
        "| Design | Mode | Before | Now | at 0 µm | at 1000 µm | Largest change (points) | in SE |",
        "|" + "---|" * 8,
    ]
    for row in summary["pin_check"]:
        cells = [f"{old:.2f} -> {new:.2f}" for old, new in (row["at_0_um"], row["at_1000_um"])]
        lines.append(
            f"| {row['design']} | {row['mode']} | {row['before_pin'][:8]} | {row['now_pin'][:8]} | "
            f"{' | '.join(cells)} | {row['largest_change_points']:.4f} | "
            f"{row['largest_change_in_standard_errors']:.3f} |"
        )
    lines += [
        "",
        "### H8: the 22 degree acceptance as a cut at the photocathode (quick)",
        "",
        "| Design | Focus | Half-angle | at 0 µm | at 1000 µm | Worst | RMS | Within ±6 |",
        "|" + "---|" * 8,
    ]
    for row in summary["acceptance_angle"]:
        angle = row["acceptance_half_angle_deg"]
        lines.append(
            f"| {row['design']} | {row['focus']} | {f'{angle:g}°' if angle else 'no cut'} | "
            + " | ".join(f"{v:.1f} ± {e:.1f}" for v, e in (row["at_0_um"], row["at_1000_um"]))
            + f" | {row['worst']:+.1f} | {row['rms']:.1f} | "
            f"{'yes' if row['passed'] else '**no**'} |"
        )
    return "\n".join(lines)


def _header(photons: int) -> dict:
    return {
        "source": "reproduction/sensitivity_fig6c.py",
        "raycrafter_pin": reproduce.raycrafter_pin(),
        "photons_requested_per_depth": photons,
        "replicates": reproduce.REPLICATES,
    }


def run_step(step: str) -> None:
    """One of STEPS, written to ``results/``, with at most MAX_WORKERS processes."""
    photons = reproduce.PHOTONS_FULL if step == "full" else reproduce.PHOTONS_QUICK
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        if step == "footprint":
            pairs = [(number, focus) for focus in FOCUSES for number in FOOTPRINT_DESIGNS]
            entries = list(pool.map(footprint, *zip(*pairs), [photons] * len(pairs)))
            diameters = [float(each) for each in FOOTPRINT_DIAMETERS_MM]
            content = {"circle_diameters_mm": diameters, "footprints": entries}
            _write(step, {**_header(photons), **content}, indent=None)
        elif step == "focus_scan":
            count = len(FOCUS_OFFSETS_UM)
            points = list(pool.map(focus_scan_point, FOCUS_OFFSETS_UM, [photons] * count))
            content = {"depths_um": list(FOOTPRINT_DEPTHS_UM), "points": points}
            _write(step, {**_header(photons), **content})
        elif step == "dichroic_plane":
            count = len(FOCUS_OFFSETS_UM)
            points = list(pool.map(dichroic_plane_point, FOCUS_OFFSETS_UM, [photons] * count))
            content = {"diameters_mm": list(DICHROIC_PLANE_DIAMETERS_MM), "points": points}
            _write(step, {**_header(photons), **content})
        elif step == "acceptance_angle":
            outputs = pool.map(acceptance_angle_runs, FOCUSES, [photons] * len(FOCUSES))
            runs = [run for output in outputs for run in output]
            _write(
                step,
                {**_header(photons), "depths_um": list(ACCEPTANCE_DEPTHS_UM), "runs": runs},
            )
        elif step == "pin_check":
            outputs = pool.map(
                reproduce.run_phantom,
                [main_phantom()] * len(FOCUSES),
                [reproduce.depth_grid(True)] * len(FOCUSES),
                [photons] * len(FOCUSES),
                FOCUSES,
                [PIN_CHECK_DESIGNS] * len(FOCUSES),
            )
            runs = {
                reproduce.mode_name(True, focus): output["runs"]
                for focus, output in zip(FOCUSES, outputs)
            }
            _write(step, {**_header(photons), "runs_by_mode": runs}, indent=None)
        else:
            quick = step == "quick"
            outputs = pool.map(
                reproduce.run_phantom,
                [main_phantom()] * len(FOCUSES),
                [reproduce.depth_grid(quick)] * len(FOCUSES),
                [photons] * len(FOCUSES),
                FOCUSES,
                [QUICK_DESIGNS if quick else FULL_DESIGNS] * len(FOCUSES),
            )
            for focus, output in zip(FOCUSES, outputs):
                content = {"focus": reproduce.FOCUS_NOTES[focus], "runs": output["runs"]}
                _write(
                    reproduce.mode_name(quick, focus), {**_header(photons), **content}, indent=None
                )


def main() -> None:
    """Command line: see the module's description."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--steps", nargs="*", choices=STEPS, default=STEPS, help="what to run")
    for step in parser.parse_args().steps:
        run_step(step)

    from reproduction import sensitivity_fig6c_plots  # matplotlib only when drawing

    all_results = {}
    for quick in (True, False):
        for focus in FOCUSES:
            mode = reproduce.mode_name(quick, focus)
            if results_file(mode).exists():
                new = json.loads(results_file(mode).read_text())
                all_results[mode] = merged(committed_results(mode), new)
                reproduce.add_run_transmissions(all_results[mode]["runs"])
    footprints = json.loads(results_file("footprint").read_text())
    scan = json.loads(results_file("focus_scan").read_text())
    acceptance_angle = json.loads(results_file("acceptance_angle").read_text())
    dichroic_plane = json.loads(results_file("dichroic_plane").read_text())
    summary = summarise(all_results, acceptance_angle, dichroic_plane)
    pin_check = json.loads(results_file("pin_check").read_text())
    summary["pin_check"] = pin_check_rows(pin_check, all_results)
    summary["raycrafter_pins"] = {
        "footprint": footprints["raycrafter_pin"],
        "focus_scan": scan["raycrafter_pin"],
        "dichroic_plane": dichroic_plane["raycrafter_pin"],
        "acceptance_angle": acceptance_angle["raycrafter_pin"],
        "pin_check": pin_check["raycrafter_pin"],
    }
    _write("summary", summary)
    for path in sensitivity_fig6c_plots.draw_all(all_results, footprints, scan):
        print(path)
    print(markdown(summary, footprints["footprints"], scan))


if __name__ == "__main__":
    main()
