"""Tests of the aplanatic-objective validation scripts on small synthetic data."""

from __future__ import annotations

import math

import numpy as np
import pytest

from objective_validation import ideal_lens, paraxial, verdicts
from objective_validation.common import pupil_grid, rms_waves_after_fit
from objective_validation.verdicts import Verdict, count, failures_first
from phantom_tools.site.pages_aplanatic_objective import delivered_range, span


def test_pupil_grid_has_equal_weight_and_fills_the_disc():
    points = pupil_grid(0.5, rings=10)
    radius = np.hypot(points[:, 0], points[:, 1])
    assert len(points) == 3 * 10**2  # 3 (2 i + 1) summed over i < 10
    assert radius.max() < 0.5
    assert np.mean(radius**2) == pytest.approx(0.5**2 / 2, rel=0.02)  # uniform over the disc


def test_rms_after_fit_removes_piston_tilt_and_defocus():
    points = pupil_grid(1.0, rings=12)
    tilt = 0.3 + 0.2 * points[:, 0] - 0.1 * points[:, 1]
    assert rms_waves_after_fit(tilt, points, 0.5) == pytest.approx(0.0, abs=1e-9)
    defocus = points[:, 0] ** 2 + points[:, 1] ** 2
    assert rms_waves_after_fit(defocus, points, 0.5) > 0.1
    assert rms_waves_after_fit(defocus, points, 0.5, remove_defocus=True) == pytest.approx(
        0.0, abs=1e-9
    )


def test_back_aperture_closed_form_and_rays_agree():
    for na, n in ((0.5, 1.0), (0.94, 1.333), (1.4, 1.515)):
        result = paraxial.marginal_heights(4.0, na, n)
        assert result["aplanatic_mm"] == pytest.approx(4.0 * na, rel=1e-9)
        ratio = result["ideal_mm"] / result["aplanatic_mm"]
        assert ratio == pytest.approx(paraxial.closed_forms(na, n)["aperture_ratio"], rel=1e-9)
        assert ideal_lens.back_aperture(4.0, na, n)["ideal_over_virtual"] == pytest.approx(
            ratio, rel=1e-9
        )


def test_ideal_numerical_aperture_round_trip():
    na, n, f = 0.8, 1.333, 5.0
    radius_of_aplanat = f * na
    got = paraxial.ideal_numerical_aperture_at(radius_of_aplanat, f, n)
    assert got == pytest.approx(
        paraxial.closed_forms(na, n)["ideal_numerical_aperture_at_same_aperture"]
    )
    assert got < na


def test_low_na_models_converge():
    forms = paraxial.closed_forms(0.02, 1.0)
    assert forms["aperture_ratio"] == pytest.approx(1.0, abs=1e-3)
    assert forms["point_share_ratio"] == pytest.approx(1.0, abs=2e-3)


def test_verdict_words_and_order():
    pending = Verdict("a", False, "", pending=True)
    calibrated = Verdict("b", True, "", calibrated=True)
    contrast = Verdict("c", False, "", contrast=True)
    same = Verdict("d", True, "", contrast=True)
    failed = Verdict("e", False, "")
    passed = Verdict("f", True, "")
    info = Verdict("g", None, "")
    words = [v.word for v in (pending, calibrated, contrast, same, failed, passed, info)]
    assert words == ["PENDING", "INFO", "DIFFERS", "SAME", "FAIL", "PASS", "INFO"]
    ordered = failures_first([passed, info, pending, contrast, failed])
    assert [v.name for v in ordered] == ["e", "c", "a", "f", "g"]
    assert count([pending, calibrated, contrast, same, failed, passed, info]) == (1, 1)


def test_delivered_range_and_span():
    def entry(detector: float) -> dict:
        return {"places": [{"place": "Detector", "fraction_of_emitted": detector}]}

    result = {
        "kinds": {
            "patent": {"depths": [entry(0.10), entry(0.20)]},
            "other": {"depths": [entry(0.11), entry(0.18)]},
        }
    }
    low, high = delivered_range(result, "other", "detector")
    assert (low, high) == pytest.approx((-0.10, 0.10))
    assert span((low, high)) == "-10 % to +10 %"


def test_committed_results_give_verdicts():
    """The committed JSON feeds every verdict function, and the sine-condition checks pass."""
    from objective_validation.common import read_result

    model = verdicts.model_verdicts(read_result("model_checks"))
    assert all(v.passed for v in model if not v.calibrated)
    assert math.isfinite(sum(1 for _ in verdicts.cousa_verdicts(read_result("cousa"))))
    assert any(v.pending for v in verdicts.cousa_verdicts(read_result("cousa")))
