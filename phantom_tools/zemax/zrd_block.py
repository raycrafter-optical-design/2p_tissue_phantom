"""Fast ZRD reading: the per-segment loop runs in .NET, the summary in numpy.

Why
---
The ``properties`` reader of ``zrd_reading`` makes six to eight calls from Python into .NET for
every segment (``ReadNextRaySegment``, ``HitObject``, ``SegmentParent``, ``Intensity``, flags ...),
about 32 us per segment. Z1's fresnel point at l_s = 48.95 um, depth 0, has 279 million segments in
100 000 rays: 2.5 hours of reading for a 12 s trace. The ZOS-API has no block read for a ZRD.

How
---
``BLOCK_READER_SOURCE`` is a short C# class compiled at run time with .NET Framework's own compiler
(``Microsoft.CSharp.CSharpCodeProvider``, no SDK needed) against the loaded ZOS-API assembly. It
reads whole rays until a block holds about ``BLOCK_SEGMENTS`` segments and keeps, as flat arrays:

* per ray: the ray number, ``NumSegments`` and the segments actually read;
* per segment: hit object, parent (as ``zrd_reading.parent_number``), intensity, the status bit
  mask, the length of its parent chain (``depth``) and the bulk scatters on that chain;
* per **candidate** segment (one that hit the detector or the coverslip): its index, face,
  position, direction, path length and level, which are the CSV row.

The arrays are copied into numpy with ``Marshal.Copy`` (one call per array) and ``summarise_block``
updates a ``zrd_reading.ZrdSummary`` exactly as the ``properties`` reader does, in numpy.
``python_blocks`` is the same loop in Python, over the same properties: the tests compare it and
the summary with the ``properties`` reader, and the C# is a line-for-line copy of it.

Differences from the ``properties`` reader, only for malformed records and only in the
``bulk_scatters`` column (``scatter_detail``): a segment whose parent is itself or comes *after* it
inherits no bulk scatters here, while the properties reader's walk would follow the later parent,
or count a self-parent's flag once per step until its loop guard stops it. Depth, the terminal
segments, the fates and every other column are the same.
"""

from __future__ import annotations

import logging
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from phantom_tools.zemax.ray_csv import COLUMN_NAMES, STATUS_BITS
from phantom_tools.zemax.zrd_reading import (
    COVERSLIP_BOTTOM_Z_TOLERANCE_MM,
    STATUS_PROPERTIES,
    _flag,
)

LOG = logging.getLogger("phantom_zemax")

BLOCK_SEGMENTS = 2_000_000  # segments per block: about 60 MB of arrays
NO_COVERSLIP = -1
ERROR_BIT = STATUS_BITS["ray_error"]
BULK_BIT = STATUS_BITS["bulk_scattered"]
REFLECTED_BIT = STATUS_BITS["reflected"]

PER_RAY = ("ray_number", "ray_count", "ray_read")
PER_SEGMENT_INT = ("hit_object", "parent", "flags", "depth", "bulk_path")
PER_SEGMENT_FLOAT = ("intensity",)
PER_CANDIDATE_INT = ("cand_index", "cand_face", "cand_level")
PER_CANDIDATE_FLOAT = ("x", "y", "z", "l", "m", "n", "path_length")


@dataclass
class Block:
    """Whole rays of a ZRD as flat arrays (see the module notes); segments are in ray order."""

    ray_number: np.ndarray
    ray_count: np.ndarray
    ray_read: np.ndarray
    hit_object: np.ndarray
    parent: np.ndarray
    flags: np.ndarray
    depth: np.ndarray
    bulk_path: np.ndarray
    intensity: np.ndarray
    cand_index: np.ndarray
    cand_face: np.ndarray
    cand_level: np.ndarray
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    l: np.ndarray  # noqa: E741  (the direction cosine's name)
    m: np.ndarray
    n: np.ndarray
    path_length: np.ndarray


INT_FIELDS = PER_RAY + PER_SEGMENT_INT + PER_CANDIDATE_INT
FLOAT_FIELDS = PER_SEGMENT_FLOAT + PER_CANDIDATE_FLOAT


def _check_block_size(block_segments: int) -> None:
    """A block must be allowed at least one segment, or no ray is ever read."""
    if block_segments < 1:
        raise ValueError(f"block_segments must be at least 1, not {block_segments}")


# --- the loop, in Python (the reference) ------------------------------------------------------


def python_blocks(
    results: Any,
    detector: int,
    coverslip: int | None,
    block_segments: int = BLOCK_SEGMENTS,
) -> Iterator[Block]:
    """Blocks of whole rays from an ``IZRDReaderResults``, read through its properties."""
    _check_block_size(block_segments)
    cov = NO_COVERSLIP if coverslip is None else coverslip
    finished = False
    while not finished:
        lists: dict[str, list] = {name: [] for name in INT_FIELDS + FLOAT_FIELDS}
        while len(lists["hit_object"]) < block_segments:
            if not results.ReadNextRay():
                finished = True
                break
            count = int(results.NumSegments)
            start = len(lists["hit_object"])
            read = 0
            for k in range(1, count + 1):
                if not results.ReadNextRaySegment():
                    break
                read += 1
                hit = int(results.HitObject)
                parent = int(results.SegmentParent) + 1 if k > 1 else 0
                flags = 0
                for prop, name in STATUS_PROPERTIES:
                    if _flag(results, prop):
                        flags |= STATUS_BITS[name]
                inherited = 1 <= parent < k
                lists["hit_object"].append(hit)
                lists["parent"].append(parent)
                lists["flags"].append(flags)
                lists["intensity"].append(float(results.Intensity))
                lists["depth"].append(lists["depth"][start + parent - 1] + 1 if inherited else 1)
                lists["bulk_path"].append(
                    bool(flags & BULK_BIT)
                    + (lists["bulk_path"][start + parent - 1] if inherited else 0)
                )
                if hit == detector or (cov != NO_COVERSLIP and hit == cov):
                    lists["cand_index"].append(start + k - 1)
                    lists["cand_face"].append(int(results.HitFace))
                    lists["cand_level"].append(int(results.SegmentLevel))
                    for name, prop in zip(
                        PER_CANDIDATE_FLOAT, ("X", "Y", "Z", "L", "M", "N", "PathLength")
                    ):
                        lists[name].append(float(getattr(results, prop)))
            lists["ray_number"].append(int(results.RayNumber))
            lists["ray_count"].append(count)
            lists["ray_read"].append(read)
        if lists["ray_number"]:
            yield Block(
                **{name: np.asarray(lists[name], dtype=np.int64) for name in INT_FIELDS},
                **{name: np.asarray(lists[name], dtype=np.float64) for name in FLOAT_FIELDS},
            )


# --- the loop, in C# --------------------------------------------------------------------------


def _flag_lines() -> str:
    return "\n".join(
        f"                if (r.{prop}) f |= {STATUS_BITS[name]};"
        for prop, name in STATUS_PROPERTIES
    )


# C# 5 (the compiler that comes with .NET Framework): no string interpolation, no ``out var``.
BLOCK_READER_SOURCE = (
    """
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using ZOSAPI.Tools.RayTrace;

namespace PhantomZrd
{
    public sealed class BlockReader
    {
        private readonly IZRDReaderResults r;
        private readonly int detector;
        private readonly int coverslip;  // -1: none
        public bool Finished;
        public int[] ray_number, ray_count, ray_read;
        public int[] hit_object, parent, flags, depth, bulk_path;
        public double[] intensity;
        public int[] cand_index, cand_face, cand_level;
        public double[] x, y, z, l, m, n, path_length;

        public BlockReader(IZRDReaderResults results, int detectorObject, int coverslipObject)
        {
            r = results;
            detector = detectorObject;
            coverslip = coverslipObject;
        }

        public int Read(int blockSegments)
        {
            var rn = new List<int>(); var rc = new List<int>(); var rr = new List<int>();
            var ho = new List<int>(); var pa = new List<int>(); var fl = new List<int>();
            var de = new List<int>(); var bp = new List<int>(); var it = new List<double>();
            var ci = new List<int>(); var cf = new List<int>(); var cl = new List<int>();
            var cx = new List<double>(); var cy = new List<double>(); var cz = new List<double>();
            var cL = new List<double>(); var cM = new List<double>(); var cN = new List<double>();
            var cp = new List<double>();
            while (ho.Count < blockSegments)
            {
                if (!r.ReadNextRay()) { Finished = true; break; }
                int count = r.NumSegments;
                int start = ho.Count;
                int read = 0;
                for (int k = 1; k <= count; k++)
                {
                    if (!r.ReadNextRaySegment()) break;
                    read++;
                    int hit = r.HitObject;
                    int p = k > 1 ? r.SegmentParent + 1 : 0;
                    int f = 0;
"""
    + _flag_lines()
    + """
                    bool inherited = p >= 1 && p < k;
                    ho.Add(hit); pa.Add(p); fl.Add(f); it.Add(r.Intensity);
                    de.Add(inherited ? de[start + p - 1] + 1 : 1);
                    bp.Add(((f & """
    + str(BULK_BIT)
    + """) != 0 ? 1 : 0) + (inherited ? bp[start + p - 1] : 0));
                    if (hit == detector || (coverslip != -1 && hit == coverslip))
                    {
                        ci.Add(start + k - 1); cf.Add(r.HitFace); cl.Add(r.SegmentLevel);
                        cx.Add(r.X); cy.Add(r.Y); cz.Add(r.Z);
                        cL.Add(r.L); cM.Add(r.M); cN.Add(r.N); cp.Add(r.PathLength);
                    }
                }
                rn.Add(r.RayNumber); rc.Add(count); rr.Add(read);
            }
            ray_number = rn.ToArray(); ray_count = rc.ToArray(); ray_read = rr.ToArray();
            hit_object = ho.ToArray(); parent = pa.ToArray(); flags = fl.ToArray();
            depth = de.ToArray(); bulk_path = bp.ToArray(); intensity = it.ToArray();
            cand_index = ci.ToArray(); cand_face = cf.ToArray(); cand_level = cl.ToArray();
            x = cx.ToArray(); y = cy.ToArray(); z = cz.ToArray();
            l = cL.ToArray(); m = cM.ToArray(); n = cN.ToArray(); path_length = cp.ToArray();
            return rn.Count;
        }

        public static void CopyInts(int[] source, long destination)
        {
            Marshal.Copy(source, 0, new IntPtr(destination), source.Length);
        }

        public static void CopyDoubles(double[] source, long destination)
        {
            Marshal.Copy(source, 0, new IntPtr(destination), source.Length);
        }
    }
}
"""
)

_COMPILED: dict[str, Any] = {}


def compile_block_reader() -> Any:
    """The compiled ``PhantomZrd.BlockReader`` class (compiled once per process).

    Raises
    ------
    RuntimeError
        If the ZOS-API assembly is not loaded or the C# does not compile (the message has the
        compiler's errors).
    """
    return compile_csharp(BLOCK_READER_SOURCE, "PhantomZrd", "BlockReader")


def compile_csharp(source: str, namespace: str, class_name: str) -> Any:
    """Compile C# ``source`` against the loaded ZOS-API and return ``namespace.class_name``
    (compiled once per process and class).

    Raises
    ------
    RuntimeError
        If the ZOS-API assembly is not loaded or the C# does not compile (the message has the
        compiler's errors).
    """
    key = f"{namespace}.{class_name}"
    if key in _COMPILED:
        return _COMPILED[key]
    import clr  # noqa: PLC0415  (pythonnet: only on the Zemax machine)

    clr.AddReference("System")
    from Microsoft.CSharp import CSharpCodeProvider  # noqa: PLC0415
    from System import AppDomain  # noqa: PLC0415
    from System.CodeDom.Compiler import CompilerParameters  # noqa: PLC0415

    locations = []
    for assembly in AppDomain.CurrentDomain.GetAssemblies():
        try:
            if assembly.GetType("ZOSAPI.Tools.RayTrace.IZRDReaderResults") is not None:
                locations.append(assembly.Location)
        except Exception:  # noqa: BLE001  (dynamic assemblies have no location)
            continue
    if not locations:
        raise RuntimeError("no loaded assembly defines ZOSAPI.Tools.RayTrace.IZRDReaderResults")
    # Compiled to a DLL file, which pythonnet's ``AddReference`` takes by path (an in-memory
    # assembly could not be imported by name for certain).
    path = Path(tempfile.mkdtemp(prefix="phantom_zrd_")) / f"{namespace}.dll"
    parameters = CompilerParameters()
    parameters.GenerateInMemory = False
    parameters.OutputAssembly = str(path)
    for name in ("System.dll", "System.Core.dll", *locations):
        parameters.ReferencedAssemblies.Add(name)
    compiled = CSharpCodeProvider().CompileAssemblyFromSource(parameters, source)
    if compiled.Errors.HasErrors:
        errors = "; ".join(str(error) for error in compiled.Errors)
        raise RuntimeError(f"the ZRD reader {key} did not compile: {errors}")
    clr.AddReference(str(path))
    module = __import__(namespace, fromlist=[class_name])
    _COMPILED[key] = getattr(module, class_name)
    return _COMPILED[key]


def _to_numpy(net_array: Any, kind: str, copier: Any) -> np.ndarray:
    """A .NET ``int[]`` or ``double[]`` as a numpy array (int64 or float64), in one copy."""
    out = np.empty(int(net_array.Length), dtype=np.int32 if kind == "int" else np.float64)
    if out.size:
        from System import Int64  # noqa: PLC0415

        copier(net_array, Int64(out.ctypes.data))
    return out.astype(np.int64) if kind == "int" else out


def dotnet_blocks(
    results: Any,
    detector: int,
    coverslip: int | None,
    block_segments: int = BLOCK_SEGMENTS,
) -> Iterator[Block]:
    """As ``python_blocks``, with the loop in the compiled C#."""
    _check_block_size(block_segments)
    block_reader = compile_block_reader()
    reader = block_reader(results, detector, NO_COVERSLIP if coverslip is None else coverslip)
    while True:
        rays = int(reader.Read(block_segments))
        if rays:
            yield Block(
                **{
                    name: _to_numpy(getattr(reader, name), "int", block_reader.CopyInts)
                    for name in INT_FIELDS
                },
                **{
                    name: _to_numpy(getattr(reader, name), "float", block_reader.CopyDoubles)
                    for name in FLOAT_FIELDS
                },
            )
        if reader.Finished:
            return


# --- the summary, in numpy --------------------------------------------------------------------


def summarise_block(
    block: Block,
    setup: Any,
    summary: Any,
    scatter_detail: bool,
) -> None:
    """Add a block to a ``ZrdSummary`` exactly as ``zrd_reading``'s properties reader would."""
    rays = block.ray_number.size
    segments = block.hit_object.size
    summary.rays_read += rays
    summary.segments_read += segments
    summary.max_segments_in_ray = max(summary.max_segments_in_ray, int(block.ray_count.max()))
    summary.ray_segment_counts.extend(block.ray_count.tolist())

    starts = np.concatenate(([0], np.cumsum(block.ray_read)[:-1])).astype(np.int64)
    ray_of = np.repeat(np.arange(rays), block.ray_read)
    number = np.arange(segments) - starts[ray_of] + 1
    has_segments = block.ray_read > 0
    last = starts[has_segments] + block.ray_read[has_segments] - 1
    for obj, times in zip(*np.unique(block.hit_object[last], return_counts=True)):
        summary.last_hit_objects[int(obj)] += int(times)
    if not has_segments.all():
        summary.last_hit_objects[None] += int((~has_segments).sum())

    error = (block.flags & ERROR_BIT) != 0
    summary.rays_with_errors += int((np.bincount(ray_of[error], minlength=rays) > 0).sum())

    parent = block.parent
    valid = (parent >= 1) & (parent <= block.ray_read[ray_of])
    is_parent = np.zeros(segments, dtype=bool)
    is_parent[starts[ray_of[valid]] + parent[valid] - 1] = True
    terminal = ~is_parent
    hit = block.hit_object
    at_detector = terminal & (hit == setup.detector_object)
    left = terminal & ~at_detector & (hit == 0) & ~error
    rest = terminal & ~at_detector & ~left
    if setup.max_segments is not None:
        truncated = rest & (block.depth >= setup.max_segments)
    else:
        truncated = np.zeros(segments, dtype=bool)
    ray_error = rest & ~truncated & error
    ended = rest & ~truncated & ~error
    for fate, mask in (
        ("detector", at_detector),
        ("left_the_scene", left),
        ("truncated_at_segment_limit", truncated),
        ("ray_error", ray_error),
    ):
        if mask.any():
            summary.fate_power_w[fate] += float(block.intensity[mask].sum())
    if ended.any():
        objects, which = np.unique(hit[ended], return_inverse=True)
        powers = np.bincount(which, weights=block.intensity[ended])
        for obj, power in zip(objects, powers):
            summary.fate_power_w[f"ended_at_object_{int(obj)}"] += float(power)
    summary.rays_truncated += int((np.bincount(ray_of[truncated], minlength=rays) > 0).sum())

    depths = np.zeros(rays, dtype=np.int64)
    if has_segments.any():
        depths[has_segments] = np.maximum.reduceat(block.depth, starts[has_segments])
    summary.ray_path_depths.extend(depths.tolist())

    _keep_rows(block, setup, summary, scatter_detail, ray_of, number)


def _keep_rows(
    block: Block,
    setup: Any,
    summary: Any,
    scatter_detail: bool,
    ray_of: np.ndarray,
    number: np.ndarray,
) -> None:
    """Append the kept candidates to the summary's columns and count them."""
    index = block.cand_index
    hit = block.hit_object[index]
    flags = block.flags[index]
    at_detector = hit == setup.detector_object
    keep = at_detector.copy()
    if setup.coverslip_object is not None:
        keep |= (
            (hit == setup.coverslip_object)
            & (block.n > 0)
            & (np.abs(block.z) <= COVERSLIP_BOTTOM_Z_TOLERANCE_MM)
            & ((flags & REFLECTED_BIT) == 0)
        )
    if not keep.any():
        return
    ray = ray_of[index][keep]
    columns = {
        "ray_number": block.ray_number[ray],
        "segment_number": number[index][keep],
        "x_mm": block.x[keep],
        "y_mm": block.y[keep],
        "z_mm": block.z[keep],
        "L": block.l[keep],
        "M": block.m[keep],
        "N": block.n[keep],
        "intensity_w": block.intensity[index][keep],
        "path_length_mm": block.path_length[keep],
        "segment_level": block.cand_level[keep],
        "segment_parent": block.parent[index][keep],
        "ray_segments": block.ray_count[ray],
        "bulk_scatters": (
            block.bulk_path[index][keep] if scatter_detail else np.full(int(keep.sum()), -1)
        ),
        "status_flags": flags[keep],
        "hit_object": hit[keep],
        "hit_face": block.cand_face[keep],
    }
    for name in COLUMN_NAMES:
        summary.columns[name].extend(columns[name].tolist())

    detector_kept = at_detector[keep]
    summary.detector_segments += int(detector_kept.sum())
    summary.coverslip_entry_segments += int((~detector_kept).sum())
    summary.detected_power_w += float(columns["intensity_w"][detector_kept].sum())
    summary.detector_hits_downward += int((columns["N"][detector_kept] <= 0).sum())
    per_ray = np.bincount(ray[detector_kept], minlength=block.ray_number.size)
    summary.rays_hitting_detector += int((per_ray > 0).sum())
    summary.rays_with_multiple_detector_hits += int((per_ray > 1).sum())
