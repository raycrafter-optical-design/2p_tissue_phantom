"""Figs 6b and 6c with rim light (issue #123): hand-made rays whose fate is known, and the committed
report. No Zemax, no Monte Carlo, no ray files."""

import json

import numpy as np
import pytest
from test_zemax_z3_fig5b import (
    END,
    LENS_RAYS,
    LENS_SURFACES,
    LENSES,
    NOTHING,
    START,
    TERMINATED,
    TRANSMITTED,
    A,
    segments_of,
)

from phantom_tools.zemax import z3_fig5b
from phantom_tools.zemax import z3_layout as layout
from phantom_tools.zemax import z3_rim_light_checks as checks
from phantom_tools.zemax import z3_rim_light_layouts as rim_light
from phantom_tools.zemax import z3_rim_light_report as report
from phantom_tools.zemax.z3_sequence import Surface, follow_all
from reproduction import acceptance

OBA_Z_MM = 10.0
OBA = 6  # behind the six faces of the three flat lenses A, B and C


def plane(name, z_mm, semi_aperture_mm):
    return {
        "kind": "plane", "element": name, "z_mm": z_mm, "radius_mm": None,
        "semi_aperture_mm": semi_aperture_mm,
    }  # fmt: skip


# clear semi-diameter 2 everywhere but at A's back, which has a flat annulus from 1 to 2
SURFACES = [
    *(
        {**face, "radius_mm": None, "semi_aperture_mm": 1.0 if number == 1 else 2.0}
        for number, face in enumerate(LENS_SURFACES)
    ),
    plane("OBA", OBA_Z_MM, 3.0),
    plane("later aperture", 15.0, 1.7),
    plane("image plane", 20.0, None),
    plane("detector", 20.0, 1.55),
]
PLACES = {"OFA": 0, "OBA": OBA, "Dichroic": 7, "Image plane": 8, "Detector": 9}


def follow_behind(rays, plane_z_mm=OBA_Z_MM):
    segments = segments_of(rays)
    crossings = z3_fig5b.plane_crossings(segments, plane_z_mm)
    surfaces = [Surface.from_dict(each) for each in SURFACES]
    chosen = crossings.radius_mm <= 3.0
    return crossings, rim_light.follow_behind(segments, crossings, chosen, surfaces, OBA)


def test_rays_off_the_path_are_followed_through_each_later_opening():
    """Known by hand: x at the later aperture (Ø3.4) and on the detector (Ø3.1)."""
    crossings, progress = follow_behind(LENS_RAYS)
    assert crossings.ray_number.tolist() == [1, 2, 3, 4, 5, 6, 7, 8]
    assert dict(zip(crossings.ray_number.tolist(), progress.tolist(), strict=True)) == {
        1: 10,  # x 0.5: the imaging path, on the detector
        2: 10,  # x 1.5: through A's annulus, and all the same inside every later opening
        3: 10,  # x 0.8
        4: 7,  # beside the lenses, x 3.46 at 15 mm: in the OBA, lost at the later aperture
        5: 7,  # x 1.9 > 1.7: lost there too
        6: 10,  # x 0.7
        7: 7,  # x 1.8
        8: 7,  # beside C, x 3 at 15 mm
    }


def test_a_ray_outside_the_back_aperture_is_not_followed_even_if_it_lands_on_the_detector():
    rays = {1: [START, (0, 0, 1, A, TRANSMITTED), (2, 0, 1.5, A, TRANSMITTED),
                (5, 0, 9, A, TRANSMITTED), (0, 0, 20, END, TERMINATED)]}  # fmt: skip
    crossings, progress = follow_behind(rays)
    assert crossings.radius_mm[0] > 3.0 and progress.tolist() == [0]
    lands = rim_light.lands_on_photocathode(
        segments_of(rays), crossings.ray_number, END, Surface.from_dict(SURFACES[-1])
    )
    assert lands.tolist() == [True]


def test_a_ray_that_comes_back_is_counted_once():
    """Up through the OBA, turned back below it and up again: one row, one ray."""
    rays = {1: [START, (0, 0, 1, A, TRANSMITTED), (0, 0, 12, A, TRANSMITTED),
                (0.1, 0, 8, A, TRANSMITTED), (0.2, 0, 20, END, TERMINATED)]}  # fmt: skip
    crossings, progress = follow_behind(rays)
    assert crossings.ray_number.size == 1
    assert progress.tolist() == [OBA + 1]  # the way back stops it, as in RayCrafter


def test_a_segment_that_ends_on_the_oba_s_plane_by_rounding_does_not_lose_the_ray():
    """The last lens's vertex is on the OBA's plane. One ray in Z3's files ends its last segment
    in glass 3e-7 mm beyond it, and was lost at the next opening (optimised, 800 um)."""
    rays = {1: [START, (0, 0, 1, A, TRANSMITTED), (0, 0, OBA_Z_MM + 3e-7, A, TRANSMITTED),
                (0, 0, 20, END, TERMINATED)]}  # fmt: skip
    crossings, progress = follow_behind(rays)
    assert crossings.segment_row.tolist() == [1]  # it is that segment which crosses
    assert progress.tolist() == [len(SURFACES)]


def test_a_ray_that_leaves_the_scene_crosses_the_planes_ahead():
    rays = {1: [START, (0, 0, 1, A, TRANSMITTED), (0, 0, 9, A, TRANSMITTED),
                (0, 0, 9.5, NOTHING, TERMINATED)]}  # fmt: skip
    assert follow_behind(rays)[1].tolist() == [len(SURFACES)]


def test_the_share_is_of_the_variant_s_own_back_aperture_light():
    """Four rays, one twice as strong. The rim ray adds to what is divided by."""
    power = np.array([1.0, 1.0, 2.0, 1.0])
    progress = np.array([10, 7, 7, 10])
    imaging, everything = np.array([True, True, False, False]), np.array([True, True, True, False])
    places = {"OBA": 6, "Detector": 9}
    alone = rim_light.place_shares(progress, imaging, power, places, 10, 10.0)
    clear = rim_light.place_shares(progress, everything, power, places, 10, 10.0)
    assert alone["OBA"]["fraction_of_emitted"] == pytest.approx(0.2)
    assert clear["OBA"]["fraction_of_emitted"] == pytest.approx(0.4)
    # the fourth ray reaches the detector but belongs to neither variant
    assert alone["Detector"]["fraction_of_emitted"] == pytest.approx(0.1)
    assert clear["Detector"]["fraction_of_emitted"] == pytest.approx(0.1)
    assert alone["Detector"]["fraction_of_oba"] == pytest.approx(0.5)
    assert clear["Detector"]["fraction_of_oba"] == pytest.approx(0.25)
    assert alone["Detector"]["se_of_oba"] == pytest.approx((0.5 * 0.5 / 2) ** 0.5)  # binomial


def write_run(folder, detector_rays=1):
    """A whole run in Z3's files, from the hand-made rays (ray 1 is the only imaging-path one)."""
    segments = segments_of(LENS_RAYS)
    surfaces = [Surface.from_dict(each) for each in SURFACES]
    found = follow_all(segments["ray_number"], segments, surfaces)
    sequential = {place: int((found.progress > last).sum()) for place, last in PLACES.items()}
    sequential["Detector"] = detector_rays
    meta = {
        "rays_launched": 100,
        "source_power_w": 2e-4,  # 2e-6 a ray
        "places": {place: {"rays": rays} for place, rays in sequential.items()},
        "configuration_at_depth": {"lenses": LENSES, "surfaces": SURFACES, "places": PLACES},
    }
    folder.mkdir(parents=True)
    (folder / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    np.savez(folder / "segments.npz", **segments)
    np.savez(
        folder / "rays.npz",
        ray_number=found.ray_index,
        progress=found.progress,
        power_w=found.power,
    )


def test_a_whole_run_gives_the_shares_counted_by_hand(tmp_path):
    write_run(tmp_path / "run")
    point = layout.GridPoint("hc125", 0)
    found = rim_light.rim_light_point(tmp_path / "run", point, {}, None)
    places = {name: found["shares"]["disc"][name]["places"] for name in z3_fig5b.RIM_VARIANTS}
    rays = {name: (each["OBA"]["rays"], each["Detector"]["rays"]) for name, each in places.items()}
    assert rays == {
        "everything": (8, 4),
        "not_beside": (5, 4),  # without 4, 5 and 8
        "not_l8_rear": (8, 4),
        "no_annuli": (6, 3),  # without 2 and 7
        "no_rims": (4, 2),  # 1, 5, 6, 8
        "imaging_path": (1, 1),
    }
    assert places["everything"]["OBA"]["fraction_of_emitted"] == pytest.approx(0.08)
    assert {each["OFA"]["rays"] for each in places.values()} == {8}
    assert found["off_path"]["at_oba"]["rays"] == 7
    assert found["off_path"]["at_detector"]["rays"] == 3
    assert sum(found["off_path"]["first_missed_element"].values()) == pytest.approx(1.0)
    assert found["off_path"]["stopped_behind_oba_at"] == pytest.approx({"later aperture": 1.0})


def test_a_run_whose_imaging_path_is_not_the_committed_one_is_refused(tmp_path):
    write_run(tmp_path / "run", detector_rays=2)
    with pytest.raises(RuntimeError, match="imaging-path rays"):
        rim_light.rim_light_point(tmp_path / "run", layout.GridPoint("hc125", 0), {}, None)


def test_the_gap_between_two_flat_rims():
    def lens(element, front, clear_1, clear_2):
        return {
            "element": element, "front_z_mm": front, "thickness_mm": 1.0, "radius_1_mm": None,
            "radius_2_mm": None, "clear_1_mm": clear_1, "clear_2_mm": clear_2, "edge_mm": 3.0,
        }  # fmt: skip

    gaps = rim_light.narrow_rim_gaps([lens("A", 0.0, 3.0, 2.0), lens("B", 1.25, 1.0, 3.0),
                                      lens("C", 3.0, 3.0, 3.0)])  # fmt: skip
    assert gaps == [
        {"between": "A / B", "gap_mm": 0.25, "inner_diameter_mm": 4.0, "outer_diameter_mm": 6.0}
    ]


# --- the checks --------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def committed():
    text = (rim_light.OUTPUT_FOLDER / rim_light.RESULTS_NAME).read_text(encoding="utf-8")
    return json.loads(text)


@pytest.fixture(scope="module")
def evaluated():
    return json.loads((rim_light.OUTPUT_FOLDER / "checks.json").read_text(encoding="utf-8"))


def test_the_coating_factors_are_the_verdict_s_and_applied_once(committed):
    """Fig. 6c gets only the part behind the OBA, Fig. 6b all of it."""
    verdict = json.loads(layout.RAYCRAFTER_RESULTS.read_text(encoding="utf-8"))
    lengths = json.loads(checks.LENGTHS_RESULTS.read_text(encoding="utf-8"))["lengths"]
    results = checks.as_results(committed["points"], "everything", "square", verdict, lengths)
    run = acceptance.find_run(acceptance.primary_results(results), acceptance.PRIMARY_DESIGN, 100)
    factors = checks.transmission_factors(verdict, "optimised")
    raw = committed["points"]["optimised/1000"]["shares"]["square"]["everything"]["places"]
    of_oba = acceptance.curve(run, "Detector", "oba")[1][-1]
    of_emitted = acceptance.curve(run, "Detector", "emitted")[1][-1]
    assert factors["Detector"] < factors["OBA"] < 1.0
    assert of_oba == pytest.approx(
        100 * raw["Detector"]["fraction_of_oba"] * factors["Detector"] / factors["OBA"]
    )
    assert of_emitted == pytest.approx(
        100 * raw["Detector"]["fraction_of_emitted"] * factors["Detector"]
    )


def test_every_check_is_either_evaluated_or_named_as_not(evaluated):
    verdict = set(evaluated["controls"][checks.VERDICT])
    done = set(evaluated["coated"]["square"]["everything"])
    assert len(verdict) == 30 and done.isdisjoint(evaluated["not_evaluable"])
    assert done | set(evaluated["not_evaluable"]) == verdict


def test_which_checks_a_variant_turns():
    def rows(*passed):
        return {name: {"passed": each} for name, each in zip("abc", passed, strict=True)}

    found = checks.changed_by_rim_light(
        {"imaging_path": rows(True, False, False), "everything": rows(False, True, False)},
        "everything",
    )
    assert found == {"now_pass": ["b"], "now_fail": ["a"]}


def test_the_committed_report_is_that_of_the_committed_shares(committed, evaluated):
    again = json.loads(json.dumps(checks.evaluate(committed)))
    assert again == evaluated
    text = (rim_light.OUTPUT_FOLDER / "rim_light.md").read_text(encoding="utf-8")
    assert text == report.markdown(committed, evaluated)


def test_what_the_report_says_in_words_holds_in_its_numbers(committed):
    """The sentences that are not built from the numbers: the ratio falls mainly because the OBA's
    light grows, a barrel removes almost none of the rim light, and black rims nearly all."""
    for entry in committed["points"].values():
        shares = entry["shares"].get("square", entry["shares"]["disc"])
        oba = {name: each["places"]["OBA"]["fraction_of_emitted"] for name, each in shares.items()}
        extra = oba["everything"] - oba["imaging_path"]
        assert oba["not_beside"] - oba["imaging_path"] > 0.9 * extra
        assert oba["no_rims"] - oba["imaging_path"] < 0.05 * extra
        gained = [
            shares[name]["places"]["Detector"]["fraction_of_emitted"]
            for name in ("imaging_path", "everything")
        ]
        assert gained[1] - gained[0] < 0.25 * extra


def test_missing_ray_files_and_reference_output(tmp_path):
    with pytest.raises(SystemExit, match="ray files are missing"):
        rim_light.main([str(tmp_path), "--output", str(tmp_path / "out")])
    with pytest.raises(ValueError, match="reference output"):
        rim_light.main([str(tmp_path), "--output", str(tmp_path / "Zemax_reference_output/x")])
