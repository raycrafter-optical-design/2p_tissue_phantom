"""Grid, output layout and ray CSV format of the Z1 script (no Zemax needed)."""

import gzip
import json

import numpy as np
import pytest

from phantom_tools.zemax import ray_csv
from phantom_tools.zemax import scatter_layout as layout


def test_full_grid_is_the_plans_grid_in_both_modes():
    points = layout.grid_points()
    assert len(points) == 3 * 7 * 2
    assert {p.scattering_length_um for p in points} == {48.95, 73.43, 97.90}
    assert {p.depth_um for p in points} == {0, 100, 200, 400, 600, 800, 1000}
    assert {p.mode for p in points} == {"fresnel", "no_fresnel"}


def test_modes_match_the_raycrafter_modes():
    fresnel, plain = layout.MODES["fresnel"], layout.MODES["no_fresnel"]
    assert (fresnel.split_rays, fresnel.use_polarization, fresnel.raycrafter_fresnel) == (
        True,
        True,
        True,
    )
    assert (plain.split_rays, plain.use_polarization, plain.raycrafter_fresnel) == (
        False,
        False,
        False,
    )
    # splitting off with polarisation on matches neither RayCrafter mode, so it is not offered
    assert len(layout.MODES) == 2


def test_bad_grid_arguments_are_refused():
    with pytest.raises(ValueError, match="unknown mode"):
        layout.grid_points(modes=("splitting_off",))
    with pytest.raises(ValueError, match="positive"):
        layout.grid_points(scattering_lengths_um=(0.0,))
    with pytest.raises(ValueError, match="negative"):
        layout.grid_points(depths_um=(-1,))


def test_output_paths(tmp_path):
    point = layout.GridPoint("fresnel", 97.9, 400)
    assert point.folder == "fresnel/ls_097.90um/depth_0400um"
    assert layout.GridPoint("no_fresnel", 48.95, 0).folder == "no_fresnel/ls_048.95um/depth_0000um"
    folder = layout.run_folder(point, "quick", tmp_path)
    assert folder == tmp_path / "Zemax_reference_output/quick/fresnel/ls_097.90um/depth_0400um"
    assert not layout.is_done(point, "quick", tmp_path)
    folder.mkdir(parents=True)
    (folder / "run.json").write_text("{}")
    assert layout.is_done(point, "quick", tmp_path)


def test_set_names_keep_quick_and_full_apart():
    assert layout.set_name(500_000, quick=False) == "full"
    assert layout.set_name(layout.QUICK_RAY_COUNT, quick=True) == "quick"
    assert layout.set_name(1000, quick=False) == "rays1000"


def example_columns(rows=5):
    rng = np.random.default_rng(1)
    columns = {}
    for name, kind, _, _ in ray_csv.RAY_COLUMNS:
        columns[name] = rng.integers(-1, 50, rows) if kind == "int" else rng.normal(size=rows)
    columns["N"] = np.abs(columns["N"]) / 3
    return columns


def test_csv_round_trip(tmp_path):
    columns = example_columns()
    path = tmp_path / "rays.csv.gz"
    assert ray_csv.write_rays(path, columns) == 5
    back = ray_csv.read_rays(path)
    assert list(back) == list(ray_csv.COLUMN_NAMES)
    for name in ray_csv.COLUMN_NAMES:
        if name in ray_csv.INTEGER_COLUMNS:
            assert back[name].dtype == np.int64
            np.testing.assert_array_equal(back[name], columns[name])
        else:
            np.testing.assert_allclose(back[name], columns[name], rtol=1e-8)


def test_csv_is_deterministic_and_empty_file_reads_back(tmp_path):
    columns = example_columns(3)
    ray_csv.write_rays(tmp_path / "a.csv.gz", columns)
    ray_csv.write_rays(tmp_path / "b.csv.gz", columns)
    assert (tmp_path / "a.csv.gz").read_bytes() == (tmp_path / "b.csv.gz").read_bytes()
    empty = {name: [] for name in ray_csv.COLUMN_NAMES}
    assert ray_csv.write_rays(tmp_path / "e.csv.gz", empty) == 0
    assert all(len(v) == 0 for v in ray_csv.read_rays(tmp_path / "e.csv.gz").values())


def test_csv_schema_errors(tmp_path):
    columns = example_columns()
    del columns["x_mm"]
    with pytest.raises(ValueError, match="missing"):
        ray_csv.write_rays(tmp_path / "x.csv.gz", columns)
    columns = example_columns()
    columns["y_mm"] = columns["y_mm"][:2]
    with pytest.raises(ValueError, match="differ in length"):
        ray_csv.write_rays(tmp_path / "x.csv.gz", columns)
    with gzip.open(tmp_path / "bad.csv.gz", "wt") as stream:
        stream.write("a,b\n1,2\n")
    with pytest.raises(ValueError, match="expected"):
        ray_csv.read_rays(tmp_path / "bad.csv.gz")


def meta_for(**changes):
    meta = {key: 0 for key in ray_csv.REQUIRED_META}
    meta.update(
        schema_version=ray_csv.SCHEMA_VERSION,
        rays_launched=100,
        source_power_w=1.0,
        object_numbers={"coverslip": 2, "detector": 4},
    )
    meta.update(changes)
    return meta


def test_load_run_gives_weights_and_the_escape_fraction_of_a_known_run(tmp_path):
    # 40 of 100 rays escape with no loss: each carries 1 W / 100
    columns = example_columns(40)
    columns["intensity_w"] = np.full(40, 0.01)
    columns["N"] = np.full(40, 0.5)
    columns["hit_object"] = np.full(40, 4)
    ray_csv.write_rays(tmp_path / ray_csv.RAYS_FILE, columns)
    (tmp_path / ray_csv.META_FILE).write_text(json.dumps(meta_for()))
    run = ray_csv.load_run(tmp_path)
    assert run.escape_fraction() == pytest.approx(0.4)
    np.testing.assert_allclose(run.relative_weights(), 1.0)
    np.testing.assert_allclose(run.polar_angle_deg(), 60.0)
    assert run.rows_at("detector").all() and not run.rows_at("coverslip").any()
    np.testing.assert_allclose(run.radius_um(), 1000 * np.hypot(columns["x_mm"], columns["y_mm"]))


def test_load_run_checks_meta(tmp_path):
    ray_csv.write_rays(tmp_path / ray_csv.RAYS_FILE, example_columns())
    meta = meta_for()
    del meta["water_index"]
    (tmp_path / ray_csv.META_FILE).write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="water_index"):
        ray_csv.load_run(tmp_path)
    (tmp_path / ray_csv.META_FILE).write_text(json.dumps(meta_for(schema_version=99)))
    with pytest.raises(ValueError, match="schema"):
        ray_csv.load_run(tmp_path)


def test_status_bits_are_distinct_powers_of_two():
    values = sorted(ray_csv.STATUS_BITS.values())
    assert values == [1, 2, 4, 8, 16, 32, 64]
