"""The block ZRD reader: its Python loop and numpy summary must give what the properties reader gives.

The C# copy of the loop cannot run here (it needs .NET and the ZOS-API); ``--compare-readers`` in
``z1_sample_monte_carlo.py`` checks it against the properties reader on a real ZRD.
"""

import random
import re

import pytest

from phantom_tools.zemax import zrd_block, zrd_reading

DETECTOR = 4
COVERSLIP = 2
FLAG_PROPERTY = {name: prop for prop, name in zrd_reading.STATUS_PROPERTIES}


def random_rays(count, seed, max_segments=40):
    """Rays as split trees: each segment names an earlier one as parent (1-based; 0 for the first)."""
    rng = random.Random(seed)
    rays = {}
    for number in range(1, count + 1):
        size = rng.choice([0, 1, 2, 3, rng.randint(4, max_segments)])
        segments = []
        for k in range(1, size + 1):
            hit = rng.choice([0, 1, 1, 1, COVERSLIP, DETECTOR, 7])
            flags = {name for name in FLAG_PROPERTY if rng.random() < 0.2}
            segments.append(
                {
                    "hit": hit,
                    "parent": 0 if k == 1 else rng.randint(1, k - 1),
                    "intensity": rng.random(),
                    "flags": flags,
                    "face": rng.randint(0, 2),
                    "level": rng.randint(0, 9),
                    "xyz": (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.choice([0.0, 0.1, 0.5])),
                    "lmn": (
                        rng.uniform(-1, 1),
                        rng.uniform(-1, 1),
                        rng.choice([0.0, rng.uniform(-1, 1)]),
                    ),
                    "path": rng.uniform(0, 9),
                }
            )
        rays[number * 3] = segments  # ray numbers need not be 1, 2, 3 ...
    return rays


class Results:
    """``IZRDReaderResults`` as the properties reader uses it, over ``rays``."""

    def __init__(self, rays, short_rays=()):
        self.rays = iter(rays.items())
        self.short = set(short_rays)  # rays whose record ends before NumSegments
        self.segments = iter(())
        self.current = None

    def ReadNextRay(self):
        try:
            self.RayNumber, segments = next(self.rays)
        except StopIteration:
            return False
        self.NumSegments = len(segments) + (2 if self.RayNumber in self.short else 0)
        self.segments = iter(segments)
        return True

    def ReadNextRaySegment(self):
        try:
            self.current = next(self.segments)
        except StopIteration:
            return False
        return True

    HitObject = property(lambda self: self.current["hit"])
    HitFace = property(lambda self: self.current["face"])
    SegmentParent = property(lambda self: max(self.current["parent"] - 1, 0))  # 0-based, as Z0
    SegmentLevel = property(lambda self: self.current["level"])
    X = property(lambda self: self.current["xyz"][0])
    Y = property(lambda self: self.current["xyz"][1])
    Z = property(lambda self: self.current["xyz"][2])
    L = property(lambda self: self.current["lmn"][0])
    M = property(lambda self: self.current["lmn"][1])
    N = property(lambda self: self.current["lmn"][2])
    Intensity = property(lambda self: self.current["intensity"])
    PathLength = property(lambda self: self.current["path"])

    def __getattr__(self, name):
        for flag, prop in FLAG_PROPERTY.items():
            if prop == name:
                return flag in self.current["flags"]
        raise AttributeError(name)


def by_properties(rays, setup, scatter_detail, short_rays=()):
    return zrd_reading.read_zrd(
        lambda: Results(rays, short_rays), setup, reader="properties", scatter_detail=scatter_detail
    )


def by_blocks(rays, setup, scatter_detail, block_segments, short_rays=()):
    blocks = zrd_block.python_blocks(
        Results(rays, short_rays), setup.detector_object, setup.coverslip_object, block_segments
    )
    return zrd_reading.read_blocks(blocks, setup, scatter_detail, 0, "block")


def assert_same(fast, slow):
    a, b = fast.as_dict(), slow.as_dict()
    for key in b:
        if key in ("reader", "fate_power_w", "detected_power_w"):
            continue
        assert a[key] == b[key], key
    assert fast.detected_power_w == pytest.approx(slow.detected_power_w, rel=1e-12, abs=1e-12)
    assert set(fast.fate_power_w) == set(slow.fate_power_w)
    for fate, power in slow.fate_power_w.items():
        assert fast.fate_power_w[fate] == pytest.approx(power, rel=1e-12, abs=1e-12), fate
    assert fast.ray_segment_counts == slow.ray_segment_counts
    assert fast.ray_path_depths == slow.ray_path_depths
    assert fast.columns == slow.columns  # every kept row, value for value


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("block_segments", [1, 7, 10_000])
@pytest.mark.parametrize(
    "setup",
    [
        zrd_reading.ReadSetup(DETECTOR),
        zrd_reading.ReadSetup(DETECTOR, COVERSLIP, max_segments=5),
        zrd_reading.ReadSetup(DETECTOR, COVERSLIP, max_segments=None),
    ],
)
def test_the_block_summary_is_the_properties_summary(seed, block_segments, setup):
    rays = random_rays(60, seed)
    for detail in (False, True):
        assert_same(
            by_blocks(rays, setup, detail, block_segments), by_properties(rays, setup, detail)
        )


def test_records_shorter_than_num_segments_and_empty_rays():
    rays = random_rays(30, seed=99)
    rays[1000] = []
    short = list(rays)[:5]
    setup = zrd_reading.ReadSetup(DETECTOR, COVERSLIP, max_segments=4)
    slow = by_properties(rays, setup, True, short)
    fast = by_blocks(rays, setup, True, 13, short)
    assert_same(fast, slow)
    assert fast.last_hit_objects[None] >= 1


def test_the_module_fixtures_agree_too():
    from test_zemax_zrd_reading import RAYS, PropertyResults

    setup = zrd_reading.ReadSetup(DETECTOR, COVERSLIP, max_segments=3)
    slow = zrd_reading.read_zrd(PropertyResults, setup, reader="properties", scatter_detail=True)
    blocks = zrd_block.python_blocks(PropertyResults(), DETECTOR, COVERSLIP, 2)
    fast = zrd_reading.read_blocks(blocks, setup, True, 0, "block")
    assert_same(fast, slow)
    assert fast.rays_read == len(RAYS)


def test_auto_tries_the_block_reader_first_and_falls_back_without_dotnet():
    rays = random_rays(10, seed=3)
    summary = zrd_reading.read_zrd(lambda: Results(rays), DETECTOR, reader="auto")
    assert zrd_reading.READERS[0] == "block"
    assert summary.reader == "properties"  # no pythonnet here, so the block reader raised


def test_the_csharp_loop_reads_every_status_flag_and_the_same_properties():
    source = zrd_block.BLOCK_READER_SOURCE
    for prop, name in zrd_reading.STATUS_PROPERTIES:
        assert f"if (r.{prop}) f |= {zrd_reading.STATUS_BITS[name]};" in source
    assert source.count("{") == source.count("}")
    assert '$"' not in source  # C# 5: no string interpolation
    fields = set(re.findall(r"public (?:int|double)\[\] ([^;]+);", source))
    declared = {name.strip() for line in fields for name in line.split(",")}
    assert declared == set(zrd_block.INT_FIELDS + zrd_block.FLOAT_FIELDS)
    ints = re.search(r"public int\[\] ray_number[^;]*;", source)
    assert ints  # the int fields are declared int[], the float ones double[]
    for name in zrd_block.FLOAT_FIELDS:
        assert re.search(rf"public double\[\] [^;]*\b{name}\b", source), name
    for name in zrd_block.INT_FIELDS:
        assert re.search(rf"public int\[\] [^;]*\b{name}\b", source), name


def test_compare_summaries_finds_agreement_and_differences():
    rays = random_rays(40, seed=5)
    setup = zrd_reading.ReadSetup(DETECTOR, COVERSLIP, max_segments=6)
    fast, slow = by_blocks(rays, setup, True, 11), by_properties(rays, setup, True)
    assert zrd_reading.compare_summaries(fast, slow) == {"agree": True, "differences": []}
    fast.columns["x_mm"][0] += 1e-6
    fast.detected_power_w *= 1.001
    found = zrd_reading.compare_summaries(fast, slow)
    assert not found["agree"]
    assert "column x_mm differs" in found["differences"]
    assert any(d.startswith("detected_power_w") for d in found["differences"])


def test_malformed_parents_agree_except_for_the_bulk_scatter_column():
    rays = random_rays(40, seed=11)
    for segments in rays.values():
        for k, segment in enumerate(segments, start=1):
            if k > 1 and k % 3 == 0:
                segment["parent"] = k  # itself
            elif k > 1 and k % 5 == 0:
                segment["parent"] = k + 2  # after it (or past the end)
    setup = zrd_reading.ReadSetup(DETECTOR, COVERSLIP, max_segments=4)
    assert_same(by_blocks(rays, setup, False, 9), by_properties(rays, setup, False))


def test_a_block_must_hold_a_segment():
    with pytest.raises(ValueError, match="at least 1"):
        next(zrd_block.python_blocks(Results({}), DETECTOR, None, 0))


def test_first_ray_points_never_tries_the_block_reader():
    from test_zemax_zrd_reading import TupleResults

    used = []
    points = zrd_reading.first_ray_points(TupleResults, used=used)
    assert used == ["properties"] or used == ["tuple"]
    assert points
    with pytest.raises(ValueError):
        zrd_reading.first_ray_points(TupleResults, reader="block")
