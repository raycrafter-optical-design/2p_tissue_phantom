"""Snell's-law index measurement: the geometry on synthetic paths, and the glass calibration on fakes."""

import math

import pytest

from phantom_tools.zemax import snell_index
from phantom_tools.zemax.zrd_reading import first_ray_points


def path_through_slab(n: float, angle_deg: float = snell_index.ANGLE_DEG) -> list[dict]:
    """The points of a ray from the source (x = 0, z = -1 mm) through a slab of index ``n``."""
    theta = math.radians(angle_deg)
    entry_x = math.tan(theta) * -snell_index.SOURCE_Z_MM
    theta_glass = math.asin(math.sin(theta) / n)
    exit_x = entry_x + snell_index.SLAB_MM * math.tan(theta_glass)
    return [
        {"x": 0.0, "y": 0.0, "z": snell_index.SOURCE_Z_MM},
        {"x": entry_x, "y": 0.0, "z": 0.0},
        {"x": exit_x, "y": 0.0, "z": snell_index.SLAB_MM},
    ]


@pytest.mark.parametrize("n", [1.335, 1.33588, 1.52016])
def test_index_from_points_recovers_the_index(n):
    assert snell_index.index_from_points(path_through_slab(n)) == pytest.approx(n, abs=1e-9)


def test_a_path_missing_a_face_is_an_error():
    with pytest.raises(RuntimeError, match="both faces"):
        snell_index.index_from_points(path_through_slab(1.5)[:2])


def test_model_glass_is_calibrated_until_the_measured_index_is_the_target(monkeypatch):
    # a glass whose index at 520 nm is nd + 0.0025, as the model glass dispersion gives
    def measure(zos, run, work, set_material, label):
        return {"index": float(label.split()[-1]) + 0.0025}  # the label ends with nd

    monkeypatch.setattr(snell_index, "measure", measure)
    found = snell_index.calibrate_model_glass(None, None, None, 1.33588)
    assert found["nd"] == pytest.approx(1.33588 - 0.0025, abs=1e-9)
    assert found["index"] == pytest.approx(1.33588, abs=snell_index.SNELL_TOLERANCE)
    assert len(found["steps"]) == 2


def test_calibration_that_does_not_converge_is_an_error(monkeypatch):
    monkeypatch.setattr(snell_index, "measure", lambda *a, **k: {"index": 1.0})
    with pytest.raises(RuntimeError, match="wanted"):
        snell_index.calibrate_model_glass(None, None, None, 1.335)


def test_first_ray_points_uses_whichever_reader_works():
    class Results:
        def __init__(self):
            self.rays = [3, 2]
            self.current = None
            self.pending = []
            self.RayNumber = 0
            self.NumSegments = 0

        def ReadNextRay(self):
            if not self.rays:
                return False
            self.NumSegments = self.rays.pop(0)
            self.pending = list(range(self.NumSegments))
            return True

        def ReadNextRaySegment(self):
            if not self.pending:
                return False
            self.current = self.pending.pop(0)
            return True

        HitObject = property(lambda self: 1)
        HitFace = property(lambda self: 2)
        SegmentParent = SegmentLevel = property(lambda self: 0)
        X = Y = L = M = N = Intensity = PathLength = property(lambda self: 0.5)
        Z = property(lambda self: float(self.current))

        def __getattr__(self, name):
            if name.startswith("Seg") or name == "RayError":
                return False
            raise AttributeError(name)

    used = []
    points = first_ray_points(Results, used=used)
    assert used == ["properties"]
    assert [p["z"] for p in points] == [0.0, 1.0, 2.0]
    assert points[0]["hit_object"] == 1 and points[0]["hit_face"] == 2
