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
            run.warn(
                f"object {row.ObjectNumber}: no parameter header among {aliases} "
                f"(found {sorted(headers)}); assumed Par{fallback}"
            )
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


def place(row: Any, x: float, y: float, z: float, inside_of: int = 0, comment: str = "") -> None:
    """Position (mm), ``InsideOf`` and comment of an object, each read back."""
    row.XPosition, row.YPosition, row.ZPosition = x, y, z
    row.InsideOf = inside_of
    row.Comment = comment
    if (row.XPosition, row.YPosition, row.ZPosition) != (x, y, z) or row.InsideOf != inside_of:
        raise RuntimeError(f"object {row.ObjectNumber} did not take its position or InsideOf")


def read_index(oss: Any, object_number: int) -> float | None:
    """The object's index at the first system wavelength, or None if it cannot be read.

    ASSUMPTION: ``NCE.GetIndex(object, 1)`` returns ``(count, [index])`` under pythonnet.
    """
    try:
        reply = oss.NCE.GetIndex(object_number, 1)
        values = reply[1] if isinstance(reply, tuple | list) else reply
        return float(values[0])
    except Exception as error:  # noqa: BLE001
        LOG.debug("GetIndex(%s): %s", object_number, error)
        return None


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
    back at the system wavelength (520 nm) is ``index``. If the index cannot be read back, the
    glass is left with ``nd = index`` and a warning says that the index at 520 nm is unverified.

    Returns
    -------
    dict
        ``nd``, ``abbe``, ``dpgf`` and ``index_at_system_wavelength`` (None if unreadable).
    """
    nd = index
    found: float | None = None
    for _ in range(8):
        cell = row.MaterialCell
        solve = cell.CreateSolveType(zos.ZOSAPI.Editors.SolveType.MaterialModel)
        model = solve._S_MaterialModel  # noqa: SLF001  (the ZOS-API's name for the solve's data)
        model.IndexNd, model.AbbeVd, model.dPgF = nd, abbe, dpgf
        cell.SetSolveData(solve)
        run.oss.update_status()
        found = read_index(run.oss, row.ObjectNumber)
        if found is None:
            run.warn(
                f"object {row.ObjectNumber}: the index at the system wavelength could not be "
                f"read (NCE.GetIndex); model glass nd = {nd}, so n(520 nm) is NOT verified"
            )
            break
        if abs(found - index) <= INDEX_TOLERANCE:
            break
        nd += index - found
    else:
        raise RuntimeError(f"object {row.ObjectNumber}: model glass index {found}, wanted {index}")
    return {"nd": nd, "abbe": abbe, "dpgf": dpgf, "index_at_system_wavelength": found}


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


def hg_dll_parameter_names(dll: Any) -> tuple[int, list[str]]:
    """``(first index, names)`` of the DLL's parameters; the indices are probed (1 first, then 0)."""
    count = int(dll.NumberOfParameters)
    for first in (1, 0):
        try:
            names = [str(dll.GetParameterName(first + k)) for k in range(count)]
        except Exception:  # noqa: BLE001
            continue
        if all(names):
            return first, names
    raise RuntimeError(f"cannot read the names of the DLL's {count} parameters")


def set_hg_scatter(
    zos: Any,
    run: Run,
    row: Any,
    mean_path_mm: float,
    anisotropy: float,
    dll_name: str | None = None,
    parameter_values: dict[int, float] | None = None,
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
    first, names = hg_dll_parameter_names(dll)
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
        run.warn(f"{chosen}: parameters {unset} were left at their defaults ({found})")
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


def set_system(zos: Any, run: Run, max_segments: int, wavelength_um: float) -> dict[str, Any]:
    """Wavelength, units and the NSC limits that would silently cut rays short.

    The defaults stop a ray after 100 segments and drop rays below an absolute power of about
    1e-6 W; with 5e5 rays of 1 W in total each ray has 2e-6 W, so both would change the answer.
    """
    oss = run.oss
    oss.SystemData.Wavelengths.GetWavelength(1).Wavelength = wavelength_um
    data = oss.SystemData.NonSequentialData
    found: dict[str, Any] = {
        "wavelength_um": float(oss.SystemData.Wavelengths.GetWavelength(1).Wavelength)
    }
    found["lens_units"] = str(oss.SystemData.Units.LensUnits)
    for name, value in (
        ("MaximumIntersectionsPerRay", max_segments),
        ("MaximumSegmentsPerRay", max_segments),
        ("MinimumRelativeRayIntensity", 1e-9),
        ("MinimumAbsoluteRayIntensity", 0.0),
    ):
        before = getattr(data, name)
        try:
            setattr(data, name, value)
        except Exception as error:  # noqa: BLE001
            run.warn(f"NonSequentialData.{name} refused {value} ({error}); it stays {before}")
        found[name] = {"before": plain(before), "now": plain(getattr(data, name)), "asked": value}
    return found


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
) -> dict[str, Any]:
    """Make the whole scene in a new non-sequential system and return a description of it.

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
        ),
    }
    cover, cover_parameters = volume(COVERSLIP, thickness, 0.0, "coverslip")
    cover.Material = layout.COVERSLIP_GLASS
    description["coverslip"] = {"parameters": cover_parameters, "material": str(cover.Material)}
    water, water_parameters = volume(WATER, layout.WATER_THICKNESS_MM, thickness, "water")
    description["water"] = {
        "parameters": water_parameters,
        "model_glass": set_model_glass(zos, run, water, water_index),
    }

    detector = make_row(zos, oss, DETECTOR, "DetectorRectangle")
    place(detector, 0.0, 0.0, standoff, WATER, "detector in water")
    description["detector"] = {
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
