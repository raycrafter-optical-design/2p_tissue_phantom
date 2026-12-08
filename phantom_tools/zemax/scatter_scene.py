"""Build the Z1 scene in OpticStudio's non-sequential editor, entirely by script.

``build_scene(run, ...)`` follows ``scatter_layout.py`` (read its diagram first). Every value that
is set is read back, and a value that did not take stops the scene with its name, so that no run is
made of a scene that is not the one asked for. ZOSPy is not imported here (the objects passed in are
duck-typed), so the logic is tested with fakes.

**Assumptions to be confirmed by ``z0_capability_check.py``** (marked ASSUMPTION; Z0 writes what it
found to ``Zemax_reference_output/probe.json`` so that this can be adjusted without guessing):

* Parameter columns are found by their header text (``Cell.Header``); the Par index is only a
  fallback. The headers expected are those of the OpticStudio help for Rectangular Volume,
  Source Volume Rectangle and Detector Rectangle.
* A model glass is a solve (``SolveType.MaterialModel``) on the NSC row's ``MaterialCell``, and its
  index at the system wavelength can be read with ``NCE.GetIndex``. If ``GetIndex`` cannot be
  read, the index at 520 nm is **not verified** (the model glass's ``nd`` is at 587.6 nm).
* The HG bulk scatter is the DLL ``Henyey-Greenstein-bulk.dll`` of ``DLL\\BulkScatter`` with two
  parameters, ``Transmission`` then ``g`` (the OpticStudio help, "Henyey-Greenstein distribution
  model for bulk scattering"), and the row's ``MeanPath`` is the mean free path ``l_s``.
* ``GetParameterName`` / ``SetParameterValue`` are 1-based (the indices are probed, 1 first).
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from phantom_tools.zemax import scatter_layout as layout
from phantom_tools.zemax.zemax_session import Run, plain

LOG = logging.getLogger("phantom_zemax")

# NSC object numbers in the scene
TISSUE, COVERSLIP, WATER, DETECTOR, SOURCE = 1, 2, 3, 4, 5
OBJECT_LABELS = {
    TISSUE: "tissue (scattering volume)",
    COVERSLIP: "coverslip",
    WATER: "water",
    DETECTOR: "detector in water",
    SOURCE: "source volume",
}
TOLERANCE = 1e-9
INDEX_TOLERANCE = 2e-6
# Zemax's own default; relative to each ray's starting power. A reflected child of a few tenths of a
# percent is far above it; the energy budget in meta.json records what is cut.
MINIMUM_RELATIVE_INTENSITY = 1e-6
HG_DLL_WORDS = ("henyey", "greenstein")


def normalise(header: str) -> str:
    """A parameter header as lower-case letters and digits, e.g. ``# X Pixels`` -> ``xpixels``."""
    return re.sub(r"[^a-z0-9]", "", str(header).lower())


def nce_enum(zos: Any, name: str) -> Any:
    """An enumeration of ``ZOSAPI.Editors.NCE`` (e.g. ``ObjectType``)."""
    return getattr(zos.ZOSAPI.Editors.NCE, name)


def parameter_headers(zos: Any, row: Any, limit: int = 40) -> dict[str, int]:
    """The row's parameter columns as ``{normalised header: Par number}``, as the editor shows them."""
    columns = nce_enum(zos, "ObjectColumn")
    found: dict[str, int] = {}
    for number in range(1, limit + 1):
        try:
            header = row.GetObjectCell(getattr(columns, f"Par{number}")).Header
        except Exception:  # noqa: BLE001  (past the last column)
            break
        if header:
            found.setdefault(normalise(header), number)
    return found


def set_parameters(
    zos: Any,
    run: Run,
    row: Any,
    wanted: list[tuple[tuple[str, ...], float, int, str]],
) -> dict[str, float]:
    """Set an object's parameters by header text, and read each back.

    Parameters
    ----------
    wanted : list of (aliases, value, fallback Par number, kind)
        ``aliases`` are normalised headers that may name the parameter (the first present wins);
        ``kind`` is ``"double"`` or ``"int"``.

    Returns
    -------
    dict
        ``{first alias: value read back}``.

    Raises
    ------
    RuntimeError
        If a value does not read back as set.
    """
    columns = nce_enum(zos, "ObjectColumn")
    headers = parameter_headers(zos, row)
    result = {}
    for aliases, value, fallback, kind in wanted:
        number = next((headers[alias] for alias in aliases if alias in headers), None)
        if number is None:
            message = (
                f"object {row.ObjectNumber}: no parameter header among {aliases} "
                f"(found {sorted(headers)}); Par{fallback} would be a guess"
            )
            if not run.settings.get("accept_unverified"):
                raise RuntimeError(message + " (--accept-unverified goes on with the guess)")
            run.warn(message + "; assumed")
            number = fallback
        cell = row.GetObjectCell(getattr(columns, f"Par{number}"))
        if kind == "int":
            cell.IntegerValue = int(value)
            found = float(cell.IntegerValue)
        else:
            cell.DoubleValue = float(value)
            found = float(cell.DoubleValue)
        if abs(found - value) > TOLERANCE * max(1.0, abs(value)):
            raise RuntimeError(
                f"object {row.ObjectNumber}: {aliases[0]} (Par{number}) reads back {found}, "
                f"not {value}"
            )
        result[aliases[0]] = found
    return result


def make_row(zos: Any, oss: Any, number: int, type_name: str) -> Any:
    """Row ``number`` of the NCE, made into an object of type ``type_name`` and read back."""
    row = oss.NCE.GetObjectAt(number)
    kind = getattr(nce_enum(zos, "ObjectType"), type_name)
    row.ChangeType(row.GetObjectTypeSettings(kind))
    row = oss.NCE.GetObjectAt(number)
    if str(row.Type) != type_name and type_name not in str(row.TypeName).replace(" ", ""):
        raise RuntimeError(f"object {number} is {row.Type} ({row.TypeName}), not {type_name}")
    return row


POSITION_TOLERANCE_MM = 1e-9


def place(
    row: Any, x: float, y: float, z: float, inside_of: int = 0, comment: str = ""
) -> dict[str, Any]:
    """Position (mm), ``InsideOf`` and comment of an object, each read back.

    The positions are compared to within 1e-9 mm (OpticStudio stores 0.12, Python makes
    0.1 + 0.02 = 0.12000000000000001, and an exact comparison refused it). If ``InsideOf`` does not
    take through the property, the cell (``InsideOfCell``) is tried. A mismatch raises with exactly
    what was asked and what was read.

    Returns
    -------
    dict
        What was asked and what was read back, for each of x, y, z and inside_of.
    """
    number = row.ObjectNumber
    asked = {"x": x, "y": y, "z": z, "inside_of": inside_of}
    notes: list[str] = []
    row.XPosition, row.YPosition, row.ZPosition = x, y, z
    try:
        row.InsideOf = inside_of
    except Exception as error:  # noqa: BLE001
        notes.append(f"InsideOf property raised {type(error).__name__}: {error}")
    if row.InsideOf != inside_of:
        try:
            row.InsideOfCell.IntegerValue = inside_of
        except Exception as error:  # noqa: BLE001
            notes.append(f"InsideOfCell raised {type(error).__name__}: {error}")
    row.Comment = comment
    read = {
        "x": row.XPosition,
        "y": row.YPosition,
        "z": row.ZPosition,
        "inside_of": row.InsideOf,
    }
    wrong = [
        name
        for name in ("x", "y", "z")
        if abs(read[name] - asked[name]) > POSITION_TOLERANCE_MM * (1 + abs(asked[name]))
    ]
    if read["inside_of"] != inside_of:
        wrong.append("inside_of")
    if wrong:
        raise RuntimeError(
            f"object {number} did not take {wrong}: asked {asked}, read back {read}"
            + (f" ({'; '.join(notes)})" if notes else "")
        )
    return {"asked": asked, "read": read}


def wavelength_count(oss: Any) -> int:
    """The number of wavelengths in the system (1 if it cannot be read)."""
    try:
        return int(oss.SystemData.Wavelengths.NumberOfWavelengths)
    except Exception:  # noqa: BLE001
        return 1


def read_index(oss: Any, object_number: int, errors: list[str] | None = None) -> float | None:
    """The object's index at the first system wavelength, or None if it cannot be read.

    ``NCE.GetIndex(object, n, indexAtWavelength)`` wants ``n`` equal to the system's number of
    wavelengths and an array of that length (Z0 found that ``GetIndex(object, 1)`` fails with
    "numberOfWavelengths does not match indexAtWavelength" when the system has three wavelengths,
    which a new system does). So ``n`` is the system's count, and the call is tried with a .NET
    ``Double`` array and without one (how pythonnet passes an out array is not known); the first
    that returns a positive number wins. What each attempt raised is appended to ``errors``.
    """
    counts = list(dict.fromkeys([wavelength_count(oss), 1]))
    for count in counts:
        for with_array in (True, False):
            try:
                if with_array:
                    from System import Array, Double  # noqa: PLC0415  (pythonnet; absent in tests)

                    values = Array.CreateInstance(Double, count)
                    reply = oss.NCE.GetIndex(object_number, count, values)
                else:
                    values, reply = None, oss.NCE.GetIndex(object_number, count)
                found = _first_index(reply, values)
                if found is not None:
                    return found
                if errors is not None:
                    errors.append(f"n={count} array={with_array}: no positive index in {reply!r}")
            except Exception as error:  # noqa: BLE001
                LOG.debug("GetIndex(%s, %s): %s", object_number, count, error)
                if errors is not None:
                    errors.append(f"n={count} array={with_array}: {type(error).__name__}: {error}")
    return None


def _first_index(reply: Any, passed: Any) -> float | None:
    """The first positive finite number in a ``GetIndex`` reply, or in the array that was passed."""
    candidates = [reply[1]] if isinstance(reply, tuple | list) and len(reply) > 1 else [reply]
    candidates.append(passed)
    for candidate in candidates:
        try:
            value = float(candidate[0])
        except Exception:  # noqa: BLE001
            continue
        if value > 0 and value == value:
            return value
    return None


def apply_model_glass(zos: Any, row: Any, nd: float, abbe: float, dpgf: float) -> None:
    """Give ``row`` a model glass (a Material Model solve on its Material cell)."""
    cell = row.MaterialCell
    solve = cell.CreateSolveType(zos.ZOSAPI.Editors.SolveType.MaterialModel)
    model = solve._S_MaterialModel  # noqa: SLF001  (the ZOS-API's name for the solve's data)
    model.IndexNd, model.AbbeVd, model.dPgF = nd, abbe, dpgf
    cell.SetSolveData(solve)


def set_model_glass(
    zos: Any,
    run: Run,
    row: Any,
    index: float,
    abbe: float = 64.0,
    dpgf: float = 0.0,
) -> dict[str, Any]:
    """Give ``row`` a model glass whose index at the system wavelength is ``index``.

    A model glass is defined by its index at 587.6 nm, so ``nd`` is adjusted until the index read
    back at the system wavelength (520 nm) is ``index``, starting from the ``nd`` that Snell's law
    gave (``run.settings['index_overrides']``, set by Z1's index check) if there is one. If the
    index cannot be read back, that ``nd`` is used and its Snell index stands in for the read-back;
    with none, a warning says that the index at 520 nm is unverified.

    Returns
    -------
    dict
        ``nd``, ``abbe``, ``dpgf`` and ``index_at_system_wavelength`` (None if unreadable).
    """
    # start from the nd that Snell's law found for this index (``run_index_check``), if there is one
    seed = run.settings.get("index_overrides", {}).get(f"model:{index}", {}).get("nd")
    nd = seed if seed is not None else index
    found: float | None = None
    source = "GetIndex"
    for _ in range(8):
        apply_model_glass(zos, row, nd, abbe, dpgf)
        run.oss.update_status()
        found = read_index(run.oss, row.ObjectNumber)
        if found is None:
            override = run.settings.get("index_overrides", {}).get(f"model:{index}")
            if override:
                # GetIndex does not work here; the glass was calibrated by Snell's law instead
                # (``snell_index.calibrate_model_glass``): its nd gives this index at 520 nm.
                nd = override["nd"]
                apply_model_glass(zos, row, nd, abbe, dpgf)
                found = override["index"]
                source = "snell"
                break
            message = (
                f"object {row.ObjectNumber}: the index at the system wavelength could not be "
                f"read (NCE.GetIndex); model glass nd = {nd}, so n(520 nm) is NOT verified"
            )
            if not run.settings.get("accept_unverified"):
                raise RuntimeError(message + " (--accept-unverified goes on)")
            run.warn(message)
            break
        if abs(found - index) <= INDEX_TOLERANCE:
            break
        nd += index - found
    else:
        raise RuntimeError(f"object {row.ObjectNumber}: model glass index {found}, wanted {index}")
    return {
        "nd": nd,
        "abbe": abbe,
        "dpgf": dpgf,
        "index_at_system_wavelength": found,
        "index_from": source if found is not None else "unverified",
    }


def hg_parameter_roles(names: list[str]) -> dict[int, str]:
    """Which position (0-based, in ``names``) is ``transmission`` and which is ``g``.

    ASSUMPTION: the DLL's parameter names contain "transmission" and "g" (or "anisotropy").
    """
    roles = {}
    for position, name in enumerate(names):
        key = normalise(name)
        if key.startswith("trans"):
            roles[position] = "transmission"
        elif key == "g" or key.startswith("g") or "anisotropy" in key or "asymmetry" in key:
            roles.setdefault(position, "g")
    return roles


def hg_dll_parameter_names(dll: Any, index_base: int | None = None) -> tuple[int, list[str]]:
    """``(first index, names)`` of the DLL's parameters.

    With ``index_base`` None the names are read under both bases (0 and 1). If only one gives a full
    list of names the base is that one; if both do, which is right cannot be told from the names
    and this raises, asking for ``--hg-parameter-base``.
    """
    count = int(dll.NumberOfParameters)
    found: dict[int, list[str]] = {}
    for base in (0, 1) if index_base is None else (index_base,):
        try:
            names = [str(dll.GetParameterName(base + k)) for k in range(count)]
        except Exception:  # noqa: BLE001
            continue
        if all(names):
            found[base] = names
    if len(found) == 1:
        return next(iter(found.items()))
    if not found:
        raise RuntimeError(f"cannot read the names of the DLL's {count} parameters")
    raise RuntimeError(
        f"the DLL's {count} parameter names read under both index bases ({found}); "
        "run Z0 and give --hg-parameter-base 0 or 1"
    )


def set_hg_scatter(
    zos: Any,
    run: Run,
    row: Any,
    mean_path_mm: float,
    anisotropy: float,
    dll_name: str | None = None,
    parameter_values: dict[int, float] | None = None,
    index_base: int | None = None,
) -> dict[str, Any]:
    """Volume Physics of ``row``: DLL Defined Scattering with the Henyey-Greenstein bulk DLL.

    Parameters
    ----------
    mean_path_mm : float
        The ``Mean Path`` (the mean free path l_s) in the lens units (mm).
    anisotropy : float
        g.
    dll_name : str, optional
        The DLL's file name; by default the available one whose name has "henyey" and
        "greenstein" in it.
    parameter_values : dict, optional
        ``{index in the DLL's parameter list: value}`` that replaces the guess from the names
        (for when Z0 shows that the names are not the expected ones).

    Returns
    -------
    dict
        What was set and read back: the DLL, its parameters' names and values, the mean path.
    """
    data = row.VolumePhysicsData
    if not data.IsVolumePhysicsAvailable:
        raise RuntimeError(f"object {row.ObjectNumber} has no volume physics")
    data.Model = nce_enum(zos, "VolumePhysicsModelType").DLLDefinedScattering
    settings = data.ModelSettings
    dll = getattr(settings, "_S_DLLDefinedScattering", settings)
    available = [str(name) for name in dll.GetAvailableDLLs()]
    chosen = dll_name or next(
        (name for name in available if all(w in name.lower() for w in HG_DLL_WORDS)), None
    )
    if chosen is None or chosen not in available:
        raise RuntimeError(f"no Henyey-Greenstein bulk DLL among {available}")
    dll.DLL = chosen
    data = row.VolumePhysicsData
    dll = getattr(data.ModelSettings, "_S_DLLDefinedScattering", data.ModelSettings)

    dll.MeanPath = mean_path_mm
    first, names = hg_dll_parameter_names(dll, index_base)
    if parameter_values is None:
        roles = hg_parameter_roles(names)
        if "g" not in roles.values():
            raise RuntimeError(f"no parameter of {chosen} looks like g: {names}")
        values = {
            position: (1.0 if role == "transmission" else anisotropy)
            for position, role in roles.items()
        }
    else:
        values = dict(parameter_values)
    for position, value in values.items():
        if not dll.SetParameterValue(first + position, float(value)):
            raise RuntimeError(f"{chosen}: parameter {names[position]!r} refused {value}")

    found = {names[k]: float(dll.GetParameterValue(first + k)) for k in range(len(names))}
    for position, value in values.items():
        if abs(found[names[position]] - value) > TOLERANCE:
            raise RuntimeError(f"{chosen}: {names[position]!r} reads back {found[names[position]]}")
    if abs(float(dll.MeanPath) - mean_path_mm) > TOLERANCE:
        raise RuntimeError(f"{chosen}: MeanPath reads back {dll.MeanPath}")
    unset = [n for k, n in enumerate(names) if k not in values]
    if unset:
        raise RuntimeError(
            f"{chosen}: parameters {unset} would be left at their defaults ({found}); "
            "give every parameter with --hg-parameters"
        )
    return {
        "dll": chosen,
        "available_dlls": available,
        "mean_path_mm": float(dll.MeanPath),
        "parameters": found,
        "parameter_index_base": first,
    }


def set_source(zos: Any, run: Run, row: Any, ray_count: int, sampling: str) -> dict[str, Any]:
    """The source's rays, power, bulk-scatter mode, polarisation and sampling (each read back).

    Returns
    -------
    dict
        What was found, including whether ``sampling`` was accepted (``sampling_read_back``).
    """
    sources = row.SourcesData
    sources.BulkScatter = nce_enum(zos, "SourceBulkScatterMode").Many
    sources.RandomPolarization = True
    description: dict[str, Any] = {
        "bulk_scatter": str(sources.BulkScatter),
        "random_polarization": bool(sources.RandomPolarization),
        "sampling_requested": sampling,
    }
    try:
        sources.SamplingMethod = getattr(nce_enum(zos, "SourceSamplingMethod"), sampling)
        description["sampling_read_back"] = str(sources.SamplingMethod)
    except Exception as error:  # noqa: BLE001
        run.warn(f"source sampling {sampling!r} was not accepted ({error}); left at the default")
        description["sampling_read_back"] = str(sources.SamplingMethod)
    return description


def clear_to_rows(oss: Any, count: int) -> None:
    """Leave the NCE with exactly ``count`` rows (their contents are set afterwards)."""
    nce = oss.NCE
    while nce.NumberOfObjects < count:
        nce.AddObject()
    while nce.NumberOfObjects > count:
        nce.DeleteRowAt(nce.NumberOfObjects)


# NSC limits that OpticStudio caps (Z0: MaximumIntersectionsPerRay reads back 4000 whatever is asked)
CAPPED_LIMITS = ("MaximumIntersectionsPerRay", "MaximumSegmentsPerRay")
# Z1 stops if a cap reads back below this (OpticStudio's defaults are 100 and 500; Z0 measured 4000)
MIN_TRACE_CAP = 1000


def set_system(zos: Any, run: Run, max_segments: int, wavelength_um: float) -> dict[str, Any]:
    """One wavelength, units and the NSC limits that could silently cut rays short or change splitting.

    OpticStudio's defaults (Z0 found 100 intersections and 500 segments per ray, minimum relative
    ray intensity 1e-3) would cut scattered rays short and drop weak ones. Each value is set and
    read back. The two per-ray limits are **capped by OpticStudio** (Z0: asking 100 000 intersections
    reads back 4000), so a smaller value than asked is accepted for them and recorded as
    ``trace_cap`` (the smaller of the two limits as read back); any other value that does not take
    stops the scene. Rays that reach the cap are counted by the reader.

    The system gets exactly one wavelength (a new system has three, which ``NCE.GetIndex`` needs
    to match). ``SimpleRaySplitting`` is pinned to False and recorded: it is OpticStudio's cheaper
    way of splitting (assumed to be an either/or choice per ray rather than a full split), and whether
    it changes what ``fresnel`` means is for the interface probe to show.
    """
    oss = run.oss
    wavelengths = oss.SystemData.Wavelengths
    found: dict[str, Any] = {"wavelengths_before": int(wavelengths.NumberOfWavelengths)}
    while wavelengths.NumberOfWavelengths > 1:
        wavelengths.RemoveWavelength(wavelengths.NumberOfWavelengths)
    wavelengths.GetWavelength(1).Wavelength = wavelength_um
    data = oss.SystemData.NonSequentialData
    found["wavelength_um"] = float(wavelengths.GetWavelength(1).Wavelength)
    found["lens_units"] = str(oss.SystemData.Units.LensUnits)
    for name, value in (
        ("MaximumIntersectionsPerRay", max_segments),
        ("MaximumSegmentsPerRay", max_segments),
        ("MinimumRelativeRayIntensity", MINIMUM_RELATIVE_INTENSITY),
        ("MinimumAbsoluteRayIntensity", 0.0),
        ("SimpleRaySplitting", False),
    ):
        before = getattr(data, name)
        setattr(data, name, value)
        now = getattr(data, name)
        found[name] = {"before": plain(before), "now": plain(now), "asked": value}
        if name in CAPPED_LIMITS and now < value:
            found[name]["capped_by_opticstudio"] = True
        elif now != value:
            raise RuntimeError(f"NonSequentialData.{name}: asked {value}, reads back {now}")
    found["trace_cap"] = min(found[name]["now"] for name in CAPPED_LIMITS)
    minimum = run.settings.get("min_trace_cap", MIN_TRACE_CAP)
    if found["trace_cap"] < minimum:
        raise RuntimeError(
            f"the per-ray cap reads back {found['trace_cap']}, below {minimum} (Z0 measured 4000): "
            f"a limit did not take, and the escape fractions would be far too low ({found})"
        )
    return found


def face_indices(coat: Any) -> list[int]:
    """The face numbers of an object's coat/scatter data: from 0 if face 0 exists, else from 1."""
    count = int(coat.NumberOfFaces)
    try:
        coat.GetFaceData(0)
        return list(range(count))
    except Exception:  # noqa: BLE001
        return list(range(1, count + 1))


def set_tissue_faces_listing(oss: Any) -> list[dict[str, Any]]:
    """The tissue's faces (number and name) as they are now, from a fresh read."""
    coat = oss.NCE.GetObjectAt(TISSUE).CoatScatterData
    return [
        {"face": face, "name": str(coat.GetFaceData(face).FaceName)} for face in face_indices(coat)
    ]


def face_state(data: Any) -> dict[str, Any]:
    """What a face's coat/scatter data says about itself (each property may be missing)."""
    state: dict[str, Any] = {}
    for name in (
        "FaceNumber",
        "FaceName",
        "FaceIs",
        "IsCustom",
        "IsProfile",
        "IsReadOnly",
        "IsValid",
    ):
        try:
            state[name] = plain(getattr(data, name))
        except Exception as error:  # noqa: BLE001
            state[name] = f"unreadable: {type(error).__name__}"
    return state


def set_tissue_faces(
    zos: Any,
    row: Any,
    open_face: int | None,
    oss: Any = None,
    only_face: int | None = None,
) -> list[dict[str, Any]]:
    """Make every face of the tissue absorbing except ``open_face`` (the top, to the coverslip).

    RayCrafter's sample loses a photon that leaves by the sides or the bottom ("a matched,
    absorbing exit, as in the paper"); in air those faces would reflect it back in (Fresnel and
    total internal reflection beyond 48.5 deg). With ``open_face`` None every face is absorbing.
    With ``only_face`` given, that face alone is made absorbing (``find_top_face`` uses this).

    A Rectangular Volume has **three** faces here (Z0: ``NumberOfFaces`` is 3, numbered from 0):
    ``0, Side Faces`` (all four), ``1, Front Face`` (at the object's z, here the bottom, -10 mm) and
    ``2, Back Face`` (the top, z = 0, touching the coverslip). The top is left as it is: it is
    coincident with the coverslip's front face and the later object (the coverslip) governs a shared
    face, so a setting on the tissue's Back Face has no effect (Z0, fourth run).

    Each face is switched to custom settings first (``UseCustomSettings``, when ``IsCustom`` is
    false), set, and then **read again from a fresh** ``GetFaceData`` **and from the object
    fetched anew** (the first Z0 run's read-back of the same data object passed while the setting had
    no effect on the trace). A face that does not read back as Absorbing raises, with what was asked
    and what each read gave.

    Returns
    -------
    list of dict
        Each face's state before, after (fresh read) and asked.
    """
    absorbing = nce_enum(zos, "FaceIsType").Absorbing
    number = row.ObjectNumber
    report = []
    for face in face_indices(row.CoatScatterData):
        data = row.CoatScatterData.GetFaceData(face)
        before = face_state(data)
        wanted = face == only_face if only_face is not None else face != open_face
        notes: list[str] = []
        if wanted:
            if before.get("IsCustom") is False or before.get("IsProfile") is True:
                try:
                    data.UseCustomSettings()
                except Exception as error:  # noqa: BLE001
                    notes.append(f"UseCustomSettings raised {type(error).__name__}: {error}")
            data = row.CoatScatterData.GetFaceData(face)
            data.FaceIs = absorbing
        fresh = row.CoatScatterData.GetFaceData(face)
        again = None
        if oss is not None:
            again = oss.NCE.GetObjectAt(number).CoatScatterData.GetFaceData(face)
        reads = {
            "fresh": str(fresh.FaceIs),
            "object_refetched": str(again.FaceIs) if again else None,
        }
        report.append(
            {
                "face": face,
                "asked": "Absorbing" if wanted else "left as it is",
                "before": before,
                "after": face_state(fresh),
                "reads": reads,
                "notes": notes,
            }
        )
        if wanted and any(v not in (None, "Absorbing") for v in reads.values()):
            raise RuntimeError(
                f"object {number} ({getattr(row, 'TypeName', '?')}) face {face}: asked "
                f"Absorbing, read back {reads} (before: {before}; {notes})"
            )
    return report


def build_scene(
    zos: Any,
    run: Run,
    *,
    scattering_length_um: float,
    depth_um: float,
    ray_count: int,
    water_index: float,
    sampling: str = "Sobol",
    max_segments: int = 100_000,
    hg_dll: str | None = None,
    hg_parameter_values: dict[int, float] | None = None,
    hg_index_base: int | None = None,
    top_face: int | None = None,
    absorb_tissue_faces: bool = True,
    only_absorb_face: int | None = None,
) -> dict[str, Any]:
    """Make the whole scene in a new non-sequential system and return a description of it.

    ``only_absorb_face`` makes that face alone absorbing (to find the top face).

    ``top_face`` is the number of the tissue's face that touches the coverslip; every other face of
    the tissue is made absorbing (the sides and bottom are matched exits, as in RayCrafter). With
    ``top_face`` None and ``absorb_tissue_faces`` every face is absorbing (``find_top_face`` uses
    that); with ``absorb_tissue_faces`` False the faces are left as they are (air round the cube).

    The caller saves the system. Raises ``RuntimeError`` naming whatever did not take.
    """
    oss = run.oss
    oss.new(saveifneeded=False)
    oss.make_nonsequential()
    description: dict[str, Any] = {
        "system": set_system(zos, run, max_segments, layout.WAVELENGTH_UM),
    }
    clear_to_rows(oss, 5)
    half = layout.TISSUE_SIZE_MM / 2.0
    top = layout.depth_mm(depth_um)
    thickness = layout.COVERSLIP_THICKNESS_MM
    standoff = thickness + layout.DETECTOR_STANDOFF_MM
    source_half = [width / 2.0 for width in layout.SOURCE_FULL_WIDTH_MM]

    def volume(number: int, length: float, z_front: float, comment: str) -> Any:
        row = make_row(zos, oss, number, "RectangularVolume")
        place(row, 0.0, 0.0, z_front, 0, comment)
        return row, set_parameters(
            zos,
            run,
            row,
            [
                (("x1halfwidth",), half, 1, "double"),
                (("y1halfwidth",), half, 2, "double"),
                (("zlength",), length, 3, "double"),
                (("x2halfwidth",), half, 4, "double"),
                (("y2halfwidth",), half, 5, "double"),
            ],
        )

    tissue, tissue_parameters = volume(
        TISSUE, layout.TISSUE_SIZE_MM, -layout.TISSUE_SIZE_MM, "tissue"
    )
    description["tissue"] = {
        "parameters": tissue_parameters,
        "model_glass": set_model_glass(zos, run, tissue, layout.TISSUE_INDEX),
        "scatter": set_hg_scatter(
            zos,
            run,
            tissue,
            scattering_length_um / 1000.0,
            layout.ANISOTROPY_G,
            hg_dll,
            hg_parameter_values,
            hg_index_base,
        ),
        "faces": set_tissue_faces(zos, tissue, top_face, oss, only_absorb_face)
        if absorb_tissue_faces
        else "not set",
        "top_face": top_face,
    }
    cover, cover_parameters = volume(COVERSLIP, thickness, 0.0, "coverslip")
    cover.Material = layout.COVERSLIP_GLASS
    run.oss.update_status()
    cover_index = read_index(oss, COVERSLIP)
    description["coverslip"] = {
        "parameters": cover_parameters,
        "material": str(cover.Material),
        "index_at_system_wavelength": cover_index
        if cover_index is not None
        else run.settings.get("index_overrides", {}).get("coverslip", {}).get("index"),
        "index_from": _index_source(run, cover_index),
        "index_expected": layout.COVERSLIP_INDEX,
    }
    check_index(
        run, "coverslip", cover_index, layout.COVERSLIP_INDEX, layout.COVERSLIP_INDEX_TOLERANCE
    )
    water, water_parameters = volume(WATER, layout.WATER_THICKNESS_MM, thickness, "water")
    description["water"] = {
        "parameters": water_parameters,
        "model_glass": set_model_glass(zos, run, water, water_index),
    }

    detector = make_row(zos, oss, DETECTOR, "DetectorRectangle")
    place(detector, 0.0, 0.0, standoff, WATER, "detector in water")
    # A detector with no material lets rays through (it is transparent, like air), so escaping light
    # would be counted again after reflecting at the water surface.
    detector.Material = "ABSORB"
    if str(detector.Material).upper() != "ABSORB":
        raise RuntimeError(f"the detector's material reads back {detector.Material!r}, not ABSORB")
    description["detector"] = {
        "material": str(detector.Material),
        "parameters": set_parameters(
            zos,
            run,
            detector,
            [
                (("xhalfwidth",), half, 1, "double"),
                (("yhalfwidth",), half, 2, "double"),
                (("xpixels", "numberxpixels"), 1, 3, "int"),
                (("ypixels", "numberypixels"), 1, 4, "int"),
            ],
        ),
        "z_mm": standoff,
    }

    source = make_row(zos, oss, SOURCE, "SourceVolumeRectangular")
    # the slab's top face is at the depth, so its centre is half its thickness deeper
    place(source, 0.0, 0.0, -(top + source_half[2]), TISSUE, "isotropic source volume")
    description["source"] = {
        "parameters": set_parameters(
            zos,
            run,
            source,
            [
                (("analysisrays", "numberofanalysisrays"), ray_count, 2, "int"),
                (("layoutrays", "numberoflayoutrays"), 20, 1, "int"),
                (("powerwatts", "power"), layout.SOURCE_POWER_W, 3, "double"),
                (("wavenumber", "wave"), 1, 4, "int"),
                (("xhalfwidth",), source_half[0], 6, "double"),
                (("yhalfwidth",), source_half[1], 7, "double"),
                (("zhalfwidth",), source_half[2], 8, "double"),
            ],
        ),
        "z_centre_mm": -(top + source_half[2]),
        **set_source(zos, run, source, ray_count, sampling),
    }
    description["objects"] = OBJECT_LABELS
    run.oss.update_status()
    return description


def _index_source(run: Run, read_back: float | None) -> str:
    """Where the coverslip's index came from: GetIndex, Snell's law (if it was measured) or nowhere."""
    if read_back is not None:
        return "GetIndex"
    if run.settings.get("index_overrides", {}).get("coverslip", {}).get("index") is not None:
        return "snell"
    return "unverified"


def check_index(
    run: Run, label: str, found: float | None, expected: float, tolerance: float
) -> None:
    """The index read back against the one expected (RayCrafter's); stops the scene if they differ.

    An index that cannot be read stops it too, unless ``--accept-unverified`` was given.
    """
    if found is None:
        found = run.settings.get("index_overrides", {}).get(label, {}).get("index")
        if found is not None:  # measured by Snell's law (``snell_index``), GetIndex being unusable
            if abs(found - expected) > tolerance:
                raise RuntimeError(
                    f"the {label}'s index is {found} (Snell), RayCrafter's is {expected}"
                )
            return
        message = f"the {label}'s index at the system wavelength cannot be read (NCE.GetIndex)"
        if not run.settings.get("accept_unverified"):
            raise RuntimeError(message + " (--accept-unverified goes on)")
        run.warn(message + ": not verified")
    elif abs(found - expected) > tolerance:
        raise RuntimeError(f"the {label}'s index is {found}, RayCrafter's is {expected}")


def describe_scene(zos: Any, oss: Any) -> list[dict[str, Any]]:
    """Every object as the editor shows it (type, place, material, parameters), for ``meta.json``."""
    columns = nce_enum(zos, "ObjectColumn")
    rows = []
    for number in range(1, oss.NCE.NumberOfObjects + 1):
        row = oss.NCE.GetObjectAt(number)
        parameters = {}
        for header, par in parameter_headers(zos, row).items():
            cell = row.GetObjectCell(getattr(columns, f"Par{par}"))
            parameters[header] = plain(cell.Value)
        rows.append(
            {
                "object": number,
                "type": str(row.TypeName),
                "comment": str(row.Comment),
                "inside_of": int(row.InsideOf),
                "position_mm": [row.XPosition, row.YPosition, row.ZPosition],
                "material": str(row.Material),
                "parameters": parameters,
            }
        )
    return rows


def save_scene(oss: Any, path: Path) -> None:
    """Save the system (OpticStudio also writes a ``.ZDA`` beside it)."""
    oss.save_as(str(path))
