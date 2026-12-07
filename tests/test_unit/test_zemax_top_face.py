"""Finding the tissue's top face from its name and checking it by where the power goes (fakes)."""

from types import SimpleNamespace

import pytest

from phantom_tools.zemax import scatter_trace as trace

# Z0's fourth run: a Rectangular Volume's faces
FACES = [
    {"face": 0, "name": "0, Side Faces"},
    {"face": 1, "name": "1, Front Face"},
    {"face": 2, "name": "2, Back Face"},
]


class World:
    """OpticStudio as the fourth Z0 run saw it, for the scatter-off trace at 2000 rays.

    Light that goes up (0.4945) reaches the detector. Light that goes down leaves into air unless
    the bottom (face 1) or sides (face 0) are absorbing, except 0.0215 that needs both the sides
    and the bottom to return up (it reflects off both), so absorbing either alone removes it. The
    top face (2) is coincident with the coverslip, so absorbing it changes nothing.
    """

    def __init__(self, absorbing_works=True, faces=FACES):
        self.works, self.faces = absorbing_works, faces
        self.absorbing = set()
        self.calls = []

    def build_scene(self, zos, run, **options):
        self.calls.append(options)
        self.absorbing = set()
        if options.get("absorb_tissue_faces", True) and self.works:
            if options.get("only_absorb_face") is not None:
                self.absorbing = {options["only_absorb_face"]}
            else:
                self.absorbing = {f["face"] for f in self.faces} - {options.get("top_face")}
        return {"system": {"trace_cap": 4000}, "tissue": {"faces": list(self.absorbing)}}

    def fractions(self):
        detector = 0.4945 + (0.0215 if not ({0, 1} & self.absorbing) else 0.0)
        if {0, 1} <= self.absorbing:
            return {"detector": 0.4945, "ended_at_object_1": 0.5055}
        down = 1 - detector
        return {"detector": detector, "left_the_scene": down}


@pytest.fixture
def world(monkeypatch, tmp_path):
    state = World()
    monkeypatch.setattr(trace.scene, "build_scene", state.build_scene)
    monkeypatch.setattr(trace.scene, "save_scene", lambda oss, path: None)
    monkeypatch.setattr(trace.scene, "set_tissue_faces_listing", lambda oss: list(state.faces))
    monkeypatch.setattr(trace, "trace_scene", lambda *a, **k: {"zrd_path": "x.ZRD"})
    monkeypatch.setattr(
        trace, "ZrdSource", lambda oss, path: SimpleNamespace(open=None, close=lambda: None)
    )
    monkeypatch.setattr(
        trace,
        "read_zrd",
        lambda *a, **k: SimpleNamespace(
            budget=lambda power: {"fractions_of_emitted": state.fractions(), "unaccounted": 0.0}
        ),
    )
    monkeypatch.setattr(
        trace, "detector_flux", lambda oss, detector: {"pixel_0": state.fractions()["detector"]}
    )
    state.run = SimpleNamespace(oss=object())
    state.work = tmp_path
    return state


def find(world):
    return trace.find_top_face(
        None, world.run, world.work, water_index=1.33588, sampling="Sobol", max_segments=100_000
    )


def test_the_top_is_the_back_face_and_the_sides_and_bottom_are_checked_to_absorb(world):
    result = find(world)
    assert result["top_face"] == 2 and "Back" in result["top_face_name"]
    before, after = result["left_the_scene_before_and_after"]
    assert before > 0.4 and after == 0
    assert result["all_but_top_absorbing"]["fractions_of_emitted"]["ended_at_object_1"] > 0.5
    assert [c.get("top_face") for c in world.calls if "top_face" in c] == [2]


def test_one_side_or_the_bottom_alone_gives_the_same_flux_as_in_the_fourth_run(world):
    # the 0.4945 W for face 0 alone and face 1 alone, identical because the returning light needs both
    result = find(world)
    alone = result["one_face_absorbing"]
    assert set(alone) == {"0", "1"}
    assert alone["0"]["detector_flux_w"] == alone["1"]["detector_flux_w"]
    assert result["faces_as_they_are"]["detector_flux_w"] == pytest.approx(0.516)


def test_the_top_face_cannot_be_found_by_absorbing_it_and_is_not_tried(world):
    # the fourth run: absorbing face 2 left the flux at 0.516, so no search by absorbing it is used
    find(world)
    assert all(c.get("only_absorb_face") != 2 for c in world.calls)


def test_a_setting_that_does_not_take_is_reported(world):
    world.works = False
    with pytest.raises(RuntimeError, match="did not take effect"):
        find(world)


def test_a_cube_that_loses_nothing_to_air_anyway_cannot_confirm_the_setting(world, monkeypatch):
    monkeypatch.setattr(world, "fractions", lambda: {"detector": 1.0})
    with pytest.raises(RuntimeError, match="cannot be told whether it took effect"):
        find(world)


def test_light_still_leaving_into_air_with_the_faces_absorbing_is_reported(world, monkeypatch):
    monkeypatch.setattr(
        world,
        "fractions",
        lambda: {"detector": 0.5, "left_the_scene": 0.3 if not world.absorbing else 0.2},
    )
    with pytest.raises(RuntimeError, match="did not take effect"):
        find(world)


def test_the_top_face_is_named_back_or_rear_and_only_one_may_be():
    assert trace.top_face_from_names(FACES) == 2
    assert trace.top_face_from_names([{"face": 1, "name": "1, Rear Face"}]) == 1
    with pytest.raises(RuntimeError, match="one face named back or rear"):
        trace.top_face_from_names([{"face": 0, "name": "Side"}])
    with pytest.raises(RuntimeError, match="one face named back or rear"):
        trace.top_face_from_names([{"face": 1, "name": "Back"}, {"face": 2, "name": "Rear"}])
