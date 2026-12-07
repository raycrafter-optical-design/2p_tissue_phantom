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
from phantom_tools.zemax.zrd_reading import ReadSetup, read_zrd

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


TOP_FACE_WORDS = ("back", "rear")
LEFT_SCENE_LIMIT = 1e-3  # fraction of the power that may leave the closed cube into air
ABSORPTION_EFFECT_MIN = 0.01  # the closed cube must lose at least this fraction less to air


def top_face_from_names(faces: list[dict[str, Any]]) -> int:
    """The number of the tissue's top face from the faces' names.

    The cube is placed with its front face at z = -10 mm (the object's own z) and extends +z, so
    its **back face** is at z = 0, touching the coverslip. Z0's fourth run named a Rectangular
    Volume's faces ``0, Side Faces``, ``1, Front Face`` and ``2, Back Face``, and absorbing face 1
    changed the detector's flux while absorbing face 2 did not, which fits Front at the bottom.
    The name is the evidence here because face 2 cannot be tested by absorbing it (see
    ``find_top_face``).

    Raises
    ------
    RuntimeError
        If not exactly one face is named back or rear.
    """
    found = [
        face["face"]
        for face in faces
        if any(word in str(face["name"]).lower() for word in TOP_FACE_WORDS)
    ]
    if len(found) != 1:
        raise RuntimeError(
            f"expected one face named back or rear among {[f['name'] for f in faces]}: "
            "give --tissue-top-face"
        )
    return found[0]


def find_top_face(
    zos: Any, run: Run, work: Path, *, water_index: float, sampling: str, max_segments: int, **build
) -> dict[str, Any]:
    """The tissue's top face (the one touching the coverslip), checked by where the power goes.

    The top is the face named *Back Face* (``top_face_from_names``). It cannot be found by making
    it absorbing: it is coincident with the coverslip's front face, and where two objects share a
    face OpticStudio's nesting rule lets the later object in the editor (the coverslip) govern it
    (Zemax's support article on overlapping objects says this for overlaps, and no source found
    says it for exactly coincident faces), so the tissue's setting for that face has no effect, as
    Z0's fourth run saw (flux 0.516 W before and after). What matters is the other faces:
    two traces without scattering, one with every face as it is (the cube in air: light leaves by
    the sides and bottom) and one with every face but the top absorbing. The check passes when the
    first loses power to air (``left_the_scene``) and the second loses almost none, so the setting
    took effect on the sides and bottom, and the top stays open.

    Also traces with the sides alone, and the bottom alone, absorbing. They give the same detector
    flux when rays that return upwards need both (a ray that total-internally reflects off a side
    and then the bottom is removed by either), as Z0's fourth run saw (0.4945 W each).

    Raises
    ------
    RuntimeError
        If the top face cannot be named, or making the other faces absorbing leaves more than
        0.1 % of the power leaving into air, or changes nothing.

    Returns
    -------
    dict
        ``top_face``, its name, and the power fractions (detector, left the scene, absorbed at
        object 1) with the faces as they are, with all but the top absorbing, and with each other
        face absorbing alone.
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

    def traced(name: str, **options: Any) -> dict[str, Any]:
        description = scene.build_scene(zos, run, **kwargs, **options)
        scene.save_scene(run.oss, work / f"{name}.zmx")
        trace = trace_scene(zos, run, layout.MODES["no_fresnel"], f"{name}.ZRD", scatter=False)
        source = ZrdSource(run.oss, trace["zrd_path"])
        try:
            summary = read_zrd(
                source.open,
                ReadSetup(scene.DETECTOR, scene.COVERSLIP, description["system"]["trace_cap"]),
                reader="auto",
            )
        finally:
            source.close()
        fractions = summary.budget(layout.SOURCE_POWER_W)["fractions_of_emitted"]
        return {
            "detector_flux_w": detector_flux(run.oss, scene.DETECTOR).get("pixel_0"),
            "fractions_of_emitted": fractions,
            "faces": description["tissue"]["faces"],
        }

    baseline = traced("faces_baseline", absorb_tissue_faces=False)
    top = top_face_from_names(scene.set_tissue_faces_listing(run.oss))
    others = [
        face["face"] for face in scene.set_tissue_faces_listing(run.oss) if face["face"] != top
    ]
    closed = traced("faces_closed", top_face=top)
    alone = {face: traced(f"faces_only_{face}", only_absorb_face=face) for face in others}
    left_before = baseline["fractions_of_emitted"].get("left_the_scene", 0.0)
    left_after = closed["fractions_of_emitted"].get("left_the_scene", 0.0)
    report = {
        "top_face": top,
        "top_face_name": next(
            f["name"] for f in scene.set_tissue_faces_listing(run.oss) if f["face"] == top
        ),
        "faces_as_they_are": baseline,
        "all_but_top_absorbing": closed,
        "one_face_absorbing": {str(face): value for face, value in alone.items()},
        "left_the_scene_before_and_after": [left_before, left_after],
    }
    if left_after > LEFT_SCENE_LIMIT:
        raise RuntimeError(
            f"with every face but the top absorbing {left_after:.3f} of the power still leaves "
            f"into air: the setting did not take effect: {report}"
        )
    if left_before - left_after < ABSORPTION_EFFECT_MIN:
        raise RuntimeError(
            f"making the faces absorbing changed the power leaving into air by only "
            f"{left_before - left_after:.4f}: it cannot be told whether it took effect: {report}"
        )
    return report
