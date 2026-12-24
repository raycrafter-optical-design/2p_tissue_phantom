"""Tests for the reproduction's design file builder and objective transmission (#28)."""

import math

import pytest
from raycrafter import Bench
from raycrafter.core import user_parts

from phantom_tools.paper import load_setup
from reproduction import objective_transmission as transmission
from reproduction import zinter_levene_design as design


def test_positions_follow_the_setup_file():
    positions = design.collection_positions()
    path = load_setup()["collection_path"]
    assert positions["dichroic"] == 58.45
    assert positions["lens_1_plano"] == 79.96
    assert positions["lens_1_convex"] == pytest.approx(
        path["lens_1"]["convex_from_oba_mm"]["value"]
    )
    assert positions["lens_2_convex"] == pytest.approx(
        path["lens_2"]["convex_from_oba_mm"]["value"]
    )
    assert positions["lens_2_plano"] == pytest.approx(path["lens_2"]["plano_from_oba_mm"]["value"])
    assert positions["photocathode"] == pytest.approx(path["photocathode_from_oba_mm"]["value"])
    lens_2_alone = load_setup()["configurations"]["list"][1]["lens_placement"]
    assert positions["lens_2_alone_plano"] == pytest.approx(
        lens_2_alone["plano_vertex_from_oba_mm"]
    )


def test_recess_geometry_from_issue_28():
    recess = design.recess_positions(207.54)
    assert recess["module_front"] == pytest.approx(191.24)
    assert recess["window_front"] == pytest.approx(197.64)
    assert recess["window_back"] == recess["bore_front"] == pytest.approx(198.64)
    assert recess["bore_back"] == pytest.approx(206.04)
    assert design.recess_half_angle_deg() == pytest.approx(22.0, abs=0.05)  # the paper's 22 deg


def test_lens_2_clears_the_module():
    positions = design.collection_positions()
    optimised, alone = design.CONFIGURATIONS[0], design.CONFIGURATIONS[1]
    assert design.lens_2_clearance_mm(optimised, positions) == pytest.approx(7.32, abs=1e-6)
    assert design.lens_2_clearance_mm(alone, positions) == pytest.approx(7.90, abs=1e-6)
    plano_first = design.CONFIGURATIONS[12]
    assert design.lens_2_clearance_mm(plano_first, positions) == pytest.approx(13.70, abs=1e-6)
    # plano first: the convex vertex, the rear principal plane, f = 30 mm before the cathode
    assert positions["lens_2_plano_first_back"] == pytest.approx(177.54)
    assert positions["lens_2_plano_first_front"] == pytest.approx(168.90)


def test_lens_2_at_lens_1s_focal_length():
    """#98 H2: the rear principal plane 80 mm before the cathode, either way round."""
    positions = design.collection_positions()
    # convex first: the principal plane is f - f_b = 5.8 mm in front of the plano vertex
    assert positions["photocathode"] - (positions["lens_2_f1_plano"] - 5.8) == pytest.approx(80.0)
    assert positions["photocathode"] - positions["lens_2_f1_plano_first_back"] == pytest.approx(80)


def test_only_the_closest_designs_move_the_photocathode():
    """All keep the paper's equal OBA-to-photocathode distance but #98's H7."""
    distances = {
        number: design.positions_for(each)["photocathode"]
        for number, each in enumerate(design.CONFIGURATIONS)
    }
    assert distances.pop(35) == pytest.approx(79.96)
    # Lens 2's front at 79.96, then 8.64 of glass and 24.2 mm of back focal length
    assert distances.pop(36) == pytest.approx(79.96 + 8.64 + 24.2)
    assert set(distances.values()) == {design.collection_positions()["photocathode"]}


def test_dichroic_2_fits_between_the_lenses():
    """#98 H6: a 36 mm plate at 45 degrees, at each end of its range and in the middle."""
    positions = design.collection_positions()
    reach = 36 / 2 * math.cos(math.radians(45))
    nearest, middle, farthest = design.DICHROIC_2_PLACES_MM
    assert nearest == pytest.approx(positions["lens_1_convex"] + reach, abs=0.06)
    assert farthest == pytest.approx(positions["lens_2_convex"] - reach, abs=0.06)
    assert middle == pytest.approx((nearest + farthest) / 2, abs=0.06)


def test_design_names_start_with_their_number():
    for number, configuration in enumerate(design.CONFIGURATIONS):
        assert int(configuration.name.split()[0]) == number


def test_lens_1_part(tmp_path):
    part = user_parts.load_part(design.write_lens_1_part(tmp_path))
    lens = part.elements[0]
    assert lens.surfaces[0].radius == float("inf")  # plano towards the OBA
    assert lens.surfaces[0].thickness_after == pytest.approx(7.13)
    assert lens.surfaces[1].radius == pytest.approx(-41.34)
    assert lens.semi_aperture == pytest.approx(20.0)


@pytest.fixture(scope="module")
def bench():
    return Bench.from_project(design.PROJECT_FILE)


def test_project_file_has_every_design(bench):
    assert [each.name for each in bench.designs] == [c.name for c in design.CONFIGURATIONS]


@pytest.mark.parametrize("configuration", design.CONFIGURATIONS, ids=lambda c: c.name)
def test_project_file_positions(bench, configuration):
    """Each design's elements sit where the setup file and the recess put them."""
    bench.choose_design(configuration.name)
    elements = bench.elements
    oba = next(each for each in elements if each.is_back_aperture)
    assert oba.label == "Olympus back aperture" and oba.clear_diameter_mm == pytest.approx(17.1)
    placed = {each.label: each.front_z_mm - oba.front_z_mm for each in elements[oba.index + 1 :]}
    positions = design.positions_for(configuration)
    expected = {f"{design.DICHROIC_LABEL} (Ø{configuration.aperture_diameter_mm:g})": 58.45}
    if configuration.lens_1:
        expected[design.LENS_1_LABEL] = positions["lens_1_plano"]
    if configuration.lens_2:
        key = {
            "optimised": "lens_2_convex",
            "alone": "lens_2_alone_convex",
            "alone_plano_first": "lens_2_plano_first_front",
            "alone_f1": "lens_2_f1_convex",
            "alone_f1_plano_first": "lens_2_f1_plano_first_front",
        }[configuration.lens_2]
        expected[design.LENS_2_LABEL] = positions[key]
        lens_2 = next(each for each in elements if each.label == design.LENS_2_LABEL)
        assert lens_2.flipped == configuration.lens_2.endswith("plano_first")
    if configuration.dichroic_2_mm:
        expected[design.DICHROIC_2_LABEL] = configuration.dichroic_2_mm
    if configuration.second_aperture:
        expected[design.SECOND_APERTURE_LABEL] = positions["lens_2_convex"]
    if configuration.cathode_aperture:
        expected[design.CATHODE_APERTURE_LABEL] = positions["photocathode"] - 1.0
    if configuration.recess:
        recess = design.recess_positions(positions["photocathode"])
        expected[design.WINDOW_LABEL] = recess["window_front"]
        expected[design.BORE_FRONT_LABEL] = recess["bore_front"]
        expected[design.BORE_BACK_LABEL] = recess["bore_back"]
    assert placed == pytest.approx(expected, abs=1e-6)
    assert bench.image_z_mm - oba.front_z_mm == pytest.approx(positions["photocathode"])
    detector = bench.detector
    if configuration.photocathode_side_mm:
        assert detector.shape == "rectangle"
        assert (detector.width_mm, detector.height_mm) == (5.0, 5.0)
    else:
        assert detector.shape == "round"
        assert detector.diameter_mm == configuration.photocathode_diameter_mm


def test_sample_side(bench):
    bench.choose_design(design.CONFIGURATIONS[0].name)
    coverslip, objective = bench.elements[0], bench.elements[1]
    assert coverslip.label == design.COVERSLIP_LABEL
    assert coverslip.front_z_mm - bench.source_z_mm == pytest.approx(0.005)  # within 0.01 mm
    assert coverslip.thickness_mm == pytest.approx(0.1)
    assert coverslip.medium_after == "WATER"
    # In focus on the tissue top: closer than the patent WD, by about the coverslip's optical
    # thickness in water (paraxially 0.1 x n_w / n_glass + 0.005 x n_w / n_t = 0.093 mm)
    gap = objective.front_z_mm - coverslip.back_z_mm
    assert gap == pytest.approx(design.water_gap_mm(bench.state()))
    assert 1.95 < gap < 1.98
    assert design.patent_working_distance_mm() == 2.05


def test_in_focus_means_collimated(bench):
    """The design's direct light from the tissue top leaves the OBA collimated; the patent-WD
    variant converges about a metre behind the OBA (focus about 80 µm above the tissue)."""
    bench.choose_design(design.CONFIGURATIONS[0].name)
    state = bench.state()
    assert abs(design.oba_vergence_per_m(state)) < 0.01  # focus over 100 m away
    baseline = design.patent_wd_baseline_mm(state)
    assert -0.095 < baseline < -0.07
    variant = design.objective_moved(state, baseline)
    assert design.water_gap_mm(variant) == pytest.approx(2.05)
    assert 0.5 < design.oba_vergence_per_m(variant) < 2.0  # converging, focus 0.5-2 m away


def test_focused_on_moves_the_objective_not_the_coverslip(bench):
    bench.choose_design(design.CONFIGURATIONS[0].name)
    state = bench.state()
    moved = design.focused_on(state, 1000.0)
    shift = state.elements[1].z - moved.elements[1].z
    assert shift == pytest.approx(1.0 * 1.33588 / 1.335, abs=2e-4)  # depth x n_water / n_tissue
    assert moved.elements[0].z == state.elements[0].z
    assert state.image_z - moved.image_z == pytest.approx(shift)
    with pytest.raises(ValueError):
        design.focused_on(state, 5000.0)  # more than the water gap
    patent = design.focused_on(state, 1000.0, design.patent_wd_baseline_mm(state))
    assert design.water_gap_mm(patent) == pytest.approx(2.05 - shift)


def test_build_matches_the_committed_file(bench):
    """Regenerating the first design gives the committed positions."""
    built = design.build_bench(design.CONFIGURATIONS[:1])
    bench.choose_design(design.CONFIGURATIONS[0].name)
    assert [e.label for e in built.elements] == [e.label for e in bench.elements]
    assert [e.front_z_mm for e in built.elements] == pytest.approx(
        [e.front_z_mm for e in bench.elements], abs=1e-9
    )


def test_fresnel_known_values():
    assert transmission.fresnel_reflectance(1.0, 1.5) == pytest.approx(0.04)
    # A quarter-wave MgF2 layer on n 1.52: ((1.52 - 1.38^2) / (1.52 + 1.38^2))^2
    assert transmission.quarter_wave_reflectance(1.0, 1.52, 1.38) == pytest.approx(
        0.01261, abs=1e-5
    )
    assert transmission.surface_reflectance(1.0, 1.0, coated=True) == 0.0
    # Cemented faces stay bare when coated
    assert transmission.surface_reflectance(1.5, 1.7, coated=True) == pytest.approx(
        transmission.fresnel_reflectance(1.5, 1.7)
    )


def test_objective_transmission_matches_raycrafter(bench):
    """17 air-glass faces; the uncoated estimate equals RayCrafter's own surface transmission."""
    bench.choose_design(design.CONFIGURATIONS[0].name)
    state = bench.state()
    result = transmission.objective_transmission(state)
    assert result["air_glass_surfaces"] == 17
    surfaces, glass = transmission.raycrafter_lens_transmission(state)
    assert result["uncoated"] == pytest.approx(surfaces, rel=1e-6)
    assert 0.75 < result["mgf2_single_layer"] < 0.82


def test_transmission_product():
    indices = [(1.0, 1.5), (1.5, 1.0)]
    assert transmission.transmission(indices, coated=False) == pytest.approx(0.96**2)
