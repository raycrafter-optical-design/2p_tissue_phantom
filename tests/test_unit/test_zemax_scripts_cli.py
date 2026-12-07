"""Argument parsing, ``--list`` and probe selection of the two Zemax scripts (no Zemax needed)."""

import pytest

from phantom_tools.zemax import scatter_layout as layout
from phantom_tools.zemax import z0_capability_check as z0
from phantom_tools.zemax import z1_sample_monte_carlo as z1


def parse(*arguments):
    return z1.build_parser().parse_args(list(arguments))


def test_z1_defaults_are_the_full_grid():
    points, run_set, rays = z1.plan(parse())
    assert (len(points), run_set, rays) == (42, "full", 500_000)


def test_z1_quick_is_short():
    points, run_set, rays = z1.plan(parse("--quick"))
    assert run_set == "quick" and rays == layout.QUICK_RAY_COUNT
    assert {p.depth_um for p in points} == {0, 400}
    assert {p.scattering_length_um for p in points} == {97.90}
    assert len(points) == 4  # two modes


def test_z1_selection_options():
    points, run_set, rays = z1.plan(
        parse("--mode", "no_fresnel", "--ls", "48.95,73.43", "--depths", "0,100", "--rays", "1000")
    )
    assert len(points) == 4 and {p.mode for p in points} == {"no_fresnel"}
    assert (run_set, rays) == ("rays1000", 1000)
    with pytest.raises(SystemExit):
        parse("--mode", "splitting_off")


def test_z1_zrd_filter_text():
    assert z1.zrd_filter_text(parse()) is None
    assert z1.zrd_filter_text(parse("--zrd-filter", "hits")) == "H4"
    assert z1.zrd_filter_text(parse("--zrd-filter", "B1&H{detector}")) == "B1&H4"


def test_z1_hg_parameter_option():
    assert z1.parse_hg_parameters(None) is None
    assert z1.parse_hg_parameters("0=1.0,1=0.9254") == {0: 1.0, 1: 0.9254}


def test_z1_list_needs_no_zemax_and_shows_done_runs(tmp_path, capsys):
    options = parse("--quick", "--list")
    point = layout.GridPoint("fresnel", 97.9, 0)
    folder = layout.run_folder(point, "quick", tmp_path)
    folder.mkdir(parents=True)
    (folder / "run.json").write_text("{}")
    todo = z1.list_plan(options, root=tmp_path)
    text = capsys.readouterr().out
    assert todo == 3
    assert "done (use --overwrite to redo)" in text and "3 of 4 runs to do" in text


def test_z1_main_list_returns_without_connecting(capsys):
    assert z1.main(["--quick", "--list"]) == 0
    assert "Set 'quick'" in capsys.readouterr().out


def test_z0_probe_selection_and_list(capsys):
    assert z0.selected_steps(None) == list(z0.STEPS)
    assert z0.selected_steps("zrd_reader,application") == ["application", "zrd_reader"]
    with pytest.raises(SystemExit, match="unknown probe"):
        z0.selected_steps("nonsense")
    assert z0.main(["--list"]) == 0
    assert "volume_physics" in capsys.readouterr().out


def test_z0_covers_every_capability_the_issue_names():
    assert {
        "application",
        "volume_physics",
        "sources",
        "batch_trace",
        "zrd_reader",
        "scene_trial",
    } <= set(z0.STEPS)


def test_z0_summary_reads_findings():
    findings = {
        "application": {"ok": True, "value": {"licence_edition": "PremiumEdition"}},
        "nsc_objects": {"ok": True, "value": {}},
        "batch_trace": {"ok": True, "value": {"x_agrees": True}},
        "sources": {
            "ok": True,
            "value": {"SourceVolumeRectangular": {"sampling": {"Sobol": {"accepted": True}}}},
        },
        "zrd_reader": {"ok": False, "error": "boom"},
    }
    summary = z0.summary_of(findings)
    assert summary["licence_edition"] == "PremiumEdition"
    assert summary["nsc_available"] and summary["batch_ray_trace_direct_unpol_ok"]
    assert summary["sobol_accepted_on_volume_source"] is True
    assert summary["failed_probes"] == ["zrd_reader"]
