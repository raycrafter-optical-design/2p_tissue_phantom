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
        return {"detector": {"z_mm": 0.12}, "kwargs": kwargs}

    def save_scene(oss, path):
        path.write_text("scene")

    def trace_scene(zos, run, mode, zrd_path, **kwargs):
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

    def read_zrd(open_results, detector, **kwargs):
        summary = ZrdSummary(reader="properties")
        for index in range(RAYS // 4):  # a quarter of the rays reach the detector
            for name in ray_csv.COLUMN_NAMES:
                summary.columns[name].append(index + 1 if name == "ray_number" else 0.001)
            summary.columns["intensity_w"][-1] = 1.0 / RAYS
        summary.rays_read, summary.segments_read = RAYS, 20 * RAYS
        summary.detector_segments = RAYS // 4
        summary.detected_power_w = 0.25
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
    assert {p.name for p in folder.iterdir()} == {
        "rays.csv.gz",
        "meta.json",
        "scene.zmx",
        "run.json",
    }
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
    assert not (layout.set_folder("quick", fake_zemax.root) / "superseded").exists()

    z1.run_point(*args, options("--overwrite"), point, "quick", RAYS, "T3", fake_zemax.root)
    kept = layout.set_folder("quick", fake_zemax.root) / "superseded" / "T3" / point.folder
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
    failed = layout.set_folder("quick", fake_zemax.root) / "_failed" / "T1" / point.folder
    run_json = json.loads((failed / "run.json").read_text())
    assert run_json["failed_steps"] == ["scene, trace and read"] and not run_json["complete"]


def test_count_disagreements_are_warned_not_hidden(fake_zemax, monkeypatch):
    monkeypatch.setattr(z1, "detector_flux", lambda oss, detector: {"pixel_0": 0.5})
    point = layout.GridPoint("fresnel", 97.9, 0)
    z1.run_point(
        fake_zemax.zos, fake_zemax.oss, options(), point, "quick", RAYS, "T1", fake_zemax.root
    )
    run_json = json.loads(
        (layout.run_folder(point, "quick", fake_zemax.root) / "run.json").read_text()
    )
    assert any("detector counted" in warning for warning in run_json["warnings"])
