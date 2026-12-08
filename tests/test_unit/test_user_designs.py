"""Tests for WP7's user-design helpers (#35, #36), on small designs built headless."""

import math

import pytest
from raycrafter import Bench

from reproduction import zinter_levene_design as wp5
from user_designs import designs, follow_ups, report

PARAXIAL_FOCAL_MM = 20.0


def small_design() -> Bench:
    """Coverslip on the tissue, a paraxial f = 20 objective with a Ø20 back aperture at its back
    focal plane, an ACL2520U-A and the detector 11 mm behind it, with the H7422 recess."""
    bench = Bench(empty=True)
    bench.add_paraxial_lens(PARAXIAL_FOCAL_MM, front_z_mm=21.0)
    back = bench.add_aperture(front_z_mm=41.0, diameter_mm=20.0)
    bench.set_back_aperture(back.index)
    bench.add_lens("ACL2520U-A", front_z_mm=60.0)
    bench.set_image_z(bench.elements[-1].back_z_mm + 11.0)
    bench.set_detector(width_mm=3.5, height_mm=3.5)
    bench.set_finite_object(True)
    designs._add_sample(bench, "paraxial")
    designs._add_h7422(bench)
    return bench


def test_refocus_is_depth_times_index_ratio():
    assert designs.refocus_mm(1000.0, 1.335) == pytest.approx(1.0 / 1.335)
    assert designs.refocus_mm(0.0, 1.335) == 0.0


def test_objective_moved_keeps_the_sample_and_moves_the_rest():
    state = small_design().state()
    moved = designs.objective_moved(state, 0.5)
    coverslip = designs.element_index(state, designs.COVERSLIP_LABEL)
    assert moved.elements[coverslip].z == state.elements[coverslip].z
    assert moved.source_z == state.source_z
    for before, after in zip(state.elements[coverslip + 1 :], moved.elements[coverslip + 1 :]):
        assert after.z == pytest.approx(before.z - 0.5)
    assert moved.image_z == pytest.approx(state.image_z - 0.5)
    with pytest.raises(ValueError):
        designs.objective_moved(state, 100.0)


def test_h7422_recess_is_at_wp5_distances_and_comes_out():
    state = small_design().state()
    assert designs.has_h7422(state)
    window = state.elements[designs.element_index(state, wp5.WINDOW_LABEL)]
    assert state.image_z - window.z == pytest.approx(16.3 - 6.4)
    bare = designs.without_h7422(state)
    assert not designs.has_h7422(bare)
    assert len(bare.elements) == len(state.elements) - 3
    with pytest.raises(ValueError):
        designs.without_h7422(bare)


def test_in_focus_on_the_tissue_top_matches_the_paraxial_gap():
    """A paraxial f objective in air is in focus on the tissue top under a coverslip of
    thickness t and index n when the air gap is f - t / n (apparent thickness)."""
    state = small_design().state()
    focused = designs.objective_moved(state, designs.in_focus_shift_mm(state))
    coverslip = designs.element_index(focused, designs.COVERSLIP_LABEL)
    gap = focused.elements[coverslip + 1].z - focused.elements[coverslip].back_z
    glass = 1.5202  # N-BK7 at 520 nm
    expected = PARAXIAL_FOCAL_MM - designs.COVERSLIP_THICKNESS_MM / glass
    assert gap == pytest.approx(expected, abs=0.02)


def test_back_end_moves_l2_and_the_recess_with_the_detector():
    state = small_design().state()
    moved = follow_ups.back_end(state, "ACL2520U-A", 65.0, 100.0, h7422=True)
    assert moved.elements[follow_ups.l2_index(moved)].z == 65.0
    window = moved.elements[designs.element_index(moved, wp5.WINDOW_LABEL)]
    assert moved.image_z - window.z == pytest.approx(16.3 - 6.4)
    bare = follow_ups.back_end(state, "ACL2520U-A", 65.0, 100.0, h7422=False)
    assert not designs.has_h7422(bare)
    assert bare.image_z == 100.0


def test_relative_change_and_its_error():
    change, error = report.relative_change((10.0, 0.1), (9.0, 0.09))
    assert change == pytest.approx(-10.0)
    assert error == pytest.approx(0.9 * math.hypot(0.01, 0.01) * 100)
    assert math.isnan(report.relative_change((0.0, 0.0), (1.0, 0.1))[0])


def test_detector_variants_and_clearances():
    from user_designs import score_designs

    state = designs.h7422_cathode(small_design().state())
    assert state.detector.shape.value == "round" and state.detector.diameter_mm == 5.0
    bare = score_designs.variant_state(state, score_designs.BARE)
    assert not designs.has_h7422(bare)
    assert (bare.detector.width_mm, bare.detector.height_mm) == (3.5, 3.5)
    pda45 = score_designs.variant_state(state, score_designs.PDA45)
    opening = pda45.elements[-1]
    assert opening.diameter_mm == 9.9
    assert pda45.image_z - opening.z == pytest.approx(2.1)
    assert pda45.detector.width_mm == 3.0
    open_square = score_designs.variant_state(state, score_designs.PDA45_OPEN)
    assert len(open_square.elements) == len(bare.elements)
    room = score_designs.clearances(state)
    assert room["lens_to_detector_mm"] == pytest.approx(11.0)
    assert room["pda45_boss_clearance_mm"] == pytest.approx(11.0 - 3.3)
    assert room["h7422_front_clearance_mm"] == pytest.approx(11.0 - 16.3)
