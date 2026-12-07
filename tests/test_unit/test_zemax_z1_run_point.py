"""The plumbing of one Z1 grid point (output files, failures, overwrite) with Zemax replaced by fakes."""

import json
from types import SimpleNamespace

import pytest

from phantom_tools.zemax import ray_csv
from phantom_tools.zemax import scatter_layout as layout
from phantom_tools.zemax import z1_sample_monte_carlo as z1
from phantom_tools.zemax.zrd_reading import ZrdSummary

RAYS = 1000


@pytest.fixture
def fake_zemax(monkeypatch, tmp_path):
    def build_scene(zos, run, **kwargs):
        return {
            "detector": {"z_mm": 0.12, "material": "ABSORB"},
            "coverslip": {"index_at_system_wavelength": 1.52016},
            "system": {"trace_cap": 4000},
            "kwargs": kwargs,
        }

    def save_scene(oss, path):
        path.write_text("scene")

    def trace_scene(zos, run, mode, zrd_name, **kwargs):
        zrd_path = tmp_path / "zrd" / zrd_name
        zrd_path.parent.mkdir(parents=True, exist_ok=True)
        zrd_path.write_bytes(b"zrd")
        return {
            "tool_settings": {
                "SplitNSCRays": mode.split_rays,
                "UsePolarization": mode.use_polarization,
            },
            "total_ray_energy_w": 1.0,
            "zrd_path": zrd_path,
            "zrd_bytes": 3,
        }

    def read_zrd(open_results, setup, **kwargs):
        summary = ZrdSummary(reader="properties")
        for index in range(RAYS // 4):  # a quarter of the rays reach the detector
            for name in ray_csv.COLUMN_NAMES:
                summary.columns[name].append(index + 1 if name == "ray_number" else 0.001)
            summary.columns["intensity_w"][-1] = 1.0 / RAYS
            summary.columns["hit_object"][-1] = 4
            summary.columns["N"][-1] = 0.5
        summary.rays_read, summary.segments_read = RAYS, 20 * RAYS
        summary.detector_segments = RAYS // 4
        summary.detected_power_w = 0.25
        summary.rays_hitting_detector = RAYS // 4
        summary.fate_power_w.update({"detector": 0.25, "left_the_scene": 0.75})
        return summary

    class Source:
        def __init__(self, oss, path, reader_filter=None):
            pass

        def open(self):
            return None

        def close(self):
            pass

    monkeypatch.setattr(z1.scene, "build_scene", build_scene)
    monkeypatch.setattr(z1.scene, "save_scene", save_scene)
    monkeypatch.setattr(layout, "sessions_folder", lambda root=None: tmp_path / "sessions")
    monkeypatch.setattr(z1.scene, "describe_scene", lambda zos, oss: [])
    monkeypatch.setattr(z1, "trace_scene", trace_scene)
    monkeypatch.setattr(z1, "read_zrd", read_zrd)
    monkeypatch.setattr(z1, "ZrdSource", Source)
    monkeypatch.setattr(z1, "detector_flux", lambda oss, detector: {"pixel_0": 0.25})
    monkeypatch.setattr(z1, "software_versions", lambda zos: {"fake": "1"})
    monkeypatch.setattr(z1, "add_file_log", lambda path: __import__("logging").NullHandler())
    return SimpleNamespace(zos=object(), oss=SimpleNamespace(), root=tmp_path)


def options(*extra):
    return z1.build_parser().parse_args(["--quick", *extra])


def test_a_run_writes_the_format_the_comparison_reads(fake_zemax):
    point = layout.GridPoint("fresnel", 97.9, 400)
    ok = z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    assert ok
    folder = layout.run_folder(point, "quick", fake_zemax.root)
    names = {p.name for p in folder.iterdir()}
    assert names == {"rays.csv.gz", "meta.json", "scene.zmx", "run.json"}
    assert not list(folder.glob("*.ZRD")), "a ZRD must never reach the output folder"
    run = ray_csv.load_run(folder)
    assert run.meta["escape_fraction"] == pytest.approx(0.25)
    assert run.escape_fraction() == pytest.approx(0.25)
    assert run.meta["raycrafter_equivalent"] == "fresnel=True"
    run_json = json.loads((folder / "run.json").read_text())
    assert run_json["complete"] and not run_json["failed_steps"] and not run_json["warnings"]
    assert run_json["settings"]["nsc_requested"]["SplitNSCRays"] is True
    assert run_json["settings"]["nsc_trace_settings_read_back"]["UsePolarization"] is True


def test_no_fresnel_has_splitting_and_polarization_off(fake_zemax):
    point = layout.GridPoint("no_fresnel", 97.9, 0)
    z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    run_json = json.loads(
        (layout.run_folder(point, "quick", fake_zemax.root) / "run.json").read_text()
    )
    assert run_json["settings"]["nsc_requested"] == {
        "SplitNSCRays": False,
        "UsePolarization": False,
        "ScatterNSCRays": True,
        "IgnoreErrors": True,
    }
    assert run_json["settings"]["raycrafter_equivalent"] == "fresnel=False"


def test_done_points_are_skipped_and_overwrite_sets_the_old_run_aside(fake_zemax):
    point = layout.GridPoint("fresnel", 97.9, 0)
    args = (fake_zemax.zos, fake_zemax.oss)
    z1.run_point(*args, options(), point, "quick", RAYS, "T1", fake_zemax.root)
    before = (layout.run_folder(point, "quick", fake_zemax.root) / "meta.json").read_bytes()
    assert z1.run_point(*args, options(), point, "quick", RAYS, "T2", fake_zemax.root)
    z1.run_point(*args, options("--overwrite"), point, "quick", RAYS, "T3", fake_zemax.root)
    kept = layout.superseded_folder("quick", "T3", fake_zemax.root) / point.folder
    assert not (layout.set_folder("quick", fake_zemax.root) / "superseded").exists()
    assert (kept / "meta.json").read_bytes() == before
    assert layout.is_done(point, "quick", fake_zemax.root)


def test_a_failed_run_is_kept_apart_and_does_not_block_a_rerun(fake_zemax, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("no Henyey-Greenstein DLL among []")

    monkeypatch.setattr(z1.scene, "build_scene", broken)
    point = layout.GridPoint("fresnel", 97.9, 0)
    ok = z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    assert not ok
    assert not layout.is_done(point, "quick", fake_zemax.root)
    failed = layout.failed_folder(point, "quick", "T1", fake_zemax.root)
    assert not str(failed).startswith(str(layout.set_folder("quick", fake_zemax.root)))
    run_json = json.loads((failed / "run.json").read_text())
    assert run_json["failed_steps"] == ["scene, trace and read"] and not run_json["complete"]


def failed_run(fake_zemax, point):
    folder = layout.failed_folder(point, "quick", "T1", fake_zemax.root)
    return json.loads((folder / "run.json").read_text())


def test_a_detector_flux_disagreement_fails_the_run(fake_zemax, monkeypatch):
    monkeypatch.setattr(z1, "detector_flux", lambda oss, detector: {"pixel_0": 0.5})
    point = layout.GridPoint("fresnel", 97.9, 0)
    ok = z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    assert not ok and not layout.is_done(point, "quick", fake_zemax.root)
    assert any("detector counted" in step for step in failed_run(fake_zemax, point)["failed_steps"])


def test_an_unclosed_energy_budget_fails_the_run(fake_zemax, monkeypatch):
    original = z1.read_zrd

    def short(open_results, setup, **kwargs):
        summary = original(open_results, setup, **kwargs)
        summary.fate_power_w["left_the_scene"] = 0.5  # a quarter of the power is nowhere
        return summary

    monkeypatch.setattr(z1, "read_zrd", short)
    point = layout.GridPoint("fresnel", 97.9, 0)
    assert not z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    assert any("budget" in step for step in failed_run(fake_zemax, point)["failed_steps"])


def test_light_coming_back_through_the_detector_fails_the_run(fake_zemax, monkeypatch):
    original = z1.read_zrd

    def downward(open_results, setup, **kwargs):
        summary = original(open_results, setup, **kwargs)
        summary.detector_hits_downward = 5
        return summary

    monkeypatch.setattr(z1, "read_zrd", downward)
    point = layout.GridPoint("no_fresnel", 97.9, 0)
    assert not z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    assert any("N <= 0" in step for step in failed_run(fake_zemax, point)["failed_steps"])


def test_meta_records_what_compare_sample_needs(fake_zemax):
    point = layout.GridPoint("fresnel", 97.9, 0)
    z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    meta = json.loads(
        (layout.run_folder(point, "quick", fake_zemax.root) / "meta.json").read_text()
    )
    assert meta["object_numbers"]["detector"] == 4 and meta["object_numbers"]["coverslip"] == 2
    assert meta["water_index"] == pytest.approx(1.33588)
    assert meta["coverslip"]["index"] == pytest.approx(1.52016)
    assert meta["energy_budget"]["unaccounted"] == pytest.approx(0.0)


def test_the_full_grid_projection_scales_from_the_runs_made():
    measured = [
        {
            "mode": mode,
            "scattering_length_um": 97.9,
            "depth_um": 400,
            "rays": 1000,
            "seconds": 10.0,
            "zrd_bytes": 1_000_000,
            "segments_per_ray": 20.0,
        }
        for mode in ("fresnel", "no_fresnel")
    ]
    projection = z1.project_full_grid(measured)
    # 500 times the rays; l_s 97.9 gives x1, 73.43 gives x1.33, 48.95 gives x2: 7 depths each
    expected_runs = 2 * 7 * (1 + 97.9 / 73.43 + 2)
    assert projection["hours"] == pytest.approx(expected_runs * 500 * 10.0 / 3600.0)
    assert projection["runs"] == 42
    assert projection["zrd_largest_gb"] == pytest.approx(2 * 500 * 1_000_000 / 1e9)
    assert z1.project_full_grid([]) is None


def test_rays_that_reach_the_intersection_cap_are_recorded_not_fatal(fake_zemax, monkeypatch):
    original = z1.read_zrd

    def truncated(open_results, setup, **kwargs):
        assert setup.max_segments == 4000  # the cap as read back, not the value asked for
        summary = original(open_results, setup, **kwargs)
        summary.rays_truncated = 50
        summary.fate_power_w["left_the_scene"] -= 0.05
        summary.fate_power_w["truncated_at_segment_limit"] = 0.05
        return summary

    monkeypatch.setattr(z1, "read_zrd", truncated)
    point = layout.GridPoint("fresnel", 48.95, 1000)
    assert z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    folder = layout.run_folder(point, "quick", fake_zemax.root)
    meta = json.loads((folder / "meta.json").read_text())
    assert meta["truncation"]["cap"] == 4000
    assert meta["truncation"]["fraction_of_rays"] == pytest.approx(0.05)
    assert meta["truncation"]["power_fraction_of_emitted"] == pytest.approx(0.05)
    run_json = json.loads((folder / "run.json").read_text())
    assert any("reached the cap" in warning for warning in run_json["warnings"])


def test_the_index_check_gives_the_nd_seeds_and_drops_the_coverslip_when_get_index_works(
    fake_zemax, monkeypatch
):
    seeds = {
        "coverslip": {"index": 1.5201597},
        "model:1.335": {"nd": 1.33282, "index": 1.335},
    }
    monkeypatch.setattr(z1, "snell_overrides", lambda zos, run, work, targets: dict(seeds))
    working = {"index": 1.52016, "index_by_get_index": 1.52016, "get_index_errors": []}
    monkeypatch.setattr("phantom_tools.zemax.snell_index.measure", lambda *a, **k: working)
    found = z1.run_index_check(fake_zemax.zos, fake_zemax.oss, options())
    assert found == {"model:1.335": seeds["model:1.335"]}  # GetIndex reads the coverslip itself

    broken = {"index": 1.52016, "index_by_get_index": None, "get_index_errors": ["no"]}
    monkeypatch.setattr("phantom_tools.zemax.snell_index.measure", lambda *a, **k: broken)
    assert z1.run_index_check(fake_zemax.zos, fake_zemax.oss, options()) == seeds

    def fails(*args):
        raise RuntimeError("no ZRD")

    monkeypatch.setattr(z1, "snell_overrides", fails)
    assert z1.run_index_check(fake_zemax.zos, fake_zemax.oss, options()) is None  # no way to verify
    monkeypatch.setattr("phantom_tools.zemax.snell_index.measure", lambda *a, **k: working)
    assert z1.run_index_check(fake_zemax.zos, fake_zemax.oss, options()) == {}  # GetIndex is enough


def test_light_leaving_into_air_fails_the_run_when_the_faces_should_absorb(fake_zemax):
    # the fake's budget has 0.75 of the power leaving the scene
    point = layout.GridPoint("fresnel", 97.9, 0)
    assert not z1.run_point(
        fake_zemax.zos,
        fake_zemax.oss,
        options("--tissue-top-face", "2"),
        point,
        "quick",
        RAYS,
        "T1",
        fake_zemax.root,
    )
    assert any(
        "did not take effect" in step for step in failed_run(fake_zemax, point)["failed_steps"]
    )
    # without the faces being set (an air cube) it is just the budget
    assert z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T2", fake_zemax.root
    )
