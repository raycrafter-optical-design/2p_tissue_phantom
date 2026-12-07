"""Finding the tissue's top face by absorbing one face at a time, on fakes of the scene and trace."""

from types import SimpleNamespace

import pytest

from phantom_tools.zemax import scatter_trace as trace


class World:
    """Stands in for OpticStudio: the detector's flux depends on which tissue face is absorbing."""

    def __init__(self, top_face=2, absorbing_works=True, faces=(0, 1, 2)):
        self.top, self.works, self.faces = top_face, absorbing_works, faces
        self.absorbed = None
        self.calls = []

    def build_scene(self, zos, run, **options):
        self.calls.append(options)
        self.absorbed = options.get("only_absorb_face")
        return {"tissue": {"faces": [{"face": f} for f in self.faces]}}

    def flux(self, oss, detector):
        if self.works and self.absorbed == self.top:
            return {"pixel_0": 0.0}
        return {"pixel_0": 0.4945}


@pytest.fixture
def world(monkeypatch, tmp_path):
    state = World()
    monkeypatch.setattr(trace.scene, "build_scene", state.build_scene)
    monkeypatch.setattr(trace.scene, "save_scene", lambda oss, path: None)
    monkeypatch.setattr(
        trace.scene, "set_tissue_faces_listing", lambda oss: [{"face": f} for f in state.faces]
    )
    monkeypatch.setattr(trace, "trace_scene", lambda *a, **k: {})
    monkeypatch.setattr(trace, "detector_flux", state.flux)
    state.run = SimpleNamespace(oss=object())
    state.work = tmp_path
    return state


def find(world):
    return trace.find_top_face(
        None, world.run, world.work, water_index=1.33588, sampling="Sobol", max_segments=100_000
    )


def test_the_face_whose_absorption_removes_the_flux_is_the_top(world):
    result = find(world)
    assert result["top_face"] == 2
    assert result["baseline_flux_w"] == 0.4945
    assert result["flux_w_with_face_absorbing"] == {0: 0.4945, 1: 0.4945, 2: 0.0}
    assert world.calls[0]["absorb_tissue_faces"] is False  # the baseline leaves the faces alone
    assert [c.get("only_absorb_face") for c in world.calls[1:]] == [0, 1, 2]


def test_a_face_setting_that_has_no_effect_is_reported_as_such(world):
    # the first Z0 run: the same flux whichever face was open
    world.works = False
    with pytest.raises(RuntimeError, match="had no effect on the detector flux"):
        find(world)


def test_two_faces_removing_the_flux_is_not_a_top_face(world, monkeypatch):
    monkeypatch.setattr(
        world,
        "flux",
        lambda oss, detector: {"pixel_0": 0.0 if world.absorbed in (1, 2) else 0.4945},
    )
    monkeypatch.setattr(trace, "detector_flux", world.flux)
    with pytest.raises(RuntimeError, match="exactly one face"):
        find(world)
