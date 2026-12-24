"""Z3 (end-to-end NSC): geometry, the sequential test on ray paths, the ZRD reader, the script's
plan and the comparison, on synthetic data (no Zemax)."""

import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from phantom_tools.zemax import compare_z3, z3_layout, z3_scene, z3_sequence, z3_zrd
from phantom_tools.zemax import z3_end_to_end as script
from phantom_tools.zemax.z3_geometry import check_clearances
from phantom_tools.zemax.z3_sequence import RayPath, Surface, follow

GEOMETRY = z3_layout.load_geometry()


# --- geometry.json -------------------------------------------------------------------------------


def test_geometry_is_the_wp5_design():
    """The committed geometry matches the WP5 set-up: water gap, front face, places, refocus."""
    results = json.loads(z3_layout.RAYCRAFTER_RESULTS.read_text())
    optimised = GEOMETRY["configurations"]["optimised"]
    assert optimised["water_gap_mm"] == pytest.approx(results["water_gap_in_focus_mm"], abs=1e-9)
    assert optimised["surfaces"][0]["z_mm"] == pytest.approx(0.1 + optimised["water_gap_mm"])
    assert optimised["surfaces"][0]["semi_aperture_mm"] == pytest.approx(2.201)  # the OFA
    places = optimised["places"]
    assert list(places) == [p for p in z3_layout.PLACES if p in places]
    assert sorted(places.values()) == list(places.values())
    assert optimised["photocathode"]["z_mm"] - optimised["surfaces"][places["OBA"]]["z_mm"] == (
        pytest.approx(207.54, abs=0.01)
    )  # the paper's OBA to photocathode
    assert "Lens 1" not in GEOMETRY["configurations"]["lens_2_only"]["places"]
    assert GEOMETRY["refocus_mm_per_mm_depth"] == pytest.approx(1.33588 / 1.335, abs=2e-4)
    assert GEOMETRY["coverslip_index"] == pytest.approx(1.52016, abs=1e-5)


def test_no_lenses_overlap_in_any_configuration():
    for name, configuration in GEOMETRY["configurations"].items():
        found = check_clearances(configuration["lenses"], name)
        assert found["thinnest_glass_mm"] > 0.05 and found["narrowest_air_mm"] > 0.01


def test_overlapping_lenses_are_refused():
    lens = {"label": "a", "front_z_mm": 0.0, "radius_1_mm": None, "radius_2_mm": -10.0,
            "thickness_mm": 2.0, "clear_1_mm": 5.0, "clear_2_mm": 5.0, "edge_mm": 5.0}  # fmt: skip
    second = dict(lens, label="b", front_z_mm=2.0, radius_1_mm=-20.0)  # its rim reaches back
    with pytest.raises(ValueError, match="overlap"):
        check_clearances([lens, second])


def test_at_depth_moves_everything_behind_the_water():
    configuration = GEOMETRY["configurations"]["optimised"]
    shift = z3_layout.objective_shift_mm(GEOMETRY, 1000)
    moved = z3_layout.at_depth(configuration, shift)
    assert moved["water_gap_mm"] == pytest.approx(configuration["water_gap_mm"] - shift)
    assert moved["water_gap_mm"] == pytest.approx(
        moved["lenses"][0]["front_z_mm"] - moved["coverslip_thickness_mm"]
    )
    assert shift == pytest.approx(1.00067, abs=1e-5)
    assert moved["lenses"][3]["front_z_mm"] == pytest.approx(
        configuration["lenses"][3]["front_z_mm"] - shift
    )
    assert moved["photocathode"]["z_mm"] == pytest.approx(
        configuration["photocathode"]["z_mm"] - shift
    )
    assert configuration["surfaces"][0]["z_mm"] != moved["surfaces"][0]["z_mm"]  # a copy


# --- the sequential test, against RayCrafter's own trace ----------------------------------------


def optiland_paths(configuration: str = "optimised", rays: int = 400, seed: int = 4):
    """Rays traced by RayCrafter's sequential system (Optiland) from the water through the WP5
    Optimised design, made into NSC-like segments: one per lens face and the photocathode, with
    the direction travelled before the hit, as a ZRD has them. Returns the paths and, per ray, the
    first surface (in geometry.json's numbering) at which Optiland stops it."""
    from optiland.rays import RealRays
    from raycrafter import Bench
    from raycrafter.core.optic_builder import build_optic

    from reproduction import zinter_levene_design as design

    bench = Bench.from_project(design.PROJECT_FILE)
    bench.choose_design(z3_layout.CONFIGURATIONS[configuration])
    optic = build_optic(bench.state())
    surfaces = z3_sequence.surfaces_from(GEOMETRY["configurations"][configuration])
    first = 3  # Optiland's surface of the OFA (0 object, 1 and 2 the coverslip)
    random = np.random.default_rng(seed)
    polar = np.arccos(random.uniform(math.cos(math.radians(55)), 1.0, rays))
    azimuth = random.uniform(0, 2 * math.pi, rays)
    traced = RealRays(
        x=random.uniform(-0.6, 0.6, rays), y=random.uniform(-0.6, 0.6, rays),
        z=np.full(rays, 0.1), L=np.sin(polar) * np.cos(azimuth),
        M=np.sin(polar) * np.sin(azimuth), N=np.cos(polar),
        intensity=np.ones(rays), wavelength=np.full(rays, 0.52),
    )  # fmt: skip
    before = np.stack([np.asarray(traced.L), np.asarray(traced.M), np.asarray(traced.N)], 1)
    records = []
    for surface in optic.surfaces.surfaces[first:]:
        surface.trace(traced, record=False)
        after = np.stack([np.asarray(getattr(traced, n), float) for n in "xyzLMNi"], 1)
        records.append((before.copy(), after))
        before = after[:, 3:6]
    paths, stopped = [], []
    for ray in range(rays):
        segments = []
        stop = len(surfaces) - 1  # the detector's opening, tested below
        for number, (direction, after) in enumerate(records):
            alive = after[ray, 6] > 0 and np.isfinite(after[ray, :6]).all()
            if not alive and stop == len(surfaces) - 1:
                stop = number
            if surfaces[number].kind == "face" or number == len(records) - 1:
                if not np.isfinite(after[ray, :3]).all():
                    # it misses the sphere: in Zemax it flies on and leaves the scene (object 0,
                    # no end), which ``follow_all`` turns into z = inf
                    if np.isfinite(direction[ray]).all():
                        segments.append((math.nan, math.nan, math.inf, *direction[ray], 1.0))
                    break
                segments.append((*after[ray, :3], *direction[ray], 1.0))
        if stop == len(surfaces) - 1:
            x, y = records[-1][1][ray, :2]
            radius = surfaces[-1].semi_aperture_mm
            stop = len(surfaces) if math.hypot(x, y) <= radius else len(surfaces) - 1
        array = np.array(segments) if segments else np.zeros((0, 7))
        paths.append(RayPath(*(array[:, k] for k in range(7))))
        stopped.append(stop)
    return paths, stopped, surfaces


@pytest.mark.parametrize("configuration", ["optimised", "lens_2_only", "hc125"])
def test_sequence_agrees_with_raycrafters_sequential_trace(configuration):
    """Known value: every ray's place from its NSC-like path is where RayCrafter's own sequential
    trace stops it (this also checks geometry.json's positions, radii and signs)."""
    paths, stopped, surfaces = optiland_paths(configuration)
    found = [follow(path, surfaces).progress for path in paths]
    assert found == stopped
    # the sample covers rays stopped inside the objective, behind it, and reaching the detector
    assert min(stopped) <= 5 and len(surfaces) in stopped and len(set(stopped)) >= 4


# --- the sequential test on hand-made paths -------------------------------------------------------

SLAB = [
    Surface("face", 1.0, None, 2.0, "front"),
    Surface("face", 2.0, None, 2.0, "back"),
    Surface("plane", 5.0, None, 1.0, "stop"),
    Surface("face", 10.0, None, 3.0, "lens"),
    Surface("face", 11.0, 50.0, 3.0, "lens back"),
    Surface("plane", 20.0, None, None, "image"),
    Surface("plane", 20.0, None, 0.5, "detector"),
]


def straight(x0, slope, zs, intensity=0.5, extra=()):
    """A ray going straight up from (x0, 0, 0) with dx/dz = slope, ending on each z."""
    norm = math.sqrt(1 + slope**2)
    rows = [(x0 + slope * z, 0.0, z, slope / norm, 0.0, 1 / norm, intensity) for z in zs]
    rows += list(extra)
    array = np.array(rows)
    return RayPath(*(array[:, k] for k in range(7)))


def lens_back_z(x):
    return 11.0 + float(z3_layout.sag_mm(50.0, abs(x)))


def test_a_ray_on_axis_reaches_everything():
    path = straight(0.0, 0.0, [0.5, 1.0, 2.0, 10.0, lens_back_z(0.0), 20.0])
    assert follow(path, SLAB).progress == len(SLAB)


def test_rays_stop_where_raycrafter_would():
    # outside the stop (|x| 1.25 at z 5): lost at the plane (surface 2)
    assert follow(straight(0.0, 0.25, [1, 2, 10, lens_back_z(2.5), 20]), SLAB).progress == 2
    # outside the front face's clear radius: never starts
    assert follow(straight(2.5, 0.0, [1.0, 2.0]), SLAB).progress == 0
    # reaches the image plane beside the detector: image yes, detector no
    x_at = 0.6 / 20
    path = straight(0.0, x_at, [1, 2, 10, lens_back_z(11 * x_at), 20])
    assert follow(path, SLAB).progress == len(SLAB) - 1
    # a segment ending off the next face (a lens edge, say) stops the ray there
    assert follow(straight(0.0, 0.0, [1.0, 1.7]), SLAB).progress == 1


def test_a_duplicate_hit_and_hits_before_the_ofa_are_ignored():
    path = straight(0.0, 0.0, [0.2, 0.5, 1.0, 1.0, 2.0, 10.0, lens_back_z(0), 20.0])
    assert follow(path, SLAB).progress == len(SLAB)


def test_a_duplicate_hit_stored_in_single_precision_is_still_skipped():
    """The two ends of a touching face may differ by about 1e-5 mm (float32 in the ZRD)."""
    path = straight(0.0, 0.0, [1.0, 1.0 + 1e-5, 2.0, 10.0, lens_back_z(0), 20.0])
    path.x[1] = 1.2e-5
    assert follow(path, SLAB).progress == len(SLAB)
    # a second hit far from the first on the same face is not a duplicate: the sequence breaks
    moved = straight(0.0, 0.0, [1.0, 1.0, 2.0])
    moved.x[1] = 0.5
    assert follow(moved, SLAB).progress == 1


def test_a_ray_that_leaves_the_scene_still_crosses_the_planes_before():
    """A segment that left the scene (object 0) has no end: it crosses the stop and goes on."""
    path = straight(0.0, 0.0, [1.0, 2.0, 0.0])  # the last end is meaningless
    found = z3_sequence.follow_all(
        np.zeros(3, int),
        {**{n: getattr(path, n) for n in ("x", "y", "z", "L", "M", "N", "intensity")},
         "hit_object": np.array([5, 5, 0])},
        SLAB,
    )  # fmt: skip
    assert found.progress.tolist() == [3]  # through the stop, then no lens


def test_a_ray_going_back_down_is_lost():
    down = (0.0, 0.0, 1.0, 0.0, 0.0, -1.0, 0.5)
    path = straight(0.0, 0.0, [1.0, 2.0], extra=[down])
    assert follow(path, SLAB).progress == 2


def test_place_fractions_known_values():
    progress = np.array([7, 7, 3, 1])
    power = np.full(4, 0.25)  # 4 of 8 launched rays of 1/8 W each? no: 0.25 W each of 4 launched
    found = z3_sequence.place_fractions(progress, power, {"OFA": 0, "stop": 2, "det": 6}, 4, 1.0)
    assert found["OFA"]["fraction_of_emitted"] == pytest.approx(1.0)
    assert found["stop"]["fraction_of_emitted"] == pytest.approx(0.75)
    assert found["det"]["fraction_of_emitted"] == pytest.approx(0.5)
    assert found["det"]["standard_error"] == pytest.approx(math.sqrt(0.25 / 3))
    # rays never saved count as launched rays that reached nothing
    sparse = z3_sequence.place_fractions(np.array([7]), np.array([0.01]), {"det": 6}, 100, 1.0)
    assert sparse["det"]["fraction_of_emitted"] == pytest.approx(0.01)


def test_losses_by_surface():
    lost = z3_sequence.losses(np.array([3, 3, 0, 7]), np.array([1.0, 2.0, 5.0, 1.0]), SLAB)
    assert lost == {"3: lens (face)": 3.0}


# --- the ZRD reader --------------------------------------------------------------------------------


class FakeResults:
    """An ``IZRDReaderResults`` over rays given as lists of (hit object, x, y, z)."""

    def __init__(self, rays):
        self.rays, self.ray, self.segment = rays, -1, -1

    def ReadNextRay(self):
        self.ray += 1
        self.segment = -1
        if self.ray >= len(self.rays):
            return False
        self.RayNumber, self.NumSegments = self.ray + 1, len(self.rays[self.ray])
        return True

    def ReadNextRaySegment(self):
        self.segment += 1
        if self.segment >= self.NumSegments:
            return False
        hit, x, y, z = self.rays[self.ray][self.segment]
        self.HitObject, self.HitFace, self.X, self.Y, self.Z = hit, 1, x, y, z
        self.L, self.M, self.N, self.Intensity = 0.0, 0.0, 1.0, 0.5
        for prop in ("SegTerminated", "SegReflected", "SegTransmitted", "SegScattered",
                     "SegBulkScattered", "SegmentTIR", "RayError"):  # fmt: skip
            setattr(self, prop, False)
        return True


def test_python_reader_keeps_the_water_and_beyond_in_whole_rays():
    rays = [
        [(1, 0, 0, -1), (1, 0, 0, -0.5), (2, 0, 0, 0.05), (3, 0, 0, 1.0), (5, 0, 0, 2.0)],
        [(1, 0, 0, -1), (0, 0, 0, 9.0)],
        [(2, 0, 0, 0.1)],
    ]
    blocks = list(z3_zrd.python_blocks(FakeResults(rays), first_object=3, block_segments=3))
    assert [b.ray_number.tolist() for b in blocks] == [[1], [2, 3]]
    assert blocks[0].hit_object.tolist() == [3, 5] and blocks[0].kept_ray.tolist() == [0, 0]
    assert blocks[1].hit_object.tolist() == [0] and blocks[1].kept_ray.tolist() == [0]
    assert blocks[1].ray_read.tolist() == [2, 1]


def test_read_rays_end_to_end_on_a_fake_zrd():
    """The script's reading: whole fake rays through SLAB give the known shares."""

    def ray(x, zs, objects):
        return [(1, 0.0, 0.0, -1.0)] + [(o, x, 0.0, z) for o, z in zip(objects, zs)]

    through = ray(0.0, [0.5, 1.0, 2.0, 10.0, lens_back_z(0), 20.0], [3, 5, 5, 6, 6, 7])
    beside = ray(2.5, [0.5, 1.0], [3, 3])  # misses the front face: absorbed by the water's top
    rays = [through, through, beside, beside]
    found = script.read_rays(lambda: FakeResults(rays), 3, "properties", SLAB, (0, 2))
    fractions = z3_sequence.place_fractions(
        found["rays"]["progress"], found["rays"]["power_w"], {"OFA": 0, "det": 6}, 4, 2.0
    )
    assert fractions["OFA"]["fraction_of_emitted"] == pytest.approx(0.5)
    assert fractions["det"]["fraction_of_emitted"] == pytest.approx(0.5)
    assert found["counts"]["rays_read"] == 4
    assert found["rays"]["crossing_2"][0, :2].tolist() == [0.0, 0.0]
    assert np.isnan(found["rays"]["crossing_2"][2]).all()
    assert found["segments"]["ray_number"].tolist().count(1) == 6


def test_read_rays_budget_counts_each_rays_first_and_last_power():
    rays = [[(1, 0.0, 0.0, -1.0), (3, 0.0, 0.0, 0.5)], [(1, 0.0, 0.0, -1.0)]]
    found = script.read_rays(lambda: FakeResults(rays), 3, "properties", SLAB, (0,))
    assert found["counts"]["power_at_start_w"] == pytest.approx(1.0)  # 0.5 W each
    assert found["counts"]["power_at_end_w"] == pytest.approx(1.0)


class FailingResults(FakeResults):
    """Fails on the first ray, as a reader that breaks while reading (not while compiling)."""

    def ReadNextRay(self):
        raise RuntimeError("CopyInts failed")


def test_auto_reads_again_with_python_if_the_compiled_reader_fails_while_reading(monkeypatch):
    rays = [[(1, 0.0, 0.0, -1.0), (3, 0.0, 0.0, 0.5)]]
    opened = []

    def fake_blocks(open_results, first_object, reader):
        opened.append(reader)
        if reader == "block":  # compiles, then fails on the first block
            return z3_zrd.python_blocks(FailingResults(rays), first_object)
        return z3_zrd.python_blocks(open_results(), first_object)

    monkeypatch.setattr(z3_zrd, "blocks", fake_blocks)
    found = script.read_rays(lambda: FakeResults(rays), 3, "auto", SLAB, (0,))
    assert opened == ["block", "properties"] and found["reader"] == "properties"
    assert found["counts"]["rays_read"] == 1
    with pytest.raises(RuntimeError, match="CopyInts"):
        script.read_rays(lambda: FakeResults(rays), 3, "block", SLAB, (0,))


def test_blocks_names_its_readers():
    rays = [[(3, 0.0, 0.0, 0.5)]]
    assert next(z3_zrd.blocks(lambda: FakeResults(rays), 3, "properties")).ray_number.tolist() == [
        1
    ]
    with pytest.raises(ValueError):
        z3_zrd.blocks(lambda: FakeResults(rays), 3, "auto")


def test_the_csharp_reader_is_a_copy_of_the_python_one():
    """The C# keeps the same objects and fills the same fields (it is compiled only in Zemax)."""
    source = z3_zrd.READER_SOURCE
    assert "hit == 0 || hit >= firstObject" in source
    for name in z3_zrd.INT_FIELDS + z3_zrd.FLOAT_FIELDS:
        assert f"{name} = " in source


# --- the scene and the script ---------------------------------------------------------------------


def test_scene_objects_and_filter():
    configuration = GEOMETRY["configurations"]["optimised"]
    assert z3_scene.object_count(configuration) == 4 + len(configuration["lenses"]) + 1
    assert z3_scene.zrd_filter_objects(configuration) == (5, 6)
    parameters = dict(
        (a[0], v) for a, v, _, _ in z3_scene.lens_parameters(configuration["lenses"][0])
    )
    assert parameters["radius1"] == 0.0  # flat
    assert parameters["radius2"] == pytest.approx(-2.339)
    assert parameters["edge1"] == parameters["edge2"] == pytest.approx(2.201)


def test_plan_defaults_quick_and_options():
    options = script.build_parser().parse_args([])
    points, run_set, rays = script.plan(options)
    assert (run_set, rays, len(points)) == ("full", 500_000, 12)
    assert {p.configuration for p in points} == {"optimised", "lens_2_only"}
    quick = script.plan(script.build_parser().parse_args(["--quick"]))
    assert quick[1:] == ("quick", 50_000) and [p.depth_um for p in quick[0]] == [0, 1000, 0, 1000]
    every = script.plan(script.build_parser().parse_args(["--configs", "all", "--depths", "0"]))
    assert len(every[0]) == 5
    with pytest.raises(ValueError):
        script.plan(script.build_parser().parse_args(["--configs", "nonsense"]))
    configuration = GEOMETRY["configurations"]["optimised"]
    assert script.zrd_filter_text(options, configuration) == "H5|H6"
    none = script.build_parser().parse_args(["--zrd-filter", "none"])
    assert script.zrd_filter_text(none, configuration) is None


def test_list_needs_no_zemax(capsys):
    assert script.main(["--quick", "--list"]) == 0
    assert "4 runs" in capsys.readouterr().out


def test_raycrafter_reference_reads_the_no_fresnel_values():
    found = script.raycrafter_reference("optimised", 0)
    assert found["OFA"] == pytest.approx(0.233, abs=0.005)


# --- the comparison --------------------------------------------------------------------------------


def fake_point(ofa, detector, se=0.001, water_top="absorbing"):
    places = {"OFA": ofa, "OBA": 0.18, "Detector": detector}
    return {
        "meta": {"paper_curve": "Optimised", "rays_launched": 500_000, "water_top": water_top},
        "places": {k: {"fraction_of_emitted": v, "standard_error": se} for k, v in places.items()},
    }


def fake_raycrafter(points, ofa=0.245, detector=0.11):
    places = {"OFA": ofa, "OBA": 0.18, "Detector": detector}
    return {
        "results": {
            f"{c}/{d}": {
                "photons": 524_288,
                "places": {k: {"fraction_of_emitted": v, "replicate_error": 0.0005,
                               "fraction_of_oba": v / 0.18} for k, v in places.items()},
            }
            for c, d in points
        }
    }  # fmt: skip


def test_comparison_verdicts():
    expected = [("optimised", 0), ("optimised", 200)]
    raycrafter = fake_raycrafter(expected)
    agree = {key: fake_point(0.247, 0.112) for key in expected}
    report = compare_z3.compare_set(agree, raycrafter, expected)
    assert report["status"] == "PASS"
    point = report["points"]["optimised/0"]
    assert point["places"]["OFA"]["tolerance"] == pytest.approx(0.005)  # the floor
    assert point["paper_digitised"]["OFA"] == pytest.approx(0.24)
    assert point["detector_over_oba"]["paper_digitised"] == pytest.approx(0.67)
    differ = {**agree, ("optimised", 200): fake_point(0.26, 0.112)}
    assert compare_z3.compare_set(differ, raycrafter, expected)["status"] == "FAIL"
    missing = {("optimised", 0): agree[("optimised", 0)]}
    assert compare_z3.compare_set(missing, raycrafter, expected)["status"] == "INCOMPLETE"
    broken = {**agree, ("optimised", 0): {"error": "unreadable"}}
    assert compare_z3.compare_set(broken, raycrafter, expected)["status"] == "ERROR"
    text = compare_z3.markdown(compare_z3.compare_set(differ, raycrafter, expected), "full")
    assert "## Failures" in text and "optimised/200 OFA" in text
    # a point run with the water's top open is a diagnostic: no verdict, and the set says so
    opened = {**agree, ("optimised", 0): fake_point(0.247, 0.112, water_top="open")}
    report = compare_z3.compare_set(opened, raycrafter, expected)
    assert (
        report["status"] == "ERROR"
        and "--water-top open" in report["points"]["optimised/0"]["error"]
    )
    assert "places" not in report["points"]["optimised/0"]
    assert "--water-top open" in compare_z3.markdown(report, "full")


def test_comparison_plot(tmp_path):
    expected = [("optimised", 0), ("optimised", 200)]
    report = compare_z3.compare_set(
        {key: fake_point(0.247, 0.112) for key in expected}, fake_raycrafter(expected), expected
    )
    paths = compare_z3.plot(report, tmp_path)
    assert [path.name for path in paths] == ["z3_optimised.png"] and paths[0].stat().st_size > 0


def test_recompute_from_segments_matches_meta(tmp_path):
    """compare-z3 --recompute works the places out again from segments.npz alone."""
    configuration = {"surfaces": [vars(s) for s in SLAB], "places": {"OFA": 0, "det": 6}}
    through = straight(0.0, 0.0, [1.0, 2.0, 10.0, lens_back_z(0), 20.0], intensity=0.25)
    columns = {n: np.tile(getattr(through, n), 2) for n in ("x", "y", "z", "L", "M", "N")}
    columns["intensity"] = np.full(10, 0.25)
    columns["ray_number"] = np.repeat([1, 2], 5)
    columns["hit_object"] = np.full(10, 5)
    np.savez_compressed(tmp_path / "segments.npz", **columns)
    meta = {"configuration_at_depth": configuration, "rays_launched": 4, "source_power_w": 1.0}
    found = compare_z3.recompute_places(tmp_path, meta)
    assert found["det"]["fraction_of_emitted"] == pytest.approx(0.5)


def test_zemax_set_reads_folders(tmp_path):
    folder = tmp_path / "optimised" / "depth_0200um"
    folder.mkdir(parents=True)
    (folder / "meta.json").write_text(json.dumps({"places": {}, "paper_curve": "Optimised"}))
    bad = tmp_path / "lens_2_only" / "depth_0000um"
    bad.mkdir(parents=True)
    (bad / "meta.json").write_text("{")
    (folder / "run.json").write_text(json.dumps({"settings": {"water_top": "open"}}))
    found = compare_z3.zemax_set(tmp_path)
    assert set(found) == {("optimised", 200), ("lens_2_only", 0)}
    assert "error" in found[("lens_2_only", 0)]
    assert found[("optimised", 200)]["meta"]["water_top"] == "open"  # from run.json if not in meta


def test_fraction_verdict_matches_compare_fraction():
    from phantom_tools.zemax import compare_stats as stats

    zemax = np.r_[np.ones(250), np.zeros(750)]
    replicates = np.array([0.24, 0.26, 0.25, 0.25])
    full = stats.compare_fraction(zemax, replicates, 1000)
    binomial = math.sqrt(0.25 * 0.75 / 4000)
    again = stats.fraction_verdict(
        0.25, float(zemax.std(ddof=1) / math.sqrt(1000)), 0.25, binomial,
        float(replicates.std(ddof=1) / 2),
    )  # fmt: skip
    assert again == full


def test_quick_projection():
    measured = [{"seconds": 60.0, "rays": 50_000}, {"seconds": 120.0, "rays": 50_000}]
    assert script.projected_hours(measured, 12) == pytest.approx(120 / 50_000 * 500_000 * 12 / 3600)
    assert script.projected_hours([], 12) is None


def test_scene_builder_is_importable_without_zemax():
    assert callable(z3_scene.build_scene) and SimpleNamespace  # duck-typed: no ZOSPy needed


def test_projection_uses_the_chosen_configurations():
    quick_one = script.plan(script.build_parser().parse_args(["--quick", "--configs", "hc125"]))
    assert script.full_grid_runs(quick_one[0]) == len(z3_layout.DEPTHS_UM)
    quick = script.plan(script.build_parser().parse_args(["--quick"]))
    assert script.full_grid_runs(quick[0]) == 12
    every = script.plan(script.build_parser().parse_args(["--quick", "--configs", "all"]))
    assert script.full_grid_runs(every[0]) == 30


# --- check_run ---------------------------------------------------------------------------------------


class FatalRun:
    def __init__(self):
        self.warnings, self.fatals = [], []

    def warn(self, message):
        self.warnings.append(message)

    def fatal(self, message):
        self.fatals.append(message)
        raise RuntimeError(message)


def good_meta(**zrd):
    places = {"OFA": 0.25, "OBA": 0.18, "Image plane": 0.11, "Detector": 0.10}
    meta = {
        "places": {k: {"fraction_of_emitted": v} for k, v in places.items()},
        "source_power_w": 1.0,
        "rays_launched": 1000,
        "photocathode_detector_flux_w": {"pixel_0": 0.11},
        "zrd": {"filter": None, "rays_read": 1000, "segments_with_errors": 0,
                "power_of_rays_with_errors_w": 0.0, "rays_at_intersection_cap": 0,
                "power_at_start_w": 1.0, "power_at_end_w": 1.0},
    }  # fmt: skip
    meta["zrd"].update(zrd)
    return meta


def test_check_run_passes_a_good_run_and_tests_the_oba_not_the_ofa():
    script.check_run(FatalRun(), good_meta())
    meta = good_meta()
    meta["places"]["OBA"]["fraction_of_emitted"] = 0.0  # the OFA is still 0.25 by geometry
    with pytest.raises(RuntimeError, match="--water-top open"):
        script.check_run(FatalRun(), meta)


def test_check_run_with_no_filter_checks_the_ray_count_and_the_energy_budget():
    with pytest.raises(RuntimeError, match="999 rays"):
        script.check_run(FatalRun(), good_meta(rays_read=999))
    with pytest.raises(RuntimeError, match="energy budget"):
        script.check_run(FatalRun(), good_meta(power_at_end_w=0.99))
    with pytest.raises(RuntimeError, match="energy budget"):
        script.check_run(FatalRun(), good_meta(power_at_start_w=0.9, power_at_end_w=0.9))
    # power lost to rays with errors is accounted for (and only warned about, below the limit)
    run = FatalRun()
    script.check_run(run, good_meta(power_at_end_w=0.9995, power_of_rays_with_errors_w=0.0005,
                                    segments_with_errors=1))  # fmt: skip
    assert run.warnings
    # with the filter, most rays are not saved: neither is checked
    script.check_run(FatalRun(), good_meta(filter="H5|H6", rays_read=10, power_at_end_w=0.0))


# --- the scene, on a fake non-sequential editor ----------------------------------------------------

HEADERS = {
    "RectangularVolume": ["X1 Half Width", "Y1 Half Width", "Z Length", "X2 Half Width",
                          "Y2 Half Width"],
    "SourceVolumeRectangular": ["# Layout Rays", "# Analysis Rays", "Power(Watts)", "Wavenumber",
                                "Color #", "X Half Width", "Y Half Width", "Z Half Width"],
    "StandardLens": ["Radius 1", "Conic 1", "Clear 1", "Edge 1", "Thickness", "Radius 2",
                     "Conic 2", "Clear 2", "Edge 2"],
    "DetectorRectangle": ["X Half Width", "Y Half Width", "# X Pixels", "# Y Pixels"],
}  # fmt: skip


class Cell:
    def __init__(self, header):
        self.Header, self.DoubleValue, self.IntegerValue = header, 0.0, 0


class EditorRow:
    def __init__(self, number):
        self.ObjectNumber, self.Type, self.TypeName = number, "Null", "Null Object"
        self.Material, self.cells = "", {}
        self.XPosition = self.YPosition = self.ZPosition = 0.0
        self.InsideOf, self.Comment = 0, ""

    def GetObjectTypeSettings(self, kind):
        return kind

    def ChangeType(self, kind):
        self.Type = self.TypeName = kind
        self.cells = {f"Par{i}": Cell(h) for i, h in enumerate(HEADERS[kind], start=1)}

    def GetObjectCell(self, column):
        return self.cells[column]


class FakeEditor:
    def __init__(self):
        self.rows = {}
        self.NumberOfObjects = 0

    def AddObject(self):
        self.NumberOfObjects += 1
        self.rows[self.NumberOfObjects] = EditorRow(self.NumberOfObjects)

    def DeleteRowAt(self, number):
        del self.rows[number]
        self.NumberOfObjects -= 1

    def GetObjectAt(self, number):
        return self.rows[number]


def test_build_scene_on_a_fake_editor(monkeypatch):
    """Object types, parameter cells (by header), positions and materials of the whole scene."""
    from phantom_tools.zemax import scatter_layout as z1_layout
    from phantom_tools.zemax import scatter_scene as scene
    from phantom_tools.zemax.zemax_session import Run

    columns = SimpleNamespace(**{f"Par{i}": f"Par{i}" for i in range(1, 60)})
    types = SimpleNamespace(**{name: name for name in HEADERS})
    zos = SimpleNamespace(ZOSAPI=SimpleNamespace(Editors=SimpleNamespace(
        NCE=SimpleNamespace(ObjectColumn=columns, ObjectType=types))))  # fmt: skip
    editor = FakeEditor()
    oss = SimpleNamespace(NCE=editor, new=lambda saveifneeded: None,
                          make_nonsequential=lambda: None, update_status=lambda: None)  # fmt: skip
    glasses, faces = {}, []
    monkeypatch.setattr(scene, "set_system", lambda *a, **k: {"trace_cap": 4000})
    monkeypatch.setattr(scene, "set_hg_scatter", lambda *a, **k: {})
    monkeypatch.setattr(scene, "set_source", lambda *a, **k: {})
    monkeypatch.setattr(scene, "read_index", lambda oss, number: GEOMETRY["coverslip_index"])

    def model_glass(zos, run, row, index, **k):
        glasses[row.ObjectNumber] = index
        row.Material = f"model {index}"
        return {"n": index}

    def tissue_faces(zos, row, open_face, oss=None, only_face=None):
        faces.append((row.ObjectNumber, open_face, only_face))
        return []

    monkeypatch.setattr(scene, "set_model_glass", model_glass)
    monkeypatch.setattr(scene, "set_tissue_faces", tissue_faces)

    configuration = GEOMETRY["configurations"]["lens_2_only"]
    shift = z3_layout.objective_shift_mm(GEOMETRY, 400)
    moved = z3_layout.at_depth(configuration, shift)
    run = Run(zos, oss, None, {})
    description = z3_scene.build_scene(
        zos, run, geometry=GEOMETRY, configuration=moved, depth_um=400, ray_count=1000
    )
    lenses = moved["lenses"]
    rows = editor.rows
    count = z3_scene.object_count(moved)
    assert editor.NumberOfObjects == count == 4 + len(lenses) + 1
    assert [rows[n].Type for n in range(1, count + 1)] == (
        ["RectangularVolume"] * 3 + ["SourceVolumeRectangular"] + ["StandardLens"] * len(lenses)
        + ["DetectorRectangle"]
    )  # fmt: skip

    def cells(row):
        return {cell.Header: cell.DoubleValue or cell.IntegerValue for cell in row.cells.values()}

    # the water reaches from the coverslip to the objective's front vertex at this depth
    water = cells(rows[z3_scene.WATER])
    assert water["Z Length"] == pytest.approx(moved["water_gap_mm"])
    assert rows[z3_scene.WATER].ZPosition == pytest.approx(moved["coverslip_thickness_mm"])
    assert description["water"]["gap_mm"] == pytest.approx(moved["water_gap_mm"])
    assert faces == [(1, 2, None), (3, None, 0), (3, None, 2)]  # tissue top open; water sides, top
    # every lens: front vertex, radii, clear and edge radii, thickness, and its index
    for offset, lens in enumerate(lenses):
        row = rows[z3_scene.FIRST_LENS + offset]
        found = cells(row)
        assert row.ZPosition == pytest.approx(lens["front_z_mm"]) and row.InsideOf == 0
        assert found["Radius 1"] == pytest.approx(lens["radius_1_mm"] or 0.0)
        assert found["Radius 2"] == pytest.approx(lens["radius_2_mm"] or 0.0)
        assert found["Thickness"] == pytest.approx(lens["thickness_mm"])
        assert (found["Clear 1"], found["Clear 2"]) == pytest.approx(
            (lens["clear_1_mm"], lens["clear_2_mm"])
        )
        assert found["Edge 1"] == found["Edge 2"] == pytest.approx(lens["edge_mm"])
        assert found["Conic 1"] == found["Conic 2"] == 0.0
        assert glasses[row.ObjectNumber] == lens["index"]
    # materials: model glasses for tissue, water and lenses; N-BK7 coverslip; absorbing detector
    assert glasses[z3_scene.TISSUE] == z1_layout.TISSUE_INDEX
    assert glasses[z3_scene.WATER] == GEOMETRY["water_index"]
    assert rows[z3_scene.COVERSLIP].Material == z1_layout.COVERSLIP_GLASS
    photocathode = rows[count]
    assert photocathode.Material == "ABSORB"
    assert photocathode.ZPosition == pytest.approx(moved["photocathode"]["z_mm"])
    assert cells(photocathode)["# X Pixels"] == 1
    # the source sits in the tissue with its top at the depth
    source = rows[z3_scene.SOURCE]
    assert source.InsideOf == z3_scene.TISSUE
    assert source.ZPosition + cells(source)["Z Half Width"] == pytest.approx(-0.4)
    assert cells(source)["# Analysis Rays"] == 1000
    # and with the water's top open, the water's faces are left alone
    faces.clear()
    z3_scene.build_scene(
        zos, run, geometry=GEOMETRY, configuration=moved, depth_um=400, ray_count=1000,
        absorb_water=False,
    )  # fmt: skip
    assert faces == [(1, 2, None)]


def test_another_phantom_has_a_set_of_its_own_and_no_raycrafter_values():
    """#111: l_s 50 and 75 for Fig. 5b's tail. The output must not land in the l_s 100 set, and
    RayCrafter's l_s 100 values must not be printed beside it."""
    parse = script.build_parser().parse_args
    try:
        options = parse(["--scattering-length", "50", "--configs", "optimised", "--depths", "0"])
        z3_layout.use_scattering_length(options.scattering_length)
        points, run_set, _rays = script.plan(options)
        assert run_set == "full_ls50" and len(points) == 1
        assert z3_layout.SCATTERING_LENGTH_UM == 48.95
        assert script.settings_of(options, points[0], 10)["point"]["scattering_length_um"] == 48.95
        assert script.raycrafter_reference("optimised", 0) == {}
    finally:
        z3_layout.use_scattering_length(z3_layout.DEFAULT_NOMINAL_L_S)
    assert script.plan(parse([]))[1] == "full"
    assert script.raycrafter_reference("optimised", 0)


def test_lists_may_be_separated_by_spaces():
    """PowerShell passes an unquoted ``a,b`` as ``"a b"`` (Rob's run of 2026-12-24 failed on it)."""
    options = script.build_parser().parse_args(
        ["--configs", "hc125 no_lenses", "--depths", "0 400"]
    )
    points, _run_set, _rays = script.plan(options)
    assert [(p.configuration, p.depth_um) for p in points] == [
        ("hc125", 0), ("hc125", 400), ("no_lenses", 0), ("no_lenses", 400)
    ]  # fmt: skip
