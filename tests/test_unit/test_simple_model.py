"""Tests of the simple model of the scattered light and its comparison with the full model (#74)."""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest
from raycrafter.core.tissue_scattering import Emitter, TissuePhantom
from scipy.special import expn

from phantom_tools.site.pages_simple_model import (
    COMPARISON_FILE,
    FIG_6C,
    WP7_SMALL,
    absolute_text,
    best_design_text,
    depth_text,
    fixed_detector_facts,
    fixed_detector_rows,
    require_radii,
    require_same_detectors,
    set_summary,
    sizes_text,
    summary_rows,
    user_design_facts,
)
from simple_model import model
from simple_model.compare import (
    PAGE_DEPTHS_UM,
    WP7_LARGE,
    compare_set,
    featured_rows,
    fixed_detector_picks,
    merge_simple,
    merge_wp7,
    misordered_pairs,
    page_depths_only,
    pick_within_noise,
    relative_fall,
    simple_pick,
)
from simple_model.labels import emitter_diameter, emitter_label, set_label, split_row

ROOT = Path(__file__).resolve().parents[2]
PHANTOM = TissuePhantom("test", 97.9, 0.9254, 1.335)
AIR_ABOVE = ((1.335, 0.0), (1.52, 0.17), (1.0, 2.0))  # tissue, coverslip, air


def draw(depth_um: float, photons: int = 200_000, layers=AIR_ABOVE) -> model.SimplePhotons:
    emitter = Emitter("disc", radius_um=250.0, thickness_um=0.0, depth_um=depth_um)
    return model.simple_photons(PHANTOM, emitter, layers, photons, seed=3)


def test_ballistic_share_is_half_the_exponential_integral():
    # The known value: (1/2) E2(z / l_s), the unscattered share of an isotropic source
    for depth in (0.0, 50.0, 200.0, 1000.0):
        assert model.ballistic_share(depth, 97.9) == pytest.approx(
            0.5 * expn(2, depth / 97.9), rel=1e-4, abs=1e-12
        )


@pytest.mark.parametrize("depth", [0.0, 100.0, 300.0])
def test_drawn_ballistic_share_matches_the_expected_value(depth):
    drawn = draw(depth)
    share = drawn.ballistic.sum() / drawn.escaped.emitted
    expected = model.ballistic_share(depth, PHANTOM.scattering_length_um)
    error = math.sqrt(expected * (1 - expected) / drawn.escaped.emitted)
    assert abs(share - expected) < 5 * error + 1e-9


def test_half_goes_up_and_every_photon_is_counted():
    drawn = draw(200.0)
    escaped = drawn.escaped
    assert escaped.escaped_top + escaped.lost_bottom == escaped.emitted
    assert escaped.escaped_top / escaped.emitted == pytest.approx(0.5, abs=0.005)
    assert np.all(escaped.N > 0)


def test_glow_fills_its_disc_and_is_lambertian_in_air():
    depth = 400.0
    drawn = draw(depth)
    glow = ~drawn.ballistic
    escaped = drawn.escaped
    radius_mm = np.hypot(escaped.x_mm[glow], escaped.y_mm[glow])
    assert radius_mm.max() <= (250.0 + depth) / 1000.0 + 1e-12
    # A uniform disc: half the photons inside 1/sqrt(2) of the radius
    assert np.mean(radius_mm < (250.0 + depth) / 1000.0 / math.sqrt(2)) == pytest.approx(
        0.5, abs=0.01
    )
    # Carried into air by Snell's law, the directions are Lambertian: mean cos theta is 2/3
    sin_air = 1.335 * np.hypot(escaped.L[glow], escaped.M[glow])
    assert sin_air.max() <= 1.0
    assert np.mean(np.sqrt(1 - sin_air**2)) == pytest.approx(2 / 3, abs=0.005)


def test_glow_in_a_denser_medium_stays_inside_the_tissue_cone():
    drawn = draw(400.0, layers=((1.34, 2.0),))
    glow = ~drawn.ballistic
    escaped = drawn.escaped
    assert np.all(np.isfinite(escaped.N[glow]))
    # In the water the glow fills the cone up to sin theta = 1.335 / 1.34, cosine-weighted:
    # sin^2 theta in the water is uniform up to that edge
    sin_water = 1.335 / 1.34 * np.hypot(escaped.L[glow], escaped.M[glow])
    edge = 1.335 / 1.34
    assert sin_water.max() <= edge + 1e-12
    assert np.mean(sin_water**2) == pytest.approx(edge**2 / 2, rel=0.01)


def test_box_emitter_glow_starts_from_the_disc_of_equal_area():
    box = Emitter("box", size_x_um=100.0, size_y_um=100.0, depth_um=300.0)
    assert model.glow_radius_um(box) == pytest.approx(math.sqrt(1e4 / math.pi) + 300.0)


def test_a_tie_or_a_pick_within_noise_counts_as_as_good():
    rows = {
        "a": {"full": [1.00], "full_se": [0.01]},
        "b": {"full": [0.99], "full_se": [0.01]},
        "c": {"full": [0.90], "full_se": [0.01]},
    }
    assert pick_within_noise(rows, "a", "a", 0)
    assert pick_within_noise(rows, "a", "b", 0)
    assert not pick_within_noise(rows, "a", "c", 0)


def test_a_tie_in_the_simple_model_is_scored_by_its_worst_row():
    rows = {
        "a": {"full": [1.00], "simple": [0.5], "simple_se": [0.001]},
        "b": {"full": [0.80], "simple": [0.5], "simple_se": [0.001]},
        "c": {"full": [0.90], "simple": [0.4], "simple_se": [0.001]},
    }
    pick, tied = simple_pick(rows, ["a", "b", "c"], 0)
    assert tied == ["a", "b"]
    assert pick == "b"


def test_misordered_pairs_counts_only_pairs_both_models_tell_apart():
    full = [(1.0, 0.01), (2.0, 0.01), (3.0, 0.01), (3.01, 0.01)]
    simple = [(2.0, 0.01), (1.0, 0.01), (3.0, 0.01), (3.0, 0.01)]
    separated, misordered = misordered_pairs(full, simple)
    assert separated == 5  # the last pair is within noise in the full model
    assert misordered == 1  # rows 0 and 1 swapped


def test_relative_fall_and_set_summary():
    assert relative_fall([2.0, 1.5, 1.0]) == pytest.approx(0.5)
    simple_rows = {
        name: [{"detector": v, "detector_se": 0.001, "detector_from_glow": v / 2} for v in values]
        for name, values in {"a": [0.1, 0.12], "b": [0.05, 0.06]}.items()
    }
    full_rows = {
        "a": {"value": [0.2, 0.1], "se": [0.001] * 2},
        "b": {"value": [0.1, 0.08], "se": [0.001] * 2},
    }
    entry = compare_set(simple_rows, full_rows, [0.0, 1000.0])
    assert entry["per_depth"][0]["ratio_median"] == pytest.approx(0.5)
    assert entry["per_depth"][0]["pick_shortfall"] == 0.0
    assert entry["follow_ups"] == {
        "full_flags": 2, "simple_flags": 0, "agree": 0, "simple_rises": 2, "full_rises": 0
    }  # fmt: skip
    summary = set_summary(entry)
    assert summary["same_best"] == 2
    row = summary_rows({"sets": {"test": entry}})[0]
    assert row[-1][1] == "cell-bad"  # the trend disagrees


def test_featured_rows_come_from_the_deepest_depth():
    def depth(depth_um, full_best, simple_best):
        return {"depth_um": depth_um, "full_best": full_best, "simple_best": simple_best}

    comparison = {
        "sets": {
            WP7_LARGE: {"per_depth": [depth(100.0, "A", "B"), depth(1000.0, "C", "C")]},
        }
    }
    assert featured_rows(comparison) == {"depth_um": 1000.0, "typical_design": "C"}


def test_extra_depth_is_merged_in_order_and_zero_is_left_out():
    base = {
        "depths_um": [0.0, 200.0],
        "sets": {"s": {"rows": {"r": [{"depth_um": 0.0}, {"depth_um": 200.0}]}}},
        "glow_check": {"2 mm": [{"depth_um": 0.0}, {"depth_um": 200.0}]},
    }
    extra = {
        "depths_um": [100.0],
        "sets": {"s": {"rows": {"r": [{"depth_um": 100.0}]}}},
        "glow_check": {"2 mm": [{"depth_um": 100.0}]},
    }
    merged = merge_simple(base, extra)
    assert merged["depths_um"] == [0.0, 100.0, 200.0]
    assert [each["depth_um"] for each in merged["sets"]["s"]["rows"]["r"]] == [0.0, 100.0, 200.0]
    kept = page_depths_only(merged)
    assert kept["depths_um"] == PAGE_DEPTHS_UM
    assert [each["depth_um"] for each in kept["sets"]["s"]["rows"]["r"]] == [100.0, 200.0]
    assert len(base["sets"]["s"]["rows"]["r"]) == 2  # the inputs are not changed


def test_wp7_extra_depth_is_added_to_the_matching_run():
    key = {"project": "p", "emitter_radius_um": 2000.0, "phantom": {"scattering_length_um": 97.9}}
    base = {
        "depths_um": [200.0],
        "runs": [{**key, "designs": {"d": {"v": [{"depth_um": 200.0}], "notes": []}}}],
    }
    extra = {
        "depths_um": [100.0],
        "runs": [{**key, "designs": {"d": {"v": [{"depth_um": 100.0}], "notes": ["x"]}}}],
    }
    merged = merge_wp7(base, extra)
    assert [each["depth_um"] for each in merged["runs"][0]["designs"]["d"]["v"]] == [100.0, 200.0]
    assert merged["runs"][0]["designs"]["d"]["notes"] == []


def test_the_glow_alone_can_be_traced_through_an_objective():
    """Every per-photon array is cut to the glow (RayCrafter added the photons' origins in its
    #339, and the trace then failed on arrays of different lengths)."""
    photons = draw(100.0, photons=1000)
    glow = model._only(photons, ~photons.ballistic)
    count = int((~photons.ballistic).sum())
    assert 0 < count < photons.escaped.escaped_top
    arrays = {name: value for name, value in vars(glow).items() if isinstance(value, np.ndarray)}
    assert {name: value.size for name, value in arrays.items()} == dict.fromkeys(arrays, count)


@pytest.fixture
def committed() -> dict:
    """What the page's sentences are written from: each set's summary and the deepest glow check."""
    comparison = json.loads((ROOT / COMPARISON_FILE).read_text(encoding="utf-8"))
    sets = comparison["sets"]
    return {
        "large": set_summary(sets[WP7_LARGE]),
        "small": set_summary(sets[WP7_SMALL]),
        "layouts": set_summary(sets[FIG_6C]),
        "glow": comparison["glow_check"]["0.25 mm"][-1],
        "designs": user_design_facts(sets),
        "depths_um": comparison["depths_um"],
        "separation": {"se": comparison["separation_se"]},
    }


def _best_design(inputs: dict) -> tuple[str, str, str]:
    return best_design_text(
        inputs["large"],
        inputs["small"],
        inputs["layouts"],
        inputs["designs"],
        inputs["separation"]["se"],
    )


def _depth(inputs: dict) -> tuple[str, str]:
    return depth_text(
        "a design", inputs["depths_um"], inputs["glow"], inputs["large"], inputs["small"]
    )


def _absolute(inputs: dict) -> tuple[str, str]:
    return absolute_text([inputs["large"], inputs["small"], inputs["layouts"]])


def test_the_page_states_the_missed_best_design_in_its_heading(committed):
    """#124: the Ø0.5 mm emitter's failure stood only in a closed table, under "Agrees"."""
    committed["small"].update(same_best=1, depths=7, worst_shortfall=0.41)
    committed["large"].update(same_best=7, depths=7, worst_shortfall=0.002)
    committed["layouts"].update(misordered_depths=3, depths=7, same_best=7, rows=8)
    committed["designs"]["fixed"] = {
        WP7_SMALL: {"cases": 9, "not_right": 5, "worst_shortfall": 0.07},
        WP7_LARGE: {"cases": 8, "not_right": 1, "worst_shortfall": 0.23},
    }
    heading, note, caption = _best_design(committed)
    assert heading.startswith(
        "Misleads: with the Ø0.5 mm emitter it picks the best design and detector at 1 of 7"
    )
    assert "The paper's 8 Fig. 6c layouts" in caption and "At 3 of 7 depths" in caption
    assert "(Ø4 mm emitter: 7 of 7" in heading
    assert "With the Ø0.5 mm emitter the pick loses up to 41 % of the light" in note
    assert "in 5 of 9 cases with Ø0.5 mm and 1 of 8 with Ø4 mm (losses up to 23 %)" in note


def test_the_depth_and_absolute_sentences_quote_the_comparison(committed):
    committed["small"].update(simple_rises=40, rows=60)
    committed["depths_um"] = [150.0, 900.0]
    committed["large"].update(simple_median_fall=0.44, full_median_fall=0.11)
    heading, caption = _depth(committed)
    assert heading.endswith("wrong in 40 of 60 rows")
    assert "median fall is 44 %, against 11 %" in caption
    assert "more light at 900 µm than at 150 µm" in caption
    committed["layouts"]["ratio_low"] = 0.2
    committed["small"]["ratio_high"] = 3.0
    assert _absolute(committed)[0] == "Misleads: its light is 0.20× to 3.00× the full model's"


@pytest.mark.parametrize(
    ("write", "which", "change", "sentence"),
    [
        (_best_design, "small", {"same_best": 6}, "misses the best design for the Ø0.5 mm"),
        (_best_design, "small", {"worst_shortfall": 0.01}, "misses the best design for the Ø0.5"),
        (_best_design, "large", {"same_best": 5}, "at every depth for the Ø4 mm emitter"),
        (_best_design, "large", {"worst_shortfall": 0.2}, "at every depth for the Ø4 mm emitter"),
        (_best_design, "layouts", {"same_best": 5}, "at every depth for the Fig. 6c layouts"),
        (_best_design, "layouts", {"misordered_depths": 0}, "in the wrong order"),
        (_best_design, "separation", {"se": 3.0}, "within 2 standard errors"),
        (
            _best_design,
            "designs",
            {"worst_pick": ("another design", "bare detector")},
            "the right design with the wrong detector",
        ),
        (_best_design, "large", {"worst_shortfall": 0.01}, "pick loses nothing"),
        (_depth, "small", {"simple_rises": 10}, "mostly rises in the simple one"),
        (_depth, "small", {"full_rises": 3}, "mostly rises in the simple one"),
        (_depth, "large", {"simple_rises": 1}, "falls in every row of both models"),
        (_depth, "large", {"simple_median_fall": 0.1}, "falls more steeply in the simple model"),
        (_depth, "glow", {"simple_glow_radius_um": 4000.0}, "glow is narrower"),
        (_absolute, "layouts", {"ratio_low": 1.0}, "too low in some rows and too high in others"),
    ],
)
def test_a_sentence_the_comparison_no_longer_supports_stops_the_build(
    committed, write, which, change, sentence
):
    if write is _absolute:  # the lowest ratio of every set must change
        for name in ("large", "small", "layouts"):
            committed[name].update(change)
    committed[which].update(change)
    with pytest.raises(ValueError, match=f"{sentence}.*pages_simple_model.py"):
        write(committed)


def test_emitter_sizes_are_given_as_diameters_worked_out_from_the_radius_in_the_name():
    """#124: "0.25 mm emitter" was read as a diameter; the results name the disc's radius."""
    assert emitter_diameter("WP7, emitter radius 0.75 mm") == "Ø1.5 mm"
    assert emitter_label("0.25 mm") == "Ø0.5 mm emitter (radius 0.25 mm)"
    assert set_label(WP7_LARGE) == "User designs, Ø4 mm emitter (radius 2 mm)"
    assert set_label(FIG_6C) == FIG_6C  # a box emitter: no radius
    with pytest.raises(ValueError, match="No emitter radius"):
        emitter_diameter(FIG_6C)


def test_the_sizes_not_compared_are_stated_until_another_size_is_compared():
    _, text = sizes_text([WP7_LARGE, WP7_SMALL, FIG_6C])
    assert "Ø0.5 mm and Ø4 mm emitters only" in text
    assert "(for example Ø1 mm and Ø1.5 mm) were not compared" in text
    with pytest.raises(ValueError, match="emitters only.*pages_simple_model.py"):
        sizes_text([WP7_LARGE, WP7_SMALL, FIG_6C, "WP7, emitter radius 0.5 mm"])


def test_with_the_detector_held_fixed_each_detector_has_its_own_pick():
    """Chosen freely, design a with the wide detector is best in both models. With the narrow
    detector the simple model ties b and c, and the tie is scored by the worse of them."""

    def row(full, simple):
        return {"full": [full], "full_se": [0.001], "simple": [simple], "simple_se": [0.001]}

    rows = {
        "a (one) (wide)": row(1.00, 1.5),
        "b (wide)": row(0.90, 1.2),
        "a (one) (narrow)": row(0.50, 0.6),
        "b (narrow)": row(0.45, 0.7),
        "c (narrow)": row(0.40, 0.7),
    }
    assert split_row("a (one) (wide)") == ("a (one)", "wide")
    picks = fixed_detector_picks(rows, [100.0])
    wide, narrow = picks["wide"], picks["narrow"]
    assert (wide["designs"], narrow["designs"]) == (2, 3)
    assert wide["per_depth"][0]["pick_within_noise"]
    assert wide["per_depth"][0]["pick_shortfall"] == 0.0
    assert wide["right_depths_um"] == [100.0] and narrow["wrong_depths_um"] == [100.0]
    missed = narrow["per_depth"][0]
    assert not missed["pick_within_noise"]
    assert missed["full_best"] == "a (one) (narrow)"
    assert missed["simple_best"] == "c (narrow)"
    assert missed["simple_ties"] == ["b (narrow)", "c (narrow)"]
    assert missed["pick_shortfall"] == pytest.approx(0.2)

    per_depth = [
        dict(missed, pick_shortfall=0.5, simple_best="b (wide)", full_best="a (one) (wide)")
    ]
    sets = {
        name: {"rows": rows, "per_depth": per_depth, "detector_fixed": picks}
        for name in (WP7_SMALL, WP7_LARGE)
    }
    facts = user_design_facts(sets)
    assert (facts["designs"], facts["most_detectors"]) == (3, 2)
    assert facts["worst_pick"] == ("b", "wide") and facts["worst_best"] == ("a (one)", "wide")
    for name in (WP7_SMALL, WP7_LARGE):
        assert facts["fixed"][name]["cases"] == 2 and facts["fixed"][name]["not_right"] == 1
        assert facts["fixed"][name]["worst_shortfall"] == pytest.approx(0.2)
    table_rows = fixed_detector_rows(sets)
    empty = ("–", "cell-none")
    assert table_rows[0][3:6] == [("100", "cell-ok"), empty, empty]
    assert table_rows[1][3:] == [empty, empty, ("100", "cell-bad"), "20.0", "100", "c", "a (one)"]


def test_a_tie_with_the_right_design_is_not_counted_as_a_wrong_pick():
    """Four depths for one detector: right, tied with the right design and a worse one, wrong, and
    a tie between two designs that are both worse."""
    errors = [0.001] * 4
    rows = {
        name: {"full": full, "full_se": errors, "simple": simple, "simple_se": errors}
        for name, full, simple in (
            ("a (x)", [1.0, 1.0, 1.0, 1.0], [2.0, 2.0, 1.0, 1.0]),
            ("b (x)", [0.9, 0.9, 0.9, 0.9], [1.0, 2.0, 2.0, 2.0]),
            ("c (x)", [0.8, 0.8, 0.8, 0.8], [1.0, 1.0, 1.0, 2.0]),
        )
    }
    entry = fixed_detector_picks(rows, [100.0, 200.0, 400.0, 600.0])["x"]
    assert entry["right_depths_um"] == [100.0]
    assert entry["tied_depths_um"] == [200.0]
    assert entry["wrong_depths_um"] == [400.0, 600.0]

    # The bare 3.0 mm square is the PDA45 again, so it adds no cases
    facts = fixed_detector_facts({"PDA45": entry, "3.0 mm square, no opening": entry})
    assert (facts["cases"], facts["not_right"]) == (4, 3)
    assert facts["worst_shortfall"] == pytest.approx(0.2)


@pytest.mark.parametrize("size", [WP7_SMALL, WP7_LARGE])
@pytest.mark.parametrize("change", [{"not_right": 0}, {"worst_shortfall": 0.01}])
def test_each_emitter_size_must_support_the_fixed_detector_sentence(committed, size, change):
    committed["designs"]["fixed"][size].update(change)
    sentence = f"held fixed.*{emitter_diameter(size)} emitter.*pages_simple_model.py"
    with pytest.raises(ValueError, match=sentence):
        _best_design(committed)


def test_the_build_stops_if_the_pda45_and_the_square_differ():
    sets = json.loads((ROOT / COMPARISON_FILE).read_text(encoding="utf-8"))["sets"]
    require_same_detectors(sets)
    changed = copy.deepcopy(sets)
    row = next(name for name in changed[WP7_LARGE]["rows"] if name.endswith("(PDA45)"))
    changed[WP7_LARGE]["rows"][row]["simple"][2] *= 1.001
    with pytest.raises(ValueError, match="same light in every row"):
        require_same_detectors(changed)


def test_the_build_stops_if_the_sizes_in_the_names_are_not_radii():
    records = [{"depth_um": 100.0, "simple_glow_radius_um": 350.0}]
    require_radii({"0.25 mm": records})
    with pytest.raises(ValueError, match="are radii"):
        require_radii({"0.5 mm": records})  # the diameter
