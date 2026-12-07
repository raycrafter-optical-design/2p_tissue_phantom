"""Read a ZRD (OpticStudio's ray database) through the ZOS-API's ``IZRDReader``, without ZOSPy.

Two ways of reading exist and **which one works under ZOSPy's pythonnet 3 is not yet known**
(Zemax's community reports that ``ReadNextSegmentFull`` raises under pythonnet 3, because of how it
converts an int32 and an enumeration). ``z0_capability_check.py`` tries both and writes which one
worked; ``z1_sample_monte_carlo.py --zrd-reader auto`` tries the first and falls back to the second.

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
from collections.abc import Callable, Iterator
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
READERS = ("properties", "tuple")


@dataclass
class ZrdSummary:
    """What reading a ZRD gave: the detector segments as columns, and counts of everything."""

    reader: str
    columns: dict[str, list] = field(default_factory=lambda: {name: [] for name in COLUMN_NAMES})
    rays_read: int = 0
    segments_read: int = 0
    detector_segments: int = 0
    detected_power_w: float = 0.0
    max_segments_in_ray: int = 0
    last_hit_objects: Counter = field(
        default_factory=Counter
    )  # hit object of each ray's last segment
    rays_hitting_detector: int = 0

    def as_dict(self) -> dict[str, Any]:
        """The counts (not the columns), for ``meta.json``."""
        return {
            "reader": self.reader,
            "rays_read": self.rays_read,
            "segments_read": self.segments_read,
            "detector_segments": self.detector_segments,
            "rays_hitting_detector": self.rays_hitting_detector,
            "detected_power_w": self.detected_power_w,
            "max_segments_in_ray": self.max_segments_in_ray,
            "last_segment_hit_object_counts": {
                str(key): count for key, count in sorted(self.last_hit_objects.items())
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
    detector_object: int,
    reader: str = "auto",
    scatter_detail: bool = False,
    progress_every: int = 0,
) -> ZrdSummary:
    """Read a ZRD and keep the segments that hit the detector.

    Parameters
    ----------
    open_results : callable
        Returns a fresh ``IZRDReaderResults`` positioned at the first ray (it opens the reader,
        sets ``ZRDFile`` and runs it). Called again if the first reader fails.
    detector_object : int
        The NSC object number of the detector in the water.
    reader : {"auto", "properties", "tuple"}
        ``auto`` tries ``properties`` and falls back to ``tuple`` if that raises.
    scatter_detail : bool
        Also count the bulk-scatter events on each detector segment's ancestry (reads two more
        properties on every segment of the record, which is slow).
    progress_every : int
        Log a line each time this many rays have been read (0 for none).

    Raises
    ------
    ValueError
        If ``reader`` is not one of the choices.
    """
    if reader != "auto" and reader not in READERS:
        raise ValueError(f"reader must be 'auto' or one of {READERS}, not {reader!r}")
    order = READERS if reader == "auto" else (reader,)
    last_error: Exception | None = None
    for name in order:
        try:
            reading = _read_with(
                name, open_results(), detector_object, scatter_detail, progress_every
            )
        except Exception as error:  # noqa: BLE001  (pythonnet raises many kinds)
            LOG.warning("ZRD reader %r failed: %s", name, error)
            last_error = error
            continue
        return reading
    raise RuntimeError(f"no ZRD reader worked; the last error was: {last_error}") from last_error


def _read_with(
    name: str, results: Any, detector_object: int, scatter_detail: bool, progress_every: int
) -> ZrdSummary:
    """One pass over the whole ZRD with the reader called ``name``."""
    summary = ZrdSummary(reader=name)
    segment_stream = _properties_segments if name == "properties" else _tuple_segments
    for ray_number, count, segment_iterator in segment_stream(results, scatter_detail):
        summary.rays_read += 1
        summary.max_segments_in_ray = max(summary.max_segments_in_ray, count)
        chain: dict[int, tuple[int, bool]] = {}
        hits: list[dict[str, Any]] = []
        last_hit = None
        for number, segment in enumerate(segment_iterator, start=1):
            summary.segments_read += 1
            last_hit = segment["hit_object"]
            if scatter_detail:
                chain[number] = (segment["parent"], segment["bulk"])
            if last_hit == detector_object:
                hits.append(segment["read"](number))
        summary.last_hit_objects[last_hit] += 1
        if hits:
            summary.rays_hitting_detector += 1
        for hit in hits:
            hit["ray_number"], hit["ray_segments"] = ray_number, count
            hit["bulk_scatters"] = (
                count_bulk_scatters(chain, hit["segment_number"]) if scatter_detail else -1
            )
            for column in COLUMN_NAMES:
                summary.columns[column].append(hit[column])
            summary.detector_segments += 1
            summary.detected_power_w += hit["intensity_w"]
        if progress_every and summary.rays_read % progress_every == 0:
            LOG.info(
                "  ZRD: %d rays read, %d detector segments",
                summary.rays_read,
                summary.detector_segments,
            )
    return summary


def _properties_segments(results: Any, scatter_detail: bool) -> Iterator[tuple[int, int, Iterator]]:
    """Per ray, an iterator over its segments (properties reader); each segment has a ``read``
    function that gives the full row while the segment is current."""
    while results.ReadNextRay():
        ray_number, count = int(results.RayNumber), int(results.NumSegments)
        yield ray_number, count, _properties_segment_iterator(results, count, scatter_detail)


def _properties_segment_iterator(results: Any, count: int, scatter_detail: bool) -> Iterator:
    for _ in range(count):
        if not results.ReadNextRaySegment():
            return
        segment = {"hit_object": int(results.HitObject)}
        if scatter_detail:
            segment["parent"] = int(results.SegmentParent)
            segment["bulk"] = bool(results.SegBulkScattered)
        segment["read"] = lambda number: _properties_row(results, number)
        yield segment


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
        "segment_parent": int(results.SegmentParent),
        "status_flags": status_mask(names),
    }


def _flag(results: Any, name: str) -> bool:
    """A boolean property that an older OpticStudio may not have."""
    try:
        return bool(getattr(results, name))
    except AttributeError:
        return False


def _tuple_segments(results: Any, scatter_detail: bool) -> Iterator[tuple[int, int, Iterator]]:
    """Per ray, an iterator over its segments (tuple reader)."""
    while True:
        header = results.ReadNextResult()
        if not header[0]:
            return
        ray_number, count = int(header[1]), int(header[4])
        yield ray_number, count, _tuple_segment_iterator(results, count)


def _tuple_segment_iterator(results: Any, count: int) -> Iterator:
    for _ in range(count):
        data = results.ReadNextSegmentFull()
        if not data[0]:
            return
        (level, parent, hit_object, _face, _inside, status, x, y, z, cos_l, cos_m, cos_n) = data[
            1:13
        ]
        intensity, path_length = data[19], data[20]
        bit = STATUS_NAMES.get(str(status))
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
            "segment_parent": int(parent),
            "status_flags": STATUS_BITS[bit] if bit else 0,
        }
        yield {
            "hit_object": int(hit_object),
            "parent": int(parent),
            "bulk": bit == "bulk_scattered",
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
                    "parent": int(results.SegmentParent),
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
    segments: list[dict[str, Any]], object_names: dict[int, str] | None = None
) -> list[dict[str, Any]]:
    """What happened to a ray's energy at each place it was hit, from the whole record.

    Segments are grouped into *events*: the children of one parent segment (``parent`` numbers
    the parent within the same ray). With ray splitting on, an interface gives two children
    (transmitted and reflected); with it off, one. For each (hit object, hit face) the result has
    the number of events, how many children they had, the **sum of the children's power as a
    fraction of the parent's power** (1 means no energy was lost or made at the event), and for each
    combination of status flags the mean power of such a child as a fraction of its parent's.

    ``object_names`` maps an object number to a label. This relies on a segment's intensity being
    the power after the hit (assumed; ``z0_capability_check.py`` dumps rays to confirm).
    """
    names = object_names or {}
    by_ray: dict[int, dict[int, dict[str, Any]]] = defaultdict(dict)
    for segment in segments:
        by_ray[segment["ray"]][segment["number"]] = segment

    events: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for ray_segments in by_ray.values():
        children: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for segment in ray_segments.values():
            if segment["parent"] in ray_segments and segment["parent"] != segment["number"]:
                children[segment["parent"]].append(segment)
        for parent_number, kids in children.items():
            parent_power = ray_segments[parent_number]["intensity"]
            if parent_power <= 0:
                continue
            key = (kids[0]["hit_object"], kids[0]["hit_face"])
            events[key].append(
                {
                    "children": len(kids),
                    "sum_ratio": sum(kid["intensity"] for kid in kids) / parent_power,
                    "kids": [
                        (tuple(kid["flags"]), kid["intensity"] / parent_power) for kid in kids
                    ],
                }
            )

    summary = []
    for (hit_object, hit_face), found in sorted(events.items()):
        ratios = [event["sum_ratio"] for event in found]
        by_flags: dict[tuple[str, ...], list[float]] = defaultdict(list)
        for event in found:
            for flags, ratio in event["kids"]:
                by_flags[flags].append(ratio)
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
                "child_power_over_parent_power_by_flags": {
                    "+".join(flags) or "(none)": {
                        "count": len(values),
                        "mean": sum(values) / len(values),
                    }
                    for flags, values in sorted(by_flags.items())
                },
            }
        )
    return summary
