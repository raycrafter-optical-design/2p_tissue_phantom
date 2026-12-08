"""What the virtual-objective (MRC-LMB DLL) Zemax run does, and the checks on what it returns.

Issue #5. ``objective_dll_reference.py`` is the uv single-file script that runs OpticStudio; this
module holds everything it needs that does not need Zemax, so that it can be tested on any computer:
the objectives' values, the system each one becomes, the fields and pupil heights, and the
sine-condition check.

The DLL
-------
``ImmersionObjective.dll`` (David Nguyen, MRC Laboratory of Molecular Biology, posted on the Zemax
Community Code Exchange in 2020, thread 319) is a sequential user-defined surface that implements
Hwang and Lee's immersion-objective model (Opt. Express 16, 21170, 2008): one spherical surface of
radius ``n f`` centred on the focus, with a modified refraction law. Its two parameters, read from
the DLL and from the sample file in the thread's archive, are

* ``Par 1``: "Objective lens focal length" ``f`` (lens units, mm);
* ``Par 2``: "Immersion medium refractive index" ``n``.

(The thread's text lists them the other way round; the DLL's own names decide, see
``parameter_columns``.) The sample file puts the stop at the surface's front focal plane (``f``
before it, so the model is telecentric in the sample), gives the surface a radius of ``n f`` and puts
the image ``n f`` after it, in no material (air). That set-up is copied here.

The sine condition
------------------
For an objective that obeys it, a ray that leaves the focus at angle ``theta`` in the immersion
medium crosses the back aperture at height ``h = f n sin(theta)`` (``n sin(theta)`` is the ray's
NA; issue #1 writes it ``h = f sin(theta)`` with ``theta`` in air). The run traces single real rays
from the axis of the back aperture at several heights to the image and compares ``h`` with
``f n sin(theta)``, ``theta`` taken from the ray's direction in image space.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
OBJECTIVES_FOLDER = REPOSITORY_ROOT / "objectives"
RUN_FOLDER = REPOSITORY_ROOT / "zemax_runs" / "objective_dll"
OUTPUT_FOLDER = "Zemax_reference_output"  # append-only (reference_guard.py)

DLL_NAME = "ImmersionObjective.dll"
DLL_NAME_WORDS = ("immersion",)  # a DLL whose name has these words is taken if the name differs
# Words in the DLL's own parameter names (read from the DLL file), lower case.
FOCAL_LENGTH_WORDS = ("focal",)
INDEX_WORDS = ("index",)
# The sample file's parameter columns, used only if the names cannot be read.
SAMPLE_FILE_COLUMNS = {"focal_length": 1, "index": 2}

WAVELENGTH_UM = 0.5875618  # d line: the immersion indices are n_d, and the DLL's sample uses it
# Normalised pupil heights of the single rays of the sine-condition check (0 is the chief ray).
PUPIL_HEIGHTS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0)
# Fields as fractions of the rated field radius (the sample file has five evenly spaced).
FIELD_FRACTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)
# Single-ray fans traced at every field: normalised pupil (px, py).
FAN_PUPIL = tuple((0.0, p) for p in (-1.0, -0.7, -0.5, 0.0, 0.5, 0.7, 1.0)) + tuple(
    (p, 0.0) for p in (-1.0, -0.5, 0.5, 1.0)
)
FOOTPRINT_RINGS = 8  # hexapolar rings of the footprint at the stop and at the DLL surface

# |h - f n sin(theta)| / h on the axis must be below this: the model is exact by construction, so
# anything bigger is a set-up or DLL error, not an approximation.
SINE_RELATIVE_TOLERANCE = 1e-6
# An on-axis ray must cross the axis at the image within this (mm): the focus is stigmatic.
FOCUS_TOLERANCE_MM = 1e-6

# The image-space medium after the DLL surface. "sample_air" copies the author's sample file (no
# material); "immersion" puts a model glass of the immersion index there, as the sample would be.
MEDIA = ("sample_air", "immersion")
DEFAULT_MEDIA = MEDIA


@dataclass(frozen=True)
class ObjectiveSpec:
    """The numbers the DLL needs for one objective, and where they came from.

    Attributes
    ----------
    key : str
        Folder-safe name, used for the output folder.
    label : str
        Human-readable name.
    focal_length_mm : float
        Effective focal length ``f``.
    numerical_aperture : float
        ``n sin(theta_max)`` in the immersion medium.
    immersion_index : float
        ``n`` (at the d line).
    field_radius_mm : float
        Rated field radius in the sample (the last field point).
    source : str
        Where ``f``, NA and ``n`` came from.
    field_source : str
        Where the field radius came from.
    """

    key: str
    label: str
    focal_length_mm: float
    numerical_aperture: float
    immersion_index: float
    field_radius_mm: float
    source: str
    field_source: str

    @property
    def back_aperture_diameter_mm(self) -> float:
        """The back aperture (entrance pupil) diameter, ``2 f NA``."""
        return 2.0 * self.focal_length_mm * self.numerical_aperture

    @property
    def surface_radius_mm(self) -> float:
        """The DLL surface's radius and its distance to the focus, ``n f`` (the sample file's)."""
        return self.immersion_index * self.focal_length_mm

    @property
    def max_field_angle_deg(self) -> float:
        """Field angle at the back aperture of the rated field edge: ``atan(r / f)``.

        ASSUMPTION: an object at height ``r`` in the sample leaves the objective at
        ``tan(alpha) = r / f`` (the usual infinity-corrected mapping, as with a tube lens of
        focal length F the image is at ``F tan(alpha)``). The run records where the DLL actually
        puts each field (``chief_image_y_mm``), so this choice only sets which fields are sampled.
        """
        return math.degrees(math.atan(self.field_radius_mm / self.focal_length_mm))

    @property
    def field_angles_deg(self) -> list[float]:
        """The field angles traced, from the axis to the rated edge."""
        return [fraction * self.max_field_angle_deg for fraction in FIELD_FRACTIONS]

    def as_dict(self) -> dict[str, Any]:
        """Everything, derived values included, for ``run.json``."""
        return {
            **asdict(self),
            "back_aperture_diameter_mm": self.back_aperture_diameter_mm,
            "surface_radius_mm": self.surface_radius_mm,
            "max_field_angle_deg": self.max_field_angle_deg,
            "field_angles_deg": self.field_angles_deg,
        }


# The three objectives: (folder in objectives/, key). Their f, NA and n are read from the patent
# values the repository already uses (the same as RayCrafter's catalogue entries), not typed here.
PATENT_OBJECTIVES = (
    ("olympus_xlumplfln20xw", "olympus_xlumplfln20xw"),
    ("nikon_cfi75_lwd16xw", "nikon_cfi75_lwd16xw"),
    ("olympus_lumplfln40xw", "olympus_lumplfln40xw"),
)
# The datasheet of the Olympus 20x says NA 1.0 at f = 9 mm (180 mm tube lens / 20); the patent
# embodiment used everywhere else is NA 0.94, f = 9.005 mm. Both are run; the patent one is primary.
DATASHEET_VARIANTS = {
    "olympus_xlumplfln20xw_datasheet_na1": {
        "folder": "olympus_xlumplfln20xw",
        "label": "Olympus XLUMPLFLN20XW, datasheet values (NA 1.0, f 9 mm)",
        "focal_length_mm": 9.0,
        "numerical_aperture": 1.0,
        "source": "Olympus datasheet: 20x with a 180 mm tube lens (f = 9 mm), NA 1.0, water",
    },
}


def load_objective(folder: str, key: str | None = None) -> ObjectiveSpec:
    """The patent values of an objective folder (its default design) as an ``ObjectiveSpec``.

    ``f``, NA and the immersion ``n_d`` come from the folder's stated-values JSON (the values
    RayCrafter's catalogue also holds); the field radius from its ``apertures.json``.
    """
    root = OBJECTIVES_FOLDER / folder
    description = json.loads((root / "objective.json").read_text(encoding="utf-8"))
    stated_file = description["files"]["stated_values"]
    stated = json.loads((root / stated_file).read_text(encoding="utf-8"))
    design = str(description["default_design"])
    values = stated["embodiments"][design]
    apertures = json.loads((root / "apertures.json").read_text(encoding="utf-8"))
    return ObjectiveSpec(
        key=key or folder,
        label=f"{description['report_title']}: patent values",
        focal_length_mm=float(values["focal_length_mm"]),
        numerical_aperture=float(values["numerical_aperture"]),
        immersion_index=float(values["immersion_n_d"]),
        field_radius_mm=float(apertures["field_radius_mm"]),
        source=f"objectives/{folder}/{stated_file}, {description['design_word']} {design}",
        field_source=f"objectives/{folder}/apertures.json field_radius_mm",
    )


def load_datasheet_variant(key: str) -> ObjectiveSpec:
    """A datasheet variant: the patent objective's ``n`` and field with the datasheet ``f`` and NA."""
    variant = DATASHEET_VARIANTS[key]
    patent = load_objective(variant["folder"])
    return ObjectiveSpec(
        key=key,
        label=variant["label"],
        focal_length_mm=variant["focal_length_mm"],
        numerical_aperture=variant["numerical_aperture"],
        immersion_index=patent.immersion_index,
        field_radius_mm=patent.field_radius_mm,
        source=variant["source"],
        field_source=patent.field_source,
    )


def all_objectives() -> list[ObjectiveSpec]:
    """Every objective of the run, the patent ones first."""
    found = [load_objective(folder, key) for folder, key in PATENT_OBJECTIVES]
    return found + [load_datasheet_variant(key) for key in DATASHEET_VARIANTS]


def select_objectives(names: str | None) -> list[ObjectiveSpec]:
    """The objectives named in a comma-separated list of keys (all if ``names`` is None)."""
    everything = all_objectives()
    if not names:
        return everything
    by_key = {spec.key: spec for spec in everything}
    wanted = [name.strip() for name in names.split(",") if name.strip()]
    unknown = [name for name in wanted if name not in by_key]
    if unknown:
        raise SystemExit(f"unknown objective {unknown}; choose from {sorted(by_key)}")
    return [by_key[name] for name in wanted]


def select_media(names: str | None) -> list[str]:
    """The image-space media named in a comma-separated list (all if None)."""
    if not names:
        return list(DEFAULT_MEDIA)
    wanted = [name.strip() for name in names.split(",") if name.strip()]
    unknown = [name for name in wanted if name not in MEDIA]
    if unknown:
        raise SystemExit(f"unknown medium {unknown}; choose from {list(MEDIA)}")
    return wanted


# --------------------------------------------------------------------------------------------
# Finding the DLL and its parameters
# --------------------------------------------------------------------------------------------


def choose_dll(available: Iterable[str], wanted: str | None = None) -> str | None:
    """The DLL to use from OpticStudio's list of user-defined-surface DLLs, or None.

    ``wanted`` (the ``--dll`` option) must be in the list. Otherwise ``ImmersionObjective.dll``
    (case ignored), else the only name with "immersion" in it. Two such names and no exact match
    is ambiguous: None, so that the run stops and asks for ``--dll``.
    """
    names = [str(name) for name in available]
    lowered = {name.lower(): name for name in names}
    if wanted:
        return lowered.get(wanted.lower())
    if DLL_NAME.lower() in lowered:
        return lowered[DLL_NAME.lower()]
    candidates = [name for name in names if all(w in name.lower() for w in DLL_NAME_WORDS)]
    return candidates[0] if len(candidates) == 1 else None


def parameter_columns(headers: dict[int, str]) -> tuple[dict[str, int], str]:
    """Which parameter column holds ``f`` and which ``n``, from the columns' headers.

    Parameters
    ----------
    headers : dict
        ``{parameter number: header}`` as the Lens Data Editor shows them after the DLL loaded.

    Returns
    -------
    (columns, how)
        ``{"focal_length": column, "index": column}`` and how they were found: ``"by name"``,
        or ``"sample file order"`` if the headers do not name both (a warning in the run).
    """
    found: dict[str, int] = {}
    for column, header in sorted(headers.items()):
        text = str(header).lower()
        if "focal_length" not in found and any(word in text for word in FOCAL_LENGTH_WORDS):
            found["focal_length"] = column
        elif "index" not in found and any(word in text for word in INDEX_WORDS):
            found["index"] = column
    if set(found) == {"focal_length", "index"}:
        return found, "by name"
    return dict(SAMPLE_FILE_COLUMNS), "sample file order"


def dll_problem(available: list[str], data_folder: str | None, wanted: str | None) -> str:
    """What to tell the person when the DLL is not in OpticStudio's list."""
    where = f"{data_folder}\\DLL\\Surfaces" if data_folder else "Documents\\Zemax\\DLL\\Surfaces"
    named = wanted or DLL_NAME
    similar = [name for name in available if "immers" in name.lower()]
    lines = [
        f"The user-defined surface DLL {named!r} is not in OpticStudio's list.",
        f"Check: (1) the file {DLL_NAME} is in {where} (opening the thread's archive "
        "immersionobjective.zar in OpticStudio, File > Load Archive, puts it there);",
        "(2) it is the 64-bit DLL from https://community.zemax.com/code-exchange-10/"
        "dll-user-defined-surface-immersion-objective-lens-model-319 ;",
        "(3) Windows has not blocked it (right-click > Properties > Unblock).",
    ]
    if similar:
        lines.append(f"Similar names in the list: {similar}; pass one with --dll NAME.")
    lines.append(f"The list has {len(available)} DLLs: {sorted(available)[:40]}")
    return "\n".join(lines)


# --------------------------------------------------------------------------------------------
# The sine-condition check (single real rays on the axis)
# --------------------------------------------------------------------------------------------


def sine_condition_rows(
    spec: ObjectiveSpec, rays: list[dict[str, Any]], stop_rays: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Per ray: its back-aperture height ``h``, its angle in image space and the residual.

    Parameters
    ----------
    spec : ObjectiveSpec
    rays : list of dict
        Rays at the image surface, each with ``py`` (normalised pupil height, ``px`` = 0), ``Y``,
        ``L``, ``M``, ``N`` (direction cosines in image space) and ``ErrorCode``.
    stop_rays : list of dict, optional
        The same rays at the stop, whose ``Y`` is the measured height. Without them ``h`` is
        ``py`` times the back-aperture radius (exact: the stop is the first surface and the
        object is at infinity).

    Returns
    -------
    list of dict
        ``h_mm``, ``sin_theta``, ``f_n_sin_theta_mm``, ``residual_mm`` (``h - f n sin(theta)``),
        ``relative_residual``, and for comparison ``f_tan_theta_mm`` (a paraxial lens's mapping in
        the same medium) and ``image_y_mm`` (where the ray crosses the image plane).
    """
    radius = spec.back_aperture_diameter_mm / 2.0
    rows = []
    for index, ray in enumerate(rays):
        height = (
            float(stop_rays[index]["Y"]) if stop_rays is not None else float(ray["py"]) * radius
        )
        sin_theta = math.hypot(float(ray["L"]), float(ray["M"]))
        predicted = spec.focal_length_mm * spec.immersion_index * sin_theta
        residual = height - predicted
        cos_theta = abs(float(ray["N"]))
        tan_theta = sin_theta / cos_theta if cos_theta > 0 else math.inf
        rows.append(
            {
                "py": float(ray["py"]),
                "h_mm": height,
                "sin_theta": sin_theta,
                "ray_na": spec.immersion_index * sin_theta,
                "f_n_sin_theta_mm": predicted,
                "residual_mm": residual,
                "relative_residual": residual / height if height else None,
                "f_tan_theta_mm": spec.focal_length_mm * tan_theta,
                "image_y_mm": float(ray["Y"]),
                "error_code": int(ray.get("ErrorCode", 0) or 0),
            }
        )
    return rows


def sine_condition_verdict(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Pass if no ray failed, every ``|relative residual|`` is within tolerance and every ray
    crosses the axis at the image within ``FOCUS_TOLERANCE_MM``."""
    problems = []
    errored = [row["py"] for row in rows if row["error_code"]]
    if errored:
        problems.append(f"ray errors at py {errored}")
    relative = [
        abs(row["relative_residual"]) for row in rows if row["relative_residual"] is not None
    ]
    worst = max(relative) if relative else None
    if worst is None:
        problems.append("no off-axis ray to check")
    elif not worst <= SINE_RELATIVE_TOLERANCE:  # also catches NaN
        problems.append(f"|h - f n sin(theta)| / h is {worst:.3g} > {SINE_RELATIVE_TOLERANCE:g}")
    off_focus = max((abs(row["image_y_mm"]) for row in rows), default=0.0)
    if not off_focus <= FOCUS_TOLERANCE_MM:
        problems.append(f"an on-axis ray misses the focus by {off_focus:.3g} mm")
    edge = [row for row in rows if row["py"] == max(r["py"] for r in rows)]
    return {
        "ok": not problems,
        "problems": problems,
        "max_relative_residual": worst,
        "max_abs_residual_mm": max((abs(row["residual_mm"]) for row in rows), default=None),
        "max_image_y_mm": off_focus,
        "edge_ray_na": edge[0]["ray_na"] if edge else None,
        "tolerance_relative": SINE_RELATIVE_TOLERANCE,
        "tolerance_focus_mm": FOCUS_TOLERANCE_MM,
    }


def hexapolar_pupil(rings: int) -> tuple[list[float], list[float]]:
    """Normalised pupil points of a hexapolar grid: the centre, then 6 k points on ring k."""
    px, py = [0.0], [0.0]
    for ring in range(1, rings + 1):
        radius = ring / rings
        for step in range(6 * ring):
            angle = 2.0 * math.pi * step / (6 * ring)
            px.append(radius * math.sin(angle))
            py.append(radius * math.cos(angle))
    return px, py


def footprint_extent(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The extent of a footprint (rays at a surface): count, vignetted and failed rays, max radius."""
    good = [row for row in rows if not row.get("ErrorCode") and not row.get("vignetteCode")]
    radii = [math.hypot(float(row["X"]), float(row["Y"])) for row in good]
    return {
        "rays": len(rows),
        "vignetted": sum(1 for row in rows if row.get("vignetteCode")),
        "errors": sum(1 for row in rows if row.get("ErrorCode")),
        "max_radius_mm": max(radii) if radii else None,
        "y_min_mm": min((float(row["Y"]) for row in good), default=None),
        "y_max_mm": max((float(row["Y"]) for row in good), default=None),
    }


def plan_text(specs: list[ObjectiveSpec], media: list[str]) -> str:
    """What the run will do (``--list``)."""
    lines = [
        f"DLL: {DLL_NAME} (user-defined surface; Par 1 = f, Par 2 = n, checked by name)",
        f"Wavelength {WAVELENGTH_UM} um; image-space media: {', '.join(media)}",
        f"Sine-condition rays at py = {list(PUPIL_HEIGHTS)} "
        f"(pass: |h - f n sin(theta)| / h <= {SINE_RELATIVE_TOLERANCE:g})",
        "",
    ]
    for spec in specs:
        lines.append(f"{spec.key}: {spec.label}")
        lines.append(
            f"    f {spec.focal_length_mm} mm, NA {spec.numerical_aperture}, n "
            f"{spec.immersion_index}, back aperture {spec.back_aperture_diameter_mm:.4f} mm, "
            f"surface radius {spec.surface_radius_mm:.4f} mm"
        )
        angles = ", ".join(f"{angle:.4f}" for angle in spec.field_angles_deg)
        lines.append(
            f"    field radius {spec.field_radius_mm} mm -> angles {angles} degrees "
            f"({spec.source}; {spec.field_source})"
        )
    lines.append("")
    lines.append(
        "Each objective and medium: prescription, system numbers, sine-condition rays, ray fans "
        "at every field, footprints at the stop and the DLL surface, spot, wavefront map, "
        "Zernike, OPD fan and Huygens PSF at every field, RMS spot / RMS wavefront / Strehl "
        "against field, system.zmx."
    )
    return "\n".join(lines)
