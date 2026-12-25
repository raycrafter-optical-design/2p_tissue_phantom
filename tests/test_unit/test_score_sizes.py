"""Tests of the simple model's added emitter sizes, Ø1.0 and Ø1.5 mm (#127)."""

from __future__ import annotations

import math

import pytest

from simple_model import score_sizes
from simple_model.compare import add_sizes, shortfall_error
from user_designs import score_designs as wp7

MADE = {
    "raycrafter_pin": "abc",
    "photons_per_depth": 1024,
    "replicates": 8,
    "depths_um": [0.0, 100.0],
    "phantom": {"name": "p", "scattering_length_um": 97.9},
    "full_seed": 17,
    "simple_seed": 1017,
}
NAMES = {"paraxial": ["S1"], "cousa": ["C1"]}


def results(radii_um: list[float]) -> dict:
    """A stand-in for every design's result, each value naming its radius and design."""
    found = {}
    for radius in radii_um:
        for name in ("S1", "C1"):
            found[radius, name] = {
                "full": {"bare detector": [{"from": [radius, name]}]},
                "simple": {f"{name} (bare detector)": [{"depth_um": 0.0, "from": [radius, name]}]},
            }
        found[radius, "glow"] = {"records": [{"depth_um": 0.0, "from": radius}]}
    return found


def test_the_added_sizes_leave_the_user_designs_sizes_alone():
    """The user-design verdicts come from ``EMITTER_RADII_UM``: it must not grow with this work."""
    assert wp7.EMITTER_RADII_UM == [2000.0, 250.0]
    assert score_sizes.TYPICAL_RADII_UM == [500.0, 750.0]
    assert score_sizes.DEPTHS_UM == [0.0, 100.0, 200.0, 400.0, 600.0, 800.0, 1000.0]


def test_a_saved_design_is_used_only_with_the_same_settings(tmp_path):
    path = score_sizes.checkpoint_path(tmp_path, "full", 500.0, "S1")
    assert path != score_sizes.checkpoint_path(tmp_path, "full", 750.0, "S1")
    assert path != score_sizes.checkpoint_path(tmp_path, "full", 500.0, "S2")
    assert score_sizes.saved(path, MADE) is None
    score_sizes.save(path, MADE, {"value": 1})
    assert score_sizes.saved(path, MADE) == {"value": 1}
    assert score_sizes.saved(path, {**MADE, "raycrafter_pin": "other"}) is None


def test_every_result_goes_to_its_own_size_and_design():
    full, simple = score_sizes.assemble(results([500.0, 750.0]), NAMES, [500.0, 750.0], MADE)
    assert (full["seed"], simple["seed"]) == (17, 1017)
    for run in full["runs"]:
        for name, record in run["designs"].items():
            assert name in NAMES[run["project"]]
            assert record["bare detector"][0]["from"] == [run["emitter_radius_um"], name]
    assert list(simple["sets"]) == ["WP7, emitter radius 0.5 mm", "WP7, emitter radius 0.75 mm"]
    for entry in simple["sets"].values():
        assert set(entry["rows"]) == {"S1 (bare detector)", "C1 (bare detector)"}
        assert all(row[0]["from"][0] == entry["radius_um"] for row in entry["rows"].values())
    assert simple["glow_check"]["0.75 mm"][0]["from"] == 750.0


@pytest.fixture
def committed_and_added() -> tuple[dict, dict, dict, dict]:
    """The committed sizes (simple, full) and the added ones (simple, full)."""
    full, simple = score_sizes.assemble(results([2000.0, 250.0]), NAMES, [2000.0, 250.0], MADE)
    simple["sets"]["Fig. 6c layouts"] = {"radius_um": None, "rows": {}}
    full_sizes, simple_sizes = score_sizes.assemble(
        results([500.0, 750.0]), NAMES, [500.0, 750.0], MADE
    )
    return simple, full, simple_sizes, full_sizes


def test_the_sizes_are_added_smallest_first_and_the_committed_ones_kept(committed_and_added):
    simple, full, _, _ = committed_and_added
    merged, merged_full = add_sizes(*committed_and_added)
    assert list(merged["sets"]) == [
        "WP7, emitter radius 0.25 mm",
        "WP7, emitter radius 0.5 mm",
        "WP7, emitter radius 0.75 mm",
        "WP7, emitter radius 2 mm",
        "Fig. 6c layouts",
    ]
    assert all(merged["sets"][name] == entry for name, entry in simple["sets"].items())
    assert merged_full["runs"][: len(full["runs"])] == full["runs"]
    assert len(merged_full["runs"]) == 8
    assert list(merged["glow_check"]) == ["0.25 mm", "0.5 mm", "0.75 mm", "2 mm"]


@pytest.mark.parametrize("which", [2, 3])
@pytest.mark.parametrize(
    "key", ["raycrafter_pin", "photons_per_depth", "replicates", "seed", "depths_um", "phantom"]
)
def test_sizes_run_with_other_settings_are_refused(committed_and_added, which, key):
    committed_and_added[which][key] = "other"
    with pytest.raises(ValueError, match="the added sizes"):
        add_sizes(*committed_and_added)


def test_a_size_that_is_already_there_is_refused(committed_and_added):
    simple, full, _, _ = committed_and_added
    with pytest.raises(ValueError, match="already"):
        add_sizes(simple, full, simple, {**full, "phantom": MADE["phantom"]})


def test_the_error_of_the_light_lost_by_a_pick():
    rows = {"a": {"full": [0.10], "full_se": [0.001]}, "b": {"full": [0.08], "full_se": [0.002]}}
    # 0.08 / 0.10 = 0.8, with relative errors of 1 % and 2.5 %
    assert shortfall_error(rows, "a", "b", 0) == pytest.approx(0.8 * math.hypot(0.01, 0.025))
    assert shortfall_error(rows, "a", "a", 0) == 0.0
