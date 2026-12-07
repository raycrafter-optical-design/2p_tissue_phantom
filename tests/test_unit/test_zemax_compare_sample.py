"""The Z1 comparison (``compare_sample.py``) on synthetic ``rays.csv.gz`` fixtures.

The fixtures are written with ``ray_csv.write_rays``, so they have the reader's real columns. The
"Zemax" rays are made from RayCrafter's own Stage A with another seed, so an honest comparison
must pass; the failure tests damage them in one known way and the comparison must say FAIL.
"""

import json
import math

import numpy as np
import pytest

from phantom_tools.zemax import compare_sample as cs
from phantom_tools.zemax import compare_stats as stats
from phantom_tools.zemax import scatter_layout as layout
from phantom_tools.zemax.ray_csv import RAY_COLUMNS, SCHEMA_VERSION, load_run, write_rays

PHOTONS = 4096
REPLICATES = 4
GLASS_INDEX = 1.52016
WATER_INDEX = 1.33588
OBJECT_NUMBERS = {"tissue": 1, "coverslip": 2, "water": 3, "detector": 4, "source": 5}


def make_meta(mode, scattering_length_um, depth_um, photons=PHOTONS, **changes):
    meta = {
        "schema_version": SCHEMA_VERSION,
        "mode": mode,
        "scattering_length_um": scattering_length_um,
        "depth_um": depth_um,
        "anisotropy_g": layout.ANISOTROPY_G,
        "rays_launched": photons,
        "source_power_w": 1.0,
        "rays_read": photons,
        "tissue_index": layout.TISSUE_INDEX,
        "water_index": WATER_INDEX,
        "wavelength_um": layout.WAVELENGTH_UM,
        "object_numbers": OBJECT_NUMBERS,
        "coverslip": {"glass": "N-BK7", "thickness_mm": 0.1, "index": GLASS_INDEX},
        "detector_z_mm": 0.12,
        "truncation": {"power_fraction_of_emitted": 0.0},
        "mode_mapping_verified": {"ok": True},
    }
    meta.update(changes)
    return meta


def write_run(
    set_folder,
    mode="no_fresnel",
    scattering_length_um=97.9,
    depth_um=0,
    *,
    seed=1000,
    photons=PHOTONS,
    keep_fraction=1.0,
    angle_stretch=1.0,
    split=False,
    finished=True,
):
    """A Zemax-like run folder made from RayCrafter's rays; damaged as asked.

    ``keep_fraction`` drops that share of the rays (the escape fraction falls), ``angle_stretch``
    multiplies the transverse direction cosines (the angular distribution changes), ``split``
    gives each ray two detector segments with 70 % and 30 % of its power, as a Fresnel split does.
    """
    point = layout.GridPoint(mode, scattering_length_um, depth_um)
    folder = set_folder / point.folder
    folder.mkdir(parents=True)
    meta = make_meta(mode, scattering_length_um, depth_um, photons)
    geometry = cs.geometry_from_meta(meta, working_distance_mm=2.05)
    sample = cs.raycrafter_replicate(meta, geometry, photons, seed)

    rng = np.random.default_rng(seed)
    keep = rng.random(sample.x_mm.size) < keep_fraction
    L, M = sample.L[keep] * angle_stretch, sample.M[keep] * angle_stretch
    N = np.sqrt(1.0 - L**2 - M**2)
    x, y = sample.x_mm[keep], sample.y_mm[keep]
    ray_number = np.flatnonzero(keep) + 1
    weights = np.full(x.size, 1.0 / photons)
    if split:
        x, y, L, M, N, ray_number = (np.concatenate([a, a]) for a in (x, y, L, M, N, ray_number))
        weights = np.concatenate([0.7 * weights, 0.3 * weights])

    rows = x.size
    columns = {name: np.zeros(rows) for name, *_ in RAY_COLUMNS}
    columns.update(
        ray_number=ray_number,
        segment_number=np.arange(1, rows + 1),
        x_mm=x,
        y_mm=y,
        z_mm=np.full(rows, 0.12),
        L=L,
        M=M,
        N=N,
        intensity_w=weights,
        hit_object=np.full(rows, OBJECT_NUMBERS["detector"]),
        hit_face=np.zeros(rows),
    )
    # a few segments entering the coverslip at the tissue top, as the real files have
    extra = 5
    for name in columns:
        columns[name] = np.concatenate([columns[name], columns[name][:extra]])
    columns["hit_object"][rows:] = OBJECT_NUMBERS["coverslip"]
    columns["z_mm"][rows:] = 0.0
    write_rays(folder / "rays.csv.gz", columns)

    meta["escape_fraction"] = float(weights.sum())
    meta["detected_power_w"] = float(weights.sum())
    meta["detector_segments"] = rows
    (folder / "meta.json").write_text(json.dumps(meta))
    if finished:
        (folder / "run.json").write_text("{}")
    return folder


@pytest.fixture(scope="module")
def run_options():
    return {"replicates": REPLICATES, "seed": 0}


# --- statistics, against known values -------------------------------------------------------


def test_ks_critical_scale_is_the_known_value_for_four_sigma():
    # sqrt(-ln(p/2)/2) with p = 2 * (1 - Phi(4)) = 6.334e-5
    assert stats.ks_critical_scale(4.0) == pytest.approx(2.2760, abs=2e-3)


def test_weighted_cdf_difference_on_a_hand_worked_case():
    grid, difference = stats.weighted_cdf_difference(
        [1.0, 2.0, 3.0, 4.0], [1, 1, 1, 1], [1.0, 2.0], [3.0, 1.0]
    )
    # CDF a: .25 .5 .75 1 ; CDF b: .75 1 1 1
    np.testing.assert_allclose(grid, [1, 2, 3, 4])
    np.testing.assert_allclose(difference, [0.5, 0.5, 0.25, 0.0])


def test_effective_sample_size_and_weighted_quantile():
    assert stats.effective_sample_size(np.ones(10)) == pytest.approx(10.0)
    assert stats.effective_sample_size([1.0, 0.0, 0.0]) == pytest.approx(1.0)
    assert stats.weighted_quantile([1, 2, 3, 4], [1, 1, 1, 1], 0.5) == 2


def test_fraction_comparison_passes_equal_and_fails_a_shift_with_the_right_tolerance():
    rng = np.random.default_rng(3)
    zemax = (rng.random(20000) < 0.4).astype(float)
    same = stats.compare_fraction(zemax, np.array([0.40, 0.402, 0.399, 0.401]), 20000)
    assert same.verdict == stats.PASS
    # binomial SE of 0.4 over 20000 is 0.00346; 4 combined SEs is about 0.02, above the 0.005 floor
    assert same.tolerance == pytest.approx(4 * same.combined_standard_error)
    assert same.tolerance_set_by == "sigma"
    shifted = stats.compare_fraction(zemax, np.array([0.5, 0.5, 0.5, 0.5]), 20000)
    assert shifted.verdict == stats.FAIL


def test_fraction_floor_governs_when_the_errors_are_tiny():
    zemax = np.concatenate([np.ones(10**6), np.zeros(10**6)])
    comparison = stats.compare_fraction(zemax, np.array([0.5036] * 3), 10**6)
    assert comparison.tolerance == stats.FRACTION_FLOOR
    assert comparison.tolerance_set_by == "floor"
    assert comparison.verdict == stats.PASS  # 0.0036 is within the 0.5 point floor
    assert stats.compare_fraction(zemax, np.array([0.51] * 3), 10**6).verdict == stats.FAIL


def test_distribution_comparison_sees_a_shifted_distribution():
    rng = np.random.default_rng(4)
    a, b = rng.normal(size=20000), rng.normal(size=20000)
    ones = np.ones(20000)
    assert stats.compare_distribution(a, ones, b, ones).verdict == stats.PASS
    worse = stats.compare_distribution(a, ones, b + 0.2, ones)
    assert worse.verdict == stats.FAIL
    assert worse.ratio_to_tolerance > 1


# --- geometry, against known values ---------------------------------------------------------


def geometry():
    return cs.geometry_from_meta(make_meta("no_fresnel", 97.9, 0), working_distance_mm=2.05)


def test_normal_rays_do_not_move_and_oblique_rays_shift_by_snell():
    stack = geometry()
    x, y, L, M, N = cs.carry_to_detector(
        np.array([0.0, 0.0]), np.zeros(2), np.array([0.0, math.sin(0.5)]), np.zeros(2), stack
    )
    assert x[0] == 0.0 and N[0] == pytest.approx(1.0)
    # the oblique ray: sin in the tissue 0.4794, so tan in glass and water by Snell's law
    sin_tissue = math.sin(0.5)
    tan_glass = (
        sin_tissue
        * stack.tissue_index
        / stack.glass_index
        / math.sqrt(1 - (sin_tissue * stack.tissue_index / stack.glass_index) ** 2)
    )
    sin_water = sin_tissue * stack.tissue_index / stack.water_index
    tan_water = sin_water / math.sqrt(1 - sin_water**2)
    assert x[1] == pytest.approx(0.1 * tan_glass + 0.02 * tan_water)
    assert L[1] == pytest.approx(sin_water)


def test_carrying_to_the_detector_and_back_is_the_identity():
    stack = geometry()
    rng = np.random.default_rng(5)
    x_mm, y_mm = rng.normal(scale=0.1, size=(2, 50))
    L, M = rng.uniform(-0.6, 0.6, size=(2, 50))
    detector = cs.carry_to_detector(x_mm, y_mm, L, M, stack)
    sample = cs.Sample(*detector, np.ones(50), np.arange(50), 50)
    back_x, back_y = cs.carry_to_tissue_top(sample, stack)
    np.testing.assert_allclose(back_x, x_mm, atol=1e-12)
    np.testing.assert_allclose(back_y, y_mm, atol=1e-12)


def test_front_aperture_share_of_a_point_source_is_the_solid_angle_formula():
    # An isotropic point source on the axis at the detector plane: the share of the upward hemisphere
    # through a disc of radius R at distance h is (1 - h / sqrt(h**2 + R**2)) / 2 of all rays.
    stack = geometry()
    rng = np.random.default_rng(6)
    count = 400_000
    cosine = rng.random(count)  # upward hemisphere, uniform in cos(theta)
    sine = np.sqrt(1 - cosine**2)
    azimuth = rng.random(count) * 2 * np.pi
    sample = cs.Sample(
        np.zeros(count),
        np.zeros(count),
        sine * np.cos(azimuth),
        sine * np.sin(azimuth),
        cosine,
        np.ones(count),
        np.arange(count),
        2 * count,  # half the emitted rays go up
    )
    distance, radius = 2.05 - stack.water_gap_mm, 2.2
    expected = (1 - distance / math.hypot(distance, radius)) / 2
    share = cs.front_aperture_mask(sample, stack).sum() / sample.launched
    assert share == pytest.approx(expected, abs=4 * math.sqrt(expected / count))
    # and the NA 0.95 cone: n sin(theta) <= 0.95
    inside = cs.cone_mask(sample, stack).sum() / count
    assert inside == pytest.approx(1 - math.sqrt(1 - (0.95 / WATER_INDEX) ** 2), abs=0.003)


# --- one run ---------------------------------------------------------------------------------


def test_an_honest_zemax_like_run_passes(tmp_path, run_options):
    folder = write_run(tmp_path / "quick", "no_fresnel", depth_um=0)
    result, _ = cs.compare_run(load_run(folder), **run_options)
    assert result["verdict"] == "PASS", result["failing"]
    assert set(result["fractions"]) == {name for name, _ in cs.FRACTION_METRICS}
    assert result["raycrafter_photons_per_replicate"] == PHOTONS
    # no absorption and strong forward scattering: the downward half mostly comes back up
    assert 0.7 < result["fractions"]["escape_fraction"]["zemax"] < 1.0


def test_fresnel_split_rays_are_weighted_by_power_and_pass(tmp_path, run_options):
    folder = write_run(tmp_path / "quick", "fresnel", depth_um=100, split=True, seed=7)
    result, _ = cs.compare_run(load_run(folder), **run_options)
    assert result["verdict"] == "PASS", result["failing"]
    # two segments per ray with 0.7 + 0.3 of the power: the fraction counts rays, not segments
    plain = write_run(tmp_path / "plain", "fresnel", depth_um=100, split=False, seed=7)
    plain_result, _ = cs.compare_run(load_run(plain), **run_options)
    assert result["fractions"]["escape_fraction"]["zemax"] == pytest.approx(
        plain_result["fractions"]["escape_fraction"]["zemax"]
    )


def test_missing_light_is_a_failure_in_the_escape_fraction_and_the_report_says_so(
    tmp_path, run_options
):
    folder = write_run(tmp_path / "quick", "no_fresnel", depth_um=0, keep_fraction=0.85)
    result, _ = cs.compare_run(load_run(folder), **run_options)
    assert result["verdict"] == "FAIL"
    assert "escape_fraction" in result["failing"]
    assert result["fractions"]["escape_fraction"]["difference"] > 0  # RayCrafter has more


def test_a_changed_angular_distribution_fails_the_angle_but_not_the_escape(tmp_path, run_options):
    folder = write_run(tmp_path / "quick", "no_fresnel", depth_um=0, angle_stretch=0.8)
    result, _ = cs.compare_run(load_run(folder), **run_options)
    assert "polar_angle_deg" in result["failing"]
    assert result["fractions"]["escape_fraction"]["verdict"] == stats.PASS


def test_data_checks_fail_when_meta_and_rows_disagree(tmp_path, run_options):
    folder = write_run(tmp_path / "quick", "no_fresnel", depth_um=0)
    meta = json.loads((folder / "meta.json").read_text())
    meta["escape_fraction"] += 0.01
    meta["truncation"]["power_fraction_of_emitted"] = 0.05
    meta["mode_mapping_verified"] = None
    (folder / "meta.json").write_text(json.dumps(meta))
    result, _ = cs.compare_run(load_run(folder), **run_options)
    assert result["verdict"] == "FAIL"
    assert "escape fraction from the rows equals meta.json's" in result["failing"]
    assert len(result["warnings"]) == 2  # truncation and the unconfirmed mapping


# --- a set: partial grids, errors, report files ----------------------------------------------


def test_a_partial_quick_grid_is_compared_and_listed_as_incomplete(tmp_path, run_options):
    set_folder = tmp_path / "Zemax_reference_output" / "quick"
    write_run(set_folder, "no_fresnel", depth_um=0)
    write_run(set_folder, "fresnel", depth_um=400, finished=False)  # no run.json yet
    report, _ = cs.compare_set(set_folder, **run_options)
    assert report["verdict"] == "INCOMPLETE"
    assert report["points_compared"] == 1
    assert report["points_expected"] == 4
    reasons = {item["folder"]: item["reason"] for item in report["not_done"]}
    assert len(reasons) == 3  # the unfinished one and the two never started
    assert "fresnel/ls_097.90um/depth_0400um" in reasons
    assert "run.json missing" in reasons["fresnel/ls_097.90um/depth_0400um"]


def test_a_failure_outranks_missing_points(tmp_path, run_options):
    set_folder = tmp_path / "Zemax_reference_output" / "quick"
    write_run(set_folder, "no_fresnel", depth_um=0, keep_fraction=0.8)
    report, _ = cs.compare_set(set_folder, **run_options)
    assert report["verdict"] == "FAIL"
    assert report["points_failed"] == 1


def test_an_unreadable_run_is_an_error_and_the_others_are_still_compared(tmp_path, run_options):
    set_folder = tmp_path / "Zemax_reference_output" / "quick"
    write_run(set_folder, "no_fresnel", depth_um=0)
    broken = write_run(set_folder, "no_fresnel", depth_um=400)
    (broken / "meta.json").write_text("{not json")
    report, _ = cs.compare_set(set_folder, **run_options)
    assert report["verdict"] == "ERROR"
    assert report["points_compared"] == 1
    assert report["errors"][0]["folder"] == "no_fresnel/ls_097.90um/depth_0400um"


def test_a_complete_quick_grid_passes(tmp_path, run_options):
    set_folder = tmp_path / "Zemax_reference_output" / "quick"
    for mode in ("fresnel", "no_fresnel"):
        for depth in (0, 400):
            write_run(set_folder, mode, depth_um=depth, seed=11 + depth, split=mode == "fresnel")
    report, plotting = cs.compare_set(set_folder, **run_options)
    assert report["verdict"] == "PASS", [p["failing"] for p in report["points"]]
    assert report["points_compared"] == 4 and not report["not_done"]
    assert len(plotting) == 4


def test_the_report_goes_beside_the_reference_output_and_leads_with_failures(tmp_path, run_options):
    set_folder = tmp_path / "z1_sample_only" / "Zemax_reference_output" / "quick"
    write_run(set_folder, "no_fresnel", depth_um=0, keep_fraction=0.8)
    destination = cs.comparison_folder(set_folder)
    assert destination == tmp_path / "z1_sample_only" / "comparison" / "quick"
    report, plotting = cs.compare_set(set_folder, **run_options)
    cs.write_report(report, plotting, destination)
    written = {path.name for path in destination.iterdir()}
    assert {"comparison.json", "comparison.md", "summary.png"} <= written
    assert any(name.endswith(".png") and name.startswith("no_fresnel") for name in written)
    text = (destination / "comparison.md").read_text()
    assert text.index("**VERDICT: FAIL.**") < text.index("## Fractions")
    assert "- **FAIL** no_fresnel, l_s 97.9 um, depth 0 um: escape_fraction" in text
    assert "NOT DONE" in text  # the rest of the quick grid
    assert "proposed" in text
    assert json.loads((destination / "comparison.json").read_text())["verdict"] == "FAIL"
    # nothing was written into the reference output
    assert not any(
        path.name.startswith("comparison") for path in set_folder.rglob("*") if path.is_file()
    )


def test_writing_into_reference_output_is_refused(tmp_path):
    with pytest.raises(ValueError, match="reference output"):
        cs.check_not_reference_output(tmp_path / "z1" / "Zemax_reference_output" / "quick")
    with pytest.raises(ValueError, match="reference output"):
        cs.write_report({"points": []}, {}, tmp_path / "x_reference_output" / "report")
    cs.check_not_reference_output(tmp_path / "z1" / "comparison" / "quick")


def test_the_command_line_returns_the_verdict_as_the_exit_status(tmp_path, capsys):
    passing = tmp_path / "a" / "Zemax_reference_output" / "rays4096"
    write_run(passing, "no_fresnel", depth_um=0)
    assert cs.main([str(passing), "--replicates", str(REPLICATES), "--no-plots"]) == 0
    out = capsys.readouterr().out
    assert "VERDICT: PASS" in out
    assert (tmp_path / "a" / "comparison" / "rays4096" / "comparison.json").exists()

    failing = tmp_path / "b" / "Zemax_reference_output" / "rays4096"
    write_run(failing, "no_fresnel", depth_um=0, keep_fraction=0.7)
    assert cs.main([str(failing), "--replicates", str(REPLICATES), "--no-plots"]) == 1

    empty = tmp_path / "c" / "Zemax_reference_output" / "quick"
    empty.mkdir(parents=True)
    assert cs.main([str(empty), "--no-plots"]) == 3  # nothing run yet: incomplete
    assert cs.main([str(tmp_path / "nowhere")]) == 2
    # a failure in one set is not hidden by an incomplete set
    assert cs.main([str(failing), str(empty), "--replicates", str(REPLICATES), "--no-plots"]) == 1
    capsys.readouterr()


def test_a_missing_set_is_expected_to_hold_the_whole_grid():
    assert len(cs.expected_folders("quick")) == 4
    assert len(cs.expected_folders("full")) == 42
    assert cs.expected_folders("rays1000") is None
