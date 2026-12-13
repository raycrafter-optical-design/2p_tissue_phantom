"""Tests of the virtual-objective validation code (``virtual_objective/validation``, #7) on
synthetic data: the helpers, the verdict logic (a failure is reported as a failure, a calibrated
check is not counted) and the small physics checks the comparisons rest on."""

from __future__ import annotations

import numpy as np
import pytest

from phantom_tools.site.pages_virtual_objective import counted, failure_list, verdict_rows
from virtual_objective import AplanaticObjective
from virtual_objective.validation import common, ideal_lens, tolerances, verdicts
from virtual_objective.validation.common import (
    directions_from_sines,
    pupil_grid,
    rms_waves_after_fit,
)
from virtual_objective.validation.defocus import solid_angle_cone
from virtual_objective.validation.dll import two_sphere_pupil_positions

WAVELENGTH_UM = 0.52


def test_pupil_grid_is_even_in_area_and_inside_the_cone():
    sines = pupil_grid(0.8, rings=20)
    radius = np.hypot(*sines.T)
    assert radius.max() < 0.8
    # Even in area: the mean of r^2 is that of a uniform disc, sine_max^2 / 2.
    assert np.mean(radius**2) == pytest.approx(0.8**2 / 2, rel=0.02)
    directions = directions_from_sines(sines)
    np.testing.assert_allclose(np.linalg.norm(directions, axis=1), 1.0)


def test_solid_angle_cone_is_even_in_cos_theta():
    sines = solid_angle_cone(0.9)
    cosine = np.sqrt(1.0 - np.sum(sines**2, axis=1))
    low = np.sqrt(1 - 0.81)
    assert cosine.min() > low and cosine.max() < 1.0
    assert np.mean(cosine) == pytest.approx((1.0 + low) / 2, rel=0.01)  # uniform in cos(theta)


def test_rms_after_fit_removes_piston_and_tilt_but_not_defocus_or_coma():
    sines = pupil_grid(0.8, 24)
    xy = 10.0 * sines  # mm
    um = WAVELENGTH_UM * 1e-3  # one wave in mm
    tilt = 3 * um + 5 * um * xy[:, 0] / 8 + 2 * um * xy[:, 1] / 8
    assert rms_waves_after_fit(tilt, xy, WAVELENGTH_UM) < 1e-9
    defocus = um * (xy[:, 0] ** 2 + xy[:, 1] ** 2) / 64
    with_defocus = rms_waves_after_fit(defocus, xy, WAVELENGTH_UM)
    assert with_defocus > 0.05
    assert rms_waves_after_fit(defocus, xy, WAVELENGTH_UM, remove_defocus=True) < 1e-9
    coma = um * xy[:, 0] * (xy[:, 0] ** 2 + xy[:, 1] ** 2) / 512
    assert rms_waves_after_fit(coma, xy, WAVELENGTH_UM, remove_defocus=True) > 0.01


def test_write_result_is_stable_and_turns_nan_into_null(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "RESULTS_DIR", tmp_path)
    path = common.write_result("t", {"b": np.float64("nan"), "a": np.array([1.0, 2.0])})
    first = path.read_bytes()
    common.write_result("t", {"a": np.array([1.0, 2.0]), "b": float("nan")})
    assert path.read_bytes() == first
    assert common.read_result("t") == {"a": [1.0, 2.0], "b": None}


def test_the_two_sphere_rule_equals_the_sine_mapping_on_axis_and_differs_off_axis():
    focal_length, index = 9.0, 1.333
    sines = pupil_grid(0.9 / index, 10)
    directions = directions_from_sines(sines)
    on_axis = two_sphere_pupil_positions(focal_length, index, np.zeros((len(sines), 3)), directions)
    np.testing.assert_allclose(on_axis, index * focal_length * sines, atol=1e-12)
    starts = np.tile([0.0, 0.66, 0.0], (len(sines), 1))
    off_axis = two_sphere_pupil_positions(focal_length, index, starts, directions)
    virtual = AplanaticObjective(focal_length, 0.9, index).trace(starts, directions)
    # Same to first order, different at the edge: the finding of the DLL comparison.
    difference = np.abs(off_axis - virtual.pupil_positions_mm).max()
    assert 0.01 < difference < 1.0


def test_coma_check_sees_coma_and_not_its_absence():
    sines = pupil_grid(0.8, 24)
    u, v = sines[:, 0] / 0.8, sines[:, 1] / 0.8
    one_wave_mm = WAVELENGTH_UM * 1e-3
    coma = 0.7 * one_wave_mm * (3 * (u**2 + v**2) - 2) * v
    assert ideal_lens.coma_waves(coma, sines, 0.8) == pytest.approx(0.7, rel=1e-6)
    assert abs(ideal_lens.coma_waves(0.3 * one_wave_mm * (u**2 + v**2), sines, 0.8)) < 1e-9


# ---------------------------------------------------------------- verdicts


def test_verdicts_report_failures_first_and_leave_calibrated_checks_out_of_the_count():
    items = [
        verdicts.Verdict("a", True, "ok"),
        verdicts.Verdict("b", False, "bad"),
        verdicts.Verdict("c", None, "number only"),
        verdicts.Verdict("d", True, "calibrated", calibrated=True),
        verdicts.Verdict("e", False, "calibrated and bad", calibrated=True),
    ]
    assert [v.name for v in verdicts.failures_first(items)][:1] == ["b"]
    assert counted(items) == (1, 1)
    assert "b" in failure_list(items) and "calibrated and bad" not in failure_list(items)
    rows = verdict_rows(items)
    assert "bad" in rows[0][0] or "FAIL" in rows[0][0]
    assert "calibrated" in " ".join(row[0] for row in rows)


def _ideal_result(control):
    keys = {
        "virtual_sphere_waves": 1e-11,
        "virtual_plane_waves": 1e-11,
        "ideal_correct_path_waves": 1e-11,
        "ideal_optiland_path_waves": control,
    }
    return {
        "tolerance": {"coma_waves_per_mm": tolerances.COMA_WAVES_PER_MM},
        "objectives": {"x": {"coma": {"waves_per_mm_at_smallest_field": keys}}},
    }


def test_the_coma_negative_control_must_show_the_coma():
    assert all(v.passed is not False for v in verdicts.ideal_lens_verdicts(_ideal_result(360.0)))
    broken = verdicts.ideal_lens_verdicts(_ideal_result(0.0))  # a check that cannot fail
    assert broken[-1].passed is False


def test_a_mapping_error_above_the_tolerance_is_a_failure():
    def system(error):
        return {
            "fields": [
                {
                    "height_mm": 0.6,
                    "position_error_max_over_f_na": error,
                    "position_error_after_common_shift_max_over_f_na": error / 2,
                    "direction_error_max_over_tan_alpha": None,
                    "rms_wavefront_waves_plane": 0.0,
                    "rms_wavefront_waves_sphere": 3.0,
                }
            ]
        }

    result = {
        "tolerances": {
            "pupil_mapping_relative": 0.01,
            "direction_relative": 0.01,
            "wavefront_absolute_waves": 0.01,
        },
        "systems": {"s": system(0.086)},
    }
    by_name = {v.name: v for v in verdicts.dll_verdicts(result)}
    assert by_name["s: pupil position at every field"].passed is False
    assert by_name["s: wavefront, field_path=sphere"].passed is False
    assert by_name["s: wavefront, field_path=plane"].passed is True
    result["systems"]["s"] = system(0.005)
    assert verdicts.dll_verdicts(result)[0].passed is True


def test_the_committed_results_agree_with_the_stated_decision():
    """The field_path decision rests on these: the plane path is flat and within Marechal of the
    box to the nominal scan; the sphere path is not (read from the committed results)."""
    cousa = common.read_result("cousa")
    nominal = [f for f in cousa["fields"] if f["field_deg"] <= 3.0 + 1e-9]
    assert max(f["rms_wavefront_waves"]["plane"] for f in cousa["fields"]) < 1e-6
    assert max(f["rms_wavefront_waves"]["sphere"] for f in nominal) > 1.0
    by_name = {v.name: v for v in verdicts.cousa_verdicts(cousa)}
    trace_check = [v for name, v in by_name.items() if "against Zemax" in name][0]
    assert trace_check.passed is not False


def test_dll_position_difference_is_two_conventions_not_a_propagation_distance():
    """Committed result: the sphere-centre and run-on terms explain the difference between the
    virtual objective's pupil position and the DLL's to rounding; a common shift does not."""
    for system in common.read_result("dll")["systems"].values():
        edge = system["fields"][-1]
        assert edge["position_error_beyond_both_terms_max_over_f_na"] < 1e-9
        assert edge["position_error_after_common_shift_max_over_f_na"] > 0.02
