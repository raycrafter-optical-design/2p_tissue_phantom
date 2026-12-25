"""Tests for the reproduction's design file builder and objective transmission (#28)."""

import math
from dataclasses import replace

import numpy as np
import pytest
from raycrafter import Bench
from raycrafter.core import user_parts
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom
from raycrafter.core.transmission import compute_transmission

from phantom_tools.paper import load_setup
from reproduction import coating_angle_error, coating_effects, reproduce_zinter_levene
from reproduction import objective_transmission as transmission
from reproduction import zinter_levene_design as design
from reproduction.coating_angle_error import angle_error, film_reflectance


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


@pytest.mark.parametrize("number", (0, 1, 3, 4))
def test_the_primary_h7422_photocathodes_are_the_papers_square(bench, number):
    """Written out, not read from the configuration, so that a changed primary design is caught."""
    configuration = design.CONFIGURATIONS[number]
    assert (configuration.photocathode_side_mm, configuration.photocathode_diameter_mm) == (5.0, 0)
    bench.choose_design(configuration.name)
    detector = bench.detector
    assert (detector.shape, detector.width_mm, detector.height_mm) == ("rectangle", 5.0, 5.0)


def test_the_primary_hc125_photocathode_is_a_round_21_mm(bench):
    configuration = design.CONFIGURATIONS[2]
    assert configuration.name.startswith("2 HC125")
    assert (configuration.photocathode_side_mm, configuration.photocathode_diameter_mm) == (0, 21.0)
    bench.choose_design(configuration.name)
    assert (bench.detector.shape, bench.detector.diameter_mm) == ("round", 21.0)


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


# ------------------------------------------------------------------ the stated coatings (#45, #99)


def test_the_designs_carry_the_stated_coatings(bench):
    """MgF2 on every objective lens, the vendor's limit on Lens 1, a bare window."""
    bench.choose_design(design.CONFIGURATIONS[0].name)
    state = bench.state()
    stated = transmission.stated_coatings()
    by_name = {element.name: element for element in state.elements}
    for index in transmission.objective_elements(state)[:-1]:
        coating = state.elements[index].coating
        assert (coating.kind, coating.design_wavelength_nm) == ("MgF2", 520.0)
    assert by_name[design.LENS_1_LABEL].coating.reflectance_percent == pytest.approx(
        stated["lens_1"]["reflectance_percent"]
    )


def test_transmission_of_a_hand_worked_singlet():
    """One N-BK7 lens in air: (1 - R)^2 with R worked out by hand from the indices."""
    from raycrafter import Bench
    from raycrafter.core.lens_coating import make_coating

    bench = Bench()
    bench.add_lens("LA1805", 50.0)
    state = bench.state()
    fields = [replace(each, wavelength_nm=520.0) for each in state.fields]
    # Not a catalogue part: RayCrafter takes a catalogue lens's coating from the catalogue
    unknown_part = replace(state.elements[0], part_number="hand-worked singlet", vendor="")
    state = replace(state, fields=fields, elements=[unknown_part])
    n, layer = 1.5202, 1.3792  # at 520 nm: N-BK7 (Schott); MgF2, ordinary ray (Dodge 1984)
    bare = ((n - 1.0) / (n + 1.0)) ** 2
    quarter_wave = ((n - layer**2) / (n + layer**2)) ** 2
    assert bare == pytest.approx(0.04261, abs=1e-5)
    assert quarter_wave == pytest.approx(0.01246, abs=1e-5)
    for coating, reflectance in (
        (make_coating("Uncoated"), bare),
        (make_coating("MgF2", 520.0), quarter_wave),
        (make_coating("Fixed reflectance", reflectance_percent=0.6), 0.006),
    ):
        coated = transmission.with_coating(state, 0, coating)
        surfaces = compute_transmission(coated, 0).lenses[0].surfaces
        assert surfaces == pytest.approx((1.0 - reflectance) ** 2, abs=5e-5)


def test_objective_transmission_agrees_with_the_estimate_it_replaces(bench):
    """The estimate of #45 (own Fresnel sums, MgF2 index 1.38) gave 0.7866."""
    bench.choose_design(design.CONFIGURATIONS[0].name)
    result = transmission.objective_transmission(bench.state())
    assert result["coated_faces"] == 17
    assert result["coated"] == pytest.approx(0.7866, abs=0.003)
    assert result["uncoated"] == pytest.approx(0.452, abs=0.001)


def test_transmission_up_to_each_place_is_cumulative(bench):
    bench.choose_design(design.CONFIGURATIONS[0].name)
    state = bench.state()
    shares = transmission.transmission_up_to(state)
    names = [element.name for element in state.elements]
    assert shares[0] == 1.0  # the coverslip, in front of the OFA, is left out
    assert shares == sorted(shares, reverse=True)
    lens_1 = names.index(design.LENS_1_LABEL)
    assert shares[lens_1] / shares[lens_1 - 1] == pytest.approx(0.994**2, abs=2e-3)  # and glass
    # The window is our assumption: in the stated set it passes everything
    (window,) = transmission.pmt_windows(state)
    assert shares[window] == shares[window - 1]
    assumed = transmission.transmission_up_to(state, with_pmt_window=True)
    assert assumed[window] / assumed[window - 1] == pytest.approx(0.931, abs=1e-3)


def test_lens_2_has_the_reflectance_the_file_states(bench):
    """RayCrafter takes it from its catalogue, so a pin move could change it unnoticed."""
    bench.choose_design("1 Lens 2 only")
    state = bench.state()
    (lens_2,) = [i for i, each in enumerate(state.elements) if each.name == design.LENS_2_LABEL]
    percent = transmission.stated_coatings()["lens_2"]["reflectance_percent"]
    faces = [
        surface.reflectance
        for surface in compute_transmission(state, 0).surfaces
        if surface.element_index == lens_2
    ]
    assert faces == pytest.approx([percent / 100.0] * 2)


def test_objective_sensitivities(bench):
    """MgF2 on the outer faces only: the uncoated objective with its last face, and no other,
    coated. Another design wavelength hardly matters."""
    bench.choose_design(design.CONFIGURATIONS[0].name)
    state = bench.state()
    result = transmission.objective_transmission(state)
    outer = transmission.outer_faces_only(state)
    # The last face reflects at least bare glass's 4 % and at most 8 %, and MgF2 about 1 %
    assert 1.03 < outer / result["uncoated"] < 1.09
    back = transmission.objective_elements(state)[-1]
    at_550 = transmission.transmission_up_to(transmission.with_objective_coating(state, 550.0))
    assert result["coated"] - 0.01 < at_550[back] < result["coated"]


# --------------------------------------------------------------- loss at the real angles (#99)


def test_film_reflectance_known_values():
    """Normal incidence: the quarter-wave formula. Bare glass: Fresnel at Brewster's angle."""
    quarter_wave_phase = 2.0 * np.pi / (4.0 * 1.38)
    s, p = film_reflectance(1.0, 1.38, 1.52, np.array([1.0]), quarter_wave_phase)
    expected = ((1.52 - 1.38**2) / (1.52 + 1.38**2)) ** 2
    assert s[0] == pytest.approx(expected, abs=1e-9) and p[0] == pytest.approx(expected, abs=1e-9)

    brewster = np.cos(np.arctan(1.5))
    s, p = film_reflectance(1.0, 1.0, 1.5, np.array([brewster]), 0.0)
    assert p[0] == pytest.approx(0.0, abs=1e-12)
    assert s[0] == pytest.approx(((1 - 1.5**2) / (1 + 1.5**2)) ** 2, abs=1e-12)


@pytest.fixture
def singlet():
    """One lens as the objective of a small synthetic phantom."""
    bench = Bench()
    bench.set_finite_object(True)
    bench.add_lens("LA1805", 25.0)
    state = bench.state()
    fields = [replace(each, wavelength_nm=520.0) for each in state.fields]
    lens = replace(state.elements[0], is_back_aperture=True)
    state = replace(state, fields=fields, elements=[lens])
    return state, TissuePhantom("thin", 1e6, 0.9, 1.0), Emitter("disc", 1.0, depth_um=1.0)


def test_real_angle_loss_through_a_singlet(singlet):
    """Collected rays near the axis lose what they would at normal incidence; none loses less
    than nothing, and the mean is near 1."""
    state, phantom, emitter = singlet
    found = angle_error(state, phantom, emitter, 520.0, photons=20_000)
    assert found["rays"] > 50
    assert 0.0 < found["largest_angle_deg"] < 90.0
    assert found["ratio_lowest_ray"] <= found["ratio_mean"] == pytest.approx(1.0, abs=0.05)


def test_real_angle_loss_stops_if_the_rays_differ_from_raycrafters(singlet, monkeypatch):
    state, phantom, emitter = singlet
    real_trace = coating_angle_error.objective_trace

    def one_ray_changed(*arguments, **keywords):
        trace = real_trace(*arguments, **keywords)
        collected = trace.collected.copy()
        collected[0] = not collected[0]
        return replace(trace, collected=collected)

    monkeypatch.setattr(coating_angle_error, "objective_trace", one_ray_changed)
    with pytest.raises(RuntimeError, match="the two traces differ"):
        angle_error(state, phantom, emitter, 520.0, photons=20_000)


def test_the_assumed_window_is_at_every_pmt():
    """The H7422's modelled window counts once; HC125's PMT, whose window is not modelled, gets the
    same loss at the detector, and nowhere before it (our assumption, #99)."""
    bench = Bench.from_project(design.PROJECT_FILE)
    window_key = coating_effects.SENSITIVITIES[coating_effects.WINDOW].key
    window_passes = None
    for number, modelled in ((0, True), (2, False)):
        configuration = design.CONFIGURATIONS[number]
        bench.choose_design(configuration.name)
        state = bench.state()
        assert bool(transmission.pmt_windows(state)) is modelled
        if window_passes is None:
            window_passes = reproduce_zinter_levene._assumed_window_passes(state)
            assert 0.9 < window_passes < 0.95  # two bare faces of fused silica
        places = {"OFA": {}, "OBA": {}, "Image plane": {}, "Detector": {}}
        found = reproduce_zinter_levene._run_transmissions(state, places, window_passes)
        stated, window = found[coating_effects.STATED.key], found[window_key]
        for place in ("Image plane", "Detector"):
            assert window[place] == pytest.approx(window_passes * stated[place])
        assert (window["OFA"], window["OBA"]) == (stated["OFA"], stated["OBA"])
    assert configuration.paper_curve == "HC125"
