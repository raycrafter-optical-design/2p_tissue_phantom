"""Trace a scene with OpticStudio's NSC ray trace tool, saving a ZRD, and open that ZRD to read.

ZOSPy is not imported here (the objects passed in are duck-typed). The NSC tool's properties are
those of ``INSCRayTrace`` in ZOSPy's stubs; a property this OpticStudio lacks is recorded as such
rather than stopping the run.

**ASSUMPTIONS to be confirmed by ``z0_capability_check.py``:**

* ``SaveRaysFile`` accepts an absolute path. If the ZRD is not found there it is looked for beside
  the scene file, and ``zrd_found_at`` says where it was.
* ``tool.Filter`` is the ray-save filter and takes the same strings as OpticStudio's filter box
  (``H<n>``: the ray hit object n; ``B<n>``: it bulk scattered in object n).
* ``NCE.GetDetectorData(object, pixel, 0)`` returns ``(ok, value)``, the flux in watts, and pixel 0
  is the total over the detector.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

from phantom_tools.zemax.scatter_layout import Mode
from phantom_tools.zemax.zemax_session import Run, plain

LOG = logging.getLogger("phantom_zemax")

ZRD_FORMATS = ("UncompressedFullData", "CompressedBasicData", "CompressedFullData")
TOOL_PROPERTIES = (
    "SplitNSCRays",
    "ScatterNSCRays",
    "UsePolarization",
    "IgnoreErrors",
    "SaveRays",
    "SaveRaysFile",
    "ZRDFormat",
    "Filter",
    "NumberOfCores",
    "RayMultiplier",
    "DeadRayThreshold",
)


def trace_scene(
    zos: Any,
    run: Run,
    mode: Mode,
    zrd_path: Path,
    *,
    seed: int = 1,
    cores: int | None = None,
    zrd_format: str = "CompressedBasicData",
    zrd_filter: str | None = None,
    scatter: bool = True,
) -> dict[str, Any]:
    """Run the NSC ray trace of the scene in ``run.oss`` and save the rays to ``zrd_path``.

    Returns
    -------
    dict
        The tool's settings as read back, the run time, the ZRD's size and where it was found, the
        total ray energy, and any error message. Raises ``RuntimeError`` if the trace failed.
    """
    tool = run.oss.Tools.OpenNSCRayTrace()
    report: dict[str, Any] = {"requested": {"mode": mode.name, "seed": seed, "scatter": scatter}}
    try:
        tool.SplitNSCRays = mode.split_rays
        tool.UsePolarization = mode.use_polarization
        tool.ScatterNSCRays = scatter
        tool.IgnoreErrors = True
        tool.SaveRays = True
        tool.SaveRaysFile = str(zrd_path)
        try:
            tool.ZRDFormat = getattr(zos.ZOSAPI.Tools.RayTrace.ZRDFormatType, zrd_format)
        except Exception as error:  # noqa: BLE001
            run.warn(f"ZRD format {zrd_format!r} not set ({error}); the default is used")
        if zrd_filter:
            tool.Filter = zrd_filter
        if cores:
            tool.NumberOfCores = int(cores)
        tool.SetRandomSeed(int(seed))
        tool.ClearDetectors(0)
        report["tool_settings"] = {
            name: plain(getattr(tool, name, "absent")) for name in TOOL_PROPERTIES
        }
        started = time.monotonic()
        tool.RunAndWaitForCompletion()
        report["seconds"] = round(time.monotonic() - started, 2)
        report["succeeded"] = bool(tool.Succeeded)
        report["error_message"] = str(tool.ErrorMessage)
        try:
            report["total_ray_energy_w"] = float(tool.GetTotalRayEnergy())
        except Exception as error:  # noqa: BLE001
            report["total_ray_energy_w"] = f"unreadable: {error}"
    finally:
        tool.Close()
    if not report["succeeded"]:
        raise RuntimeError(f"NSC ray trace failed: {report['error_message']}")
    system_file = str(run.oss.SystemFile)
    found = find_zrd(zrd_path, Path(system_file).parent if system_file else None)
    report["zrd_found_at"] = str(found)
    report["zrd_bytes"] = found.stat().st_size
    report["zrd_path"] = found
    return report


def find_zrd(requested: Path, scene_folder: Path | None) -> Path:
    """Where the ZRD is: the requested path, else beside the scene file.

    Raises
    ------
    FileNotFoundError
        If it is in neither place.
    """
    candidates = [requested]
    if scene_folder is not None:
        candidates.append(scene_folder / requested.name)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"no ZRD at {[str(c) for c in candidates]}")


def detector_flux(oss: Any, detector_object: int) -> dict[str, Any]:
    """The detector's own flux (W), as OpticStudio counted it, for pixels 0 (total) and 1."""
    found: dict[str, Any] = {}
    for pixel in (0, 1):
        try:
            reply = oss.NCE.GetDetectorData(detector_object, pixel, 0)
            ok, value = (reply[0], reply[1]) if isinstance(reply, tuple | list) else (True, reply)
            found[f"pixel_{pixel}"] = float(value) if ok else "refused"
        except Exception as error:  # noqa: BLE001
            found[f"pixel_{pixel}"] = f"unreadable: {error}"
    return found


class ZrdSource:
    """Opens the same ZRD as often as needed and closes every reader it opened.

    ``open`` is the ``open_results`` callable of ``zrd_reading.read_zrd``.
    """

    def __init__(self, oss: Any, path: Path, reader_filter: str | None = None) -> None:
        self.oss, self.path, self.reader_filter = oss, path, reader_filter
        self.readers: list[Any] = []

    def open(self) -> Any:
        """A fresh ``IZRDReaderResults`` for the file."""
        reader = self.oss.Tools.OpenRayDatabaseReader()
        self.readers.append(reader)
        reader.ZRDFile = str(self.path)
        if self.reader_filter:
            reader.Filter = self.reader_filter
        reader.RunAndWaitForCompletion()
        if not reader.Succeeded:
            raise RuntimeError(f"ZRD reader: {reader.ErrorMessage}")
        return reader.GetResults()

    def close(self) -> None:
        """Close every reader opened."""
        for reader in self.readers:
            try:
                reader.Close()
            except Exception as error:  # noqa: BLE001
                LOG.debug("closing a ZRD reader: %s", error)
        self.readers.clear()
