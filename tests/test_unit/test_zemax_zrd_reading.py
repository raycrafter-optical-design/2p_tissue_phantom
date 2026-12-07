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
        seg(2, 0, 1.0, {"reflected", "transmitted"}, level=0),
        seg(DETECTOR, 1, 0.95, {"terminated"}, level=1),
        seg(0, 1, 0.04, {"terminated"}, level=1),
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
    # a ZRD's SegmentParent is the 0-based index of the parent (Z0): the tests' segments name their
    # parent by 1-based number, so it is converted here as OpticStudio would give it
    SegmentParent = property(lambda self: max(self.current["parent"] - 1, 0))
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
            max(s["parent"] - 1, 0),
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
    assert summary.rays_read == 3 and summary.segments_read == 9
    assert summary.detector_segments == 2 and summary.rays_hitting_detector == 2
    assert summary.detected_power_w == pytest.approx(0.9 + 0.95)
    assert summary.columns["ray_number"] == [1, 3]
    assert summary.columns["segment_number"] == [4, 2]
    assert summary.columns["ray_segments"] == [4, 3]
    assert summary.last_hit_objects == {DETECTOR: 1, 0: 2}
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


def test_interface_summary_groups_children_by_the_parents_own_end_event():
    segments = zrd_reading.read_all_segments(PropertyResults())
    assert len(segments) == 9
    summary = zrd_reading.summarise_interfaces(segments, {2: "coverslip"})
    coverslip = next(item for item in summary if item["hit_object"] == 2)
    # the segment that ends at the coverslip splits into two children, whatever they hit next
    assert coverslip["events"] == 1 and coverslip["label"] == "coverslip"
    assert coverslip["children_per_event"] == {2: 1}
    assert coverslip["children_power_over_parent_power"]["mean"] == pytest.approx(0.99)
    assert coverslip["by_parent_flags"]["reflected+transmitted"]["mean_children"] == 2
    by_flags = coverslip["child_power_over_parent_power_by_flags"]
    assert by_flags["terminated"]["mean"] == pytest.approx(0.495)
    assert coverslip["max_deficit_over_source"] == pytest.approx(0.01)
    example = coverslip["worst_events"][0]
    assert example["parent"]["flags"] == ["reflected", "transmitted"]
    assert [kid["hit_object"] for kid in example["children"]] == [DETECTOR, 0]


def results_of(rays, kind=PropertyResults):
    """A results class over other rays than the module's ``RAYS``."""

    class Custom(kind):
        def __init__(self):
            super().__init__()
            self.rays = iter(rays.items())

    return Custom


COVERSLIP = 2


def test_the_energy_budget_is_the_power_of_the_terminal_segments_by_fate():
    summary = zrd_reading.read_zrd(PropertyResults, DETECTOR, reader="properties")
    # ray 1 ends at the detector (0.9); ray 2 leaves the scene (1.0); ray 3: the reflected child
    # (0.04) leaves the scene, the other ends at the detector (0.95)
    assert summary.fate_power_w["detector"] == pytest.approx(0.9 + 0.95)
    assert summary.fate_power_w["left_the_scene"] == pytest.approx(1.04)
    budget = summary.budget(emitted_power_w=3.0)
    assert budget["fractions_of_emitted"]["detector"] == pytest.approx(1.85 / 3.0)
    assert budget["unaccounted"] == pytest.approx(1 - sum(budget["fractions_of_emitted"].values()))


def test_segments_entering_the_coverslip_are_kept_with_their_object_and_face():
    rays = {
        1: [
            seg(1),
            seg(COVERSLIP, 1, 0.99, {"transmitted"}, z=0.0, n=0.7),  # enters through z = 0
            seg(COVERSLIP, 1, 0.01, {"reflected"}, z=0.0, n=-0.7),  # the reflection: not kept
            seg(COVERSLIP, 2, 0.98, {"transmitted"}, z=0.1, n=0.7),  # leaves at 0.1: not kept
            seg(DETECTOR, 4, 0.98, {"terminated"}),
        ]
    }
    setup = zrd_reading.ReadSetup(DETECTOR, COVERSLIP, max_segments=100)
    summary = zrd_reading.read_zrd(results_of(rays), setup, reader="properties")
    assert summary.columns["hit_object"] == [COVERSLIP, DETECTOR]
    assert summary.columns["segment_number"] == [2, 5]
    assert summary.columns["hit_face"] == [1, 1]
    assert summary.coverslip_entry_segments == 1 and summary.detector_segments == 1


def test_detector_integrity_counters():
    rays = {
        1: [seg(1), seg(DETECTOR, 1, 0.5, n=0.8), seg(DETECTOR, 1, 0.4, n=0.8)],
        2: [seg(1), seg(DETECTOR, 1, 0.3, n=-0.8)],
    }
    summary = zrd_reading.read_zrd(results_of(rays), DETECTOR, reader="properties")
    assert summary.rays_with_multiple_detector_hits == 1
    assert summary.detector_hits_downward == 1
    assert summary.rays_hitting_detector == 2


def test_truncated_and_erroring_rays_are_counted_and_their_power_has_its_own_fate():
    rays = {
        1: [seg(1), seg(1, 1, 0.7), seg(1, 2, 0.7)],
        2: [seg(1), seg(1, 1, 0.2, {"ray_error"})],
    }
    setup = zrd_reading.ReadSetup(DETECTOR, None, max_segments=3)
    summary = zrd_reading.read_zrd(results_of(rays), setup, reader="properties")
    assert summary.rays_truncated == 1 and summary.rays_with_errors == 1
    assert summary.fate_power_w["truncated_at_segment_limit"] == pytest.approx(0.7)
    assert summary.fate_power_w["ray_error"] == pytest.approx(0.2)


def test_the_tuple_reader_splits_a_flags_status():
    assert zrd_reading.status_names("Transmitted, BulkScattered") == {
        "transmitted",
        "bulk_scattered",
    }
    assert zrd_reading.status_names("Terminated") == {"terminated"}
    assert zrd_reading.status_names("Unknown") == set()


def interface(children, powers, obj=2, face=1):
    return {
        "hit_object": obj,
        "hit_face": face,
        "events": 10,
        "children_per_event": dict.fromkeys(children, 10),
        "children_power_over_parent_power": {"min": powers[0], "max": powers[1], "mean": powers[0]},
    }


def test_mapping_verdict_for_splitting_and_for_no_splitting():
    two = interface([2], (1.0, 1.0))
    one_full = interface([1], (1.0, 1.0))
    weighted = interface([1], (0.996, 0.996))
    assert zrd_reading.mapping_verdict([two], split_rays=True)["ok"]
    assert not zrd_reading.mapping_verdict([one_full], split_rays=True)["ok"]  # no splitting seen
    assert zrd_reading.mapping_verdict([one_full], split_rays=False)["ok"]
    verdict = zrd_reading.mapping_verdict([weighted], split_rays=False)
    assert not verdict["ok"] and "0.996" in verdict["problems"][0]
    assert not zrd_reading.mapping_verdict([], split_rays=False)["ok"]


def test_the_zrd_source_closes_the_reader_before_it_opens_another():
    from types import SimpleNamespace

    from phantom_tools.zemax.scatter_trace import ZrdSource

    open_readers = []

    class Reader:
        Succeeded = True

        def __init__(self):
            self.closed = False

        def RunAndWaitForCompletion(self):
            pass

        def GetResults(self):
            return "results"

        def Close(self):
            self.closed = True
            open_readers.remove(self)

    def open_reader():
        if open_readers:  # OpticStudio: one tool at a time
            return None
        reader = Reader()
        open_readers.append(reader)
        return reader

    oss = SimpleNamespace(Tools=SimpleNamespace(OpenRayDatabaseReader=open_reader))
    source = ZrdSource(oss, "x.ZRD")
    assert source.open() == "results"
    assert source.open() == "results"  # the first reader is closed first, so this one opens
    assert len(open_readers) == 1
    source.close()
    assert not open_readers


def test_a_leaf_of_a_ray_that_reached_the_cap_is_truncated_even_if_flagged_as_an_error():
    rays = {
        1: [seg(1), seg(1, 1, 0.7, {"ray_error"}), seg(1, 2, 0.7, {"ray_error"})],  # at the cap
        2: [seg(1), seg(1, 1, 0.2, {"ray_error"})],  # an error well below the cap
        3: [seg(1), seg(DETECTOR, 1, 0.5), seg(0, 1, 0.1)],  # leaves normally, tree of 3 segments
    }
    setup = zrd_reading.ReadSetup(DETECTOR, None, max_segments=3)
    summary = zrd_reading.read_zrd(results_of(rays), setup, reader="properties")
    assert summary.rays_truncated == 1  # ray 3's tree has 3 segments but each path only 2
    assert summary.fate_power_w["truncated_at_segment_limit"] == pytest.approx(0.7)
    assert summary.fate_power_w["ray_error"] == pytest.approx(0.2)
    assert summary.fate_power_w["detector"] == pytest.approx(0.5)
    assert summary.fate_power_w["left_the_scene"] == pytest.approx(0.1)
    assert summary.as_dict()["truncated_fraction_of_rays"] == pytest.approx(1 / 3)


def test_segments_per_ray_percentiles():
    summary = zrd_reading.ZrdSummary(reader="properties")
    assert summary.segment_percentiles() is None
    summary.ray_segment_counts = list(range(1, 101))
    assert summary.segment_percentiles() == {"p50": 51, "p90": 91, "p99": 100, "max": 100}


def test_truncation_is_per_path_not_per_split_tree():
    # splits twice: 7 segments in the tree, leaves are segments 3 (depth 2), 6 and 7 (depth 4)
    rays = {
        1: [
            seg(1),
            seg(1, 1, 0.5),
            seg(1, 1, 0.5),  # the reflected child of segment 1
            seg(1, 2, 0.25),
            seg(1, 2, 0.25),
            seg(1, 4, 0.25),
            seg(DETECTOR, 5, 0.25),
        ]
    }
    summary = zrd_reading.read_zrd(
        results_of(rays), zrd_reading.ReadSetup(DETECTOR, None, max_segments=5), reader="properties"
    )
    assert summary.ray_segment_counts == [7] and summary.ray_path_depths == [4]
    assert summary.rays_truncated == 0  # the tree is longer than the cap, no path is
    assert "truncated_at_segment_limit" not in summary.fate_power_w
    summary = zrd_reading.read_zrd(
        results_of(rays), zrd_reading.ReadSetup(DETECTOR, None, max_segments=4), reader="properties"
    )
    assert summary.rays_truncated == 1
    assert summary.fate_power_w["truncated_at_segment_limit"] == pytest.approx(0.25)  # segment 6
    assert summary.fate_power_w["detector"] == pytest.approx(0.25)  # segment 7 reached it


def test_an_unsplit_path_has_one_leaf_and_the_budget_closes():
    # Z0: SegmentParent along an unsplit path is 0, 0, 1, 2, 3 (the 0-based index of the parent),
    # which read as 1-based numbers made the last two segments both leaves and doubled the budget
    rays = {
        1: [seg(1), seg(1, 1), seg(1, 2), seg(1, 3), seg(DETECTOR, 4, 0.6)],
        2: [seg(1), seg(1, 1), seg(0, 2, 0.4)],
    }
    summary = zrd_reading.read_zrd(
        results_of(rays), zrd_reading.ReadSetup(DETECTOR), reader="properties"
    )
    assert dict(summary.fate_power_w) == {
        "detector": pytest.approx(0.6),
        "left_the_scene": pytest.approx(0.4),
    }
    assert summary.budget(1.0)["unaccounted"] == pytest.approx(0.0)
    assert summary.ray_path_depths == [5, 3]
    assert summary.columns["segment_parent"] == [4]  # a 1-based number, as segment_number is


def test_the_zrd_parent_index_is_converted_in_both_readers_and_in_the_dump():
    raw = [0, 0, 1, 2]  # as OpticStudio gives them for a four-segment path
    assert [zrd_reading.parent_number(n, p) for n, p in enumerate(raw, start=1)] == [0, 1, 2, 3]
    rays = {1: [seg(1), seg(1, 1), seg(1, 2), seg(DETECTOR, 3)]}
    for kind in (PropertyResults, TupleResults):
        stream = (
            zrd_reading._properties_segments
            if kind is PropertyResults
            else zrd_reading._tuple_segments
        )
        ((_, _, segments),) = list(stream(results_of(rays, kind)()))
        assert [s["parent"] for s in segments] == [0, 1, 2, 3]
    dumped = zrd_reading.read_all_segments(results_of(rays)())
    assert [s["parent"] for s in dumped] == [0, 1, 2, 3]


def split_ray(source, parent_fraction, kept, dropped_fraction, hit=2):
    """A ray whose segment 3 (power ``parent_fraction`` of the source's) ends at an interface hit
    and splits; ``kept`` is the surviving child's power as a fraction of the parent's and the
    other child, ``dropped_fraction`` of the parent, is dropped (not recorded) if it is 0.

    The first segment splits into segment 2 (the rest of the power, which just leaves) and
    segment 3, so that the earlier event sums to the parent's power and only the later one is odd.
    """
    parent = source * parent_fraction
    rows = [
        seg(5, 0, source, {"reflected", "transmitted"}, level=0),
        seg(0, 1, source - parent, {"terminated"}, level=1),
        seg(hit, 1, parent, {"reflected", "transmitted"}, level=1),
        seg(0, 3, parent * kept, {"terminated"}, level=2),
    ]
    if dropped_fraction:
        rows.append(seg(0, 3, parent * dropped_fraction, {"terminated"}, level=2))
    return rows


def interfaces_of(rays):
    return zrd_reading.summarise_interfaces(
        zrd_reading.read_all_segments(results_of(rays)()), {2: "coverslip"}
    )


def test_children_dropped_below_the_cutoff_do_not_fail_the_fresnel_mapping():
    # Z0's fourth run: sums down to 0.5 at some interfaces although the whole budget closed. A child
    # below the Minimum Relative Ray Intensity (1e-6 of the ray's power) is dropped, so a parent
    # at 1.5e-6 of the source that splits 0.53 / 0.47 keeps one child and sums to 0.53
    rays = {
        1: split_ray(1.0, 1.0, 0.996, 0.004),
        2: split_ray(1.0, 1.5e-6, 0.53, 0),  # the 0.47 child (7e-7 of the source) is dropped
    }
    interfaces = interfaces_of(rays)
    coverslip = next(item for item in interfaces if item["hit_object"] == 2)
    assert coverslip["children_power_over_parent_power"]["min"] == pytest.approx(0.53)
    assert coverslip["events_short"] == 1
    assert coverslip["max_deficit_over_source"] == pytest.approx(0.47 * 1.5e-6)
    strict = zrd_reading.mapping_verdict(interfaces, split_rays=True)
    assert not strict["ok"] and "0.530000" in strict["problems"][0]
    lenient = zrd_reading.mapping_verdict(interfaces, split_rays=True, min_relative_intensity=1e-6)
    assert lenient["ok"] and lenient["events_below_cutoff"] == 1


def test_a_deficit_above_the_cutoff_still_fails_and_is_shown_in_full():
    rays = {1: split_ray(1.0, 1.0, 0.53, 0)}  # half the power vanishes at a full-power event
    interfaces = interfaces_of(rays)
    verdict = zrd_reading.mapping_verdict(interfaces, split_rays=True, min_relative_intensity=1e-6)
    assert not verdict["ok"] and "deficit of up to 0.47" in verdict["problems"][0]
    example = next(i for i in interfaces if i["hit_object"] == 2)["worst_events"][0]
    assert example["deficit_over_source"] == pytest.approx(0.47)
    assert example["parent"]["intensity_w"] == pytest.approx(1.0)
    assert len(example["children"]) == 1


def test_children_summing_to_more_than_the_parent_fail():
    rays = {1: split_ray(1.0, 1.0, 0.7, 0.4)}
    verdict = zrd_reading.mapping_verdict(
        interfaces_of(rays), split_rays=True, min_relative_intensity=1e-6
    )
    assert not verdict["ok"] and "up to 1.100000" in verdict["problems"][0]


def test_events_are_keyed_by_the_parent_not_by_what_the_children_hit_next():
    # one parent at the coverslip; its children hit the detector and nothing: the old grouping by
    # the first child's hit object filed the event under the detector
    interfaces = interfaces_of({1: split_ray(1.0, 1.0, 0.996, 0.004)})
    assert {item["hit_object"] for item in interfaces} == {2, 5}


def segment(number, parent, hit, intensity, z, path, flags=(), level=None, face=1):
    return {
        "ray": 1,
        "number": number,
        "parent": parent,
        "level": number - 1 if level is None else level,
        "hit_object": hit,
        "hit_face": face,
        "flags": list(flags),
        "intensity": intensity,
        "z": z,
        "path_length": path,
    }


GLASS = {"glass_z_range_mm": (0.0, 0.1), "absorption_per_mm": 2.0e-4, "absorption_margin": 2.0}


def coverslip_ray():
    """Z0's fifth run, ray 752: a 0.0005 W ray splits at the tissue/coverslip face; the transmitted
    child crosses the coverslip at about 59 degrees (0.19 mm of glass) and the children's sum falls
    3.57e-5 of the source's power short of the parent's, which is the glass absorbing; the
    reflected child goes back into the tissue."""
    return [
        segment(1, 0, 5, 0.0005, -0.05, 0.05, level=0),
        segment(2, 1, 2, 0.0005, 0.0, 0.1, {"reflected", "transmitted"}),
        segment(3, 2, 3, 0.00046323106682745864, 0.1, 0.19, {"reflected", "transmitted"}),
        segment(4, 2, 1, 3.6751073715627075e-05, -0.2, 0.2, {"terminated"}),
    ]


def test_loss_on_a_path_through_the_coverslip_is_explained_by_the_glass_absorption():
    interfaces = zrd_reading.summarise_interfaces(coverslip_ray(), **GLASS)
    event = next(i for i in interfaces if i["hit_object"] == 2)
    assert event["children_power_over_parent_power"]["min"] < 1 - 1e-5
    assert event["max_deficit_over_source"] == pytest.approx(3.57e-5, rel=0.01)
    assert event["events_in_glass"] == 1 and event["events_short_in_glass"] == 1
    implied = event["implied_absorption_per_mm"]["median"]
    assert implied == pytest.approx(2.0e-4, rel=0.1)  # the data sheet's, from the event alone
    assert event["max_unexplained_deficit_over_source"] < 0
    verdict = zrd_reading.mapping_verdict(
        interfaces + [two_child_interface()], split_rays=True, min_relative_intensity=1e-6
    )
    assert verdict["ok"], verdict["problems"]
    assert verdict["events_short_in_glass"] == 1
    assert verdict["implied_absorption_per_mm_median"] == pytest.approx(2.0e-4, rel=0.1)


def two_child_interface():
    return {
        "hit_object": 1,
        "hit_face": 1,
        "events": 1,
        "children_per_event": {2: 1},
        "children_power_over_parent_power": {"min": 1.0, "max": 1.0, "mean": 1.0},
    }


def test_the_same_loss_without_glass_on_its_path_still_fails():
    # the same short sum, but the coverslip is not told about (a segment outside it: not glass)
    segments = coverslip_ray()
    segments[2]["z"] = 0.5
    interfaces = zrd_reading.summarise_interfaces(segments, **GLASS)
    event = next(i for i in interfaces if i["hit_object"] == 2)
    assert event["events_in_glass"] == 0 and event["max_unexplained_deficit_over_source"] > 3e-5
    verdict = zrd_reading.mapping_verdict(
        interfaces + [two_child_interface()], split_rays=True, min_relative_intensity=1e-6
    )
    assert (
        not verdict["ok"]
        and "beyond what the glass's absorption explains" in verdict["problems"][0]
    )


def test_loss_far_above_the_glass_data_on_a_glass_path_fails():
    segments = coverslip_ray()
    segments[2]["intensity"] *= 0.99  # 1 % lost on 0.19 mm: not N-BK7
    interfaces = zrd_reading.summarise_interfaces(segments, **GLASS)
    verdict = zrd_reading.mapping_verdict(
        interfaces + [two_child_interface()], split_rays=True, min_relative_intensity=1e-6
    )
    assert not verdict["ok"]
    assert verdict["implied_absorption_per_mm_max"] > 1e-2


def test_a_reflection_back_through_the_glass_near_the_critical_angle_is_covered():
    # Z0's fifth run, ray 1378: the event at the water face; the reflected child crosses the glass
    # downwards (z 0.1 to 0) with 0.21 mm of path and loses 4.3e-5 of its power
    segments = [
        segment(1, 0, 5, 0.0005, -0.05, 0.05, level=0),
        segment(2, 1, 2, 0.00024767218026397394, 0.1, 0.2, {"reflected", "transmitted"}),
        segment(3, 2, 4, 0.00012910657642501341, 0.12, 0.02, {"terminated"}),
        segment(4, 2, 2, 0.00011856057613765054, 0.0, 0.21, {"reflected", "transmitted"}),
    ]
    interfaces = zrd_reading.summarise_interfaces(segments, **GLASS)
    event = next(i for i in interfaces if i["hit_object"] == 2)
    assert event["children_power_over_parent_power"]["min"] == pytest.approx(0.99998, abs=2e-5)
    assert event["max_unexplained_deficit_over_source"] < 0


def test_z1_allows_the_left_the_scene_fraction_z0_measured_in_no_fresnel():
    from phantom_tools.zemax import z1_sample_monte_carlo as z1

    assert (
        z1.LEFT_SCENE_POWER_LIMIT > 0.0010000000474974513
    )  # 2 of 2000 rays; a failed setting: 0.25
    assert z1.LEFT_SCENE_POWER_LIMIT < 0.05
