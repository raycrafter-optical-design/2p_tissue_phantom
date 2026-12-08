"""The virtual-objective DLL run (issue #5): its plan and checks, on synthetic rays (no Zemax)."""

import math

import pytest

from phantom_tools.zemax import objective_dll_plan as plan
from phantom_tools.zemax import objective_dll_reference as script


def aplanatic_rays(spec, heights, scale=1.0):
    """Rays at the image of an exact sine-condition lens (``scale`` != 1 breaks it)."""
    radius = spec.back_aperture_diameter_mm / 2
    rays = []
    for py in heights:
        sin_theta = scale * py * radius / (spec.focal_length_mm * spec.immersion_index)
        rays.append(
            {
                "py": py,
                "Y": 0.0,
                "L": 0.0,
                "M": -sin_theta,  # converging towards the axis
                "N": math.sqrt(1 - sin_theta**2),
                "ErrorCode": 0,
            }
        )
    return rays


def test_objectives_match_the_patent_values_and_the_catalogue():
    # RayCrafter's catalogue (tests/test_unit/test_lenscatalog.py) holds the same f and NA.
    found = {spec.key: spec for spec in plan.all_objectives()}

    def values(key):
        return (found[key].focal_length_mm, found[key].numerical_aperture)

    assert values("olympus_xlumplfln20xw") == (9.005, 0.94)
    assert values("nikon_cfi75_lwd16xw") == (12.5, 0.8)
    assert values("olympus_lumplfln40xw") == (4.5, 0.8)
    assert found["nikon_cfi75_lwd16xw"].immersion_index == 1.33306
    datasheet = found["olympus_xlumplfln20xw_datasheet_na1"]
    assert (datasheet.focal_length_mm, datasheet.numerical_aperture) == (9.0, 1.0)


def test_derived_values_against_known_numbers():
    nikon = plan.load_objective("nikon_cfi75_lwd16xw")
    assert nikon.back_aperture_diameter_mm == pytest.approx(20.0)  # 2 f NA, the README's O20.0
    olympus40 = plan.load_objective("olympus_lumplfln40xw")
    assert olympus40.back_aperture_diameter_mm == pytest.approx(7.2)  # Edmund's O7.20 mm
    assert olympus40.surface_radius_mm == pytest.approx(1.33304 * 4.5)
    assert olympus40.max_field_angle_deg == pytest.approx(math.degrees(math.atan(0.33 / 4.5)))
    assert olympus40.field_angles_deg[0] == 0.0 and len(olympus40.field_angles_deg) == 5


def test_sample_file_geometry():
    # The DLL author's sample: f 1.8, n 1.515, ENPD 5.04 (NA 1.4), radius 2.727 = n f.
    spec = plan.ObjectiveSpec("sample", "sample", 1.8, 1.4, 1.515, 0.1, "", "")
    assert spec.back_aperture_diameter_mm == pytest.approx(5.04)
    assert spec.surface_radius_mm == pytest.approx(2.727)


def test_sine_condition_passes_for_an_aplanatic_lens():
    spec = plan.load_objective("olympus_xlumplfln20xw")
    rows = plan.sine_condition_rows(spec, aplanatic_rays(spec, plan.PUPIL_HEIGHTS))
    verdict = plan.sine_condition_verdict(rows)
    assert verdict["ok"], verdict["problems"]
    assert verdict["edge_ray_na"] == pytest.approx(0.94)
    assert verdict["max_relative_residual"] < 1e-12


def test_sine_condition_fails_for_a_tangent_lens_and_ray_errors():
    spec = plan.load_objective("nikon_cfi75_lwd16xw")
    radius = spec.back_aperture_diameter_mm / 2
    tangent = []
    for py in plan.PUPIL_HEIGHTS:  # h = f n tan(theta): a paraxial lens in the same medium
        theta = math.atan(py * radius / (spec.focal_length_mm * spec.immersion_index))
        tangent.append({"py": py, "Y": 0.0, "L": 0.0, "M": -math.sin(theta), "N": math.cos(theta)})
    verdict = plan.sine_condition_verdict(plan.sine_condition_rows(spec, tangent))
    assert not verdict["ok"] and verdict["max_relative_residual"] > 0.1
    broken = aplanatic_rays(spec, plan.PUPIL_HEIGHTS)
    broken[-1]["ErrorCode"] = 7
    assert (
        "ray errors"
        in plan.sine_condition_verdict(plan.sine_condition_rows(spec, broken))["problems"][0]
    )


def test_sine_condition_uses_measured_heights_and_checks_the_focus():
    spec = plan.load_objective("olympus_lumplfln40xw")
    rays = aplanatic_rays(spec, [0.0, 0.5, 1.0], scale=1.001)  # angles 0.1 % too big
    radius = spec.back_aperture_diameter_mm / 2
    stop = [{"Y": py * radius * 1.001} for py in (0.0, 0.5, 1.0)]  # ... and heights too
    assert plan.sine_condition_verdict(plan.sine_condition_rows(spec, rays, stop))["ok"]
    assert not plan.sine_condition_verdict(plan.sine_condition_rows(spec, rays))["ok"]
    rays = aplanatic_rays(spec, [0.0, 1.0])
    rays[1]["Y"] = 1e-3
    verdict = plan.sine_condition_verdict(plan.sine_condition_rows(spec, rays))
    assert any("misses the focus" in problem for problem in verdict["problems"])


def test_choose_dll():
    listed = ["Binary_1.dll", "ImmersionObjective.dll", "us_itera.dll"]
    assert plan.choose_dll(listed) == "ImmersionObjective.dll"
    assert plan.choose_dll(["immersionobjective.DLL"]) == "immersionobjective.DLL"
    assert plan.choose_dll(["ImmersionOL_v2.dll", "x.dll"]) == "ImmersionOL_v2.dll"
    assert plan.choose_dll(["Immersion_a.dll", "Immersion_b.dll"]) is None  # ambiguous
    assert plan.choose_dll(["x.dll"]) is None
    assert plan.choose_dll(listed, "us_itera.dll") == "us_itera.dll"
    assert plan.choose_dll(listed, "missing.dll") is None
    text = plan.dll_problem(["Immersion_a.dll"], "C:\\Users\\x\\Documents\\Zemax", None)
    assert "DLL\\Surfaces" in text and "--dll" in text


def test_parameter_columns_by_name_and_fallback():
    # The names in ImmersionObjective.dll, in its order.
    headers = {1: "Objective lens focal length", 2: "Immersion medium refractive index", 3: "Par 3"}
    assert plan.parameter_columns(headers) == ({"focal_length": 1, "index": 2}, "by name")
    swapped = {1: "Immersion medium refractive index", 2: "Objective lens focal length"}
    assert plan.parameter_columns(swapped)[0] == {"focal_length": 2, "index": 1}
    assert plan.parameter_columns({1: "Par 1", 2: "Par 2"}) == (
        plan.SAMPLE_FILE_COLUMNS,
        "sample file order",
    )


def test_hexapolar_pupil_and_footprint_extent():
    px, py = plan.hexapolar_pupil(3)
    assert len(px) == 1 + 6 + 12 + 18
    assert max(math.hypot(x, y) for x, y in zip(px, py)) == pytest.approx(1.0)
    rows = [
        {"X": 0.0, "Y": 2.0, "ErrorCode": 0, "vignetteCode": 0},
        {"X": 3.0, "Y": 4.0, "ErrorCode": 0, "vignetteCode": 0},
        {"X": 9.0, "Y": 9.0, "ErrorCode": 0, "vignetteCode": 2},
    ]
    extent = plan.footprint_extent(rows)
    assert extent["max_radius_mm"] == pytest.approx(5.0) and extent["vignetted"] == 1


def test_selection_and_list_need_no_zemax(capsys):
    assert [s.key for s in plan.select_objectives("nikon_cfi75_lwd16xw")] == ["nikon_cfi75_lwd16xw"]
    with pytest.raises(SystemExit, match="unknown objective"):
        plan.select_objectives("nonsense")
    assert plan.select_media("immersion") == ["immersion"]
    with pytest.raises(SystemExit, match="unknown medium"):
        plan.select_media("oil")
    assert script.main(["--list"]) == 0
    text = capsys.readouterr().out
    assert "ImmersionObjective.dll" in text and "olympus_lumplfln40xw" in text
    assert "back aperture 20.0000 mm" in text  # the Nikon


def fake_zemax(dlls=("ImmersionObjective.dll",)):
    """A stand-in for ZOSPy's connection that accepts every call the script makes."""
    from unittest import mock

    zos, oss = mock.MagicMock(), mock.MagicMock()
    surface = oss.LDE.GetSurfaceAt.return_value
    surface.GetSurfaceTypeSettings.return_value.GetFileNames.return_value = list(dlls)
    surface.TypeName = "User Defined"
    surface.CurrentTypeSettings.Filename = "ImmersionObjective.dll"
    headers = {"Par1": "Objective lens focal length", "Par2": "Immersion medium refractive index"}
    zos.ZOSAPI.Editors.LDE.SurfaceColumn.Par1 = "Par1"
    zos.ZOSAPI.Editors.LDE.SurfaceColumn.Par2 = "Par2"

    def cell(column):
        found = mock.MagicMock()
        found.Header = headers.get(column, f"{column}")
        found.DoubleValue = 1.0
        return found

    surface.GetSurfaceCell.side_effect = cell
    oss.MFE.GetOperandValue.return_value = 1.0
    oss.LDE.NumberOfSurfaces = 4
    return zos, oss


def test_one_system_runs_end_to_end_on_a_fake_zemax(tmp_path, monkeypatch):
    zos, oss = fake_zemax()
    spec = plan.load_objective("olympus_lumplfln40xw")

    def fake_trace(run, hx, hy, px, py, surface):
        rays = aplanatic_rays(spec, py)
        for ray, x, y, field_x, field_y in zip(rays, px, py, hx, hy):
            ray.update(hx=field_x, hy=field_y, px=x, X=0.0, Z=0.0, opd=0.0, vignetteCode=0)
            if surface != "Image":
                ray["Y"] = y * spec.back_aperture_diameter_mm / 2
        return rays

    monkeypatch.setattr(script, "trace", fake_trace)
    monkeypatch.setattr(script, "run_analysis", lambda run, relative, name, values: None)
    run = script.Run(zos, oss, tmp_path, {})
    summary = script.one_system(run, spec, "sample_air", "ImmersionObjective.dll", tmp_path)
    assert summary["sine_condition"]["ok"], summary["sine_condition"]
    assert summary["readback"]["dll"]["parameter_columns_found"] == "by name"
    assert (tmp_path / "olympus_lumplfln40xw/sample_air/sine_condition.csv").is_file()
    assert (tmp_path / "olympus_lumplfln40xw/sample_air/footprint_stop.csv").is_file()
    assert (tmp_path / "olympus_lumplfln40xw/sample_air/summary.json").is_file()
    assert [step for step in run.failed if "system.zmx" not in step] == []


def test_a_missing_dll_stops_with_what_to_check(tmp_path):
    zos, oss = fake_zemax(dlls=("us_itera.dll",))
    zos.Application.ZemaxDataDir = str(tmp_path)
    run = script.Run(zos, oss, tmp_path, {})
    with pytest.raises(script.DllNotLoaded, match="ImmersionObjective.dll"):
        script.find_dll(run, None)
