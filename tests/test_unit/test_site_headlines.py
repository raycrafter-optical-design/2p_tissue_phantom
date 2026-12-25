"""Tests for the reproduction's headline findings (the first section of its page): each sentence
that states an outcome must stop the build when the files no longer support it."""

import copy
import json

import pytest

from phantom_tools.paper import load_digitised
from phantom_tools.site import reproduction_headlines as headlines
from phantom_tools.site import rim_light, zemax_square
from phantom_tools.site.pages_reproduction import Z3_FULL_COMPARISON
from reproduction import acceptance, findings

ROOT = findings.FINDINGS_FILE.parents[2]


@pytest.fixture(scope="module")
def committed():
    """What the pages pass to the headline text, read from the committed files."""
    results_file = findings.FINDINGS_FILE.parent / "zinter_levene_full.json"
    results = json.loads(results_file.read_text(encoding="utf-8"))
    return {
        "content": json.loads(findings.FINDINGS_FILE.read_text(encoding="utf-8")),
        "results": results,
        "manufacturer_percent": acceptance.independent_transmission()["transmittance_percent"],
        "z3": json.loads((ROOT / Z3_FULL_COMPARISON).read_text(encoding="utf-8")),
    }


def fig_5b_file() -> dict:
    """Z3's saved rays behind the objective, from the committed file."""
    return json.loads((ROOT / rim_light.FIG_5B).read_text(encoding="utf-8"))


def square_files() -> tuple[dict, str, dict, dict[str, dict]]:
    """What ``square_numbers`` takes, from the committed files."""
    metas = [
        json.loads(run.read_text(encoding="utf-8"))
        for run in sorted((ROOT / zemax_square.OWN_DETECTOR_RUNS).glob("*/*/meta.json"))
    ]
    return (
        json.loads((ROOT / zemax_square.SAVED_RAYS / "square.json").read_text(encoding="utf-8")),
        (ROOT / zemax_square.SAVED_RAYS / "square.md").read_text(encoding="utf-8"),
        json.loads(
            (ROOT / zemax_square.OWN_DETECTOR / "comparison.json").read_text(encoding="utf-8")
        ),
        {f"{meta['configuration']}/{meta['depth_um']}": meta for meta in metas},
    )


def _numbers(inputs: dict) -> dict:
    return headlines.numbers(
        inputs["content"],
        inputs["results"]["objective_transmission"],
        inputs["manufacturer_percent"],
        inputs["z3"],
    )


def _variant(content: dict, key: str, focus: str = "in_focus") -> dict:
    return next(v for v in content["variants"] if (v["key"], v["focus"]) == (key, focus))


def test_every_check_is_in_one_group_and_the_groups_hold_all_of_them(committed):
    groups = headlines.grouped(committed["content"])

    assert sum(len(entries) for entries in groups.values()) == 30
    assert set(groups) == set(headlines.GROUP_LABELS)
    assert all(groups.values())
    assert all("OFA" in e["check"] for e in groups[headlines.REACHING_OBJECTIVE])
    assert all(e["check"].startswith("Fig. 5b") for e in groups[headlines.ANGLES])


def test_the_limit_quoted_is_the_acceptance_tolerance(committed):
    verdict = _variant(committed["content"], findings.VERDICT_VARIANT)["checks"]

    assert verdict[headlines.LENS_2_ONLY]["tolerance"] == (
        f"±{headlines.LAYOUT_LIMIT_POINTS:g} points"
    )


def test_the_headline_counts_are_the_files_counts(committed):
    numbers = _numbers(committed)
    content = committed["content"]

    assert numbers["passing"] + numbers["failing"] == numbers["total"] == 30
    assert numbers["passing"] == sum(e["category"] == findings.PASSES for e in content["findings"])
    assert (
        numbers["fails_patent_wd"]
        == _variant(content, findings.VERDICT_VARIANT, "patent_wd")["fails"]
    )
    assert numbers["fails_disc"] == _variant(content, "disc_stated")["fails"]
    assert numbers["fails_no_losses"] == _variant(content, "square")["fails"]


def test_the_section_leads_with_the_fail_and_keeps_its_caveats(committed):
    html = headlines.headline_section(
        **committed,
        square=zemax_square.square_numbers(*square_files()),
        rim_light=rim_light.rim_light_numbers(fig_5b_file()),
    )
    numbers = _numbers(committed)

    assert html.index("FAIL") < html.index("Matches the paper")
    assert f"{numbers['passing']} of 30 checks pass and {numbers['failing']} fail" in html
    assert html.index("Matches the paper") < html.index("Does not match")
    # The passes that need the coatings are never shown without that condition
    assert "Matches only if every glass surface of the objective is coated" in html
    for caveat in (
        "which is how the paper is read here",
        "With only the outer surfaces coated they fail",
        "at the rays' real angles",
        "digitised",
        "or more in every full run",
        "not all three do",
        "at normal incidence",
        "neither that distance nor the mirror's aperture",
        "all five layouts",
        "round Ø5 mm photocathode for all but HC125",
        "agree at 24 of 24 points (12 of them can tell the square from the round one)",
        "On the rays that pass every lens in order",
        "reads 13.50 and 7.99 % of the emitted light against RayCrafter's 13.37 and 7.46",
        "The second is just outside the 0.5-point tolerance",
        "13.50 % of the emitted light at the back aperture from 1000 µm, against 10.90 %; "
        "with black rims Zemax gives 10.94 %",
        "clear glass in the scene used here (a choice made here; the paper does not say)",
        "it does not show that the paper's model had no more light than that",
        "Zemax traced no coatings",
        "are not eight independent results",
        "which passed there in the earlier verdict run",
        "the paper lies between the two at every depth",
        "absorption in its glass included",
        "the paper's coatings are in the verdict (25 December 2026",
    ):
        assert caveat in html, caveat
    assert "not traced in Zemax" not in html and "inference" not in html


def _altered(committed: dict, change) -> dict:
    inputs = copy.deepcopy(committed)
    change(inputs)
    return inputs


def _fail(check: str, key: str, focus: str = "in_focus"):
    def change(inputs):
        _variant(inputs["content"], key, focus)["checks"][check]["passed"] = False

    return change


def _pass(check: str, key: str, focus: str = "in_focus"):
    def change(inputs):
        _variant(inputs["content"], key, focus)["checks"][check]["passed"] = True

    return change


def _set_category(name_part: str, category: str):
    def change(inputs):
        entry = next(e for e in inputs["content"]["findings"] if name_part in e["check"])
        entry["category"] = category

    return change


def _closest(check: str, **values):
    def change(inputs):
        inputs["content"]["closest_runs"][check].update(values)

    return change


def _outer_faces_pass(inputs):
    inputs["content"]["outer_faces"]["checks_square"]["Fig. 6b OBA"]["passed"] = True


def _turned_lens_passes(inputs):
    inputs["content"]["lens_2_turned"]["passed"] = True


def _z3_fails(inputs):
    inputs["z3"]["status"] = "FAIL"


def _z3_traces_another_layout(inputs):
    inputs["z3"]["points"]["another_layout/0"] = {}


def _clear_rims_fit_the_narrow_circle(inputs):
    rim = inputs["content"]["fig_5b_rim_test"]
    rim["clear_rims_23"] = rim["paper_digitised_23"]


def _clear_rims_miss(inputs):
    by_length = inputs["content"]["fig_5b_rim_test"]["clear_rims_by_l_s_um"]
    by_length["50"]["Ø38"]["within_tolerance"] = False


def _verdict_difference(check: str, points: float):
    def change(inputs):
        verdict = _variant(inputs["content"], findings.VERDICT_VARIANT)["checks"]
        verdict[check]["worst_difference_points"] = points

    return change


def _variant_difference(check: str, key: str, points: float):
    def change(inputs):
        _variant(inputs["content"], key)["checks"][check]["worst_difference_points"] = points

    return change


def _paper_not_between(layout: str):
    def change(inputs):
        inputs["content"]["between_cathodes"][layout]["between_um"] = []

    return change


def _optimised_fall(start: float, end: float):
    def change(inputs):
        row = _variant(inputs["content"], findings.VERDICT_VARIANT)["checks"][headlines.FALL]
        row["detail"] = (
            f"model {start} -> {end} %, fall 0.0 ± 0.4 %; digitised 67 -> 58 %, fall 13.4 %"
        )

    return change


def _ranking_differs_at_800_um(inputs):
    row = _variant(inputs["content"], findings.VERDICT_VARIANT)["checks"][headlines.ORDERING]
    row["detail"] += "; 800 µm: Optimised / HC125"


BEST_DICHROIC = "square_stated_dichroic_2_99_8mm"
OTHER_DICHROIC = "square_stated_dichroic_2_131_2mm"

STALE = {
    "the light reaching the objective stops matching": _set_category("OFA", findings.UNEXPLAINED),
    "the shape with depth stops matching": _set_category("OBA peaks", findings.UNEXPLAINED),
    "a check that needs the coatings fails": _set_category("Fig. 6b OBA", findings.TESTED),
    "one of them passes with only the outer faces coated": _outer_faces_pass,
    "Lens 2 only passes with the lens turned": _turned_lens_passes,
    "a Fig. 5b check is no longer unexplained": _set_category("Fig. 5b", findings.TESTED),
    "a Fig. 5b check passes": _set_category("Fig. 5b", findings.PASSES),
    "clear rims fit the narrower circle": _clear_rims_fit_the_narrow_circle,
    "a fifth layout fails": _fail("Fig. 6c No lenses", findings.VERDICT_VARIANT),
    "Lens 2 only's closest run passes": _closest(headlines.LENS_2_ONLY, passed=True),
    "Lens 2 only's closest run is far out": _closest(
        headlines.LENS_2_ONLY, worst_difference_points=-9.0
    ),
    "Lens 2 only's closest run is another design": _closest(headlines.LENS_2_ONLY, run="Disc"),
    "Lens 2 only's closest run has the coatings in too": _closest(
        headlines.LENS_2_ONLY, run=f"{headlines.LENS_2_TURNED}, stated coatings, in focus"
    ),
    "HC125's closest run assumes nothing": _closest(headlines.HC125, run="Disc, stated coatings"),
    "HC125 passes in a full run": _closest(headlines.HC125, passed=True),
    "the ranking passes": _pass(headlines.ORDERING, findings.VERDICT_VARIANT),
    "the ranking differs deep in the tissue too": _ranking_differs_at_800_um,
    "the model's Optimised falls as the paper's": _optimised_fall(67.0, 58.0),
    "the model's Optimised does not fall": _optimised_fall(67.0, 67.5),
    "the second dichroic no longer fixes all three": _fail(headlines.OPTIMISED, BEST_DICHROIC),
    "the patent working distance passes all three": _pass(
        headlines.OPTIMISED, BEST_DICHROIC, "patent_wd"
    ),
    "Lens 2 only is no longer unexplained": _set_category("Fig. 6c Lens 2 only", findings.TESTED),
    "Optimised is no longer only tested": _set_category("Fig. 6c Optimised", findings.STATED),
    "Lens 2 only misses narrowly": _verdict_difference(headlines.LENS_2_ONLY, 7.0),
    "Lens 2 only is below the paper": _verdict_difference(headlines.LENS_2_ONLY, -20.0),
    "Optimised misses by a wide margin": _verdict_difference(headlines.OPTIMISED, 30.0),
    "Optimised is below the paper": _verdict_difference(headlines.OPTIMISED, -10.0),
    "Lens 1 only is below the paper": _verdict_difference(headlines.LENS_1_ONLY, -7.0),
    "clear rims miss the paper's Ø38 value": _clear_rims_miss,
    "the round photocathode reads high too": _variant_difference(
        headlines.OPTIMISED, "disc_stated", 7.0
    ),
    "Lens 2 only matches as Zemax traced it": _variant_difference(
        headlines.LENS_2_ONLY, "disc", 3.0
    ),
    "Optimised's paper curve leaves the two photocathodes": _paper_not_between("Optimised"),
    "Lens 1 only's paper curve is never between them": _paper_not_between("Lens 1 only"),
    "Optimised passes at the patent working distance": _pass(
        headlines.OPTIMISED, findings.VERDICT_VARIANT, "patent_wd"
    ),
    "HC125 newly fails at the patent working distance": _pass(
        headlines.HC125, headlines.EARLIER_VERDICT, "patent_wd"
    ),
    "Z3 fails": _z3_fails,
    "Z3 traces another layout": _z3_traces_another_layout,
}


@pytest.mark.parametrize("change", STALE.values(), ids=STALE.keys())
def test_a_sentence_the_files_no_longer_support_stops_the_build(committed, change):
    with pytest.raises(ValueError, match="out of date"):
        _numbers(_altered(committed, change))


def test_another_place_fixing_all_three_stops_the_build(committed):
    def change(inputs):
        variant = _variant(inputs["content"], OTHER_DICHROIC)
        for check in (headlines.OPTIMISED, headlines.LENS_1_ONLY, headlines.FALL):
            variant["checks"][check]["passed"] = True
        variant["fails"] = 99  # still not the best place

    with pytest.raises(ValueError, match="other places"):
        _numbers(_altered(committed, change))


def test_the_ranking_sentence_names_each_layout_with_its_own_depths():
    above = headlines._wrong_pairs(
        "0 µm: Optimised / HC125; 200 µm: Optimised / Lens 2 only, Optimised / HC125"
    )

    assert above == {"HC125": [0, 200], "Lens 2 only": [200]}


def test_the_square_photocathodes_counts_are_the_files_counts():
    numbers = zemax_square.square_numbers(*square_files())
    counts = {key: numbers[key] for key in ("points", "passing", "telling", "own_points")}
    assert counts == {"points": 24, "passing": 24, "telling": 12, "own_points": 2}
    assert numbers["own_flux"] == pytest.approx([13.50, 7.99], abs=0.005)
    assert numbers["own_raycrafter"] == pytest.approx([13.37, 7.46], abs=0.005)
    assert numbers["own_tolerance"] == pytest.approx(0.5)


def _saved_rays_point_fails(files):
    files[0]["points"]["optimised/0"]["detector"]["verdict"] = "FAIL"


def _saved_rays_fail(files):
    files[0]["status"] = "FAIL"


def _report_states_another_count(files):
    files[1] = files[1].replace("At 12 of the points", "At 13 of the points")


def _lens_1_only_cannot_tell(files):
    for point in files[0]["points"].values():
        if point["configuration"] == "lens_1_only":
            point["disc_share"] = point["detector"]["zemax"]
    files[1] = files[1].replace("At 12 of the points", "At 6 of the points")


def _own_detector_fails(files):
    files[2]["status"] = "FAIL"


def _own_detector_incomplete(files):
    files[2]["status"] = "INCOMPLETE"


def _own_detector_disagrees_with_the_paths(files):
    check = files[3]["optimised/0"]["square_detector_check"]
    check["on_the_detector_object_but_not_in_the_square"] = 1


def _own_run_missing(files):
    del files[3]["optimised/1000"]


def _another_own_run(files):
    files[2]["points"]["lens_1_only/0"] = files[2]["points"]["optimised/0"]
    files[3]["lens_1_only/0"] = files[3]["optimised/0"]


def _own_detector_place_fails_while_the_point_passes(files):
    files[2]["points"]["optimised/0"]["places"]["Detector"]["verdict"] = "FAIL"


def _saved_point_is_outside_while_its_verdict_passes(files):
    files[0]["points"]["no_lenses/0"]["detector"]["difference"] = -0.006


def _a_layout_is_missing(files):
    for depth in zemax_square.DEPTHS_UM:
        del files[0]["points"][f"no_lenses/{depth}"]


def _a_depth_is_missing(files):
    del files[0]["points"]["no_lenses/400"]


def _own_reading_from_1000_um_is_the_imaging_path_count(files):
    files[3]["optimised/1000"]["photocathode_detector_flux_w"]["pixel_0"] = 0.0750


def _own_reading_at_the_surface_is_outside(files):
    files[3]["optimised/0"]["photocathode_detector_flux_w"]["pixel_0"] = 0.1400


@pytest.mark.parametrize(
    "change",
    [
        _saved_rays_point_fails,
        _saved_rays_fail,
        _report_states_another_count,
        _lens_1_only_cannot_tell,
        _own_detector_fails,
        _own_detector_incomplete,
        _own_detector_disagrees_with_the_paths,
        _own_run_missing,
        _another_own_run,
        _own_detector_place_fails_while_the_point_passes,
        _saved_point_is_outside_while_its_verdict_passes,
        _a_layout_is_missing,
        _a_depth_is_missing,
        _own_reading_from_1000_um_is_the_imaging_path_count,
        _own_reading_at_the_surface_is_outside,
    ],
)
def test_a_sentence_on_the_square_the_files_no_longer_support_stops_the_build(change):
    files = copy.deepcopy(list(square_files()))
    change(files)
    with pytest.raises(ValueError, match="out of date.*phantom_tools/site/zemax_square.py"):
        zemax_square.square_numbers(*files)


@pytest.mark.parametrize(
    ("reading", "words"), [(0.0795, "within"), (0.0799, "just outside"), (0.0850, "outside")]
)
def test_the_reading_from_1000_um_is_put_in_words_that_stay_true(committed, reading, words):
    files = copy.deepcopy(list(square_files()))
    files[3]["optimised/1000"]["photocathode_detector_flux_w"]["pixel_0"] = reading
    html = headlines.headline_section(
        **committed,
        square=zemax_square.square_numbers(*files),
        rim_light=rim_light.rim_light_numbers(fig_5b_file()),
    )
    assert f"The second is {words} the 0.5-point tolerance" in html


def test_the_rim_light_is_the_files():
    numbers = rim_light.rim_light_numbers(fig_5b_file())
    expected = {"zemax_oba": 13.50, "raycrafter_oba": 10.90, "black_rims_oba": 10.94}
    assert numbers == pytest.approx(expected, abs=0.005)


def _run_from_1000_um(fig_5b: dict) -> dict:
    return next(run for run in fig_5b["t1"] if run["depth_um"] == 1000)


def _extra_light_within_the_tolerance(run):
    run["curves"]["in_oba"]["oba_share_of_emitted"] = 0.1135


def _black_rims_differ(run):
    run["rim_variants_17_1_23_38"]["no_rims"]["oba_share_of_emitted"] = 0.1150


def _imaging_path_disagrees(run):
    run["sequential_against_raycrafter"]["verdict"] = "FAIL"


def _extra_light_beside_the_lenses(run):
    run["off_path"]["in_oba"]["share_by_first_event"] = {
        "annulus": 0.4, "edge": 0.2, "beside": 0.4, "other": 0.0,
    }  # fmt: skip


@pytest.mark.parametrize(
    "change",
    [
        _extra_light_within_the_tolerance,
        _black_rims_differ,
        _imaging_path_disagrees,
        _extra_light_beside_the_lenses,
    ],
)
def test_a_sentence_on_the_rim_light_the_file_no_longer_supports_stops_the_build(change):
    fig_5b = fig_5b_file()
    change(_run_from_1000_um(fig_5b))
    with pytest.raises(ValueError, match="phantom_tools/site/rim_light.py"):
        rim_light.rim_light_numbers(fig_5b)


@pytest.mark.parametrize(("diameter", "words"), [(17.1, "tighter core"), (38.0, "wider tail")])
def test_the_core_and_the_tail_are_checked_at_every_length(committed, diameter, words):
    digitised = load_digitised()
    rim_light.require_core_and_tail(committed["results"], digitised)
    for nominal in rim_light.NOMINAL_L_S_UM:
        results = copy.deepcopy(committed["results"])
        curve = acceptance.fig_5b_curve(results, nominal, 1000.0)
        entry = next(
            each
            for each in digitised["figures"]
            if (each["figure"], each.get("z_um"), each["l_s_um"]) == ("5b", 1000, nominal)
        )
        theta = 0 if diameter == 17.1 else 10
        paper = next(point["y"] for point in entry["points"] if point["x"] == theta)
        curve["fraction_of_oba"][curve["diameters_mm"].index(diameter)] = paper / 100
        with pytest.raises(ValueError, match=words):
            rim_light.require_core_and_tail(results, digitised)
