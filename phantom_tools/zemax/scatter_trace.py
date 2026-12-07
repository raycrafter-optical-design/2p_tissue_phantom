"""Trace a scene with OpticStudio's NSC ray trace tool, saving a ZRD, and open that ZRD to read.

ZOSPy is not imported here (the objects passed in are duck-typed). The NSC tool's properties are
those of ``INSCRayTrace`` in ZOSPy's stubs; a property this OpticStudio lacks is recorded as such
rather than stopping the run.

**ASSUMPTIONS to be confirmed by ``z0_capability_check.py``:**

* ``SaveRaysFile`` is a bare file name and the ZRD is written beside the saved system file (the
  Ansys examples do this: "saves to same directory as lens file"). So the system is saved in the ZRD
  scratch folder first, and ``zrd_found_at`` says where the ZRD was found. A ZRD must never be in
  the run's output folder, which is copied into the repository.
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

from phantom_tools.zemax import scatter_layout as layout
from phantom_tools.zemax import scatter_scene as scene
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
    zrd_name: str,
    *,
    seed: int = 1,
    cores: int | None = None,
    zrd_format: str = "CompressedBasicData",
    zrd_filter: str | None = None,
    scatter: bool = True,
) -> dict[str, Any]:
    """Run the NSC ray trace of the scene in ``run.oss`` and save the rays to ``zrd_name``.

    The system must have been saved already (``scene.save_scene``); the ZRD is written beside it.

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
        tool.SaveRaysFile = zrd_name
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
    if not system_file:
        raise RuntimeError("the system has not been saved, so the ZRD's place is unknown")
    found = find_zrd(zrd_name, Path(system_file).parent)
    report["zrd_found_at"] = plain(str(found))
    report["zrd_bytes"] = found.stat().st_size
    report["zrd_path"] = found
    return report


def find_zrd(name: str, scene_folder: Path) -> Path:
    """The ZRD written beside the saved system.

    Raises
    ------
    FileNotFoundError
        If it is not there.
    """
    found = scene_folder / name
    if not found.exists():
        raise FileNotFoundError(f"no ZRD {name!r} beside the saved system in {scene_folder}")
    return found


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
        """A fresh ``IZRDReaderResults`` for the file.

        OpticStudio lets one system tool be open at a time (a second ``Open...`` returns None), so
        the reader opened before is closed first.
        """
        self.close()
        reader = self.oss.Tools.OpenRayDatabaseReader()
        if reader is None:
            raise RuntimeError("OpenRayDatabaseReader returned None (another tool is open?)")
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


FACE_TEST_RAYS = 2000
FACE_TEST_DEPTH_UM = 50


def find_top_face(
    zos: Any, run: Run, work: Path, *, water_index: float, sampling: str, max_segments: int, **build
) -> dict[str, Any]:
    """Which face of the tissue cube touches the coverslip, found by absorbing one face at a time.

    A Rectangular Volume has three faces for coat/scatter settings (Z0), and which is the top is
    not known. Isotropic rays from a source 50 um deep, without scattering, that go up must leave by
    the top face. So: trace once with the faces as they are (the baseline detector flux), then once
    for each face with that face alone absorbing. The face whose absorption removes the flux (below
    1 % of the baseline) is the top; the others leave it alone.

    Raises
    ------
    RuntimeError
        If no face, or more than one, removes the flux. If none does, ``FaceIs = Absorbing`` has no
        effect on the trace (the message says so, with the fresh read-back of each face); give
        ``--tissue-top-face`` only if the flux can be read but the test is wrong.

    Returns
    -------
    dict
        ``top_face``, the baseline flux, the flux (W) with each face absorbing, and each face's
        read-back state.
    """
    kwargs = dict(
        scattering_length_um=layout.SCATTERING_LENGTHS_UM[-1],
        depth_um=FACE_TEST_DEPTH_UM,
        ray_count=FACE_TEST_RAYS,
        water_index=water_index,
        sampling=sampling,
        max_segments=max_segments,
        **build,
    )

    def flux_of(name: str, **options: Any) -> tuple[float, dict[str, Any]]:
        description = scene.build_scene(zos, run, **kwargs, **options)
        scene.save_scene(run.oss, work / f"{name}.zmx")
        trace_scene(zos, run, layout.MODES["no_fresnel"], f"{name}.ZRD", scatter=False)
        value = detector_flux(run.oss, scene.DETECTOR).get("pixel_0")
        if not isinstance(value, float):
            raise RuntimeError(
                f"the detector's flux cannot be read ({value}): give --tissue-top-face"
            )
        return value, description

    baseline, description = flux_of("faces_baseline", absorb_tissue_faces=False)
    faces = [entry["face"] for entry in scene.set_tissue_faces_listing(run.oss)]
    flux: dict[int, float] = {}
    state: dict[int, Any] = {}
    for face in faces:
        flux[face], described = flux_of(f"faces_{face}", only_absorb_face=face, top_face=None)
        state[face] = described["tissue"]["faces"]
    removed = [face for face, value in flux.items() if value < 0.01 * baseline]
    report = {"baseline_flux_w": baseline, "flux_w_with_face_absorbing": flux, "face_state": state}
    if baseline <= 0:
        raise RuntimeError(f"no light reaches the detector with the faces as they are: {report}")
    if not removed and all(abs(v - baseline) < 0.01 * baseline for v in flux.values()):
        raise RuntimeError(
            "making a face Absorbing had no effect on the detector flux, for any face "
            f"(the setting reads back but the trace ignores it): {report}"
        )
    if len(removed) != 1:
        raise RuntimeError(f"exactly one face should remove the flux, not {removed}: {report}")
    return {"top_face": removed[0], **report}
