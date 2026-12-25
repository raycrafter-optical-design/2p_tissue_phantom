"""Z3 with the paper's 5 x 5 mm square photocathode (``--cathode square``, #111): the geometry, the
scene, the plan and the comparison, on synthetic data (no Zemax). The round one must not change."""

import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from phantom_tools.zemax import compare_z3, z3_geometry, z3_layout, z3_scene, z3_sequence
from phantom_tools.zemax import scatter_scene as scene
from phantom_tools.zemax import z3_end_to_end as script
from phantom_tools.zemax.z3_sequence import RayPath, Surface, follow

ROUND = z3_layout.load_geometry()
SQUARE = z3_layout.load_geometry(z3_layout.SQUARE_GEOMETRY_FILE)
LAYOUTS = ["optimised", "lens_2_only", "lens_1_only", "no_lenses"]


def options_for(*arguments):
    return script.build_parser().parse_args(list(arguments))


# --- the geometry ----------------------------------------------------------------------------------


def without_names(geometry: dict) -> dict:
    """The configurations without the design names (#110 renumbered them; nothing else moved)."""
    return {
        key: {name: value for name, value in entry.items() if name != "design"}
        for key, entry in geometry["configurations"].items()
    }


def test_the_default_geometry_is_still_the_one_zemax_traced():
    """Built again from today's designs, the round geometry is the committed geometry.json."""
    built = json.loads(json.dumps(z3_geometry.build_geometry()))
    assert without_names(built) == without_names(ROUND)
    for key in ("frame", "water_index", "coverslip_index", "refocus_mm_per_mm_depth"):
        assert built[key] == ROUND[key]


def test_the_committed_square_geometry_is_todays_designs():
    built = json.loads(json.dumps(z3_geometry.build_geometry("square")))
    assert built["configurations"] == SQUARE["configurations"]


def test_only_the_photocathode_differs_and_it_is_5_by_5_mm():
    assert list(SQUARE["configurations"]) == LAYOUTS  # not HC125
    for name in LAYOUTS:
        square, disc = SQUARE["configurations"][name], ROUND["configurations"][name]
        assert square["lenses"] == disc["lenses"]
        assert square["surfaces"][:-1] == disc["surfaces"][:-1]
        assert square["places"] == disc["places"]
        cathode = square["photocathode"]
        assert cathode == {
            "z_mm": disc["photocathode"]["z_mm"], "width_mm": 5.0, "height_mm": 5.0
        }  # fmt: skip
        opening = square["surfaces"][-1]
        assert (opening["half_width_mm"], opening["half_height_mm"]) == (2.5, 2.5)
        assert opening["semi_aperture_mm"] is None


def test_a_leftover_diameter_does_not_make_a_rectangle_round():
    """The square designs still carry an earlier round detector's diameter in RayCrafter."""
    from raycrafter.core.state import Detector, DetectorShape

    detector = Detector(DetectorShape.RECTANGLE, diameter_mm=10.0, width_mm=5.0, height_mm=4.0)
    surface, cathode = z3_geometry._detector(detector, 20.0)
    assert (surface["half_width_mm"], surface["half_height_mm"]) == (2.5, 2.0)
    assert surface["semi_aperture_mm"] is None and "diameter_mm" not in cathode


# --- the test on the paths ---------------------------------------------------------------------------


def test_the_square_opening_is_raycrafters():
    """Known values: a corner beyond the Ø5 disc is inside, a side is not crossed, and x is width."""
    from raycrafter.core.detector import contains
    from raycrafter.core.state import Detector, DetectorShape

    opening = Surface.from_dict(SQUARE["configurations"]["optimised"]["surfaces"][-1])
    detector = Detector(DetectorShape.RECTANGLE, width_mm=5.0, height_mm=5.0)
    points = [(0, 0), (2.4, 2.4), (-2.4, 2.4), (2.6, 0), (0, -2.6), (2.5, -2.5), (3, 3)]
    ours = [z3_sequence._inside(opening, x, y) for x, y in points]
    assert ours == [True, True, True, False, False, True, False]
    assert ours == contains(detector, *np.array(points, dtype=float).T).tolist()
    wide = Surface("plane", 0.0, None, None, half_width_mm=3.0, half_height_mm=1.0)
    assert z3_sequence._inside(wide, 2.0, 0.0) and not z3_sequence._inside(wide, 0.0, 2.0)


def path_to(x, y, end_z):
    """A ray straight up at (x, y): the front face at 1 mm, then ending at ``end_z``."""
    rows = np.array([(x, y, z, 0.0, 0.0, 1.0, 1.0) for z in (1.0, end_z)], dtype=float)
    return RayPath(*rows.T)


def test_rays_end_on_the_square_or_on_the_plane_behind_it():
    surfaces = [
        Surface("face", 1.0, None, 9.0, "front"),
        Surface("plane", 20.0, None, None, "image plane"),
        Surface("plane", 20.0, None, None, "detector", 2.5, 2.5),
    ]
    behind = 20.0 + z3_layout.BACKSTOP_GAP_MM
    assert follow(path_to(2.4, -2.4, 20.0), surfaces).progress == 3
    assert follow(path_to(2.6, 0.0, behind), surfaces).progress == 2


def test_zemaxs_square_detector_is_compared_ray_by_ray():
    rays = np.array([1, 1, 2, 2, 3, 3, 4])
    objects = np.array([5, 9, 5, 10, 5, 9, 9])  # the detector is object 9, the plane behind it 10
    # in the square; beside it; in the image plane but Zemax says on it; stopped before (not judged)
    found = z3_sequence.square_detector_check(rays, objects, np.array([3, 2, 2, 1]), 3, 9)
    assert found == {
        "rays_in_the_square": 1,
        "in_the_square_but_not_on_the_detector_object": 0,
        "on_the_detector_object_but_not_in_the_square": 1,
    }
    wrong = z3_sequence.square_detector_check(rays, objects, np.array([2, 3, 1, 1]), 3, 9)
    assert wrong["in_the_square_but_not_on_the_detector_object"] == 1


class Recorder:
    def __init__(self):
        self.warnings = []

    def warn(self, message):
        self.warnings.append(message)

    def fatal(self, message):
        raise RuntimeError(message)


def square_meta(differing=0, flux=0.13):
    places = {"OBA": 0.18, "Image plane": 0.18, "Detector": 0.13}
    return {
        "places": {key: {"fraction_of_emitted": value} for key, value in places.items()},
        "source_power_w": 1.0,
        "rays_launched": 500_000,
        "photocathode_detector_flux_w": {"pixel_0": flux},
        "square_detector_check": {
            "rays_in_the_square": 65_000,
            "in_the_square_but_not_on_the_detector_object": differing,
            "on_the_detector_object_but_not_in_the_square": 0,
        },
        "zrd": {"filter": "H5|H6", "segments_with_errors": 0, "power_of_rays_with_errors_w": 0.0,
                "rays_at_intersection_cap": 0},
    }  # fmt: skip


def test_check_run_with_the_square():
    run = Recorder()
    script.check_run(run, square_meta())  # less flux than the image plane: it is the square's own
    assert not run.warnings
    script.check_run(run, square_meta(differing=3))  # a few rays at the edge
    assert len(run.warnings) == 1
    with pytest.raises(RuntimeError, match="disagree for 500 rays"):
        script.check_run(Recorder(), square_meta(differing=500))
    with pytest.raises(RuntimeError, match="the photocathode counted"):
        script.check_run(Recorder(), square_meta(flux=0.12))


# --- the scene ---------------------------------------------------------------------------------------


def built_objects(monkeypatch, geometry, name):
    """Every object ``build_scene`` makes: (type, z, comment, parameters), with the editor calls
    of ``scatter_scene`` recorded instead of made."""
    rows = {}

    def make_row(zos, oss, number, kind):
        rows[number] = SimpleNamespace(kind=kind, Material="", parameters=None)
        return rows[number]

    def place(row, x, y, z, inside_of, comment):
        row.position, row.comment = (x, y, z), comment

    def set_parameters(zos, run, row, wanted):
        row.parameters = [value for _names, value, _column, _kind in wanted]
        return row.parameters

    for function, stand_in in (("make_row", make_row), ("place", place),
                               ("set_parameters", set_parameters)):  # fmt: skip
        monkeypatch.setattr(scene, function, stand_in)
    for function in ("set_system", "set_hg_scatter", "set_source", "set_model_glass"):
        monkeypatch.setattr(scene, function, lambda *a, **k: {})
    for function in ("set_tissue_faces", "check_index", "clear_to_rows"):
        monkeypatch.setattr(scene, function, lambda *a, **k: [])
    monkeypatch.setattr(scene, "read_index", lambda *a: geometry["coverslip_index"])
    oss = SimpleNamespace(new=lambda saveifneeded: None, make_nonsequential=lambda: None,
                          update_status=lambda: None)  # fmt: skip
    configuration = geometry["configurations"][name]
    description = z3_scene.build_scene(
        None, SimpleNamespace(oss=oss), geometry=geometry, configuration=configuration,
        depth_um=0, ray_count=1000,
    )  # fmt: skip
    assert sorted(rows) == list(range(1, z3_scene.object_count(configuration) + 1))
    objects = [(r.kind, r.position, r.comment, r.parameters, r.Material) for r in rows.values()]
    return objects, description


@pytest.mark.parametrize("name", LAYOUTS)
def test_the_square_scene_is_the_round_one_with_another_detector(monkeypatch, name):
    disc, disc_description = built_objects(monkeypatch, ROUND, name)
    square, description = built_objects(monkeypatch, SQUARE, name)
    image_z = ROUND["configurations"][name]["photocathode"]["z_mm"]
    # the round scene, as it has always been: one absorbing plane 1000 mm wide, the last object
    kind, position, _comment, parameters, material = disc[-1]
    assert (kind, material) == ("DetectorRectangle", "ABSORB")
    assert position == (0.0, 0.0, image_z) and parameters == [500.0, 500.0, 1, 1]
    assert "backstop" not in disc_description
    # the square one: the same up to there, then the 5 x 5 mm detector, then the plane behind it
    assert square[: len(disc) - 1] == disc[:-1] and len(square) == len(disc) + 1
    detector, plane = square[-2:]
    assert detector[1] == (0.0, 0.0, image_z) and detector[3] == [2.5, 2.5, 1, 1]
    assert plane[1] == (0.0, 0.0, image_z + 1.0) and plane[3] == [500.0, 500.0, 1, 1]
    assert detector[4] == plane[4] == "ABSORB"
    number = z3_scene.photocathode_object(SQUARE["configurations"][name])
    assert description["photocathode"]["object"] == number == len(square) - 1


def test_a_square_run_from_scene_to_meta(tmp_path, monkeypatch):
    """``trace_and_read`` with OpticStudio's part replaced: the square object is the one read and
    checked, and the run records the photocathode and prints RayCrafter's square values."""
    from phantom_tools.zemax.zemax_session import Run

    configuration = SQUARE["configurations"]["no_lenses"]
    detector = z3_scene.photocathode_object(configuration)
    count = len(configuration["surfaces"])
    # of 10 rays launched: one in the square, one beside it on the plane behind, one lost early
    found = {
        "reader": "block",
        "counts": {"rays_read": 3, "segments_read": 6, "segments_with_errors": 0,
                   "power_of_rays_with_errors_w": 0.0},
        "ray_counts": np.array([2, 2, 2]),
        "rays": {"ray_number": np.array([1, 2, 3]), "progress": np.array([count, count - 1, 5]),
                 "power_w": np.full(3, 0.1)},
        "segments": {"ray_number": np.array([1, 1, 2, 2, 3, 3]),
                     "hit_object": np.array([5, detector, 5, detector + 1, 5, detector])},
    }  # fmt: skip
    description = {"system": {"trace_cap": 4000}, "water": {"gap_mm": 2.0}}
    read_from = []

    def flux(oss, number):
        read_from.append(number)
        return {"pixel_0": 0.2}

    source = SimpleNamespace(open=None, close=lambda: None)
    monkeypatch.setattr(script.z3_scene, "build_scene", lambda *a, **k: dict(description))
    monkeypatch.setattr(script.scene, "describe_scene", lambda *a: [])
    monkeypatch.setattr(script.scene, "save_scene", lambda oss, path: path.write_text("scene"))
    trace = {"zrd_path": str(tmp_path / "a.ZRD"), "tool_settings": {}}
    monkeypatch.setattr(script, "trace_scene", lambda *a, **k: dict(trace))
    monkeypatch.setattr(script, "detector_flux", flux)
    monkeypatch.setattr(script, "ZrdSource", lambda *a: source)
    monkeypatch.setattr(script, "read_rays", lambda *a: found)
    options = options_for("--cathode", "square", "--configs", "no_lenses", "--depths", "0")
    point = script.plan(options)[0][0]
    output = tmp_path / "output"
    output.mkdir()
    run = Run(None, SimpleNamespace(), output, {})
    meta = script.trace_and_read(None, run, options, point, 10, SQUARE, tmp_path)
    script.print_point(meta)
    assert read_from == [detector]
    assert meta["photocathode"] == "square"
    assert meta["square_detector_check"]["rays_in_the_square"] == 1
    assert meta["places"]["Detector"]["fraction_of_emitted"] == pytest.approx(0.1)
    assert meta["places"]["Image plane"]["fraction_of_emitted"] == pytest.approx(0.2)
    expected = script.raycrafter_reference("no_lenses", 0, "square")
    assert expected and meta["raycrafter_no_fresnel_fraction_of_emitted"] == expected
    assert json.loads((output / "meta.json").read_text())["photocathode"] == "square"


# --- the plan ----------------------------------------------------------------------------------------


def test_the_square_plan_has_sets_of_its_own():
    points, run_set, rays = script.plan(options_for("--cathode", "square"))
    assert (run_set, rays, len(points)) == ("full_square", 500_000, 24)
    assert list(dict.fromkeys(point.configuration for point in points)) == LAYOUTS
    assert script.plan(options_for("--cathode", "square", "--configs", "all"))[0] == points
    assert script.plan(options_for("--cathode", "square", "--quick"))[1] == "quick_square"
    both = options_for("--cathode", "square", "--scattering-length", "50")
    assert script.plan(both)[1] == "full_square_ls50"
    names = {"full": "round", "quick": "round", "full_ls50": "round", "rays1000_square": "square",
             "full_square": "square", "full_square_ls50": "square"}  # fmt: skip
    assert {name: z3_layout.cathode_of_set(name) for name in names} == names
    settings = script.settings_of(options_for("--cathode", "square"), points[0], rays)
    assert settings["cathode"] == "square"
    assert settings["point"]["design"] == "0 Optimised (paper)"


def test_the_default_plan_is_unchanged():
    points, run_set, _rays = script.plan(options_for())
    assert run_set == "full" and len(points) == 12
    assert len(script.plan(options_for("--configs", "all"))[0]) == 30
    settings = script.settings_of(options_for(), points[0], 10)
    assert settings["point"]["design"] == "13 Optimised, Ø5 disc cathode (sensitivity)"


def test_hc125_is_refused_with_the_square(capsys):
    with pytest.raises(SystemExit):
        script.main(["--cathode", "square", "--configs", "hc125", "--list"])
    assert "hc125 has no square photocathode" in capsys.readouterr().err


def test_a_geometry_with_the_other_photocathode_is_refused(monkeypatch, capsys):
    monkeypatch.setattr(script.layout, "is_done", lambda *a, **k: False)
    monkeypatch.setattr(script, "connect", lambda: pytest.fail("it must stop before Zemax"))
    with pytest.raises(SystemExit):
        script.main(["--cathode", "square", "--geometry", str(z3_layout.GEOMETRY_FILE)])
    assert "does not have the square photocathode" in capsys.readouterr().err


def list_lines(capsys, monkeypatch, *arguments):
    monkeypatch.setattr(script.layout, "is_done", lambda *a, **k: False)
    assert script.main([*arguments, "--list"]) == 0
    return capsys.readouterr().out.splitlines()


def test_list_prints_the_square_plan(capsys, monkeypatch):
    """The last line is the one RUN_ZEMAX_SCATTERING.md tells the user to look for."""
    lines = list_lines(capsys, monkeypatch, "--cathode", "square")
    assert lines[0].startswith("Set 'full_square': 500000 rays per run, 24 runs, l_s 97.9 µm")
    assert "5 x 5 mm square" in lines[2] and len(lines) == 3 + 24 + 1
    assert lines[-1] == "24 of 24 runs to do."
    guide = (z3_layout.REPOSITORY_ROOT / "RUN_ZEMAX_SCATTERING.md").read_text(encoding="utf-8")
    assert "24 of 24 runs to do." in guide


def test_list_without_the_option_does_not_mention_it(capsys, monkeypatch):
    lines = list_lines(capsys, monkeypatch)
    assert len(lines) == 2 + 12 + 1 and lines[-1] == "12 of 12 runs to do."
    assert "hotocathode" not in "\n".join(lines)


# --- RayCrafter's values and the comparison ------------------------------------------------------------


def test_raycrafters_square_values():
    """All 24 points; only the detector differs from the disc's, as the same photons are traced."""
    square = json.loads(z3_layout.RAYCRAFTER_NO_FRESNEL_SQUARE.read_text())["results"]
    disc = json.loads(z3_layout.RAYCRAFTER_NO_FRESNEL.read_text())["results"]
    assert set(square) == {f"{name}/{depth}" for name in LAYOUTS for depth in z3_layout.DEPTHS_UM}
    for key, entry in square.items():
        assert entry["replicates"] == 4
        places, before = entry["places"], disc[key]["places"]
        for place in places:
            now, then = (p[place]["fraction_of_emitted"] for p in (places, before))
            if place == "Detector":
                # the square holds the Ø5 disc, and the Ø7.07 disc around it holds the square
                assert then < now <= places["Image plane"]["fraction_of_emitted"]
            else:
                assert now == then
    assert (
        script.raycrafter_reference("optimised", 0, "square")["Detector"]
        == (square["optimised/0"]["places"]["Detector"]["fraction_of_emitted"])
    )


def test_the_guides_expected_shares_are_the_files():
    """The table in RUN_ZEMAX_SCATTERING.md is RayCrafter's file, to two decimals."""
    results = json.loads(z3_layout.RAYCRAFTER_NO_FRESNEL_SQUARE.read_text())["results"]
    guide = (z3_layout.REPOSITORY_ROOT / "RUN_ZEMAX_SCATTERING.md").read_text(encoding="utf-8")
    for name in LAYOUTS:
        for depth in (0, 1000):
            places = results[f"{name}/{depth}"]["places"]
            cells = [
                f"{100 * places[place]['fraction_of_emitted']:.2f}" if place in places else "—"
                for place in script.PRINTED_PLACES
            ]
            assert f"| {name} | {depth} µm | " + " | ".join(cells) + " |" in guide


def write_square_set(folder, cathode="square", shift=0.0):
    """A small Zemax-like set at depth 0 whose shares are RayCrafter's, plus ``shift``."""
    results = json.loads(z3_layout.RAYCRAFTER_NO_FRESNEL_SQUARE.read_text())["results"]
    for name in LAYOUTS:
        places = {
            place: {"fraction_of_emitted": value["fraction_of_emitted"], "standard_error": 5e-4}
            for place, value in results[f"{name}/0"]["places"].items()
        }
        places["Detector"]["fraction_of_emitted"] += shift
        run = folder / name / "depth_0000um"
        run.mkdir(parents=True)
        meta = {"places": places, "water_top": "absorbing", "photocathode": cathode,
                "rays_launched": 500_000, "paper_curve": "Optimised"}  # fmt: skip
        (run / "meta.json").write_text(json.dumps(meta))


@pytest.mark.parametrize(
    ("shift", "cathode", "status"),
    [(0.001, "square", "PASS"), (0.02, "square", "FAIL"), (0.0, "round", "ERROR")],
)
def test_compare_a_small_square_set(tmp_path, monkeypatch, shift, cathode, status):
    monkeypatch.setattr(compare_z3, "raycrafter_side", lambda *a: pytest.fail("no Monte Carlo"))
    folder = tmp_path / "full_square"
    write_square_set(folder, cathode, shift)
    output = tmp_path / "comparison"
    code = compare_z3.main([str(folder), "--depths", "0", "--output", str(output)])
    report = json.loads((output / "comparison.json").read_text())
    assert report["status"] == status and code == compare_z3.EXIT_STATUS[status]
    assert list(report["points"]) == [f"{name}/0" for name in LAYOUTS]  # all four expected
    if status == "PASS":
        detector = report["points"]["optimised/0"]["places"]["Detector"]
        assert detector["tolerance"] >= 0.005 and math.isclose(detector["zemax"], 0.001 + (
            detector["raycrafter"]))  # fmt: skip


def test_a_round_set_is_not_compared_with_the_square():
    point = {"meta": {"water_top": "absorbing"}, "places": {}}  # as before #111: no photocathode
    report = compare_z3.compare_set(
        {("optimised", 0): point}, {"results": {}}, [("optimised", 0)], "square"
    )
    assert report["points"]["optimised/0"]["error"] == "not run with the square photocathode"
