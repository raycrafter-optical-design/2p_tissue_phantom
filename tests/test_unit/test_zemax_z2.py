"""Z2 (issue #33): places from Zemax's codes, the comparison, and the Zemax script without Zemax."""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from phantom_tools.zemax import compare_sequential as compare
from phantom_tools.zemax import z2_layout as layout
from phantom_tools.zemax import z2_sequential_trace as trace

# A small design: object 0, window 1-2 (element 0), objective front 3, inside 4 (element 1, the
# objective, last surface 4), a lens 5-6 (element 2), an aperture 7 (element 3), image 8.
MANIFEST = {
    "design_key": "toy",
    "design_name": "toy design",
    "real_lenses": True,
    "escaped": 0,
    "launched": 0,
    "front_surface": 3,
    "objective_last_surface": 4,
    "image_surface": 8,
    "surfaces": [
        {"number": n, "element_index": e, "element_name": name}
        for n, e, name in [
            (0, None, None),
            (1, 0, "Window"),
            (2, 0, "Window"),
            (3, 1, "Objective"),
            (4, 1, "Objective"),
            (5, 2, "Lens"),
            (6, 2, "Lens"),
            (7, 3, "Stop"),
            (8, None, None),
        ]
    ],
    "detector": {"shape": "round", "diameter_mm": 4.0, "width_mm": 10.0, "height_mm": 10.0},
    "image_semi_aperture_mm": 5.0,
}


def test_first_stopping_surface_reads_error_code_as_a_kind_not_a_surface():
    # Zemax's batch trace: error code 2 = missed a surface, 3 = TIR, wherever that was; the
    # vignetting code is a surface, and Zemax traces on past it (an error may follow it).
    # Before 2026-12-08 the codes 2 and 3 were read as surfaces 2 and 3.
    error = np.array([0, 2, 3, 0, 2, 3, 2])
    vignette = np.array([0, 5, 7, 4, 0, 0, 0])
    error_surface = np.array([-1, 6, 8, -1, 6, 2, compare.UNKNOWN_SURFACE])
    surface, tir = compare.first_stopping_surface(error, vignette, error_surface)
    assert surface.tolist() == [compare.NOT_STOPPED, 5, 7, 4, 6, 2, compare.UNKNOWN_SURFACE]
    assert tir.tolist() == [False, False, False, False, False, True, False]
    # Without a per-surface trace an unvignetted ray with an error has no known surface, and a
    # vignetted one is placed by its vignetting code alone
    surface, _ = compare.first_stopping_surface(error, vignette)
    assert surface.tolist() == [compare.NOT_STOPPED, 5, 7, 4] + [compare.UNKNOWN_SURFACE] * 3


def test_error_surfaces_from_per_surface(tmp_path):
    path = tmp_path / layout.PER_SURFACE_NAME
    # rays 10 and 11 traced to surfaces 1 to 4; ray 11 misses surface 3 (code 2 from there on)
    np.savez(
        path,
        ray_id=np.array([10, 11]),
        surface=np.array([1, 2, 3, 4]),
        error_code=np.array([[0, 0], [0, 0], [0, 2], [0, 2]]),
    )
    found = compare.error_surfaces(path, np.array([11, 10, 12]), np.array([2, 0, 3]))
    assert found.tolist() == [3, compare.NOT_STOPPED, compare.UNKNOWN_SURFACE]
    missing = compare.error_surfaces(tmp_path / "none.npz", np.array([1, 2]), np.array([0, 2]))
    assert missing.tolist() == [compare.NOT_STOPPED, compare.UNKNOWN_SURFACE]


def test_surface_places_cover_every_place():
    surface = np.array([1, 2, 3, 4, 5, 7, 8, -1, -1, -1])
    tir = np.array([True, False, False, False, False, False, False, False, False, False])
    x = np.array([0, 0, 0, 0, 0, 0, 0, 1.0, 3.0, 6.0])
    places = compare.surface_places(surface, tir, x, np.zeros(10), MANIFEST)
    assert places.tolist() == [
        layout.TIR_IN_FRONT,
        layout.WINDOW_RIM,
        layout.OBJECTIVE_FRONT,
        layout.INSIDE_OBJECTIVE,
        layout.element_place(2, "Lens"),
        layout.element_place(3, "Stop"),
        layout.IMAGE_PLANE,
        layout.DETECTOR,  # r = 1 mm on the 4 mm disc
        layout.BESIDE_DETECTOR,  # r = 3 mm, inside the 5 mm opening
        layout.IMAGE_PLANE,  # r = 6 mm, outside the opening
    ]


def write_design(
    root: Path, raycrafter_places: list[str], zemax_surfaces: list[int], image_x: list[float]
) -> Path:
    """Synthetic inputs and Zemax output for MANIFEST, every ray launched."""
    count = len(raycrafter_places)
    inputs = layout.inputs_folder("toy", root)
    inputs.mkdir(parents=True)
    manifest = {**MANIFEST, "escaped": count, "launched": count}
    (inputs / layout.MANIFEST_NAME).write_text(json.dumps(manifest))
    ids = np.arange(count)
    zeros = np.zeros(count)
    np.savez(
        inputs / layout.RAYS_NAME,
        ray_id=ids,
        x=zeros,
        y=zeros,
        z=zeros,
        L=zeros,
        M=zeros,
        N=zeros + 1,
    )
    np.savez(
        inputs / layout.RAYCRAFTER_NAME,
        ray_id=ids,
        place=np.array(raycrafter_places),
        first_lost_surface=np.array(zemax_surfaces),
        image_x=np.array(image_x),
        image_y=zeros,
        image_L=zeros,
        image_M=zeros,
    )
    output = root / "out"
    output.mkdir()
    replies = [
        (True, n + 1, 0, max(s, 0), x, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0)
        for n, (s, x) in enumerate(zip(zemax_surfaces, image_x))
    ]
    trace.write_traced(output / layout.TRACED_NAME, ids, replies)
    return output


@pytest.mark.parametrize("wrong, verdict", [(4, "PASS"), (6, "FAIL")])
def test_compare_design_agreement_threshold(tmp_path, wrong, verdict):
    # 1000 rays: 600 at the objective front, 400 on the detector; ``wrong`` of the detector rays
    # Zemax stops at the lens instead (99.6 % agrees: PASS; 99.4 %: FAIL)
    surfaces = [3] * 600 + [5] * wrong + [-1] * (400 - wrong)
    places = [layout.OBJECTIVE_FRONT] * 600 + [layout.DETECTOR] * 400
    output = write_design(tmp_path, places, surfaces, [0.0] * 1000)
    result = compare.compare_design(layout.inputs_folder("toy", tmp_path), output)
    assert result["agreement"] == pytest.approx(1 - wrong / 1000)
    assert result["detector_difference_points"] == pytest.approx(-100 * wrong / 1000)
    assert result["verdict"] == verdict
    assert result["disagreements"] == [
        {"raycrafter": layout.DETECTOR, "zemax": layout.element_place(2, "Lens"), "rays": wrong}
    ]
    assert result["diagnostics"]["raycrafter_places_against_its_surface_trace"] < 1.0
    assert result["agreement_past_front"] == pytest.approx(1 - wrong / 400)  # 600 stop at the front
    assert result["detector_relative_difference"] == pytest.approx(-wrong / 400)


def test_compare_design_places_errors_by_per_surface_trace(tmp_path):
    # Three rays RayCrafter loses at the lens (5): Zemax vignettes the first at 5; the second
    # misses surface 5 (code 2, as Zemax gives it) and the third totally reflects there (code 3).
    # Read as surfaces, 2 and 3 would be the window rim and the objective's front.
    places = [layout.element_place(2, "Lens")] * 3
    output = write_design(tmp_path, places, [5, 5, 5], [0.0] * 3)
    replies = [
        (True, 1, 0, 5) + (0.0,) * 10,
        (True, 2, 2, 0) + (0.0,) * 10,
        (True, 3, 3, 0) + (0.0,) * 10,
    ]
    trace.write_traced(output / layout.TRACED_NAME, np.arange(3), replies)
    inputs = layout.inputs_folder("toy", tmp_path)
    result = compare.compare_design(inputs, output)
    assert result["rays_error_surface_unknown"] == 2
    assert result["disagreements"] == [
        {"raycrafter": places[0], "zemax": layout.ERROR_SURFACE_UNKNOWN, "rays": 2}
    ]
    errors = np.zeros((8, 3), int)
    errors[4:, 1] = 2  # surfaces 1 to 8: from surface 5 on
    errors[4:, 2] = 3
    np.savez(
        output / layout.PER_SURFACE_NAME,
        ray_id=np.arange(3),
        surface=np.arange(1, 9),
        error_code=errors,
    )
    result = compare.compare_design(inputs, output)
    assert result["agreement"] == 1.0 and result["rays_error_surface_unknown"] == 0


def test_compare_design_detector_share_alone_fails(tmp_path):
    # Every place a ray is lost at agrees with the lens, but 6 detector rays land beside it:
    # agreement 99.4 % fails, and the detector share is 0.6 points lower
    surfaces = [3] * 600 + [-1] * 400
    places = [layout.OBJECTIVE_FRONT] * 600 + [layout.DETECTOR] * 400
    image_x = [0.0] * 994 + [3.0] * 6
    output = write_design(tmp_path, places, surfaces, image_x)
    result = compare.compare_design(layout.inputs_folder("toy", tmp_path), output)
    assert result["verdict"] == "FAIL"
    assert result["detector_difference_points"] == pytest.approx(-0.6)
    assert len(result["reasons"]) == 2


def test_compare_design_missing_rays_is_an_error(tmp_path):
    output = write_design(tmp_path, [layout.DETECTOR] * 10, [-1] * 10, [0.0] * 10)
    result = compare.compare_design(
        layout.inputs_folder("toy", tmp_path), output, expected_rays=None
    )
    assert result["verdict"] == "PASS"
    with np.load(layout.inputs_folder("toy", tmp_path) / layout.RAYS_NAME) as data:
        longer = {name: np.concatenate([data[name], data[name][:1]]) for name in data.files}
    np.savez(layout.inputs_folder("toy", tmp_path) / layout.RAYS_NAME, **longer)
    result = compare.compare_design(layout.inputs_folder("toy", tmp_path), output)
    assert result["verdict"] == "ERROR" and "expected" in result["reasons"][0]


def test_surrogate_is_reported_not_judged():
    assert compare.design_verdict(False, 0.5, 0.2) == "REPORTED"
    assert compare.design_verdict(True, 0.995, 0.005) == "PASS"


def test_compare_set_with_no_output_is_incomplete(tmp_path):
    report = compare.compare_set("quick", tmp_path)
    assert report["verdict"] == "INCOMPLETE"
    assert {each["design"] for each in report["designs"]} == set(layout.DESIGN_KEYS)


# ------------------------------------------------------------------ the Zemax script, no Zemax


def parse(*arguments):
    return trace.build_parser().parse_args(list(arguments))


def test_plan_sets():
    assert trace.plan(parse()) == (list(layout.DESIGN_KEYS), "full", None)
    assert trace.plan(parse("--quick"))[1:] == ("quick", layout.QUICK_RAY_COUNT)
    assert trace.plan(parse("--rays", "500", "--glass", "model"))[1:] == (
        "rays500_model_glass",
        500,
    )
    with pytest.raises(KeyError):
        trace.plan(parse("--designs", "cousa_design1"))


def test_committed_inputs_are_listed_and_match_their_manifests(capsys):
    assert trace.main(["--quick", "--list"]) == 0
    text = capsys.readouterr().out
    assert "inputs unreadable" not in text
    for key in layout.DESIGN_KEYS:
        manifest, rays = trace.load_inputs(key)  # checks the hashes
        assert len(rays["ray_id"]) == manifest["launched"]
        assert np.allclose(rays["L"] ** 2 + rays["M"] ** 2 + rays["N"] ** 2, 1.0)
        assert np.all(rays["z"] == 0.0)  # on the object surface


def test_csv_text_and_summary():
    assert [trace.csv_text(v) for v in (True, np.int64(3), np.float64(0.1), -2)] == [
        "True",
        "3",
        "0.1",
        "-2",
    ]
    replies = [
        (True, 1, 0, 0) + (0.0,) * 10,
        (True, 2, 2, 0) + (0.0,) * 10,  # missed a surface
        (True, 3, 3, 2) + (0.0,) * 10,  # total internal reflection after vignetting at 2
    ]
    summary = trace.summary_of(replies)
    assert (summary["clear"], summary["error_missed"], summary["error_tir"]) == (1, 1, 1)
    assert summary["vignetted"] == 1


class FakeBatch:
    """A direct batch trace that carries each ray straight through a gap of ``gap_mm``."""

    def __init__(self, gap_mm):
        self.gap_mm, self.rays, self.created = gap_mm, [], None

    def CreateDirectUnpol(self, count, kind, start, to):  # noqa: N802  (OpticStudio's name)
        self.created = (count, kind, start, to)
        self.rays = []
        return self

    def AddRay(self, wave, x, y, z, L, M, N):  # noqa: N802
        self.rays.append((wave, x, y, z, L, M, N))
        return True

    def RunAndWaitForCompletion(self):  # noqa: N802
        self.read = iter(self.rays)

    def StartReadingResults(self):  # noqa: N802
        self.number = 0

    def ReadNextResult(self):  # noqa: N802
        _, x, y, _, L, M, N = next(self.read)
        self.number += 1
        moved = (x + self.gap_mm * L / N, y + self.gap_mm * M / N, 0.0)
        return (True, self.number, 0, 0, *moved, L, M, N, 0.0, 0.0, 1.0, 1.0)

    def Close(self):  # noqa: N802
        pass


def fake_run(gap_mm):
    batch = FakeBatch(gap_mm)
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Tools=SimpleNamespace(RayTrace=SimpleNamespace(RaysType=SimpleNamespace(Real="Real")))
        )
    )
    oss = SimpleNamespace(Tools=SimpleNamespace(OpenBatchRayTrace=lambda: batch))
    run = SimpleNamespace(zos=zos, oss=oss, failed=[])
    run.fatal = run.failed.append
    return run, batch


def test_trace_direct_chunks_and_argument_order(monkeypatch):
    monkeypatch.setattr(trace, "CHUNK_RAYS", 3)
    run, batch = fake_run(10.0)
    rays = {
        name: np.full(7, value)
        for name, value in dict(x=1.0, y=2.0, z=0.0, L=0.0, M=0.0, N=1.0).items()
    }
    replies = trace.trace_direct(run, rays, to_surface=9)
    assert len(replies) == 7 and batch.created == (1, "Real", 0, 9)  # the last chunk of one
    assert batch.rays[0] == (trace.WAVE_NUMBER, 1.0, 2.0, 0.0, 0.0, 0.0, 1.0)


def test_start_surface_check_known_landing():
    run, _ = fake_run(0.005)
    found = trace.start_surface_check(run, {"object_gap_mm": 0.005})
    assert not run.failed
    tilted = found["rays"][1]
    assert tilted["expected_x"] == pytest.approx(0.1 + 0.005 * 0.3 / np.sqrt(1 - 0.13))
    run, _ = fake_run(0.006)  # Zemax would cross a different gap: the check fails
    trace.start_surface_check(run, {"object_gap_mm": 0.005})
    assert run.failed


# ------------------------------------------------------------------ the inputs (RayCrafter side)


def test_matched_model_glass_gives_the_index_at_the_wavelength():
    from raycrafter.core.model_glass import model_glass_index

    from phantom_tools.zemax import z2_make_inputs as inputs

    glass = inputs.matched_model_glass(1.52016, 0.52)  # N-BK7 at 520 nm
    found = float(np.ravel(model_glass_index(glass["nd"], glass["vd"], glass["dpgf"], 0.52))[0])
    assert found == pytest.approx(1.52016, abs=1e-12)
    assert 1.515 < glass["nd"] < 1.52016  # nd (587.6 nm) is below the index at 520 nm


def test_zmx_gaps_and_behind_places():
    from raycrafter.core import collection

    from phantom_tools.zemax import z2_make_inputs as inputs

    text = "SURF 0\n  DISZ 0.005\nSURF 1\n  DISZ INFINITY\nSURF 2\n"
    gaps = inputs.zmx_gaps_mm(text)
    assert gaps[:2] == [0.005, float("inf")] and np.isnan(gaps[2])
    state = SimpleNamespace(elements=[SimpleNamespace(name="A"), SimpleNamespace(name="Lens 2")])
    label = inputs.scattered._LABEL_PREFIX
    assert inputs.behind_place(f"{label}1", False, state) == layout.element_place(1, "Lens 2")
    assert inputs.behind_place("", True, state) == layout.DETECTOR
    assert inputs.behind_place(collection.MISSED_IMAGE, False, state) == layout.IMAGE_PLANE
    assert inputs.behind_place(collection.BESIDE_DETECTOR, False, state) == layout.BESIDE_DETECTOR


def test_selected_rays_spread_through_the_file():
    assert layout.selected_rays(10, None).tolist() == list(range(10))
    assert layout.selected_rays(10, 20).tolist() == list(range(10))
    assert layout.selected_rays(101, 5).tolist() == [0, 25, 50, 75, 100]


# ------------------------------------------------------------------ review of PR #58


def test_a_result_not_read_or_a_batch_not_completed_is_fatal():
    run, batch = fake_run(1.0)
    rays = {
        name: np.full(2, value)
        for name, value in dict(x=0.0, y=0.0, z=0.0, L=0.0, M=0.0, N=1.0).items()
    }
    batch.ReadNextResult = lambda: (False, 1, 0, 0) + (0.0,) * 10
    with pytest.raises(RuntimeError, match="no result"):
        trace.trace_direct(run, rays, to_surface=1)
    run, batch = fake_run(1.0)
    batch.RunAndWaitForCompletion = lambda: False
    with pytest.raises(RuntimeError, match="did not complete"):
        trace.trace_direct(run, rays, to_surface=1)


def test_attempt_reports_the_exception(caplog):
    from phantom_tools.zemax.zemax_session import Run

    run = Run(None, None, Path("."), {})

    def broken():
        raise ValueError("glass SSL2 unknown")

    with caplog.at_level("ERROR", logger="phantom_zemax"):
        assert run.attempt("load", broken) is None
    assert "glass SSL2 unknown" in caplog.text and run.failed == ["load"]


def test_surface_agreement_on_the_committed_inputs():
    key = layout.DESIGN_KEYS[0]
    _, rays = trace.load_inputs(key)
    with np.load(layout.inputs_folder(key) / layout.RAYCRAFTER_NAME) as data:
        first_lost = data["first_lost_surface"][rays["ray_id"]]
    replies = [(True, n + 1, 0, max(int(s), 0)) + (0.0,) * 10 for n, s in enumerate(first_lost)]
    assert trace.surface_agreement(key, rays["ray_id"], replies)["fraction"] == 1.0
    replies[0] = (True, 1, 0, 2) + (0.0,) * 10  # ray 0 stopped at surface 2 instead
    found = trace.surface_agreement(key, rays["ray_id"], replies)
    assert found["differing"] == 1


def test_trace_every_surface_saves_each_surface(tmp_path):
    from phantom_tools.zemax.zemax_session import Run

    fake, _ = fake_run(1.0)
    run = Run(fake.zos, fake.oss, tmp_path, {})
    rays = {
        name: np.full(3, value)
        for name, value in dict(ray_id=0, x=0.0, y=0.0, z=0.0, L=0.0, M=0.0, N=1.0).items()
    }
    trace.trace_every_surface(run, rays, image=4, start=0)
    with np.load(tmp_path / trace.PER_SURFACE_NAME) as data:
        assert data["surface"].tolist() == [1, 2, 3, 4] and data["x"].shape == (4, 3)


def test_rays_to_trace_each_surface_are_the_unplaced_ones():
    rays = {"ray_id": np.array([5, 6, 7, 8]), "x": np.array([0.5, 0.6, 0.7, 0.8])}
    replies = [
        (True, 1, 0, 0) + (0.0,) * 10,  # clear
        (True, 2, 2, 3) + (0.0,) * 10,  # vignetted at 3, then missed a surface: placed
        (True, 3, 3, 0) + (0.0,) * 10,  # TIR, surface not given
        (True, 4, 2, 0) + (0.0,) * 10,  # missed a surface, surface not given
    ]
    assert trace.rays_to_trace_each_surface(rays, replies, quick=False)["ray_id"].tolist() == [7, 8]
    assert trace.rays_to_trace_each_surface(rays, replies, quick=True) is rays


def test_object_surface_index_falls_back_with_a_warning():
    from phantom_tools.zemax.zemax_session import Run

    wavelength = SimpleNamespace(Wavelength=0.52)
    oss = SimpleNamespace(
        SystemData=SimpleNamespace(Wavelengths=SimpleNamespace(GetWavelength=lambda n: wavelength))
    )
    run = Run(None, oss, Path("."), {})
    manifest = {
        "wavelength_um": 0.52,
        "surfaces": [
            {"index_after": 1.335, "model_glass_fallback": {"nd": 1.33, "vd": 64.0, "dpgf": 0.0}},
            {"index_after": 1.0, "model_glass_fallback": None},
        ],
    }
    rows = [
        {"surface": 0, "index": "unreadable: no", "material": "MODEL"},
        {"surface": 1, "index": 1.0},
    ]
    trace.check_system(run, manifest, rows)
    assert not run.failed and rows[0]["index"] == 1.335 and run.warnings


def test_run_json_is_copied_last(tmp_path, monkeypatch):
    for name in ("run.json", "a.csv.gz", "system.json"):
        (tmp_path / name).write_text(name)
    copied = []
    monkeypatch.setattr(
        trace.shutil, "copyfile", lambda source, target: copied.append(Path(source).name)
    )
    trace.copy_output(tmp_path, tmp_path / "out", {"run.json", "a.csv.gz", "system.json"})
    assert copied[-1] == "run.json"


def test_failed_design_points_at_failed_runs(tmp_path):
    (tmp_path / "failed_runs" / "quick" / "20261209T100000Z" / "zinter_optimised").mkdir(
        parents=True
    )
    report = compare.compare_set("quick", tmp_path)
    reasons = {each["design"]: each["reasons"][0] for each in report["designs"]}
    assert reasons["zinter_optimised"].startswith("failed in Zemax: see failed_runs")
    assert reasons["paraxial_design1"] == "no output"


# ------------------------------------------------------------------ RayCrafter pin moves (#99)


def test_the_committed_rays_are_reproduced_at_the_pinned_raycrafter():
    """The rays Zemax was given come out of the pinned RayCrafter again (one Zinter design): its
    imports resolve, and Stage A, the launch and ``local_z`` still give the same rays."""
    from raycrafter import Bench
    from raycrafter.core.optic_builder import build_optic

    from phantom_tools.zemax import z2_make_inputs as inputs

    design = layout.design_by_key("zinter_lens2_only")
    bench = Bench.from_project(str(inputs.project_paths([])[design.key]))
    bench.choose_design(design.design_name)
    state = bench.state()
    phantom = inputs.phantom_at(inputs.design_wavelength_nm(state))
    trace_of_objective = inputs.scattered.objective_trace(
        state, phantom, inputs.emitter_for(design, state), inputs.PHOTONS, inputs.SEED
    )
    optic = build_optic(state)
    rays = inputs.launched_rays(state, optic, phantom, trace_of_objective.escaped)
    launched = inputs.transmitted(rays)

    committed = np.load(layout.inputs_folder(design.key) / layout.RAYS_NAME)
    assert np.array_equal(np.flatnonzero(launched), committed["ray_id"])
    object_z_mm = float(optic.surfaces.surfaces[0].geometry.cs.z)
    for name in ("x", "y", "z", "L", "M", "N"):
        ours = np.asarray(getattr(rays, name), dtype=float)[launched]
        if name == "z":
            ours = ours - object_z_mm  # as written: in the object surface's own frame
        # Identical on the machine that wrote them; the margin is for another platform's rounding
        np.testing.assert_allclose(ours, committed[name], rtol=0, atol=1e-10, err_msg=name)
