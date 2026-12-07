"""Measure a material's index at 520 nm by Snell's law, for when ``NCE.GetIndex`` cannot be used.

A single ray in air, tilted 30 degrees about Y, enters a 5 mm slab (a Rectangular Volume) of the
material at z = 0 and leaves through its rear face at z = 5 mm. The two positions where it meets
the faces, and the source's position, give both angles without any assumption about what a ZRD
segment's direction means::

    tan(theta_air)   = x_entry / 1 mm              (source at x = 0, z = -1 mm)
    tan(theta_glass) = (x_exit - x_entry) / 5 mm
    n = sin(theta_air) / sin(theta_glass)           (relative to the air the slab sits in)

The ray is traced with splitting and polarisation off and no bulk scatter, so it has one path. A
material whose index is wanted at 520 nm (a model glass is defined at 587.6 nm) is adjusted in
``nd`` until the measured index is the target (``calibrate_model_glass``).

ASSUMPTIONS to be confirmed by Z0 (``index_by_snell``): ``Source Point`` with cone angle 0 sends
its rays along the tilted z axis; a ZRD holds a segment at each face crossing.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

from phantom_tools.zemax import scatter_layout as layout
from phantom_tools.zemax import scatter_scene as scene
from phantom_tools.zemax.scatter_trace import ZrdSource, trace_scene
from phantom_tools.zemax.zemax_session import Run
from phantom_tools.zemax.zrd_reading import first_ray_points

LOG = logging.getLogger("phantom_zemax")

ANGLE_DEG = 30.0
SOURCE_Z_MM = -1.0
SLAB_MM = 5.0
SLAB_HALF_WIDTH_MM = 10.0
FACE_TOLERANCE_MM = 1e-4
SNELL_TOLERANCE = 5e-5  # on the index: the positions are single precision in a compressed ZRD
CALIBRATION_STEPS = 6


def index_from_points(points: list[dict[str, Any]]) -> float:
    """The index from the path's points (see the module docstring).

    Raises
    ------
    RuntimeError
        If the path has no point on the front face (z = 0) or on the rear face (z = 5 mm).
    """

    def at(z: float) -> dict[str, Any] | None:
        return next((p for p in points if abs(p["z"] - z) < FACE_TOLERANCE_MM), None)

    entry, exit_ = at(0.0), at(SLAB_MM)
    if entry is None or exit_ is None:
        raise RuntimeError(f"the path has no point on both faces of the slab: {points}")
    tan_air = math.hypot(entry["x"], entry["y"]) / (0.0 - SOURCE_Z_MM)
    lateral = math.hypot(exit_["x"] - entry["x"], exit_["y"] - entry["y"])
    tan_glass = lateral / SLAB_MM
    return math.sin(math.atan(tan_air)) / math.sin(math.atan(tan_glass))


def measure(
    zos: Any, run: Run, work: Path, set_material: Callable[[Any], None], label: str
) -> dict[str, Any]:
    """Build the slab scene with ``set_material`` applied to the slab, trace one ray, give its index.

    Returns
    -------
    dict
        ``index`` (Snell), ``index_by_get_index`` (``NCE.GetIndex`` on the slab, None if unusable,
        with ``get_index_errors``) and the path's points.
    """
    oss = run.oss
    oss.new(saveifneeded=False)
    oss.make_nonsequential()
    scene.set_system(zos, run, 100_000, layout.WAVELENGTH_UM)
    scene.clear_to_rows(oss, 2)
    slab = scene.make_row(zos, oss, 1, "RectangularVolume")
    scene.place(slab, 0.0, 0.0, 0.0, 0, f"slab of {label}")
    scene.set_parameters(
        zos,
        run,
        slab,
        [
            (("x1halfwidth",), SLAB_HALF_WIDTH_MM, 1, "double"),
            (("y1halfwidth",), SLAB_HALF_WIDTH_MM, 2, "double"),
            (("zlength",), SLAB_MM, 3, "double"),
            (("x2halfwidth",), SLAB_HALF_WIDTH_MM, 4, "double"),
            (("y2halfwidth",), SLAB_HALF_WIDTH_MM, 5, "double"),
        ],
    )
    set_material(slab)
    source = scene.make_row(zos, oss, 2, "SourcePoint")
    scene.place(source, 0.0, 0.0, SOURCE_Z_MM, 0, "one ray")
    source.TiltAboutY = ANGLE_DEG
    scene.set_parameters(
        zos,
        run,
        source,
        [
            (("layoutrays", "numberoflayoutrays"), 1, 1, "int"),
            (("analysisrays", "numberofanalysisrays"), 1, 2, "int"),
            (("powerwatts", "power"), 1.0, 3, "double"),
            (("wavenumber", "wave"), 1, 4, "int"),
            (("coneangle",), 0.0, 6, "double"),
        ],
    )
    oss.update_status()
    errors: list[str] = []
    by_get_index = scene.read_index(oss, 1, errors)
    scene.save_scene(oss, work / "snell.zmx")
    trace = trace_scene(
        zos,
        run,
        layout.MODES["no_fresnel"],
        "snell.ZRD",
        zrd_format="UncompressedFullData",
        scatter=False,
    )
    opener = ZrdSource(oss, trace["zrd_path"])
    reader_used: list[str] = []
    try:
        points = first_ray_points(opener.open, used=reader_used)
    finally:
        opener.close()
    return {
        "label": label,
        "index": index_from_points(points),
        "index_by_get_index": by_get_index,
        "get_index_errors": errors,
        "zrd_reader_used": reader_used[0] if reader_used else None,
        "points": points,
    }


def calibrate_model_glass(
    zos: Any, run: Run, work: Path, target: float, abbe: float = 64.0, dpgf: float = 0.0
) -> dict[str, Any]:
    """The ``nd`` of a model glass whose index at 520 nm is ``target``, found by Snell's law.

    Returns
    -------
    dict
        ``nd``, ``index`` (measured with that ``nd``) and the steps taken.

    Raises
    ------
    RuntimeError
        If the measured index is not within ``SNELL_TOLERANCE`` of ``target`` after
        ``CALIBRATION_STEPS`` steps.
    """
    nd = target
    steps = []
    for _ in range(CALIBRATION_STEPS):
        found = measure(
            zos,
            run,
            work,
            lambda row, nd=nd: scene.apply_model_glass(zos, row, nd, abbe, dpgf),
            f"model glass nd {nd:.6f}",
        )
        steps.append({"nd": nd, "index": found["index"]})
        if abs(found["index"] - target) <= SNELL_TOLERANCE:
            return {"nd": nd, "index": found["index"], "steps": steps}
        nd += target - found["index"]
    raise RuntimeError(f"model glass: Snell index {steps[-1]['index']}, wanted {target}: {steps}")


def snell_overrides(
    zos: Any, run: Run, work: Path, model_targets: list[float]
) -> dict[str, dict[str, Any]]:
    """What Z1 needs from Snell's law when ``GetIndex`` is unusable (``run.settings['index_overrides']``).

    The coverslip's index (N-BK7, which must be RayCrafter's 1.52016) and the ``nd`` of each model
    glass in ``model_targets``.
    """
    overrides: dict[str, dict[str, Any]] = {}
    cover = measure(
        zos, run, work, lambda row: setattr(row, "Material", layout.COVERSLIP_GLASS), "N-BK7"
    )
    overrides["coverslip"] = {"index": cover["index"]}
    for target in model_targets:
        overrides[f"model:{target}"] = calibrate_model_glass(zos, run, work, target)
    return overrides
