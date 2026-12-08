"""Read a Z3 ZRD: every ray's segments from the water on, as numpy arrays, block by block.

Z3 needs, for each saved ray, the segments that end on the water (object ``first_object``) or any
object after it (the objective, the lenses, the photocathode), and those that leave the scene
(object 0), in order: ``z3_sequence`` decides from them which places the ray reached. The segments
in the tissue and the coverslip are only counted. Each kept segment has its end (x, y, z), its
direction (L, M, N), power, hit object and face, and status bits; each ray its number and its
segment count, and its power on its first and last segment (for the energy budget).

As for Z1 (``zrd_block``), the loop over segments runs in a short C# class compiled at run time
(``READER_SOURCE``), and ``python_blocks`` is the same loop through the ZOS-API's properties: the
tests run it on fake ZRDs, and it is the fallback if the C# fails, while compiling or while
reading (``z3_end_to_end.read_rays`` then reads the whole ZRD again).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import numpy as np

from phantom_tools.zemax.ray_csv import STATUS_BITS
from phantom_tools.zemax.zrd_block import compile_csharp
from phantom_tools.zemax.zrd_reading import STATUS_PROPERTIES, _flag

LOG = logging.getLogger("phantom_zemax")

BLOCK_SEGMENTS = 2_000_000  # segments read per block (all of them, kept or not)
ERROR_BIT = STATUS_BITS["ray_error"]
PER_RAY = ("ray_number", "ray_count", "ray_read")
PER_KEPT_INT = ("kept_ray", "hit_object", "hit_face", "flags")
PER_KEPT_FLOAT = ("x", "y", "z", "L", "M", "N", "intensity")
PER_RAY_FLOAT = ("ray_start_w", "ray_end_w")  # each ray's power on its first and last segment
INT_FIELDS = PER_RAY + PER_KEPT_INT
FLOAT_FIELDS = PER_KEPT_FLOAT + PER_RAY_FLOAT
PROPERTY_OF = {"x": "X", "y": "Y", "z": "Z", "L": "L", "M": "M", "N": "N", "intensity": "Intensity"}


@dataclass
class Block:
    """Whole rays: per ray ``ray_number``, ``ray_count`` (NumSegments), ``ray_read``; per kept
    segment its ray's row in this block (``kept_ray``) and its columns; per ray again its power
    on its first and last segment read (``ray_start_w``, ``ray_end_w``)."""

    ray_number: np.ndarray
    ray_count: np.ndarray
    ray_read: np.ndarray
    kept_ray: np.ndarray
    hit_object: np.ndarray
    hit_face: np.ndarray
    flags: np.ndarray
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    L: np.ndarray
    M: np.ndarray
    N: np.ndarray
    intensity: np.ndarray
    ray_start_w: np.ndarray
    ray_end_w: np.ndarray


def _kept(hit: int, first_object: int) -> bool:
    return hit == 0 or hit >= first_object


def python_blocks(
    results: Any, first_object: int, block_segments: int = BLOCK_SEGMENTS
) -> Iterator[Block]:
    """Blocks of whole rays from an ``IZRDReaderResults``, read through its properties."""
    if block_segments < 1:
        raise ValueError("block_segments must be at least 1")
    finished = False
    while not finished:
        lists: dict[str, list] = {name: [] for name in INT_FIELDS + FLOAT_FIELDS}
        segments = 0
        while segments < block_segments:
            if not results.ReadNextRay():
                finished = True
                break
            count = int(results.NumSegments)
            row = len(lists["ray_number"])
            read = 0
            start = end = 0.0
            for _ in range(count):
                if not results.ReadNextRaySegment():
                    break
                read += 1
                end = float(results.Intensity)
                if read == 1:
                    start = end
                hit = int(results.HitObject)
                if not _kept(hit, first_object):
                    continue
                flags = 0
                for prop, name in STATUS_PROPERTIES:
                    if _flag(results, prop):
                        flags |= STATUS_BITS[name]
                lists["kept_ray"].append(row)
                lists["hit_object"].append(hit)
                lists["hit_face"].append(int(results.HitFace))
                lists["flags"].append(flags)
                for name in PER_KEPT_FLOAT:
                    lists[name].append(float(getattr(results, PROPERTY_OF[name])))
            segments += read
            lists["ray_number"].append(int(results.RayNumber))
            lists["ray_count"].append(count)
            lists["ray_read"].append(read)
            lists["ray_start_w"].append(start)
            lists["ray_end_w"].append(end)
        if lists["ray_number"]:
            yield Block(
                **{name: np.asarray(lists[name], dtype=np.int64) for name in INT_FIELDS},
                **{name: np.asarray(lists[name], dtype=np.float64) for name in FLOAT_FIELDS},
            )


def _flag_lines() -> str:
    return "\n".join(
        f"                    if (r.{prop}) f |= {STATUS_BITS[name]};"
        for prop, name in STATUS_PROPERTIES
    )


# C# 5 (.NET Framework's own compiler): a line-for-line copy of ``python_blocks``.
READER_SOURCE = (
    """
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using ZOSAPI.Tools.RayTrace;

namespace PhantomZrdZ3
{
    public sealed class CollectionReader
    {
        private readonly IZRDReaderResults r;
        private readonly int firstObject;
        public bool Finished;
        public int[] ray_number, ray_count, ray_read, kept_ray, hit_object, hit_face, flags;
        public double[] x, y, z, L, M, N, intensity, ray_start_w, ray_end_w;

        public CollectionReader(IZRDReaderResults results, int first)
        {
            r = results;
            firstObject = first;
        }

        public int Read(int blockSegments)
        {
            var rn = new List<int>(); var rc = new List<int>(); var rr = new List<int>();
            var kr = new List<int>(); var ho = new List<int>(); var hf = new List<int>();
            var fl = new List<int>();
            var cx = new List<double>(); var cy = new List<double>(); var cz = new List<double>();
            var cL = new List<double>(); var cM = new List<double>(); var cN = new List<double>();
            var ci = new List<double>(); var rs = new List<double>(); var re = new List<double>();
            long segments = 0;
            while (segments < blockSegments)
            {
                if (!r.ReadNextRay()) { Finished = true; break; }
                int count = r.NumSegments;
                int row = rn.Count;
                int read = 0;
                double start = 0, end = 0;
                for (int k = 0; k < count; k++)
                {
                    if (!r.ReadNextRaySegment()) break;
                    read++;
                    double power = r.Intensity;
                    end = power;
                    if (read == 1) start = power;
                    int hit = r.HitObject;
                    if (!(hit == 0 || hit >= firstObject)) continue;
                    int f = 0;
"""
    + _flag_lines()
    + """
                    kr.Add(row); ho.Add(hit); hf.Add(r.HitFace); fl.Add(f);
                    cx.Add(r.X); cy.Add(r.Y); cz.Add(r.Z);
                    cL.Add(r.L); cM.Add(r.M); cN.Add(r.N); ci.Add(power);
                }
                segments += read;
                rn.Add(r.RayNumber); rc.Add(count); rr.Add(read); rs.Add(start); re.Add(end);
            }
            ray_number = rn.ToArray(); ray_count = rc.ToArray(); ray_read = rr.ToArray();
            kept_ray = kr.ToArray(); hit_object = ho.ToArray(); hit_face = hf.ToArray();
            flags = fl.ToArray();
            x = cx.ToArray(); y = cy.ToArray(); z = cz.ToArray();
            L = cL.ToArray(); M = cM.ToArray(); N = cN.ToArray(); intensity = ci.ToArray();
            ray_start_w = rs.ToArray(); ray_end_w = re.ToArray();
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


def _to_numpy(net_array: Any, kind: str, copier: Any) -> np.ndarray:
    """A .NET ``int[]`` or ``double[]`` as numpy (int64 or float64), in one copy."""
    out = np.empty(int(net_array.Length), dtype=np.int32 if kind == "int" else np.float64)
    if out.size:
        from System import Int64  # noqa: PLC0415

        copier(net_array, Int64(out.ctypes.data))
    return out.astype(np.int64) if kind == "int" else out


def dotnet_blocks(
    results: Any, first_object: int, block_segments: int = BLOCK_SEGMENTS
) -> Iterator[Block]:
    """As ``python_blocks``, with the loop in the compiled C#."""
    reader_class = compile_csharp(READER_SOURCE, "PhantomZrdZ3", "CollectionReader")
    reader = reader_class(results, int(first_object))
    while True:
        rays = int(reader.Read(int(block_segments)))
        if rays:
            yield Block(
                **{
                    name: _to_numpy(getattr(reader, name), "int", reader_class.CopyInts)
                    for name in INT_FIELDS
                },
                **{
                    name: _to_numpy(getattr(reader, name), "float", reader_class.CopyDoubles)
                    for name in FLOAT_FIELDS
                },
            )
        if reader.Finished:
            return


READERS = ("block", "properties")  # "auto" tries them in this order


def blocks(open_results: Any, first_object: int, reader: str) -> Iterator[Block]:
    """The blocks of one reader, ``block`` (the compiled C#) or ``properties`` (Python), from a
    fresh ``IZRDReaderResults`` (``open_results()``). The caller falls back from one to the next
    if anything fails, while compiling or while reading (``z3_end_to_end.read_rays``)."""
    if reader == "block":
        return dotnet_blocks(open_results(), first_object)
    if reader == "properties":
        return python_blocks(open_results(), first_object)
    raise ValueError(f"reader must be one of {READERS}, not {reader!r}")
