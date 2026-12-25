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

from phantom_tools.site.context import SiteContext
from phantom_tools.site.pages_simple_model import (
    COMPARISON_FILE,
    FIG_6C,
    SIZES_IN_USE,
    WP7_SMALL,
    absolute_text,
    best_design_text,
    depth_text,
    fixed_detector_facts,
    fixed_detector_rows,
    require_radii,
    require_same_detectors,
    set_summary,
    simple_model_page,
    size_rows,
    sizes_text,
    summary_rows,
    user_design_facts,
    user_sets,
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
        "full_flags": 2, "simple_flags": 0, "agree": 0, "simple_rises": 2,
        "simple_rises_clear": 2, "full_rises": 0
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
    users = {name: set_summary(sets[name]) for name in user_sets(sets)}
    return {
        "users": users,
        **users,  # the same summaries by name, to change one
        "layouts": set_summary(sets[FIG_6C]),
        "glow": comparison["glow_check"]["0.25 mm"][-1],
        "designs": user_design_facts(sets),
        "depths_um": comparison["depths_um"],
        "separation": {"se": comparison["separation_se"]},
    }


def _best_design(inputs: dict) -> tuple[str, str, str]:
    return best_design_text(
        inputs["users"], inputs["layouts"], inputs["designs"], inputs["separation"]["se"]
    )


def _depth(inputs: dict) -> tuple[str, str]:
    return depth_text("a design", inputs["depths_um"], inputs["glow"], inputs["users"])


def _absolute(inputs: dict) -> tuple[str, str]:
    return absolute_text([*inputs["users"].values(), inputs["layouts"]])


def _sizes(inputs: dict) -> tuple[str, str]:
    return sizes_text(inputs["users"])


MIDDLE, LARGEST_IN_USE = SIZES_IN_USE[1:]


def test_the_page_leads_with_the_sizes_in_use(committed):
    """#127: the heading gives Ø0.5, Ø1 and Ø1.5 mm, each with its own count."""
    for name, right, depths in zip(SIZES_IN_USE, (1, 2, 5), (7, 8, 9)):
        committed[name].update(same_best=right, depths=depths)
    committed["layouts"].update(misordered_depths=3, depths=7, same_best=7, rows=8)
    miss = committed["designs"]["missed"][MIDDLE][0]
    committed["designs"]["missed"] = {
        WP7_SMALL: [{**miss, "shortfall": 0.41}],
        MIDDLE: [{**miss, "shortfall": 0.17}],
        LARGEST_IN_USE: [],
    }
    committed["designs"]["fixed"][WP7_LARGE]["worst_shortfall"] = 0.23
    heading, note, caption = _best_design(committed)
    assert heading == (
        "Misleads: at the emitter sizes in use it picks the best design and detector at "
        "1 of 7 depths (Ø0.5 mm), 2 of 8 (Ø1 mm) and 5 of 9 (Ø1.5 mm)"
    )
    assert "loses 17 to 41 % of the light" in note and "(losses up to 23 %)" in note
    assert "With the Ø4 mm emitter every pick is right" in note
    assert "The paper's 8 Fig. 6c layouts" in caption and "At 3 of 7 depths" in caption


def test_the_depth_and_absolute_sentences_quote_the_comparison(committed):
    for name, rises in zip(SIZES_IN_USE, (60, 50, 40)):
        committed[name].update(simple_rises=rises, simple_rises_clear=rises - 1)
    committed["depths_um"] = [150.0, 900.0]
    committed[WP7_LARGE].update(rows=70, simple_median_fall=0.44, full_median_fall=0.11)
    heading, caption = _depth(committed)
    assert heading.endswith("wrong in 60 (Ø0.5 mm), 50 (Ø1 mm) and 40 (Ø1.5 mm) of 70 rows")
    assert "median fall is 44 %, against 11 %" in caption
    assert "more light at 900 µm than at 150 µm (beyond 2 standard errors in 59, 49 and 39)" in (
        caption
    )
    committed["layouts"]["ratio_low"] = 0.2
    committed[WP7_SMALL]["ratio_high"] = 3.0
    assert _absolute(committed)[0] == "Misleads: its light is 0.20× to 3.00× the full model's"


@pytest.mark.parametrize(
    ("write", "which", "change", "sentence"),
    [
        *(
            (_best_design, name, change, f"misses the best design for the {emitter_diameter(name)}")
            for name in SIZES_IN_USE
            for change in ({"same_best": 6}, {"worst_shortfall": 0.01})
        ),
        (_best_design, WP7_LARGE, {"same_best": 5}, "at every depth for the Ø4 mm emitter"),
        (_best_design, WP7_LARGE, {"worst_shortfall": 0.2}, "at every depth for the Ø4 mm emitter"),
        (_best_design, WP7_LARGE, {"worst_shortfall": 0.01}, "pick loses nothing"),
        (_best_design, "layouts", {"same_best": 5}, "at every depth for the Fig. 6c layouts"),
        (_best_design, "layouts", {"misordered_depths": 0}, "in the wrong order"),
        (_best_design, "separation", {"se": 3.0}, "within 2 standard errors"),
        (_sizes, LARGEST_IN_USE, {"same_best": 6}, "at more depths the larger the emitter"),
        (_sizes, MIDDLE, {"same_best": 0}, "at more depths the larger the emitter"),
        (_depth, MIDDLE, {"simple_rises_clear": 10}, "rises in many rows of the simple model"),
        (_depth, LARGEST_IN_USE, {"full_rises": 3}, "falls in every row of the full model"),
        (_depth, WP7_LARGE, {"simple_rises": 1}, "falls in every row of the simple model"),
        (_depth, WP7_LARGE, {"simple_median_fall": 0.1}, "falls more steeply in the simple model"),
        (_depth, "glow", {"simple_glow_radius_um": 4000.0}, "glow is narrower"),
    ],
)
def test_a_sentence_the_comparison_no_longer_supports_stops_the_build(
    committed, write, which, change, sentence
):
    committed[which].update(change)
    with pytest.raises(ValueError, match=f"{sentence}.*pages_simple_model.py"):
        write(committed)


def test_the_absolute_sentence_needs_light_both_too_low_and_too_high(committed):
    for summary in (*committed["users"].values(), committed["layouts"]):
        summary["ratio_low"] = 1.0
    with pytest.raises(ValueError, match="too low in some rows and too high in others"):
        _absolute(committed)


@pytest.mark.parametrize("name", SIZES_IN_USE)
@pytest.mark.parametrize(
    "change", [{"picked_detectors": ["H7422 bore", "PDA45"]}, {"best_detector": "PDA45"}]
)
def test_every_wrong_pick_must_be_the_wrong_detector_the_page_names(committed, name, change):
    committed["designs"]["missed"][name][-1].update(change)
    with pytest.raises(ValueError, match="every wrong pick has the H7422"):
        _best_design(committed)


@pytest.mark.parametrize("write", [_best_design, _depth, _sizes])
def test_another_emitter_size_stops_the_build(committed, write):
    committed["users"]["WP7, emitter radius 1 mm"] = committed[WP7_LARGE]
    with pytest.raises(ValueError, match="sizes in use and one larger.*pages_simple_model.py"):
        write(committed)


def test_the_text_on_trust_quotes_the_largest_size_in_use(committed):
    for right, summary in enumerate(committed["users"].values(), start=2):
        summary.update(same_best=right, depths=9)
    heading, text = _sizes(committed)
    assert heading == "None of the sizes in use is large enough to trust it"
    assert "with Ø1.5 mm it is still wrong at 5 of 9 depths" in text
    assert "No size between Ø1.5 mm and Ø4 mm was run" in text


def test_emitter_sizes_are_given_as_diameters_worked_out_from_the_radius_in_the_name():
    """#124: "0.25 mm emitter" was read as a diameter; the results name the disc's radius."""
    assert emitter_diameter("WP7, emitter radius 0.75 mm") == "Ø1.5 mm"
    assert emitter_label("0.25 mm") == "Ø0.5 mm emitter (radius 0.25 mm)"
    assert set_label(WP7_LARGE) == "User designs, Ø4 mm emitter (radius 2 mm)"
    assert set_label(FIG_6C) == FIG_6C  # a box emitter: no radius
    with pytest.raises(ValueError, match="No emitter radius"):
        emitter_diameter(FIG_6C)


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
        dict(
            missed, pick_shortfall=0.5, pick_shortfall_se=0.01, full_best="a (one) (wide)",
            simple_best="b (wide)", simple_ties=["b (wide)", "a (one) (narrow)"],
        )
    ]  # fmt: skip
    sets = {
        name: {"rows": rows, "per_depth": per_depth, "detector_fixed": picks}
        for name in (WP7_SMALL, WP7_LARGE)
    }
    facts = user_design_facts(sets)
    assert (facts["designs"], facts["most_detectors"]) == (3, 2)
    assert facts["missed"][WP7_SMALL] == [
        {"depth_um": 100.0, "picked_detectors": ["narrow", "wide"], "best_detector": "wide",
         "shortfall": 0.5, "shortfall_se": 0.01}
    ]  # fmt: skip
    for name in (WP7_SMALL, WP7_LARGE):
        assert facts["fixed"][name]["cases"] == 2
        assert (facts["fixed"][name]["tied"], facts["fixed"][name]["wrong"]) == (0, 1)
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
    assert (facts["cases"], facts["tied"], facts["wrong"]) == (4, 1, 2)
    assert facts["worst_shortfall"] == pytest.approx(0.2)


@pytest.mark.parametrize("size", [*SIZES_IN_USE, WP7_LARGE])
@pytest.mark.parametrize("change", [{"tied": 0, "wrong": 0}, {"worst_shortfall": 0.01}])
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


def test_the_visible_table_has_one_row_a_size_with_the_wrong_depths_apart():
    sets = json.loads((ROOT / COMPARISON_FILE).read_text(encoding="utf-8"))["sets"]
    rows = size_rows(sets)
    assert [row[0].replace("\u00a0", " ") for row in rows] == [
        "Ø0.5 mm",
        "Ø1 mm",
        "Ø1.5 mm",
        "Ø4 mm",
    ]
    for row, name in zip(rows, user_sets(sets)):
        per_depth = sets[name]["per_depth"]
        for cell, right in ((row[1], True), (row[2], False)):
            depths = [f"{d['depth_um']:g}" for d in per_depth if d["pick_within_noise"] is right]
            assert cell[0] == (", ".join(depths) or "–")
    assert rows[-1][3] == "–"  # no wrong pick, so no loss


def test_table_headers_are_not_put_in_capitals():
    """In capitals "µm" reads "MM"."""
    css = (ROOT / "phantom_tools/site/style.css").read_text(encoding="utf-8")
    rules = [line for line in css.splitlines() if line.startswith("th {")]
    assert "text-transform: none" in rules[-1]


def test_the_page_kept_off_the_site_still_builds(tmp_path):
    """Every sentence's guard runs against the committed comparison."""
    page = simple_model_page(SiteContext.for_repository(ROOT, tmp_path))
    assert "at the emitter sizes in use" in page.body


def test_the_table_in_the_agent_docs_matches_the_comparison():
    sets = json.loads((ROOT / COMPARISON_FILE).read_text(encoding="utf-8"))["sets"]
    text = (ROOT / "agent_docs/off_the_site.md").read_text(encoding="utf-8")
    section = text.split("## The simple model\n")[1].split("\n## ")[0]
    written = [line for line in section.splitlines() if line.startswith("| Ø")]
    expected = []
    for name, row in zip(user_sets(sets), size_rows(sets), strict=True):
        summary = set_summary(sets[name])
        cells = (
            row[0].replace("\u00a0", " "),
            f"{summary['same_best']} of {summary['depths']}",
            row[3],
            f"{summary['simple_rises']} of {summary['rows']}",
            f"{summary['ratio_low']:.2f}–{summary['ratio_high']:.2f}",
        )
        expected.append(f"| {' | '.join(cells)} |")
    assert written == expected
