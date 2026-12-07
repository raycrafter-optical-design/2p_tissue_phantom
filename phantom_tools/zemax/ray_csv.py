"""The file format of a Z1 run, written by ``z1_sample_monte_carlo.py`` and read by the comparison.

Each run folder (``zemax_runs/z1_sample_only/Zemax_reference_output/<set>/<mode>/ls_<..>um/
depth_<..>um/``) holds:

``rays.csv.gz``
    Two kinds of row, told apart by ``hit_object`` (the object numbers are in
    ``meta["object_numbers"]``): every ray segment that **hit the detector in the water**
    (``hit_object`` = detector: the rays that escaped the sample and the coverslip), and every
    segment that **entered the coverslip through its bottom face** (``hit_object`` = coverslip,
    z = 0, N > 0, not a reflection), for comparison at the tissue top. Whether a segment's direction
    is the one before or after the interaction is settled by Z0's ray dump, not assumed here: for the
    coverslip rows it is the direction in the glass if it is "after" (refract back with Snell's
    law to compare with a direction in the tissue). Gzipped CSV with the header row below. Positions are in
    millimetres in the scene's coordinates (the axis of the source is x = y = 0; the coverslip's
    top is z = 0.1 mm), directions are unit cosines with **N > 0 pointing up, into the water**.
    ``intensity_w`` is the segment's power in watts for a source of ``source_power_w`` watts
    launching ``rays_launched`` rays, so a ray that lost nothing carries
    ``source_power_w / rays_launched``; ``relative_weights`` divides that out.
``meta.json``
    What the rows mean and how they were made: the settings, the counts (``rays_launched``,
    ``rays_read``, ``detector_segments``), the detected power and the escape fraction as Zemax gave
    it, the ray-trace flags, and how the ZRD was read. ``SCHEMA_VERSION`` below is
    ``meta["schema_version"]``.
``run.json``, ``run.log``
    Versions, every setting, failed steps, warnings; the log has the tracebacks.
``scene.zmx``
    The scene exactly as it was traced, openable in OpticStudio.

This module needs numpy only.
"""

from __future__ import annotations

import gzip
import itertools
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

SCHEMA_VERSION = 1
RAYS_FILE = "rays.csv.gz"
META_FILE = "meta.json"

# name, kind ("int" or "float"), printf format, meaning
RAY_COLUMNS: tuple[tuple[str, str, str, str], ...] = (
    ("ray_number", "int", "%d", "the launched ray this segment descends from (1-based)"),
    ("segment_number", "int", "%d", "the segment's place in that ray's record (1-based)"),
    ("x_mm", "float", "%.9g", "position at the detector, mm"),
    ("y_mm", "float", "%.9g", "position at the detector, mm"),
    ("z_mm", "float", "%.9g", "position at the detector, mm"),
    ("L", "float", "%.9g", "direction cosine along x"),
    ("M", "float", "%.9g", "direction cosine along y"),
    ("N", "float", "%.9g", "direction cosine along z (up, into the water)"),
    ("intensity_w", "float", "%.9g", "the segment's power, W"),
    ("path_length_mm", "float", "%.9g", "path length from the source, as Zemax records it"),
    ("segment_level", "int", "%d", "Zemax's segment level (how deeply split); -1 if not read"),
    (
        "segment_parent",
        "int",
        "%d",
        "the parent segment's number (as segment_number, from 1); 0 for the first segment",
    ),
    ("ray_segments", "int", "%d", "segments in the whole ray record (a measure of scattering)"),
    (
        "bulk_scatters",
        "int",
        "%d",
        "bulk-scatter events on this segment's ancestry; -1 if not read",
    ),
    ("status_flags", "int", "%d", "bit mask, see STATUS_BITS; -1 if not read"),
    ("hit_object", "int", "%d", "NSC object the segment hit: the detector or the coverslip"),
    ("hit_face", "int", "%d", "that object's face number (-1 if not read)"),
)
COLUMN_NAMES = tuple(column[0] for column in RAY_COLUMNS)
INTEGER_COLUMNS = tuple(column[0] for column in RAY_COLUMNS if column[1] == "int")

# Bits of ``status_flags`` (the ZRD reader's Seg* properties; each is the segment's own flag).
STATUS_BITS = {
    "terminated": 1,
    "reflected": 2,
    "transmitted": 4,
    "scattered": 8,
    "bulk_scattered": 16,
    "tir": 32,
    "ray_error": 64,
}

REQUIRED_META = (
    "schema_version",
    "mode",
    "scattering_length_um",
    "depth_um",
    "anisotropy_g",
    "rays_launched",
    "source_power_w",
    "rays_read",
    "detector_segments",
    "detected_power_w",
    "escape_fraction",
    "tissue_index",
    "water_index",
    "wavelength_um",
    "object_numbers",
)


def write_rays(path: Path, columns: dict[str, Any]) -> int:
    """Write the schema's columns to a gzipped CSV; return the number of rows.

    Raises
    ------
    ValueError
        If a column is missing or the columns differ in length.
    """
    missing = [name for name in COLUMN_NAMES if name not in columns]
    if missing:
        raise ValueError(f"columns missing: {missing}")
    arrays = [np.asarray(columns[name]) for name in COLUMN_NAMES]
    lengths = {len(array) for array in arrays}
    if len(lengths) != 1:
        raise ValueError(f"columns differ in length: {sorted(lengths)}")
    rows = lengths.pop()
    formats = [column[2] for column in RAY_COLUMNS]
    # no file name in the header either, so that the same rays give the same bytes
    with (
        open(path, "wb") as raw,
        gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as stream,
    ):
        stream.write((",".join(COLUMN_NAMES) + "\n").encode("ascii"))
        for index in range(rows):
            fields = [fmt % array[index] for fmt, array in zip(formats, arrays, strict=True)]
            stream.write((",".join(fields) + "\n").encode("ascii"))
    return rows


def read_rays(path: Path) -> dict[str, np.ndarray]:
    """Read a ``rays.csv.gz``; integers come back as int64 and the rest as float64.

    Raises
    ------
    ValueError
        If the header is not the schema's.
    """
    with gzip.open(path, "rt", encoding="ascii") as stream:
        header = stream.readline().strip().split(",")
        if tuple(header) != COLUMN_NAMES:
            raise ValueError(f"{path}: columns are {header}, expected {list(COLUMN_NAMES)}")
        lines = [line for line in stream if line.strip()]
    if not lines:
        return {
            name: np.empty(0, dtype=np.int64 if name in INTEGER_COLUMNS else float)
            for name in COLUMN_NAMES
        }
    table = np.array([line.split(",") for line in lines], dtype=float)
    return {
        name: table[:, index].astype(np.int64) if name in INTEGER_COLUMNS else table[:, index]
        for index, name in enumerate(COLUMN_NAMES)
    }


def read_rays_in_chunks(
    path: Path, names: tuple[str, ...], chunk_rows: int = 250_000
) -> Iterator[dict[str, np.ndarray]]:
    """Read only the columns ``names`` of a ``rays.csv.gz``, ``chunk_rows`` rows at a time.

    For files too big to hold whole (a full-grid ``fresnel`` point can have millions of rows).
    Integer columns come back as int64 and the rest as float64, as in ``read_rays``; an empty
    file yields nothing.

    Raises
    ------
    ValueError
        If the header is not the schema's or a name is not a column.
    """
    unknown = [name for name in names if name not in COLUMN_NAMES]
    if unknown:
        raise ValueError(f"not columns: {unknown}")
    positions = [COLUMN_NAMES.index(name) for name in names]
    with gzip.open(path, "rt", encoding="ascii") as stream:
        header = stream.readline().strip().split(",")
        if tuple(header) != COLUMN_NAMES:
            raise ValueError(f"{path}: columns are {header}, expected {list(COLUMN_NAMES)}")
        while True:
            lines = [line for line in itertools.islice(stream, chunk_rows) if line.strip()]
            if not lines:
                return
            table = np.loadtxt(lines, delimiter=",", usecols=positions, ndmin=2)
            yield {
                name: table[:, index].astype(np.int64)
                if name in INTEGER_COLUMNS
                else table[:, index]
                for index, name in enumerate(names)
            }


@dataclass(frozen=True)
class RayRun:
    """One run read back: its rays and its metadata."""

    folder: Path
    rays: dict[str, np.ndarray]
    meta: dict[str, Any]

    def rows_at(self, kind: str) -> np.ndarray:
        """A boolean mask of the rows at ``kind``: ``"detector"`` or ``"coverslip"``."""
        return self.rays["hit_object"] == self.meta["object_numbers"][kind]

    def relative_weights(self) -> np.ndarray:
        """Each segment's power as a fraction of one launched ray's initial power."""
        initial = self.meta["source_power_w"] / self.meta["rays_launched"]
        return self.rays["intensity_w"] / initial

    def escape_fraction(self) -> float:
        """Power at the detector over emitted power, from the rows (check against ``meta``)."""
        weights = self.relative_weights()[self.rows_at("detector")]
        return float(weights.sum() / self.meta["rays_launched"])

    def polar_angle_deg(self) -> np.ndarray:
        """The angle from the +z axis (the normal, into the water), in degrees."""
        return np.degrees(np.arccos(np.clip(self.rays["N"], -1.0, 1.0)))

    def radius_um(self) -> np.ndarray:
        """The distance from the source axis at the detector, in micrometres."""
        return 1000.0 * np.hypot(self.rays["x_mm"], self.rays["y_mm"])


def load_meta(folder: Path) -> dict[str, Any]:
    """Read and check a run folder's ``meta.json``.

    Raises
    ------
    ValueError
        If the metadata lacks a required key or has another schema version.
    """
    meta = json.loads((folder / META_FILE).read_text(encoding="utf-8"))
    missing = [key for key in REQUIRED_META if key not in meta]
    if missing:
        raise ValueError(f"{folder / META_FILE}: missing {missing}")
    if meta["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"{folder}: schema {meta['schema_version']}, this reads {SCHEMA_VERSION}")
    return meta


def load_run(folder: Path) -> RayRun:
    """Read a run folder (``rays.csv.gz`` and ``meta.json``) whole.

    Raises
    ------
    ValueError
        If the metadata lacks a required key or has another schema version.
    """
    meta = load_meta(folder)
    return RayRun(folder, read_rays(folder / RAYS_FILE), meta)
