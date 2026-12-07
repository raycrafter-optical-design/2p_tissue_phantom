"""The ZRD reading logic, on fake readers that behave as the ZOS-API's two interfaces do."""

import pytest

from phantom_tools.zemax import ray_csv, zrd_reading

DETECTOR = 4


def seg(hit, parent=0, intensity=1.0, flags=(), z=0.12, n=0.8, level=0):
    return {
        "hit": hit,
        "parent": parent,
        "intensity": intensity,
        "flags": set(flags),
        "z": z,
        "N": n,
        "level": level,
    }


# ray 1: scatters twice (segments 2, 3) then reaches the detector; ray 2: lost at the tissue's
# side; ray 3: splits at the coverslip into a transmitted (to the detector) and a reflected child
RAYS = {
    1: [
        seg(1),
        seg(1, 1, 1.0, {"bulk_scattered"}),
        seg(1, 2, 1.0, {"bulk_scattered"}),
        seg(DETECTOR, 3, 0.9, {"terminated"}),
    ],
    2: [seg(1), seg(0, 1, 1.0, {"terminated"})],
    3: [
        seg(1),
        seg(2, 1, 0.96, {"transmitted"}),
        seg(2, 1, 0.04, {"reflected"}),
        seg(DETECTOR, 2, 0.95, {"terminated"}),
    ],
}
FLAG_PROPERTY = {name: prop for prop, name in zrd_reading.STATUS_PROPERTIES}


class PropertyResults:
    """``ReadNextRay`` / ``ReadNextRaySegment`` and properties (the interface without out arguments)."""

    def __init__(self):
        self.rays = iter(RAYS.items())
        self.segments = iter(())
        self.current = None

    def ReadNextRay(self):
        try:
            self.RayNumber, segments = next(self.rays)
        except StopIteration:
            return False
        self.NumSegments = len(segments)
        self.segments = iter(segments)
        return True

    def ReadNextRaySegment(self):
        try:
            self.current = next(self.segments)
        except StopIteration:
            return False
        return True

    HitObject = property(lambda self: self.current["hit"])
    SegmentParent = property(lambda self: self.current["parent"])
    SegmentLevel = property(lambda self: self.current["level"])
    HitFace = property(lambda self: 1)
    InsideOf = property(lambda self: 0)
    X = Y = property(lambda self: 0.01)
    Z = property(lambda self: self.current["z"])
    L = M = property(lambda self: 0.1)
    N = property(lambda self: self.current["N"])
    Intensity = property(lambda self: self.current["intensity"])
    PathLength = property(lambda self: 5.0)

    def __getattr__(self, name):
        for flag, prop in FLAG_PROPERTY.items():
            if prop == name:
                return flag in self.current["flags"]
        raise AttributeError(name)


class TupleResults:
    """``ReadNextResult`` / ``ReadNextSegmentFull`` returning tuples (the out-argument interface)."""

    def __init__(self):
        self.rays = iter(RAYS.items())
        self.segments = iter(())

    def ReadNextResult(self):
        try:
            number, segments = next(self.rays)
        except StopIteration:
            return (False, 0, 0, 0.0, 0)
        self.segments = iter(segments)
        return (True, number, 1, 0.52, len(segments))

    def ReadNextSegmentFull(self):
        try:
            s = next(self.segments)
        except StopIteration:
            return (False,)
        status = "BulkScattered" if "bulk_scattered" in s["flags"] else "Terminated"
        status = "Reflected" if "reflected" in s["flags"] else status
        return (
            True,
            s["level"],
            s["parent"],
            s["hit"],
            1,
            0,
            status,
            0.01,
            0.01,
            s["z"],
            0.1,
            0.1,
            s["N"],
            0,
            0,
            0,
            0,
            0,
            0,
            s["intensity"],
            5.0,
            0,
            0,
            0,
            0,
            0,
            1.0,
            0,
            0,
            0,
        )


def test_properties_reader_keeps_only_detector_segments():
    summary = zrd_reading.read_zrd(PropertyResults, DETECTOR, reader="properties")
    assert summary.reader == "properties"
    assert summary.rays_read == 3 and summary.segments_read == 10
    assert summary.detector_segments == 2 and summary.rays_hitting_detector == 2
    assert summary.detected_power_w == pytest.approx(0.9 + 0.95)
    assert summary.columns["ray_number"] == [1, 3]
    assert summary.columns["segment_number"] == [4, 4]
    assert summary.columns["ray_segments"] == [4, 4]
    assert summary.last_hit_objects == {DETECTOR: 2, 0: 1}
    assert summary.max_segments_in_ray == 4


def test_columns_fit_the_csv_schema(tmp_path):
    summary = zrd_reading.read_zrd(PropertyResults, DETECTOR, reader="properties")
    assert ray_csv.write_rays(tmp_path / "r.csv.gz", summary.columns) == 2
    back = ray_csv.read_rays(tmp_path / "r.csv.gz")
    assert back["intensity_w"].sum() == pytest.approx(1.85)


def test_scatter_detail_counts_bulk_scatters_on_the_ancestry():
    summary = zrd_reading.read_zrd(
        PropertyResults, DETECTOR, reader="properties", scatter_detail=True
    )
    assert summary.columns["bulk_scatters"] == [2, 0]
    plain = zrd_reading.read_zrd(PropertyResults, DETECTOR, reader="properties")
    assert plain.columns["bulk_scatters"] == [-1, -1]


def test_tuple_reader_agrees_with_the_properties_reader():
    by_tuple = zrd_reading.read_zrd(TupleResults, DETECTOR, reader="tuple")
    by_property = zrd_reading.read_zrd(PropertyResults, DETECTOR, reader="properties")
    for key in ("rays_read", "segments_read", "detector_segments"):
        assert getattr(by_tuple, key) == getattr(by_property, key)
    assert by_tuple.detected_power_w == pytest.approx(by_property.detected_power_w)
    assert by_tuple.columns["z_mm"] == by_property.columns["z_mm"]


def test_auto_falls_back_to_the_tuple_reader_when_properties_fail():
    class NoProperties(TupleResults):
        def ReadNextRay(self):
            raise TypeError("pythonnet cannot convert")

    summary = zrd_reading.read_zrd(NoProperties, DETECTOR, reader="auto")
    assert summary.reader == "tuple" and summary.detector_segments == 2


def test_no_reader_working_is_an_error_and_bad_name_is_refused():
    class Broken:
        def __getattr__(self, name):
            raise TypeError(name)

    with pytest.raises(RuntimeError, match="no ZRD reader worked"):
        zrd_reading.read_zrd(Broken, DETECTOR)
    with pytest.raises(ValueError, match="reader must be"):
        zrd_reading.read_zrd(PropertyResults, DETECTOR, reader="nonsense")


def test_bulk_scatter_walk_cannot_loop():
    assert zrd_reading.count_bulk_scatters({1: (2, True), 2: (1, True)}, 1) <= 3


def test_interface_summary_splitting_gives_two_children_that_sum_to_the_parent():
    segments = zrd_reading.read_all_segments(PropertyResults())
    assert len(segments) == 10
    summary = zrd_reading.summarise_interfaces(segments, {2: "coverslip"})
    coverslip = next(item for item in summary if item["hit_object"] == 2)
    assert coverslip["events"] == 1 and coverslip["label"] == "coverslip"
    assert coverslip["children_per_event"] == {2: 1}
    assert coverslip["children_power_over_parent_power"]["mean"] == pytest.approx(1.0)
    by_flags = coverslip["child_power_over_parent_power_by_flags"]
    assert by_flags["transmitted"]["mean"] == pytest.approx(0.96)
    assert by_flags["reflected"]["mean"] == pytest.approx(0.04)
