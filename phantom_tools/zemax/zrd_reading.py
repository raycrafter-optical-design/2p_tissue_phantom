"""Read a ZRD (OpticStudio's ray database) through the ZOS-API's ``IZRDReader``, without ZOSPy.

Three ways of reading. ``--zrd-reader auto`` tries them in the order of ``READERS`` and falls back
to the next if one raises. Z0 found that ``properties`` works under ZOSPy's pythonnet 3.

``block``
    ``zrd_block``: the loop over segments runs in a small C# class compiled at run time, and the
    summary is done in numpy. The same result as ``properties``, many times faster.

``properties``
    ``results.ReadNextRay()`` moves to the next ray and fills ``RayNumber`` and ``NumSegments``;
    ``results.ReadNextRaySegment()`` moves to the next segment and fills ``HitObject``, ``X`` ...
    ``Intensity``, ``SegBulkScattered`` and so on. No out parameters, so no conversion problem.
``tuple``
    ``results.ReadNextResult()`` returns ``(ok, ray, wave, wavelength_um, segments)`` and
    ``results.ReadNextSegmentFull()`` returns ``(ok, level, parent, hit_object, hit_face, inside_of,
    status, x, y, z, l, m, n, exr, exi, eyr, eyi, ezr, ezi, intensity, path_length, ...)`` (the
    order of the C# example in the OpticStudio help).

The property names are those of ZOSPy's stubs (``IZRDReaderResults``). What a segment's position,
direction and intensity mean (after the interaction at ``HitObject``, or before) is **assumed** to
be: the position of the hit, the direction after it, the intensity after it. For a detector, which
absorbs, nothing changes at the hit. ``z0_capability_check.py`` dumps a few rays so that this can
be confirmed.
"""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from phantom_tools.zemax.ray_csv import COLUMN_NAMES, STATUS_BITS

LOG = logging.getLogger("phantom_zemax")

# (ZRD reader property, status bit) for the properties reader
STATUS_PROPERTIES = (
    ("SegTerminated", "terminated"),
    ("SegReflected", "reflected"),
    ("SegTransmitted", "transmitted"),
    ("SegScattered", "scattered"),
    ("SegBulkScattered", "bulk_scattered"),
    ("SegmentTIR", "tir"),
    ("RayError", "ray_error"),
)
# the tuple reader gives a RayStatus enumeration; its member names, as status bits
STATUS_NAMES = {
    "Terminated": "terminated",
    "Reflected": "reflected",
    "Transmitted": "transmitted",
    "Scattered": "scattered",
    "BulkScattered": "bulk_scattered",
    "TIR": "tir",
    "RayError": "ray_error",
}
READERS = ("block", "properties", "tuple")  # "auto" tries them in this order
SEGMENT_READERS = ("properties", "tuple")  # those that yield segment by segment


def parent_number(number: int, raw_parent: int) -> int:
    """A segment's parent as a 1-based segment number (0 for the first segment, which has none).

    ``SegmentParent`` in a ZRD is the **0-based index** of the parent segment, not its 1-based
    position in the ray: Z0 showed segment 1 with parent 0, segment 2 with parent 0, segment 3 with
    parent 1, and so on along an unsplit path, with ``SegmentLevel`` = the index). Read as a
    1-based number every segment's "parent" was the one before its real parent, so each ray had two
    leaves and the energy budget counted every ray twice.
    """
    return int(raw_parent) + 1 if number > 1 else 0


COVERSLIP_BOTTOM_Z_TOLERANCE_MM = 1e-6
GLASS_Z_TOLERANCE_MM = 1e-5  # z of a segment end that counts as on a face of the coverslip


@dataclass
class ReadSetup:
    """Which segments to keep, and the limits the budget is checked against.

    Parameters
    ----------
    detector_object : int
        NSC object number of the detector in the water.
    coverslip_object : int or None
        Object number of the coverslip. Its segments that enter through the bottom face (z = 0, N > 0,
        not a reflection) are kept as well (None to keep only the detector's).
    max_segments : int or None
        The NSC cap on intersections and segments per launched ray (the smaller of the two, as read
        back: OpticStudio caps the intersections at 4000, and a bulk-scatter event counts as one).
        A leaf (a path that ended) whose chain of parent segments is that long is truncated, and a ray
        with such a leaf is counted as truncated. The chain, not the whole split tree, is compared:
        the cap is per path, and with ray splitting the tree of a ray is far longer than any path.
    """

    detector_object: int
    coverslip_object: int | None = None
    max_segments: int | None = None


@dataclass
class ZrdSummary:
    """What reading a ZRD gave: the kept segments as columns, and counts of everything."""

    reader: str
    columns: dict[str, list] = field(default_factory=lambda: {name: [] for name in COLUMN_NAMES})
    rays_read: int = 0
    segments_read: int = 0
    detector_segments: int = 0
    coverslip_entry_segments: int = 0
    detected_power_w: float = 0.0
    max_segments_in_ray: int = 0
    last_hit_objects: Counter = field(default_factory=Counter)
    rays_hitting_detector: int = 0
    rays_with_multiple_detector_hits: int = 0
    detector_hits_downward: int = 0  # N <= 0: arrivals from above, i.e. light that came back down
    rays_truncated: int = 0
    ray_segment_counts: list[int] = field(default_factory=list)  # segments of each ray's tree
    ray_path_depths: list[int] = field(default_factory=list)  # longest parent chain of each ray
    rays_with_errors: int = 0
    # Power of each ray's terminal segments (those no other segment names as its parent), by fate,
    # in watts. Splitting conserves power, so these sum to the emitted power less what fell below
    # the minimum ray intensity (``budget_residual_w``).
    fate_power_w: Counter = field(default_factory=Counter)

    def budget(self, emitted_power_w: float) -> dict[str, Any]:
        """The energy budget as fractions of the emitted power, with the unaccounted remainder."""
        fractions = {
            fate: power / emitted_power_w for fate, power in sorted(self.fate_power_w.items())
        }
        return {
            "fractions_of_emitted": fractions,
            "unaccounted": 1.0 - sum(fractions.values()),
            "reading": "unaccounted is power cut off below the minimum ray intensity, or lost "
            "if the segment intensities do not mean what is assumed",
        }

    def segment_percentiles(self, values: list[int] | None = None) -> dict[str, int] | None:
        """Segments per ray (or ``values``) at the 50th, 90th, 99th percentile and the maximum.

        None if there are no rays.
        """
        counts = sorted(self.ray_segment_counts if values is None else values)
        if not counts:
            return None
        pick = lambda q: counts[min(len(counts) - 1, int(q * len(counts)))]  # noqa: E731
        return {"p50": pick(0.5), "p90": pick(0.9), "p99": pick(0.99), "max": counts[-1]}

    def as_dict(self) -> dict[str, Any]:
        """The counts (not the columns), for ``meta.json``."""
        return {
            "reader": self.reader,
            "rays_read": self.rays_read,
            "segments_read": self.segments_read,
            "segments_per_ray_mean": self.segments_read / self.rays_read
            if self.rays_read
            else None,
            "detector_segments": self.detector_segments,
            "coverslip_entry_segments": self.coverslip_entry_segments,
            "rays_hitting_detector": self.rays_hitting_detector,
            "rays_with_multiple_detector_hits": self.rays_with_multiple_detector_hits,
            "detector_hits_downward": self.detector_hits_downward,
            "detected_power_w": self.detected_power_w,
            "max_segments_in_ray": self.max_segments_in_ray,
            "rays_truncated": self.rays_truncated,
            "truncated_fraction_of_rays": (
                self.rays_truncated / self.rays_read if self.rays_read else None
            ),
            "segments_per_ray_percentiles": self.segment_percentiles(),
            "longest_path_percentiles": self.segment_percentiles(self.ray_path_depths),
            "rays_with_errors": self.rays_with_errors,
            "fate_power_w": dict(sorted(self.fate_power_w.items())),
            "last_segment_hit_object_counts": {
                str(key): count
                # a ray with no segments counts under None, which does not sort with the ints
                for key, count in sorted(
                    self.last_hit_objects.items(), key=lambda kv: (kv[0] is None, kv[0] or 0)
                )
            },
        }


def status_mask(names: set[str]) -> int:
    """The ``status_flags`` bit mask of a set of status-bit names (keys of ``STATUS_BITS``)."""
    return sum(STATUS_BITS[name] for name in names)


def count_bulk_scatters(chain: dict[int, tuple[int, bool]], segment: int) -> int:
    """Bulk-scatter events on a segment's ancestry.

    ``chain`` maps a segment number to ``(parent number, was bulk scattered)``. The walk is
    bounded, so that a record that loops cannot hang it.
    """
    count, steps = 0, 0
    while segment in chain and steps <= len(chain):
        parent, scattered = chain[segment]
        count += bool(scattered)
        segment, steps = parent, steps + 1
    return count


def read_zrd(
    open_results: Callable[[], Any],
    setup: ReadSetup | int,
    reader: str = "auto",
    scatter_detail: bool = False,
    progress_every: int = 0,
) -> ZrdSummary:
    """Read a ZRD and keep the segments that hit the detector (and enter the coverslip).

    Parameters
    ----------
    open_results : callable
        Returns a fresh ``IZRDReaderResults`` positioned at the first ray (it opens the reader,
        sets ``ZRDFile`` and runs it). Called again if the first reader fails; the caller makes
        sure that the earlier reader is closed first (``scatter_trace.ZrdSource.open`` does).
    setup : ReadSetup or int
        What to keep (an int is just the detector's object number).
    reader : {"auto", "block", "properties", "tuple"}
        ``auto`` tries them in the order of ``READERS`` and falls back to the next if one raises.
    scatter_detail : bool
        Also count the bulk-scatter events on each kept segment's ancestry.
    progress_every : int
        Log a line each time this many rays have been read (0 for none).

    Raises
    ------
    ValueError
        If ``reader`` is not one of the choices.
    """
    if reader != "auto" and reader not in READERS:
        raise ValueError(f"reader must be 'auto' or one of {READERS}, not {reader!r}")
    if isinstance(setup, int):
        setup = ReadSetup(setup)
    order = READERS if reader == "auto" else (reader,)
    last_error: Exception | None = None
    for name in order:
        try:
            return _read_with(name, open_results(), setup, scatter_detail, progress_every)
        except Exception as error:  # noqa: BLE001  (pythonnet raises many kinds)
            LOG.warning("ZRD reader %r failed: %s", name, error)
            last_error = error
    raise RuntimeError(f"no ZRD reader worked; the last error was: {last_error}") from last_error


def _fate(segment: dict[str, Any], setup: ReadSetup, truncated: bool) -> str:
    """What became of a ray's terminal segment.

    A leaf of a ray whose tree reached the NSC cap, and that neither reached the detector nor left
    the scene, is counted as truncated whether or not OpticStudio flagged it as an error.
    """
    if segment["hit_object"] == setup.detector_object:
        return "detector"
    if segment["hit_object"] == 0 and not segment["error"]:
        return "left_the_scene"
    if truncated:
        return "truncated_at_segment_limit"
    if segment["error"]:
        return "ray_error"
    return f"ended_at_object_{segment['hit_object']}"


def _keep(segment: dict[str, Any], row: dict[str, Any], setup: ReadSetup) -> bool:
    """Whether a segment is one the output keeps (``row`` is read lazily by the caller)."""
    if segment["hit_object"] == setup.detector_object:
        return True
    return (
        setup.coverslip_object is not None
        and segment["hit_object"] == setup.coverslip_object
        and row["N"] > 0
        and abs(row["z_mm"]) <= COVERSLIP_BOTTOM_Z_TOLERANCE_MM
        and not row["status_flags"] & STATUS_BITS["reflected"]
    )


def read_blocks(
    blocks: Iterable[Any], setup: ReadSetup, scatter_detail: bool, progress_every: int, name: str
) -> ZrdSummary:
    """A summary from ``zrd_block`` blocks (whole rays as arrays); as ``_read_with``'s."""
    from phantom_tools.zemax.zrd_block import summarise_block  # noqa: PLC0415  (imports this)

    summary = ZrdSummary(reader=name)
    for block in blocks:
        before = summary.rays_read
        summarise_block(block, setup, summary, scatter_detail)
        if progress_every and summary.rays_read // progress_every > before // progress_every:
            LOG.info(
                "  ZRD: %d rays read, %d detector segments",
                summary.rays_read,
                summary.detector_segments,
            )
    return summary


def compare_summaries(a: ZrdSummary, b: ZrdSummary, rel: float = 1e-9) -> dict[str, Any]:
    """Whether two readings of the same ZRD agree: every count, every kept row, and the powers
    (to ``rel``, as they are summed in another order). Returns ``{"agree", "differences"}``."""
    differences = []
    first, second = a.as_dict(), b.as_dict()
    for key in second:
        if key not in ("reader", "fate_power_w", "detected_power_w") and first[key] != second[key]:
            differences.append(f"{key}: {first[key]!r} vs {second[key]!r}")
    powers = [("detected_power_w", a.detected_power_w, b.detected_power_w)]
    if set(a.fate_power_w) != set(b.fate_power_w):
        differences.append(f"fates: {sorted(a.fate_power_w)} vs {sorted(b.fate_power_w)}")
    powers += [(f"fate {k}", a.fate_power_w[k], b.fate_power_w.get(k, 0.0)) for k in a.fate_power_w]
    for name, x, y in powers:
        if abs(x - y) > rel * max(abs(x), abs(y), 1e-300):
            differences.append(f"{name}: {x!r} vs {y!r}")
    for name in COLUMN_NAMES:
        if a.columns[name] != b.columns[name]:
            differences.append(f"column {name} differs")
    return {"agree": not differences, "differences": differences}


def _read_with(
    name: str, results: Any, setup: ReadSetup, scatter_detail: bool, progress_every: int
) -> ZrdSummary:
    """One pass over the whole ZRD with the reader called ``name``."""
    if name == "block":
        from phantom_tools.zemax.zrd_block import dotnet_blocks  # noqa: PLC0415

        blocks = dotnet_blocks(results, setup.detector_object, setup.coverslip_object)
        return read_blocks(blocks, setup, scatter_detail, progress_every, name)
    summary = ZrdSummary(reader=name)
    stream = _properties_segments if name == "properties" else _tuple_segments
    for ray_number, count, segment_iterator in stream(results):
        summary.rays_read += 1
        summary.max_segments_in_ray = max(summary.max_segments_in_ray, count)
        summary.ray_segment_counts.append(count)
        records: list[dict[str, Any]] = []
        kept: list[dict[str, Any]] = []
        for number, segment in enumerate(segment_iterator, start=1):
            summary.segments_read += 1
            records.append(segment)
            if segment["hit_object"] == setup.detector_object or (
                setup.coverslip_object is not None
                and segment["hit_object"] == setup.coverslip_object
            ):
                row = segment["read"](number)
                if _keep(segment, row, setup):
                    row["hit_object"], row["hit_face"] = segment["hit_object"], segment["hit_face"]
                    kept.append(row)
        summary.last_hit_objects[records[-1]["hit_object"] if records else None] += 1
        parents = {segment["parent"] for segment in records}
        ray_has_error = any(segment["error"] for segment in records)
        summary.rays_with_errors += ray_has_error
        depth: dict[int, int] = {}  # segments on the path from the source to each segment
        ray_truncated = False
        for number, segment in enumerate(records, start=1):
            depth[number] = depth.get(segment["parent"], 0) + 1  # a parent precedes its children
            if number not in parents:  # a terminal segment
                truncated = setup.max_segments is not None and depth[number] >= setup.max_segments
                fate = _fate(segment, setup, truncated)
                ray_truncated |= fate == "truncated_at_segment_limit"
                summary.fate_power_w[fate] += segment["intensity"]
        summary.rays_truncated += ray_truncated
        summary.ray_path_depths.append(max(depth.values(), default=0))
        chain = {number: (s["parent"], s["bulk"]) for number, s in enumerate(records, start=1)}
        detector_rows = 0
        for row in kept:
            row["ray_number"], row["ray_segments"] = ray_number, count
            row["bulk_scatters"] = (
                count_bulk_scatters(chain, row["segment_number"]) if scatter_detail else -1
            )
            for column in COLUMN_NAMES:
                summary.columns[column].append(row[column])
            if row["hit_object"] == setup.detector_object:
                detector_rows += 1
                summary.detector_segments += 1
                summary.detected_power_w += row["intensity_w"]
                summary.detector_hits_downward += row["N"] <= 0
            else:
                summary.coverslip_entry_segments += 1
        summary.rays_hitting_detector += detector_rows > 0
        summary.rays_with_multiple_detector_hits += detector_rows > 1
        if progress_every and summary.rays_read % progress_every == 0:
            LOG.info(
                "  ZRD: %d rays read, %d detector segments",
                summary.rays_read,
                summary.detector_segments,
            )
    return summary


def _properties_segments(results: Any) -> Iterator[tuple[int, int, Iterator]]:
    """Per ray, an iterator over its segments (properties reader)."""
    while results.ReadNextRay():
        ray_number, count = int(results.RayNumber), int(results.NumSegments)
        yield ray_number, count, _properties_segment_iterator(results, count)


def _properties_segment_iterator(results: Any, count: int) -> Iterator:
    """Each segment's light record (hit object, parent, power, error flag, bulk flag), read now;
    its ``read`` function gives the full row while the segment is still the current one."""
    for number in range(1, count + 1):
        if not results.ReadNextRaySegment():
            return
        yield {
            "hit_object": int(results.HitObject),
            "hit_face": int(results.HitFace),
            "parent": parent_number(number, results.SegmentParent),
            "intensity": float(results.Intensity),
            "error": _flag(results, "RayError"),
            "bulk": _flag(results, "SegBulkScattered"),
            "read": lambda number: _properties_row(results, number),
        }


def _properties_row(results: Any, segment_number: int) -> dict[str, Any]:
    """The columns of the segment the properties reader is on."""
    names = {name for prop, name in STATUS_PROPERTIES if _flag(results, prop)}
    return {
        "segment_number": segment_number,
        "x_mm": float(results.X),
        "y_mm": float(results.Y),
        "z_mm": float(results.Z),
        "L": float(results.L),
        "M": float(results.M),
        "N": float(results.N),
        "intensity_w": float(results.Intensity),
        "path_length_mm": float(results.PathLength),
        "segment_level": int(results.SegmentLevel),
        "segment_parent": parent_number(segment_number, results.SegmentParent),
        "status_flags": status_mask(names),
    }


def _flag(results: Any, name: str) -> bool:
    """A boolean property that an older OpticStudio may not have."""
    try:
        return bool(getattr(results, name))
    except AttributeError:
        return False


def status_names(status: Any) -> set[str]:
    """The status-bit names in a ``RayStatus`` value, which is a flags enumeration: a combination
    prints as ``"Transmitted, BulkScattered"``."""
    return {STATUS_NAMES[part] for part in str(status).split(", ") if part in STATUS_NAMES}


def _tuple_segments(results: Any) -> Iterator[tuple[int, int, Iterator]]:
    """Per ray, an iterator over its segments (tuple reader)."""
    while True:
        header = results.ReadNextResult()
        if not header[0]:
            return
        yield int(header[1]), int(header[4]), _tuple_segment_iterator(results, int(header[4]))


def _tuple_segment_iterator(results: Any, count: int) -> Iterator:
    for number in range(1, count + 1):
        data = results.ReadNextSegmentFull()
        if not data[0]:
            return
        (level, parent, hit_object, hit_face, _inside, status, x, y, z, cos_l, cos_m, cos_n) = data[
            1:13
        ]
        intensity, path_length = data[19], data[20]
        names = status_names(status)
        row = {
            "segment_number": 0,  # filled by the caller's ``read``
            "x_mm": float(x),
            "y_mm": float(y),
            "z_mm": float(z),
            "L": float(cos_l),
            "M": float(cos_m),
            "N": float(cos_n),
            "intensity_w": float(intensity),
            "path_length_mm": float(path_length),
            "segment_level": int(level),
            "segment_parent": parent_number(number, parent),
            "status_flags": status_mask(names),
        }
        yield {
            "hit_object": int(hit_object),
            "hit_face": int(hit_face),
            "parent": parent_number(number, parent),
            "intensity": float(intensity),
            "error": "ray_error" in names,
            "bulk": "bulk_scattered" in names,
            "read": lambda number, row=row: {**row, "segment_number": number},
        }


# --------------------------------------------------------------------------------------------
# Every segment of every ray: for the interface test (what Zemax does to energy at an interface)
# --------------------------------------------------------------------------------------------


def read_all_segments(results: Any, max_rays: int | None = None) -> list[dict[str, Any]]:
    """Every segment of the first ``max_rays`` rays, with the properties reader.

    Each dictionary has ``ray``, ``number``, ``level``, ``parent``, ``hit_object``, ``hit_face``,
    ``inside_of``, the position and direction, ``intensity``, ``path_length`` and ``flags`` (the
    names of the status properties that are true).
    """
    segments = []
    rays = 0
    while results.ReadNextRay():
        rays += 1
        if max_rays is not None and rays > max_rays:
            break
        ray_number, count = int(results.RayNumber), int(results.NumSegments)
        for number in range(1, count + 1):
            if not results.ReadNextRaySegment():
                break
            segments.append(
                {
                    "ray": ray_number,
                    "number": number,
                    "level": int(results.SegmentLevel),
                    "parent": parent_number(number, results.SegmentParent),
                    "hit_object": int(results.HitObject),
                    "hit_face": int(results.HitFace),
                    "inside_of": int(results.InsideOf),
                    "x": float(results.X),
                    "y": float(results.Y),
                    "z": float(results.Z),
                    "L": float(results.L),
                    "M": float(results.M),
                    "N": float(results.N),
                    "intensity": float(results.Intensity),
                    "path_length": float(results.PathLength),
                    "flags": sorted(
                        name for prop, name in STATUS_PROPERTIES if _flag(results, prop)
                    ),
                }
            )
    return segments


def summarise_interfaces(
    segments: list[dict[str, Any]],
    object_names: dict[int, str] | None = None,
    examples: int = 3,
    glass_z_range_mm: tuple[float, float] | None = None,
    absorption_per_mm: float = 0.0,
    absorption_margin: float = 1.0,
) -> list[dict[str, Any]]:
    """What happened to a ray's energy at each place it was hit, from the whole record.

    A segment's ``hit_object``, ``hit_face`` and status flags describe **its own end** (Z0: a
    bulk-scattered segment has ``hit_object`` 0 and the flag ``bulk_scattered``; a segment that
    reaches the absorbing detector has ``hit_object`` 4 and ``terminated``), and its position is
    where it ends. So an *event* is a segment together with the **children** that start where it
    ends (the segments whose ``parent`` is its number): with ray splitting on an interface gives
    two children (transmitted and reflected), with it off one. Events are grouped by the parent's
    ``(hit_object, hit_face)`` (an earlier version grouped by the first child's, which mixed
    the interface with the next thing the child hit).

    Per group the result has the number of events, how many children they had, the **sum of the
    children's power as a fraction of the parent's** (1 means no energy was lost or made), and the
    mean fraction by the parent's flags and by each child's flags. Because OpticStudio drops a
    ray below its Minimum Relative Ray Intensity, an event can legitimately lose power; so each
    event's **deficit** (parent power minus children's, as a fraction of the ray's first segment's
    power) and the parent's power on the same scale are kept, with the worst few events in full.

    Glass absorbs too: with ``glass_z_range_mm`` (the coverslip's front and back z) and
    ``absorption_per_mm``, a child whose segment lies inside the glass (its start and end z are
    both in the range; the faces are flat) is expected to lose ``intensity * absorption * path``.
    An event's **unexplained deficit** is its deficit less ``absorption_margin`` times that
    expectation; and the absorption each such event implies (its deficit over ``intensity * path``)
    is summarised, so that it can be compared with the glass's data.

    ``object_names`` maps an object number to a label. This relies on a segment's intensity being
    the power along it (arriving at its end, before the event there), as the detector's flux shows.
    """
    names = object_names or {}
    by_ray: dict[int, dict[int, dict[str, Any]]] = defaultdict(dict)
    for segment in segments:
        by_ray[segment["ray"]][segment["number"]] = segment

    events: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for ray_number, ray_segments in by_ray.items():
        first = ray_segments.get(1)
        source_power = first["intensity"] if first else 0.0
        children: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for segment in ray_segments.values():
            if segment["parent"] in ray_segments and segment["parent"] != segment["number"]:
                children[segment["parent"]].append(segment)
        for parent_number, kids in children.items():
            parent = ray_segments[parent_number]
            parent_power = parent["intensity"]
            if parent_power <= 0:
                continue
            total = sum(kid["intensity"] for kid in kids)
            glass_loss = glass_path = 0.0
            if glass_z_range_mm is not None:
                low, high = (
                    glass_z_range_mm[0] - GLASS_Z_TOLERANCE_MM,
                    glass_z_range_mm[1] + GLASS_Z_TOLERANCE_MM,
                )
                for kid in kids:
                    if low <= parent["z"] <= high and low <= kid["z"] <= high:
                        glass_path += kid["path_length"]
                        glass_loss += kid["intensity"] * kid["path_length"]  # W mm
            events[(parent["hit_object"], parent["hit_face"])].append(
                {
                    "ray": ray_number,
                    "parent": parent,
                    "children": len(kids),
                    "sum_ratio": total / parent_power,
                    "deficit": (parent_power - total) / source_power if source_power > 0 else 0.0,
                    "deficit_w": parent_power - total,
                    "glass_path_mm": glass_path,
                    "glass_w_mm": glass_loss,
                    "expected_absorption": absorption_per_mm * glass_loss / source_power
                    if source_power > 0
                    else 0.0,
                    "parent_over_source": parent_power / source_power if source_power > 0 else 0.0,
                    "levels_ok": all(kid["level"] == parent["level"] + 1 for kid in kids),
                    "kids": kids,
                    "source_power": source_power,
                }
            )

    summary = []
    for (hit_object, hit_face), found in sorted(events.items()):
        ratios = [event["sum_ratio"] for event in found]
        short = [event for event in found if event["sum_ratio"] < 1 - 1e-5]
        by_kid_flags: dict[tuple[str, ...], list[float]] = defaultdict(list)
        by_parent_flags: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
        for event in found:
            by_parent_flags[tuple(event["parent"]["flags"])].append(event)
            for kid in event["kids"]:
                by_kid_flags[tuple(kid["flags"])].append(
                    kid["intensity"] / event["parent"]["intensity"]
                )
        worst = sorted(found, key=lambda event: event["deficit"], reverse=True)[:examples]
        in_glass = [event for event in found if event["glass_path_mm"] > 0]
        implied = sorted(
            event["deficit_w"] / event["glass_w_mm"]
            for event in in_glass
            if event["deficit_w"] > 0 and event["glass_w_mm"] > 0
        )
        summary.append(
            {
                "hit_object": hit_object,
                "label": names.get(hit_object, ""),
                "hit_face": hit_face,
                "events": len(found),
                "children_per_event": dict(sorted(Counter(e["children"] for e in found).items())),
                "children_power_over_parent_power": {
                    "mean": sum(ratios) / len(ratios),
                    "min": min(ratios),
                    "max": max(ratios),
                },
                "events_short": len(short),
                "max_deficit_over_source": max(event["deficit"] for event in found),
                "max_unexplained_deficit_over_source": max(
                    event["deficit"] - absorption_margin * event["expected_absorption"]
                    for event in found
                ),
                "events_in_glass": len(in_glass),
                "events_short_in_glass": sum(event["sum_ratio"] < 1 - 1e-5 for event in in_glass),
                "implied_absorption_per_mm": {
                    "events": len(implied),
                    "median": implied[len(implied) // 2] if implied else None,
                    "max": implied[-1] if implied else None,
                },
                "short_events_parent_over_source_max": max(
                    (event["parent_over_source"] for event in short), default=0.0
                ),
                "level_mismatches": sum(not event["levels_ok"] for event in found),
                "by_parent_flags": {
                    "+".join(flags) or "(none)": {
                        "events": len(items),
                        "mean_children": sum(item["children"] for item in items) / len(items),
                        "mean_sum_ratio": sum(item["sum_ratio"] for item in items) / len(items),
                    }
                    for flags, items in sorted(by_parent_flags.items())
                },
                "child_power_over_parent_power_by_flags": {
                    "+".join(flags) or "(none)": {
                        "count": len(values),
                        "mean": sum(values) / len(values),
                    }
                    for flags, values in sorted(by_kid_flags.items())
                },
                "worst_events": [_event_example(event) for event in worst],
            }
        )
    return summary


def _event_example(event: dict[str, Any]) -> dict[str, Any]:
    """One event in full (parent and children), to show what a short sum looks like."""

    def line(segment: dict[str, Any]) -> dict[str, Any]:
        return {
            "number": segment["number"],
            "level": segment["level"],
            "hit_object": segment["hit_object"],
            "flags": list(segment["flags"]),
            "intensity_w": segment["intensity"],
            "z_mm": segment.get("z"),
            "path_mm": segment.get("path_length"),
        }

    return {
        "ray": event["ray"],
        "deficit_over_source": event["deficit"],
        "expected_absorption_over_source": event["expected_absorption"],
        "glass_path_mm": event["glass_path_mm"],
        "parent_over_source": event["parent_over_source"],
        "source_power_w": event["source_power"],
        "parent": line(event["parent"]),
        "children": [line(kid) for kid in event["kids"]],
    }


def mapping_verdict(
    interfaces: list[dict[str, Any]],
    split_rays: bool,
    ignore_objects: tuple[int, ...] = (0,),
    tolerance: float = 1e-5,
    min_relative_intensity: float | None = None,
) -> dict[str, Any]:
    """Whether OpticStudio did to the energy at the interfaces what the mode is assumed to mean.

    ``fresnel`` (splitting on) must give two children at some interfaces and children whose powers
    sum to the parent's at every one, **except** that a child below the Minimum Relative Ray
    Intensity is dropped, and that the coverslip's glass absorbs (N-BK7, about 2e-4 per mm: Z0's fifth
    run). With ``min_relative_intensity`` given, an event may lose up to twice that fraction of the
    ray's first segment's power (two children dropped at most) **beyond** the absorption
    ``summarise_interfaces`` was asked to expect on the path through the glass, and still pass;
    the count of such events and the absorption they imply are reported. ``no_fresnel``
    (splitting off, polarisation off) must give one child with the **full** parent's power at
    every one; a ratio near 0.996 (tissue to N-BK7 at normal incidence) would mean the
    transmitted ray keeps the weight T and the reflection is discarded, which is not RayCrafter's
    ``fresnel=False``.
    """
    problems = []
    events = 0
    short_events = 0
    level_mismatches = 0
    in_glass_short = 0
    implied_median: list[float] = []
    implied_max: list[float] = []
    two_children = False
    for item in interfaces:
        if item["hit_object"] in ignore_objects:
            continue
        events += item["events"]
        stats = item["children_power_over_parent_power"]
        where = f"object {item['hit_object']} face {item['hit_face']}"
        two_children |= 2 in item["children_per_event"]
        level_mismatches += item.get("level_mismatches", 0)
        if split_rays:
            if stats["max"] > 1 + tolerance:
                problems.append(
                    f"{where}: children sum to up to {stats['max']:.6f} of the parent's"
                )
            deficit = item.get(
                "max_unexplained_deficit_over_source", item.get("max_deficit_over_source")
            )
            for key in ("events_short_in_glass",):
                in_glass_short += item.get(key, 0)
            implied = item.get("implied_absorption_per_mm") or {}
            if implied.get("events"):
                implied_median.append(implied["median"])
                implied_max.append(implied["max"])
            if min_relative_intensity is not None and deficit is not None:
                short_events += item.get("events_short", 0)
                if deficit > 2 * min_relative_intensity * (1 + tolerance):
                    problems.append(
                        f"{where}: children sum to {stats['min']:.6f}..{stats['max']:.6f}, a deficit "
                        f"of up to {deficit:.3g} of the ray's power beyond what the glass's "
                        f"absorption explains (limit {2 * min_relative_intensity:.3g})"
                    )
            elif stats["min"] < 1 - tolerance:
                problems.append(f"{where}: children sum to {stats['min']:.6f}..{stats['max']:.6f}")
        else:
            if set(item["children_per_event"]) != {1}:
                problems.append(f"{where}: children per event {item['children_per_event']}")
            if stats["min"] < 1 - tolerance:
                problems.append(f"{where}: child power down to {stats['min']:.6f} of the parent's")
    if split_rays and events and not two_children:
        problems.append("splitting is on but no interface produced two children")
    if not events:
        problems.append("no interface events were found")
    return {
        "ok": not problems,
        "problems": problems,
        "events_checked": events,
        "events_below_cutoff": short_events,
        # events that lost power on a path through the coverslip, and the glass absorption they imply
        # (per mm; compare with the data sheet's 2.0e-4 for N-BK7 at 520 nm)
        "events_short_in_glass": in_glass_short,
        "implied_absorption_per_mm_median": (
            sorted(implied_median)[len(implied_median) // 2] if implied_median else None
        ),
        "implied_absorption_per_mm_max": max(implied_max) if implied_max else None,
        # children not one level below their parent: reported, not a failure (what a level means
        # for the second child of a split is not confirmed); wrong parent numbers would show in the sums
        "level_mismatches": level_mismatches,
    }


def first_ray_points(
    open_results: Callable[[], Any], reader: str = "auto", used: list[str] | None = None
) -> list[dict[str, Any]]:
    """Position (mm), hit object and face of every segment of the first ray, whichever reader works.

    Used by ``snell_index``: only the positions are used, so it does not matter whether a segment's
    position is the start or the end of the segment (the points of the path are the same set).
    The name of the reader that worked is appended to ``used`` (if given).
    """
    if reader != "auto" and reader not in SEGMENT_READERS:
        raise ValueError(f"reader must be 'auto' or one of {SEGMENT_READERS}, not {reader!r}")
    order = SEGMENT_READERS if reader == "auto" else (reader,)
    last_error: Exception | None = None
    for name in order:
        try:
            stream = _properties_segments if name == "properties" else _tuple_segments
            for _ray, _count, segments in stream(open_results()):
                points = []
                for number, segment in enumerate(segments, start=1):
                    row = segment["read"](number)
                    points.append(
                        {
                            "x": row["x_mm"],
                            "y": row["y_mm"],
                            "z": row["z_mm"],
                            "hit_object": segment["hit_object"],
                            "hit_face": segment["hit_face"],
                        }
                    )
                if used is not None:
                    used.append(name)
                return points
            return []
        except Exception as error:  # noqa: BLE001
            last_error = error
    raise RuntimeError(f"no ZRD reader worked: {last_error}") from last_error
