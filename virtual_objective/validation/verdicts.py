"""Pass or fail of each comparison, from the result files and the tolerances.

Nothing here is typed in: a verdict is a number from ``results/*.json`` against a tolerance
stored in the same file (copied there from ``tolerances.py`` by the comparison that wrote it).
The site page and the tests both read these.
"""

from __future__ import annotations

from dataclasses import dataclass

NOMINAL_COUSA_SCAN_DEG = 3.0  # the datasheet's nominal scan angle; the usable one is 5


@dataclass(frozen=True)
class Verdict:
    """One check: ``passed`` is True, False, or None (a number shown with no tolerance).

    ``detail`` is a short plain-text statement of the number and its tolerance.
    """

    name: str
    passed: bool | None
    detail: str
    calibrated: bool = False  # "calibrated, not independent": shown, never a pass of the model

    @property
    def word(self) -> str:
        """PASS, FAIL or INFO."""
        return "INFO" if self.passed is None else ("PASS" if self.passed else "FAIL")


def failures_first(verdicts: list[Verdict]) -> list[Verdict]:
    """Failures, then passes, then numbers with no tolerance; the order inside each is kept."""
    rank = {False: 0, True: 1, None: 2}
    return sorted(verdicts, key=lambda verdict: rank[verdict.passed])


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
                f"{key}: pupil position at every field",
                worst <= tolerances["pupil_mapping_relative"],
                f"worst {100 * worst:.1f} % of f NA at "
                f"{system['fields'][-1]['height_mm']:.2f} mm (tolerance "
                f"{100 * tolerances['pupil_mapping_relative']:.0f} %); "
                f"{100 * shifted:.1f} % after the mean shift per field, so not a propagation "
                "distance. Two conventions explain it to rounding (results/dll.json): the DLL "
                "refracts on the sphere about the on-axis focus, the prototype about the field "
                "point, and the DLL's beam runs on from the sphere point, the prototype's from a "
                "plane",
            )
        )
        direction = max(f["direction_error_max_over_tan_alpha"] or 0.0 for f in system["fields"])
        out.append(
            Verdict(
                f"{key}: exit direction at every field",
                direction <= tolerances["direction_relative"],
                f"worst {direction:.1e} of tan(alpha) (tolerance "
                f"{100 * tolerances['direction_relative']:.0f} %)",
            )
        )
        for path in ("plane", "sphere"):
            worst_wavefront = max(f[f"rms_wavefront_waves_{path}"] for f in system["fields"])
            out.append(
                Verdict(
                    f"{key}: wavefront, field_path={path}",
                    worst_wavefront <= tolerances["wavefront_absolute_waves"],
                    f"worst {worst_wavefront:.3g} waves RMS against the 0 the DLL's stigmatic "
                    f"rays imply (tolerance {tolerances['wavefront_absolute_waves']} waves)",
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
                "sine condition on axis (height against n f sin(theta))",
                axis["max_abs_residual_over_f_na"] <= tolerance["pupil_mapping_relative"],
                f"worst {100 * axis['max_abs_residual_over_f_na']:.2f} % of f NA "
                f"(tolerance {100 * tolerance['pupil_mapping_relative']:.0f} %)",
            )
        )
        edge = objective["fields"][-1]
        mapping = max(f["pupil_mapping"]["max_error_over_f_na"] for f in objective["fields"])
        verdicts.append(
            Verdict(
                "pupil position, worst over field",
                mapping <= tolerance["pupil_mapping_relative"],
                f"worst {100 * mapping:.1f} % of f NA, to {edge['height_mm']:.2f} mm "
                f"(tolerance {100 * tolerance['pupil_mapping_relative']:.0f} %)",
            )
        )
        distortion = edge["direction"]["mean_difference_over_tan_alpha"]
        verdicts.append(
            Verdict(
                "exit direction at the field edge (distortion)",
                distortion <= tolerance["direction_relative"],
                f"{100 * distortion:.1f} % of tan(alpha) (tolerance "
                f"{100 * tolerance['direction_relative']:.0f} %)",
            )
        )
        for path in ("plane", "sphere"):
            worst = max(
                f["rms_difference_from_real_best_focus_waves"][path] for f in objective["fields"]
            )
            plain = max(f["rms_difference_from_real_waves"][path] for f in objective["fields"])
            verdicts.append(
                Verdict(
                    f"wavefront at best focus, field_path={path}",
                    worst <= tolerance["marechal_rms_waves"],
                    f"worst RMS difference from the real objective {worst:.2f} waves at best "
                    f"focus ({plain:.2f} with the focus left in; tolerance "
                    f"{tolerance['marechal_rms_waves']:.3f}, Marechal)",
                )
            )
        acceptance = objective["acceptance"]
        for name, label, calibrated in (
            ("virtual_no_field_limit", "no field limit", False),
            ("virtual_datasheet_front_aperture", "datasheet-only front aperture", False),
            ("virtual_calibrated_falloff", "FieldFalloff fed the real curve", True),
        ):
            worst = acceptance["worst_absolute_difference_within_field_radius"][name]
            verdicts.append(
                Verdict(
                    f"accepted share against field: {label}",
                    worst <= acceptance["tolerance"],
                    f"worst difference {worst:.3f} of the NA cone within the rated field radius "
                    f"(tolerance {acceptance['tolerance']})",
                    calibrated=calibrated,
                )
            )
        out[key] = verdicts
    return out


# ---------------------------------------------------------------- the ideal lens


def ideal_lens_verdicts(result: dict) -> list[Verdict]:
    """No coma in the virtual objective or the corrected ideal lens; the control must show it."""
    tolerance = result["tolerance"]["coma_waves_per_mm"]
    out = []
    worst = {
        "virtual_sphere_waves": 0.0,
        "virtual_plane_waves": 0.0,
        "ideal_correct_path_waves": 0.0,
    }
    control = 1e99
    for objective in result["objectives"].values():
        per_mm = objective["coma"]["waves_per_mm_at_smallest_field"]
        for key in worst:
            worst[key] = max(worst[key], abs(per_mm[key]))
        control = min(control, abs(per_mm["ideal_optiland_path_waves"]))
    labels = {
        "virtual_sphere_waves": "virtual objective, sphere path",
        "virtual_plane_waves": "virtual objective, plane path",
        "ideal_correct_path_waves": "ideal lens with the correct path",
    }
    for key, label in labels.items():
        out.append(
            Verdict(
                f"coma: {label}",
                worst[key] <= tolerance,
                f"worst {worst[key]:.1e} waves per mm of field (tolerance {tolerance:g})",
            )
        )
    out.append(
        Verdict(
            "coma: Optiland's own ideal-lens path (negative control; not a test of the model)",
            False if control <= tolerance else None,
            f"at least {control:.0f} waves per mm, so the check can fail (a FAIL here would mean "
            "it cannot see coma)",
        )
    )
    return out


# ---------------------------------------------------------------- through focus


def defocus_verdicts(result: dict) -> list[Verdict]:
    """Ray mapping and acceptance over the source positions of the sweep."""
    tolerance = result["tolerances"]
    sources = result["sources"]
    mapping_ok = [
        s["position_error_max_over_f_na_no_limit"] <= tolerance["pupil_mapping_relative"]
        for s in sources
        if "position_error_max_over_f_na_no_limit" in s
    ]
    limit = tolerance["accepted_share_absolute"]

    def share_ok(name):
        return [
            abs(s[f"virtual_{name}_relative_to_real_on_axis"] - s["real_relative_to_real_on_axis"])
            <= limit
            for s in sources
        ]

    out = [
        Verdict(
            "ray mapping through focus (pupil position)",
            all(mapping_ok),
            f"{sum(mapping_ok)} of {len(mapping_ok)} source positions within "
            f"{100 * tolerance['pupil_mapping_relative']:.0f} % of f NA",
        )
    ]
    for name, label, calibrated in (
        ("no_limit", "no field limit", False),
        ("calibrated_falloff", "FieldFalloff calibrated in focus", True),
    ):
        flags = share_ok(name)
        out.append(
            Verdict(
                f"accepted share through focus: {label}",
                all(flags),
                f"{sum(flags)} of {len(flags)} source positions within {limit} of the real share",
                calibrated=calibrated,
            )
        )
    return out


# ---------------------------------------------------------------- the Cousa


def cousa_verdicts(result: dict) -> list[Verdict]:
    """Mapping, back aperture, wavefront (against the box, and the box against Zemax),
    acceptance."""
    tolerance = result["tolerances"]
    fields = result["fields"]
    nominal = [f for f in fields if f["field_deg"] <= NOMINAL_COUSA_SCAN_DEG + 1e-9]
    out = []
    for label, chosen in (
        ("to the nominal 3 deg scan", nominal),
        ("to 5 deg (usable scan)", fields),
    ):
        worst = max(f["pupil_mapping"]["max_error_over_f_na"] for f in chosen)
        out.append(
            Verdict(
                f"pupil mapping, fields {label}",
                worst <= tolerance["pupil_mapping_relative"],
                f"worst {100 * worst:.2f} % of f NA (tolerance "
                f"{100 * tolerance['pupil_mapping_relative']:.0f} %)",
            )
        )
    axis = result["on_axis"]
    stop, needed = axis["stop_diameter_mm"], axis["sine_mapping_diameter_mm"]
    out.append(
        Verdict(
            "back aperture: the box's 20 mm stop against 2 f NA",
            abs(stop - needed) / needed <= tolerance["pupil_mapping_relative"],
            f"{stop:.2f} mm against {needed:.2f} mm; the stop-edge ray leaves at "
            f"n sin(theta) = {axis['largest_sine_at_stop_edge']:.4f} "
            f"(NA {result['datasheet']['numerical_aperture']})",
        )
    )
    for path in ("plane", "sphere"):
        worst_nominal = max(f["rms_difference_from_box_waves"][path] for f in nominal)
        out.append(
            Verdict(
                f"wavefront, field_path={path}, to the nominal scan",
                worst_nominal <= tolerance["marechal_rms_waves"],
                f"worst RMS difference from the box {worst_nominal:.2f} waves (tolerance "
                f"{tolerance['marechal_rms_waves']:.3f}, Marechal)",
            )
        )
    worst_edge = max(f["rms_difference_from_box_waves"]["plane"] for f in fields)
    out.append(
        Verdict(
            "wavefront, field_path=plane, to 5 deg",
            worst_edge <= tolerance["marechal_rms_waves"],
            f"worst RMS difference from the box {worst_edge:.2f} waves (tolerance "
            f"{tolerance['marechal_rms_waves']:.3f}, Marechal)",
        )
    )
    # The box in RayCrafter against Zemax's own numbers (M1 tolerance: 10 % or 0.01 waves).
    zemax = {round(r["field_deg"], 3): r for r in result["zemax_reference"]["own_fields"]}
    differences = []
    for field in nominal:
        reference = zemax.get(round(field["field_deg"], 3))
        if reference is not None:
            differences.append(
                abs(field["rms_wavefront_waves"]["box"] - reference["rms_wavefront_waves_centroid"])
            )
    out.append(
        Verdict(
            "the box's RMS wavefront here against Zemax (a check of this trace, not of the model)",
            False if max(differences) > 0.01 else None,
            f"worst difference {max(differences):.4f} waves over the file's fields to 3 deg "
            "(M1 tolerance 0.01 waves; Zemax's file stops at 3 deg)",
        )
    )
    acceptance = result["acceptance"]
    for name, label, calibrated in (
        ("virtual_no_field_limit", "no field limit", False),
        ("virtual_datasheet_front_aperture", "datasheet-only front aperture", False),
    ):
        worst = acceptance["worst_absolute_difference"][name]
        out.append(
            Verdict(
                f"accepted share against field: {label}",
                worst <= acceptance["tolerance"],
                f"worst difference {worst:.3f} of the NA cone, fields to "
                f"{acceptance['field_deg'][-1]:g} deg (tolerance {acceptance['tolerance']})",
                calibrated=calibrated,
            )
        )
    return out
