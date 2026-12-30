"""Pass or fail of each comparison, from the result files and the tolerances.

Nothing here is typed in: a verdict is a number from ``results/*.json`` against a tolerance
stored in the same file (copied there from ``tolerances.py`` by the comparison that wrote it).
The site page and the tests both read these.

A verdict is one of

* PASS or FAIL: a check of the model (RayCrafter's implementation or its fit to a real objective)
  against a tolerance;
* PENDING: a check that waits for a Zemax run (the Cousa beyond 3 degrees): shown, never counted;
* calibrated: the model was fed the answer, so it is shown but never counted as a pass;
* SAME or DIFFERS: a contrast with the paraxial ideal lens, which is the alternative the
  aplanatic model is argued against, not a check of the model itself. DIFFERS is not a failure of
  the model; it is the case for it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NOMINAL_COUSA_SCAN_DEG = 3.0  # the datasheet's nominal scan angle (Zemax's file ends here)
SHORT_NAMES = {
    "olympus_xlumplfln20xw": "Olympus 20x",
    "nikon_cfi75_lwd16xw": "Nikon 16x",
    "olympus_lumplfln40xw": "Olympus 40x",
    "olympus_uplsapo10x": "UPLSAPO 10x",
}
# What the delivered light of a stand-in may differ from the patent model's by, as a fraction of
# the patent model's value (log.md 2026-12-14).
DELIVERED_LIGHT_RELATIVE = 0.10


@dataclass(frozen=True)
class Verdict:
    """One check.

    ``passed`` is True, False, or None (a number with no tolerance). ``detail`` is the result in
    plain text; ``tolerance`` the tolerance and its reason in a few words; ``source`` where a
    difference comes from ("implementation", "baseline" of a datasheet model, "design residual"
    of the real objective, "convention", "surrogate").
    """

    name: str
    passed: bool | None
    detail: str
    tolerance: str = ""
    against: str = ""
    source: str = ""
    calibrated: bool = False
    pending: bool = False
    contrast: bool = False

    @property
    def word(self) -> str:
        """PASS, FAIL, PENDING, SAME, DIFFERS or INFO."""
        if self.pending:
            return "PENDING"
        if self.passed is None or self.calibrated:
            return "INFO"
        if self.contrast:
            return "SAME" if self.passed else "DIFFERS"
        return "PASS" if self.passed else "FAIL"

    @property
    def counted(self) -> bool:
        """Whether it counts as a pass or a failure of the model."""
        return not (self.calibrated or self.pending or self.contrast or self.passed is None)


def failures_first(verdicts: list[Verdict]) -> list[Verdict]:
    """Failures, then differences, pending, passes and the rest; the order inside each is kept."""
    rank = {"FAIL": 0, "DIFFERS": 1, "PENDING": 2, "PASS": 3, "SAME": 3, "INFO": 4}
    return sorted(verdicts, key=lambda verdict: rank[verdict.word])


def count(verdicts: list[Verdict]) -> tuple[int, int]:
    """(failures, passes) among the verdicts that count."""
    counted = [verdict for verdict in verdicts if verdict.counted]
    return sum(not v.passed for v in counted), sum(bool(v.passed) for v in counted)


def _percent(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f} %"


# ---------------------------------------------------------------- the model's own checks


def model_verdicts(result: dict) -> list[Verdict]:
    """RayCrafter's implementation against its derivation (``model_checks.json``)."""
    tolerance = result["tolerances"]
    cases = result["cases"]
    out = []
    worst = max(case["sine_mapping"]["max_abs_residual_mm"] for case in cases.values())
    out.append(
        Verdict(
            "Sine mapping: height at the back aperture = n f sin(theta)",
            worst <= tolerance["exact_mm"],
            f"worst {worst:.1e} mm over {len(cases)} objectives (air, water, oil)",
            f"{tolerance['exact_mm']:g} mm: double-precision rounding of an identity",
            "the derivation",
            "implementation",
        )
    )
    worst = max(
        abs(case["back_aperture"]["diameter_mm"] - case["back_aperture"]["two_f_na_mm"])
        for case in cases.values()
    )
    worst_marginal = max(
        abs(
            case["back_aperture"]["marginal_ray_diameter_mm"] - case["back_aperture"]["two_f_na_mm"]
        )
        for case in cases.values()
    )
    out.append(
        Verdict(
            "Back aperture is 2 f NA for any immersion index",
            max(worst, worst_marginal) <= tolerance["exact_mm"],
            f"default diameter equals 2 f NA exactly; the traced marginal ray reaches it to "
            f"{worst_marginal:.1e} mm (n = 1, 1.333, 1.515)",
            f"{tolerance['exact_mm']:g} mm",
            "the derivation",
            "implementation",
        )
    )
    worst = max(case["on_axis_opd"]["max_abs_opd_waves"] for case in cases.values())
    out.append(
        Verdict(
            "OPD on axis is zero at any NA",
            worst <= tolerance["exact_waves"],
            f"worst {worst:.1e} waves at 520 nm, up to NA 1.4 in oil",
            f"{tolerance['exact_waves']:g} waves: rounding of a sum of paths of tens of mm",
            "a perfect wavefront",
            "implementation",
        )
    )
    plane = max(row["rms_waves_plane"] for row in result["field_wavefront_olympus_20x"])
    out.append(
        Verdict(
            "Off axis the wavefront is a plane (piston and tilt only)",
            plane <= tolerance["exact_waves"],
            f"worst RMS {plane:.1e} waves for object heights to 1.0 mm (Olympus 20x)",
            f"{tolerance['exact_waves']:g} waves",
            "Malus: rays normal to the wavefront",
            "implementation",
        )
    )
    per_mm = max(
        abs(case["coma"]["waves_per_mm_at_smallest_field"]["aplanatic_waves"])
        for case in cases.values()
    )
    control = min(
        abs(case["coma"]["waves_per_mm_at_smallest_field"]["ideal_optiland_path_waves"])
        for case in cases.values()
    )
    out.append(
        Verdict(
            "No linear coma",
            per_mm <= tolerance["coma_waves_per_mm"],
            f"worst {per_mm:.1e} waves per mm of field; the control (an ideal lens with "
            f"Optiland's own path) shows at least {control:.0f}, so the test can see coma",
            f"{tolerance['coma_waves_per_mm']:g} waves/mm: far below the smallest coma that "
            "changes a result, far above rounding",
            "an ideal-lens control",
            "implementation",
        )
    )
    prototype = result["prototype"]["cases"]
    worst = max(
        max(case["max_position_difference_mm"], case["max_path_difference_mm"])
        for case in prototype
    )
    worst_direction = max(case["max_direction_difference"] for case in prototype)
    out.append(
        Verdict(
            "Agrees with the prototype it was ported from",
            max(worst, worst_direction) <= tolerance["prototype_agreement_mm"],
            f"worst difference {worst:.1e} mm in position and path, {worst_direction:.1e} in "
            f"direction, over {sum(c['rays'] for c in prototype)} frozen rays",
            f"{tolerance['prototype_agreement_mm']:g} mm: the same formulas",
            "the prototype's own rays",
            "implementation",
        )
    )
    calibration = result["field_limit_calibration"]
    worst = calibration["max_abs_difference_from_table"]
    out.append(
        Verdict(
            "Field limit: a FieldFalloff fed the Olympus 20x table returns it",
            worst <= tolerance["field_limit_table_share"],
            f"worst difference {worst:.1e} of the NA cone over six heights; the prototype's "
            f"values are reproduced to {calibration['max_abs_difference_from_prototype']:.0e}",
            f"{tolerance['field_limit_table_share']:g} of the cone: the cone quadrature",
            "the Olympus table (calibrated, not independent)",
            "implementation",
        )
    )
    surface = result["optiland_surface"]
    worst = max(
        surface["max_position_difference_mm"],
        surface["max_path_difference_mm"],
        surface["max_direction_difference"],
    )
    out.append(
        Verdict(
            "The Optiland surface of a bench traces the same rays as the function",
            worst <= tolerance["exact_mm"],
            f"worst difference {worst:.1e} (mm or direction cosine) over {surface['rays']} rays, "
            "with the optical path",
            f"{tolerance['exact_mm']:g}",
            "AplanaticObjective.trace",
            "implementation",
        )
    )
    return out


# ---------------------------------------------------------------- the patent objectives


def patent_verdicts(result: dict) -> dict[str, list[Verdict]]:
    """Per objective: sine mapping on axis, pupil mapping, direction, wavefront, acceptance."""
    tolerance = result["tolerances"]
    out = {}
    for key, objective in result["objectives"].items():
        verdicts = []
        axis = objective["on_axis"]
        verdicts.append(
            Verdict(
                "Sine condition on axis (height against n f sin(theta))",
                axis["max_abs_residual_over_f_na"] <= tolerance["pupil_mapping_relative"],
                f"worst {_percent(axis['max_abs_residual_over_f_na'], 2)} of f NA",
                f"{_percent(tolerance['pupil_mapping_relative'], 0)} of f NA",
                SHORT_NAMES[key],
                "design residual",
            )
        )
        edge = objective["fields"][-1]
        mapping = max(f["pupil_mapping"]["max_error_over_f_na"] for f in objective["fields"])
        verdicts.append(
            Verdict(
                "Pupil position across the field",
                mapping <= tolerance["pupil_mapping_relative"],
                f"worst {_percent(mapping)} of f NA, to {edge['height_mm']:.2f} mm; the DLL's "
                f"two-sphere rule gives {_percent(edge['pupil_mapping']['two_sphere_rule_max_error_over_f_na'])}",
                f"{_percent(tolerance['pupil_mapping_relative'], 0)} of f NA",
                SHORT_NAMES[key],
                "design residual",
            )
        )
        distortion = edge["direction"]["mean_difference_over_tan_alpha"]
        verdicts.append(
            Verdict(
                "Exit direction at the field edge (distortion)",
                distortion <= tolerance["direction_relative"],
                f"{_percent(distortion)} of tan(alpha)",
                f"{_percent(tolerance['direction_relative'], 0)} of tan(alpha)",
                SHORT_NAMES[key],
                "design residual",
            )
        )
        worst = max(f["rms_difference_from_real_best_focus_waves"] for f in objective["fields"])
        verdicts.append(
            Verdict(
                "Wavefront at best focus against the real objective",
                worst <= tolerance["marechal_rms_waves"],
                f"worst RMS difference {worst:.2f} waves at the field edge (the aplanat's is "
                "0 by construction)",
                f"{tolerance['marechal_rms_waves']:.3f} waves (Marechal, Strehl 0.8)",
                SHORT_NAMES[key],
                "design residual",
            )
        )
        acceptance = objective["acceptance"]
        for name, label, calibrated in (
            ("virtual_no_field_limit", "no field limit", False),
            ("virtual_datasheet_front_aperture", "front aperture from the datasheet", False),
            ("virtual_calibrated_falloff", "FieldFalloff fed the real curve", True),
        ):
            worst = acceptance["worst_absolute_difference_within_field_radius"][name]
            verdicts.append(
                Verdict(
                    f"Accepted share of the NA cone against field: {label}",
                    worst <= acceptance["tolerance"],
                    f"worst difference {worst:.2f} of the cone within the rated field radius",
                    f"{acceptance['tolerance']} of the cone",
                    SHORT_NAMES[key],
                    "baseline" if not calibrated else "calibrated",
                    calibrated=calibrated,
                )
            )
        out[key] = verdicts
    return out


def patent_summary(per_objective: dict[str, list[Verdict]]) -> list[Verdict]:
    """One row per check, over the four objectives (failures name which)."""
    rows = []
    names = [verdict.name for verdict in next(iter(per_objective.values()))]
    for index, name in enumerate(names):
        verdicts = [objective[index] for objective in per_objective.values()]
        failing = [v for v in verdicts if v.passed is False]
        rows.append(
            Verdict(
                name,
                not failing,
                "; ".join(f"{v.against}: {v.detail.split(';')[0]}" for v in verdicts),
                verdicts[0].tolerance,
                "four patent objectives",
                verdicts[0].source,
                calibrated=verdicts[0].calibrated,
            )
        )
    return rows


# ---------------------------------------------------------------- the phantom's delivered light


def delivered_verdicts(result: dict) -> list[Verdict]:
    """The light a stand-in delivers from the phantom, against the patent model's, per depth."""
    patent = result["kinds"]["patent"]["depths"]

    def share(entry: dict, wanted: str) -> float:
        return next(
            p["fraction_of_emitted"]
            for p in entry["places"]
            if p["place"].lower().startswith(wanted)
        )

    labels = {
        "aplanatic": ("aplanatic, no field limit", False, False),
        "aplanatic_automatic_limit": ("aplanatic, automatic field limit", False, False),
        "aplanatic_datasheet_front_aperture": ("aplanatic, datasheet front aperture", False, False),
        "aplanatic_calibrated_falloff": ("aplanatic, FieldFalloff (calibrated)", True, False),
        "ideal_same_aperture": ("paraxial lens, the objective's back aperture", False, True),
        "ideal_same_cone": ("paraxial lens, wide enough for the same cone", False, True),
    }
    out = []
    for kind, (label, calibrated, contrast) in labels.items():
        for place, place_label in (("objective back", "back aperture"), ("detector", "detector")):
            differences = [
                share(entry, place) / share(patent_entry, place) - 1.0
                for entry, patent_entry in zip(result["kinds"][kind]["depths"], patent)
            ]
            worst = max(differences, key=abs)
            out.append(
                Verdict(
                    f"Light delivered to the {place_label} from the phantom: {label}",
                    abs(worst) <= DELIVERED_LIGHT_RELATIVE,
                    f"{100 * min(differences):+.0f} % to {100 * max(differences):+.0f} % of the patent "
                    f"model's from depth 0 to 1000 µm (worst {100 * worst:+.0f} %)",
                    f"{_percent(DELIVERED_LIGHT_RELATIVE, 0)} of the patent model's light",
                    "patent model (Olympus 20x), l_s 97.9 µm",
                    "baseline" if not calibrated else "calibrated",
                    calibrated=calibrated,
                    contrast=contrast,
                )
            )
    return out


# ---------------------------------------------------------------- the paraxial ideal lens


def paraxial_verdicts(result: dict) -> list[Verdict]:
    """Contrasts at each reference objective's rated NA: does the ideal lens differ from the
    aplanatic model by more than the tolerance?"""
    tolerance = result["tolerance_relative_difference"]
    objectives = result["reference_objectives"]

    def listing(values: dict[str, float], digits: int = 2) -> str:
        return "; ".join(
            f"{SHORT_NAMES.get(k, k.capitalize())} {v:.{digits}f}" for k, v in values.items()
        )

    rows = []
    quantities = (
        (
            "Back aperture the ideal lens needs at the rated NA (ratio to 2 f NA)",
            {k: o["back_aperture"]["ideal_over_aplanatic"] for k, o in objectives.items()},
            lambda ratio: abs(ratio - 1.0),
        ),
        (
            "NA an ideal lens collects at the aplanatic aperture (fraction of the rated NA)",
            {k: o["back_aperture"]["ideal_na_fraction"] for k, o in objectives.items()},
            lambda ratio: abs(ratio - 1.0),
        ),
        (
            "Light collected from a point at that aperture (ratio to the aplanatic)",
            {k: o["point_collection"]["ideal_over_aplanatic"] for k, o in objectives.items()},
            lambda ratio: abs(ratio - 1.0),
        ),
        (
            "Pupil edge-to-centre irradiance (ideal over aplanatic)",
            {
                k: o["pupil_edge_over_centre"]["ideal"] / o["pupil_edge_over_centre"]["aplanatic"]
                for k, o in objectives.items()
            },
            lambda ratio: abs(ratio - 1.0),
        ),
    )
    for name, values, difference in quantities:
        within = [k for k, v in values.items() if difference(v) <= tolerance]
        rows.append(
            Verdict(
                name,
                len(within) == len(values),
                listing(values) + (f" ({len(within)} of {len(values)} within tolerance)"),
                f"{_percent(tolerance, 0)} (log.md 2026-12-14)",
                "the aplanatic model, same f and NA",
                "baseline",
                contrast=True,
            )
        )
    return rows


# ---------------------------------------------------------------- the DLL


def dll_verdicts(result: dict) -> list[Verdict]:
    """Per DLL system: pupil position, ray direction, and the wavefront the rays imply."""
    tolerances = result["tolerances"]
    out = []
    for key, system in result["systems"].items():
        worst = max(f["position_error_max_over_f_na"] for f in system["fields"])
        shifted = max(
            f["position_error_after_common_shift_max_over_f_na"] for f in system["fields"]
        )
        out.append(
            Verdict(
                "Pupil position at every field",
                worst <= tolerances["pupil_mapping_relative"],
                f"worst {_percent(worst)} of f NA at {system['fields'][-1]['height_mm']:.2f} mm "
                f"({_percent(shifted)} after the mean shift per field); two conventions explain "
                "it to rounding",
                f"{_percent(tolerances['pupil_mapping_relative'], 0)} of f NA",
                system["label"].split(" (")[0],
                "convention",
            )
        )
        direction = max(f["direction_error_max_over_tan_alpha"] or 0.0 for f in system["fields"])
        out.append(
            Verdict(
                "Exit direction at every field",
                direction <= tolerances["direction_relative"],
                f"worst {direction:.1e} of tan(alpha)",
                f"{_percent(tolerances['direction_relative'], 0)} of tan(alpha)",
                system["label"].split(" (")[0],
                "convention",
            )
        )
        worst_wavefront = max(f["rms_wavefront_waves"] for f in system["fields"])
        out.append(
            Verdict(
                "Wavefront the DLL's rays imply (flat)",
                worst_wavefront <= tolerances["wavefront_absolute_waves"],
                f"worst {worst_wavefront:.1e} waves RMS against 0",
                f"{tolerances['wavefront_absolute_waves']} waves",
                system["label"].split(" (")[0],
                "implementation",
            )
        )
    return out


def dll_summary(verdicts: list[Verdict]) -> list[Verdict]:
    """One row per check over the DLL's systems."""
    rows = []
    for name in dict.fromkeys(v.name for v in verdicts):
        group = [v for v in verdicts if v.name == name]
        rows.append(
            Verdict(
                name,
                all(v.passed for v in group),
                "; ".join(f"{v.against}: {v.detail.split(' (')[0].split(';')[0]}" for v in group),
                group[0].tolerance,
                "MRC-LMB DLL in Zemax (four systems)",
                group[0].source,
            )
        )
    return rows


# ---------------------------------------------------------------- through focus


def through_focus_verdicts(result: dict) -> list[Verdict]:
    """Ray mapping and acceptance over the source positions of the two-photon depth range
    (0 to 1000 µm towards the objective)."""
    tolerance = result["tolerances"]
    sources = [s for s in result["sources"] if 0.0 <= s["axial_offset_mm"] <= 1.0]
    limit = tolerance["accepted_share_absolute"]
    mapping = [s["position_error_max_over_f_na_no_limit"] for s in sources]
    worst = max(mapping)
    out = [
        Verdict(
            "Ray mapping through focus (pupil position)",
            worst <= tolerance["pupil_mapping_relative"],
            f"{sum(m <= tolerance['pupil_mapping_relative'] for m in mapping)} of {len(mapping)} "
            f"source positions within tolerance; worst {_percent(worst)} of f NA",
            f"{_percent(tolerance['pupil_mapping_relative'], 0)} of f NA",
            "Olympus 20x, 0 to 1000 µm, three field heights",
            "baseline (Herschel)",
        )
    ]
    for name, label, calibrated in (
        ("no_limit", "no field limit", False),
        ("calibrated_falloff", "FieldFalloff calibrated in focus", True),
    ):
        flags = [
            abs(s[f"virtual_{name}_relative_to_real_on_axis"] - s["real_relative_to_real_on_axis"])
            <= limit
            for s in sources
        ]
        out.append(
            Verdict(
                f"Accepted share through focus: {label}",
                all(flags),
                f"{sum(flags)} of {len(flags)} source positions within {limit} of the real share",
                f"{limit} of the cone",
                "Olympus 20x, 0 to 1000 µm, three field heights",
                "baseline (Herschel)" if not calibrated else "calibrated",
                calibrated=calibrated,
            )
        )
    return out


# ---------------------------------------------------------------- the Cousa


def cousa_verdicts(result: dict) -> list[Verdict]:
    """Mapping, back aperture, wavefront (against the box, and the box against Zemax), acceptance.
    Beyond the nominal 3 degrees Zemax's file does not reach: those rows are PENDING."""
    tolerance = result["tolerances"]
    fields = result["fields"]
    nominal = [f for f in fields if f["field_deg"] <= NOMINAL_COUSA_SCAN_DEG + 1e-9]
    beyond = [f for f in fields if f["field_deg"] > NOMINAL_COUSA_SCAN_DEG + 1e-9]
    out = []
    mapping_tolerance = tolerance["pupil_mapping_relative"]
    for label, chosen, pending in (
        ("to the nominal 3 deg scan", nominal, False),
        ("at 4 and 5 deg (usable scan, surrogate only)", beyond, True),
    ):
        worst = max(f["pupil_mapping"]["max_error_over_f_na"] for f in chosen)
        out.append(
            Verdict(
                f"Pupil mapping {label}",
                worst <= mapping_tolerance,
                f"worst {_percent(worst, 2)} of f NA"
                + (
                    "; on the surrogate it exceeds the tolerance at 4 and 5 deg, to be settled by "
                    "Cousa_wide_field"
                    if pending and worst > mapping_tolerance
                    else ""
                ),
                f"{_percent(mapping_tolerance, 0)} of f NA",
                "Cousa black box (surrogate)",
                "design residual",
                pending=pending,
            )
        )
    axis = result["on_axis"]
    stop, needed = axis["stop_diameter_mm"], axis["sine_mapping_diameter_mm"]
    out.append(
        Verdict(
            "Back aperture: the box's stop against 2 f NA",
            abs(stop - needed) / needed <= mapping_tolerance,
            f"{stop:.2f} mm against {needed:.2f} mm; the stop-edge ray leaves at n sin(theta) = "
            f"{axis['largest_sine_at_stop_edge']:.4f} (NA {result['datasheet']['numerical_aperture']})",
            f"{_percent(mapping_tolerance, 0)}",
            "Cousa black box",
            "design residual",
        )
    )
    marechal = tolerance["marechal_rms_waves"]
    for label, chosen, pending in (
        ("to the nominal 3 deg scan", nominal, False),
        ("at 4 and 5 deg (surrogate only)", beyond, True),
    ):
        worst = max(f["rms_difference_from_box_waves"] for f in chosen)
        out.append(
            Verdict(
                f"Wavefront at the box's focus {label}",
                worst <= marechal,
                f"worst RMS difference from the box {worst:.3f} waves (the aplanat's is 0; "
                "this is the box's own aberration)",
                f"{marechal:.3f} waves (Marechal)",
                "Cousa black box (surrogate)",
                "design residual",
                pending=pending,
            )
        )
    zemax = {round(r["field_deg"], 3): r for r in result["zemax_reference"]["own_fields"]}
    differences = [
        abs(
            field["rms_wavefront_waves"]["box"]
            - zemax[round(field["field_deg"], 3)]["rms_wavefront_waves_centroid"]
        )
        for field in nominal
        if round(field["field_deg"], 3) in zemax
    ]
    out.append(
        Verdict(
            "The box's RMS wavefront traced here against Zemax's own (to 3 deg)",
            max(differences) <= tolerance["zemax_wavefront_waves"],
            f"worst difference {max(differences):.4f} waves over the {len(differences)} fields "
            "of Zemax's file",
            f"{tolerance['zemax_wavefront_waves']} waves (the evaluation tolerance)",
            "Zemax (the file stops at 3 deg)",
            "implementation",
        )
    )
    acceptance = result["acceptance"]
    angles = np.array(acceptance["field_deg"])
    shares = acceptance["shares"]
    for name, label in (
        ("virtual_no_field_limit", "no field limit"),
        ("virtual_datasheet_front_aperture", "datasheet-sized front aperture"),
    ):
        for window, pending in (
            (angles <= NOMINAL_COUSA_SCAN_DEG + 1e-9, False),
            (angles > NOMINAL_COUSA_SCAN_DEG + 1e-9, True),
        ):
            worst = float(np.max(np.abs(np.array(shares[name]) - np.array(shares["box"]))[window]))
            out.append(
                Verdict(
                    f"Accepted share against field: {label}, "
                    + ("to 3 deg" if not pending else "3 to 6 deg (surrogate only)"),
                    worst <= acceptance["tolerance"],
                    f"worst difference {worst:.3f} of the NA cone",
                    f"{acceptance['tolerance']} of the cone",
                    "Cousa black box (vignetting from the surrogate)",
                    "baseline",
                    pending=pending,
                )
            )
    return out
