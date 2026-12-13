"""A microscope objective transcribed from a patent: load, build and check it closes.

One pipeline serves every patent objective in ``objectives/``. Each objective's folder holds an
``objective.json`` that names its files and its patent's designs (the Olympus 20x from
US 6,501,603, the Nikon 16x from JP 2005-189732, the Olympus 40x from JP H08-292374, the dry
Olympus 10x from US 7,158,310). Every function here takes the loaded :class:`Objective` as its
first argument.

The three water objectives dip into their liquid: the medium in front of the first lens surface
is ``immersion_n_d`` (water) and the object sits in it. A dry objective has ``immersion_n_d`` 1.0
(air), and may be corrected for a cover glass: a ``cover_glass`` entry in the stated values gives
its thickness and index, and the stated working distance is then the air gap from the cover
glass's front face to the first lens vertex, with the object (in air) at the cover glass's back
face (the patent's own convention).

A patent prints each design as a table of surfaces in order from the object side: radius R,
on-axis spacing D to the next surface, and the d-line index n_d and Abbe number v_d of the glass
that follows. The raw tables live in the objective's folder exactly as printed; corrections (none
so far) are applied from a separate file, each with a reason.

To check a design closes, it is built in Optiland **reversed**: a collimated beam enters the rear
lens and focuses into water at the patent's working distance. This is the usual way to evaluate
an infinity objective, and on axis it is equivalent to the forward direction (sample to back
aperture). The forward, light-from-the-sample model with apertures is ``patent_objective_forward``.

Run ``uv run python -m phantom_tools.patent_objective <folder>`` to print the checks.
"""

import csv
import functools
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from optiland import wavefront
from optiland.materials import AbbeMaterial, Material
from optiland.optic import Optic
from scipy.optimize import minimize_scalar

OBJECTIVES_DIR = Path(__file__).resolve().parents[1] / "objectives"

D_LINE_UM = 0.5875618
F_LINE_UM = 0.4861327
C_LINE_UM = 0.6562725
G_LINE_UM = 0.4358343
PAPER_WAVELENGTH_UM = 0.520  # Zinter & Levene's fluorescence wavelength
CHECK_WAVELENGTHS_UM = {
    "d": D_LINE_UM,
    "520nm": PAPER_WAVELENGTH_UM,
    "F": F_LINE_UM,
    "C": C_LINE_UM,
    "g": G_LINE_UM,
}

# A wavefront with RMS error below lambda/14 has a Strehl ratio above about 0.8 (Marechal).
DIFFRACTION_LIMIT_RMS_WAVES = 1 / 14


@dataclass(frozen=True, eq=False)
class Objective:
    """One patent objective: its folder and the contents of its ``objective.json``.

    Hashable by identity (``load_objective`` returns one instance per folder), so it can key
    caches.
    """

    directory: Path
    spec: dict

    def file(self, key: str) -> Path:
        """Path of a file named under ``files`` in ``objective.json``."""
        return self.directory / self.spec["files"][key]

    @property
    def designs(self) -> tuple[int, ...]:
        """Patent design numbers (embodiments or examples) that are transcribed."""
        return tuple(self.spec["designs"])

    @property
    def default_design(self) -> int:
        """The design used for the forward model, apertures, ``.zmx`` and user part."""
        return int(self.spec["default_design"])


@functools.lru_cache(maxsize=None)
def load_objective(folder: str) -> Objective:
    """Load ``objectives/<folder>/objective.json``.

    Parameters
    ----------
    folder : str
        Name of the objective's folder, e.g. ``"olympus_xlumplfln20xw"``.
    """
    directory = OBJECTIVES_DIR / folder
    with (directory / "objective.json").open() as file:
        return Objective(directory, json.load(file))


def load_stated_values(objective: Objective) -> dict:
    """Return the values the patent states (magnification, NA, focal length, WD, immersion).

    Returns
    -------
    dict
        The contents of the objective's stated-values JSON.
    """
    with objective.file("stated_values").open() as file:
        return json.load(file)


def stated_design(objective: Objective, design: int | None = None) -> dict:
    """The stated values of one design (the default design if None)."""
    design = objective.default_design if design is None else design
    return load_stated_values(objective)["embodiments"][str(design)]


def load_patent_table(
    objective: Objective, design: int | None = None, apply_corrections: bool = True
) -> list[dict]:
    """Load one design's surface table, object side first.

    Parameters
    ----------
    objective : Objective
    design : int, optional
        Patent design number (the default design if None).
    apply_corrections : bool
        Apply the rows of ``corrections.csv`` for this design. False gives the table exactly
        as printed.

    Returns
    -------
    list of dict
        One dict per surface with keys ``surface`` (int), ``radius_mm`` (float, inf for plane),
        ``spacing_mm`` (float, None after the last surface), ``n_d`` and ``abbe_v_d`` (float, or
        None when the space after the surface is air).
    """
    design = objective.default_design if design is None else design
    return _read_table(
        objective.directory / stated_design(objective, design)["table"],
        corrections=_corrections(objective, design) if apply_corrections else (),
    )


def load_imaging_lens_table(objective: Objective) -> list[dict] | None:
    """The patent's printed imaging (tube) lens, or None if the patent gives none."""
    key = "imaging_lens_table"
    if key not in objective.spec["files"]:
        return None
    return _read_table(objective.file(key), corrections=())


def _read_table(path: Path, corrections) -> list[dict]:
    """Read a printed-table CSV, apply ``corrections`` (rows of corrections.csv) to it."""
    with path.open() as file:
        printed_rows = [dict(row) for row in csv.DictReader(file)]
    for correction in corrections:
        row = printed_rows[int(correction["surface"]) - 1]
        if row[correction["column"]] != correction["printed_value"]:
            raise ValueError(f"Correction does not match the printed table: {correction}")
        row[correction["column"]] = correction["corrected_value"]

    def number_or_none(text):
        return float(text) if text.strip() else None

    return [
        {
            "surface": int(row["surface"]),
            "radius_mm": float(row["radius_mm"]),
            "spacing_mm": number_or_none(row["spacing_mm"]),
            "n_d": number_or_none(row["n_d"]),
            "abbe_v_d": number_or_none(row["abbe_v_d"]),
        }
        for row in printed_rows
    ]


def _corrections(objective: Objective, design: int) -> list[dict]:
    """The rows of ``corrections.csv`` for one design."""
    with objective.file("corrections").open() as file:
        return [row for row in csv.DictReader(file) if int(row["embodiment"]) == design]


def paraxial_system_matrix(surfaces: list[dict], index_before: float) -> np.ndarray:
    """Paraxial (y, n*u) matrix from the first to the last listed surface, independent of Optiland.

    Parameters
    ----------
    surfaces : list of dict
        Consecutive rows of :func:`load_patent_table`. The spacing after the last listed surface
        is not included, so a sub-group (for example G2A) can be passed on its own.
    index_before : float
        Index of the medium in front of the first listed surface.

    Returns
    -------
    numpy.ndarray
        2x2 matrix [[A, B], [C, D]] acting on (height, reduced angle n*u). The power is -C.
    """
    matrix = np.eye(2)
    for position, surface in enumerate(surfaces):
        curvature = 0.0 if math.isinf(surface["radius_mm"]) else 1.0 / surface["radius_mm"]
        index_after = surface["n_d"] or 1.0
        refraction = np.array([[1.0, 0.0], [-curvature * (index_after - index_before), 1.0]])
        matrix = refraction @ matrix
        if position < len(surfaces) - 1:
            transfer = np.array([[1.0, surface["spacing_mm"] / index_after], [0.0, 1.0]])
            matrix = transfer @ matrix
        index_before = index_after
    return matrix


def paraxial_focal_length_mm(surfaces: list[dict], immersion_index: float = 1.333) -> float:
    """Effective focal length 1/power of the whole objective (or of a sub-group in air).

    Parameters
    ----------
    surfaces : list of dict
        Output of :func:`load_patent_table`, or consecutive rows of it.
    immersion_index : float
        Index of the medium in front of the first surface (the patent's water; use 1.0 for a
        sub-group inside the objective or for an imaging lens in air).

    Returns
    -------
    float
        Effective focal length in mm. For an immersion objective imaging to infinity this is the
        focal length in the air (image) space: magnification = -f_tube / EFL.
    """
    return float(-1.0 / paraxial_system_matrix(surfaces, immersion_index)[1, 0])


def cover_glass(stated: dict) -> dict | None:
    """The cover glass a dry objective is corrected for (``thickness_mm``, ``n_d``,
    ``abbe_v_d``), or None if the design has none (every immersion design)."""
    return stated.get("cover_glass")


def front_medium_name(stated: dict) -> str:
    """ "water" or "air": the medium in front of the first lens surface."""
    return "air" if stated["immersion_n_d"] == 1.0 else "water"


def effective_working_distance_mm(stated: dict) -> float:
    """The working distance in the medium in front of the first lens, as paraxial optics sees
    it: the stated one, plus the cover glass's thickness / n for a dry objective with one."""
    return stated["working_distance_mm"] + cover_glass_reduced_thickness_mm(stated)


def cover_glass_reduced_thickness_mm(stated: dict) -> float:
    """Thickness / n of the cover glass (0 if none): how much nearer, in air, it makes the
    object look paraxially."""
    glass = cover_glass(stated)
    return glass["thickness_mm"] / glass["n_d"] if glass else 0.0


def stated_working_distance_paraxial_mm(surfaces: list[dict], stated: dict) -> float:
    """The working distance as the patent states it, from the paraxial matrix.

    For an immersion objective that is ``paraxial_working_distance_mm``. With a cover glass the
    stated WD is the air gap in front of the first vertex, so the cover glass's thickness / n
    (it moves the focus paraxially, as that much air) is taken off.
    """
    return paraxial_working_distance_mm(
        surfaces, stated["immersion_n_d"]
    ) - cover_glass_reduced_thickness_mm(stated)


def paraxial_working_distance_mm(surfaces: list[dict], immersion_index: float = 1.333) -> float:
    """Object distance in water in front of surface 1 that is imaged to infinity (paraxially).

    An axial object point at distance WD gives height y = WD * (n*u) / n at surface 1; the
    output ray is collimated when C*y + D*(n*u) = 0, so WD = -n * D / C.
    """
    matrix = paraxial_system_matrix(surfaces, immersion_index)
    return float(-immersion_index * matrix[1, 1] / matrix[1, 0])


def total_length_mm(surfaces: list[dict], working_distance_mm: float) -> float:
    """Object-to-last-surface length (the 20x patent's D in Condition (1), D/F)."""
    return working_distance_mm + sum(s["spacing_mm"] for s in surfaces if s["spacing_mm"])


# ---------------------------------------------------------------------------------------------
# The conditions a patent prints, each computed from the transcribed table


def _surface_range(surfaces: list[dict], first_and_last: list[int]) -> list[dict]:
    """Rows for surfaces first..last inclusive (patent numbering)."""
    first, last = first_and_last
    return surfaces[first - 1 : last]


def _index_before(surfaces: list[dict], first: int, immersion_index: float) -> float:
    """Index of the medium in front of surface ``first``: the immersion before the first surface,
    else the glass (or air) after the previous surface."""
    return immersion_index if first == 1 else surfaces[first - 2]["n_d"] or 1.0


def _bound(text_or_number, surfaces: list[dict], focal_length_mm: float) -> float:
    """A range limit: a number, ``"4.5F"`` (times the focal length) or ``"d2"`` (the spacing after
    surface 2)."""
    if isinstance(text_or_number, str) and text_or_number.endswith("F"):
        return float(text_or_number[:-1]) * focal_length_mm
    if isinstance(text_or_number, str) and text_or_number.startswith("d"):
        return surfaces[int(text_or_number[1:]) - 1]["spacing_mm"]
    return float(text_or_number)


def condition_value(condition: dict, surfaces: list[dict], stated: dict) -> float:
    """One condition of the patent computed from the table.

    ``condition["kind"]`` is one of:

    - ``total_length_over_f``: (WD + all spacings) / F;
    - ``wd_over_f``: WD / F;  ``wd_over_spacing`` (``surface``): WD / spacing after that surface;
    - ``radius_ratio`` (``surfaces`` [a, b]): R_a / R_b;
    - ``abs_radius`` (``surface``): |R|;  ``abs_radius_over_f`` (``surface``): |R| / F;
    - ``f_over_group_f`` (``surfaces`` [first, last]): F / focal length of that group;
    - ``group_f_over_f`` (``surfaces`` [first, last]): focal length of that group / F;
    - ``index`` (``surface``): n_d of the glass after it;
    - ``index_difference`` (``surfaces`` [a, b]): n_d(b) - n_d(a);
    - ``abbe_difference`` (``surfaces`` [a, b]): v_d(a) - v_d(b);  ``abbe`` (``surface``): v_d;
    - ``abs_group_f_over_f`` (``surfaces`` [first, last]): |focal length of that group / F|.

    Groups are taken in air except at the first surface, which has the immersion in front. F and
    WD are the printed ones.
    """
    kind = condition["kind"]
    focal_length_mm = stated["focal_length_mm"]
    working_distance_mm = stated["working_distance_mm"]
    first_two = condition.get("surfaces")
    if kind == "total_length_over_f":
        return total_length_mm(surfaces, working_distance_mm) / focal_length_mm
    if kind == "wd_over_f":
        return working_distance_mm / focal_length_mm
    if kind == "wd_over_spacing":
        return working_distance_mm / surfaces[condition["surface"] - 1]["spacing_mm"]
    if kind == "radius_ratio":
        return surfaces[first_two[0] - 1]["radius_mm"] / surfaces[first_two[1] - 1]["radius_mm"]
    if kind == "abs_radius":
        return abs(surfaces[condition["surface"] - 1]["radius_mm"])
    if kind == "abs_radius_over_f":
        return abs(surfaces[condition["surface"] - 1]["radius_mm"]) / focal_length_mm
    if kind in ("f_over_group_f", "group_f_over_f", "abs_group_f_over_f"):
        group_f = paraxial_focal_length_mm(
            _surface_range(surfaces, first_two),
            _index_before(surfaces, first_two[0], stated["immersion_n_d"]),
        )
        if kind == "f_over_group_f":
            return float(focal_length_mm / group_f)
        ratio = float(group_f / focal_length_mm)
        return abs(ratio) if kind == "abs_group_f_over_f" else ratio
    if kind == "abbe":
        return surfaces[condition["surface"] - 1]["abbe_v_d"]
    if kind == "index":
        return surfaces[condition["surface"] - 1]["n_d"]
    if kind == "index_difference":
        return surfaces[first_two[1] - 1]["n_d"] - surfaces[first_two[0] - 1]["n_d"]
    if kind == "abbe_difference":
        return surfaces[first_two[0] - 1]["abbe_v_d"] - surfaces[first_two[1] - 1]["abbe_v_d"]
    raise ValueError(f"Unknown condition kind: {kind}")


def condition_in_range(condition: dict, value: float, surfaces: list[dict], stated: dict):
    """Whether ``value`` is inside the condition's printed range (None if it has none)."""
    if "range" not in condition:
        return None
    lower, upper = (
        None if limit is None else _bound(limit, surfaces, stated["focal_length_mm"])
        for limit in condition["range"]
    )
    return (lower is None or value > lower) and (upper is None or value < upper)


def patent_conditions(objective: Objective, design: int | None = None) -> dict:
    """The patent's printed conditions computed from the transcribed table.

    The conditions of each design (kind, surfaces, printed value, tolerance, range) are listed
    under ``conditions`` in the stated-values JSON. F is the printed focal length, as in the
    patent.

    Returns
    -------
    dict
        ``condition_<id>`` to the computed value.
    """
    stated = stated_design(objective, design)
    surfaces = load_patent_table(objective, design)
    return {
        f"condition_{condition['id']}": condition_value(condition, surfaces, stated)
        for condition in stated["conditions"]
    }


# ---------------------------------------------------------------------------------------------
# Glass


def load_glass_substitutions(objective: Objective) -> dict:
    """Map (n_d, v_d) as printed to (catalogue, glass name)."""
    with objective.file("glass_substitutions").open() as file:
        return {
            (float(row["patent_n_d"]), float(row["patent_abbe_v_d"])): (
                row["catalogue"],
                row["glass"],
            )
            for row in csv.DictReader(file)
        }


def make_material(n_d: float, abbe_v_d: float, glasses: str, substitutions: dict):
    """Model glass from (n_d, v_d), or the catalogue glass recorded for that pair."""
    if glasses == "model":
        return AbbeMaterial(n_d, abbe_v_d, model="buchdahl")
    catalogue, glass_name = substitutions[(n_d, abbe_v_d)]
    return Material(glass_name, reference=catalogue.upper())


def immersion_material(stated: dict) -> AbbeMaterial | str:
    """The patent's immersion liquid (water) as a model glass; "air" for a dry objective."""
    if stated["immersion_n_d"] == 1.0:
        return "air"
    return AbbeMaterial(stated["immersion_n_d"], stated["immersion_abbe_v_d"], model="buchdahl")


def cover_glass_material(stated: dict) -> AbbeMaterial:
    """The cover glass as a model glass from its printed n_d and v_d (always a model glass, as
    the water is: the patent gives a plate, not a glass name)."""
    glass = cover_glass(stated)
    return AbbeMaterial(glass["n_d"], glass["abbe_v_d"], model="buchdahl")


def build_reversed_objective(
    objective: Objective,
    design: int | None = None,
    glasses: str = "model",
    wavelengths_um: tuple = (D_LINE_UM,),
    working_distance_mm: float | None = None,
) -> Optic:
    """Build the objective reversed: collimated light in at the rear, focus in water (or, for a
    dry objective, in air at the back face of its cover glass, the glass being in the model).

    The stop is the rear lens surface with an entrance pupil diameter of 2 * F * NA (the back
    aperture an aplanatic objective of the stated focal length and NA needs). Semi-diameters are
    left to Optiland, because the patent gives none.

    Parameters
    ----------
    objective : Objective
    design : int, optional
        Patent design number (the default design if None).
    glasses : {"model", "catalogue"}
        "model": glasses from the printed n_d and v_d (Buchdahl model). "catalogue": the glass
        recorded in ``glass_substitutions.csv``. Water is the patent's model liquid in both cases.
    wavelengths_um : tuple of float
        Wavelengths in micrometres; the first is primary.
    working_distance_mm : float, optional
        Last lens surface to image plane, in water (to the cover glass's front face for a dry
        objective). Defaults to the patent's WD.

    Returns
    -------
    optiland.optic.Optic
    """
    stated = stated_design(objective, design)
    if working_distance_mm is None:
        working_distance_mm = stated["working_distance_mm"]
    surfaces = load_patent_table(objective, design)
    substitutions = load_glass_substitutions(objective)
    water = immersion_material(stated)

    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)

    # Reversing a surface flips the sign of its radius. The glass after a reversed surface is
    # the glass that came before it in the patent's order, i.e. that of the preceding row.
    reversed_surfaces = surfaces[::-1]
    for position, surface in enumerate(reversed_surfaces):
        radius = -surface["radius_mm"] if math.isfinite(surface["radius_mm"]) else np.inf
        is_last = position == len(reversed_surfaces) - 1
        if is_last:
            thickness, material = working_distance_mm, water
        else:
            previous = reversed_surfaces[position + 1]
            thickness = previous["spacing_mm"]
            material = (
                make_material(previous["n_d"], previous["abbe_v_d"], glasses, substitutions)
                if previous["n_d"]
                else "air"
            )
        optic.surfaces.add(
            index=position + 1,
            radius=radius,
            thickness=thickness,
            material=material,
            is_stop=(position == 0),
        )

    # Image surface in the object medium too, so ray directions there are read in it.
    cover = cover_glass(stated)
    image_index = len(reversed_surfaces) + 1
    if cover:
        # The cover glass: its front face, the glass, and the image (in air) on its back face.
        optic.surfaces.add(
            index=image_index,
            radius=np.inf,
            thickness=cover["thickness_mm"],
            material=cover_glass_material(stated),
        )
        image_index += 1
    optic.surfaces.add(index=image_index, material=water)

    back_aperture_diameter_mm = 2 * stated["focal_length_mm"] * stated["numerical_aperture"]
    optic.set_aperture("EPD", back_aperture_diameter_mm)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    for index, wavelength in enumerate(wavelengths_um):
        optic.wavelengths.add(wavelength, is_primary=(index == 0))
    return optic


def marginal_ray_numerical_aperture(optic: Optic, immersion_index: float) -> float:
    """Real n * sin(theta) of the full-aperture on-axis ray at the focus (in the object medium:
    pass ``stated["immersion_n_d"]``)."""
    ray = optic.trace_generic(0.0, 0.0, 0.0, 1.0, optic.primary_wavelength)
    sine_theta = math.hypot(float(ray.L[0]), float(ray.M[0]))
    return immersion_index * sine_theta


def on_axis_rms_wavefront_error_waves(optic: Optic, wavelength_um: float) -> float:
    """RMS wavefront error on axis (piston removed), in waves, over unvignetted rays."""
    wavefront_map = wavefront.Wavefront(
        optic,
        fields=[(0.0, 0.0)],
        wavelengths=[wavelength_um],
        num_rays=64,
        distribution="uniform",
    )
    data = wavefront_map.get_data((0.0, 0.0), wavelength_um)
    # Optiland gives vignetted or failed rays zero intensity (and zero OPD): leave them out.
    valid = np.asarray(data.intensity) > 0
    return float(np.std(np.asarray(data.opd)[valid]))


def best_focus(
    objective: Objective,
    design: int | None = None,
    wavelength_um: float = D_LINE_UM,
    glasses: str = "model",
) -> tuple:
    """Working distance that minimises the on-axis RMS wavefront error at one wavelength.

    Returns
    -------
    tuple of float
        (working distance in mm, RMS wavefront error in waves there).
    """
    stated_wd_mm = stated_design(objective, design)["working_distance_mm"]

    def rms_at(working_distance_mm):
        optic = build_reversed_objective(
            objective, design, glasses, (wavelength_um,), working_distance_mm=working_distance_mm
        )
        return on_axis_rms_wavefront_error_waves(optic, wavelength_um)

    result = minimize_scalar(
        rms_at,
        bounds=(stated_wd_mm - 0.05, stated_wd_mm + 0.05),
        method="bounded",
        options={"xatol": 1e-5},
    )
    return float(result.x), float(result.fun)


def strehl_from_rms(rms_waves: float) -> float:
    """Marechal approximation of the Strehl ratio from RMS wavefront error in waves."""
    return math.exp(-((2 * math.pi * rms_waves) ** 2))


def imaging_lens_check(objective: Objective, design: int | None = None) -> dict | None:
    """The printed imaging lens (if the patent gives one): its focal length in air and the
    magnification it gives with this design, against the stated one. None if there is none."""
    table = load_imaging_lens_table(objective)
    if table is None:
        return None
    focal_length_mm = paraxial_focal_length_mm(table, 1.0)
    stated = stated_design(objective, design)
    return {
        "focal_length_mm": focal_length_mm,
        "magnification": -focal_length_mm
        / paraxial_focal_length_mm(load_patent_table(objective, design), stated["immersion_n_d"]),
        "stated_magnification": stated["magnification"],
    }


def check_embodiment(
    objective: Objective, design: int | None = None, glasses: str = "model"
) -> dict:
    """Run the closure checks for one design and glass set.

    Returns
    -------
    dict
        Stated and computed focal length, NA, working distance and the patent's conditions, and
        the on-axis RMS wavefront error and Strehl at best focus for the d, F, C, g lines and
        520 nm, with the focus shift from the d-line best focus.
    """
    design = objective.default_design if design is None else design
    stated = stated_design(objective, design)
    surfaces = load_patent_table(objective, design)
    optic = build_reversed_objective(objective, design, glasses)

    paraxial_efl_mm = paraxial_focal_length_mm(surfaces, stated["immersion_n_d"])
    # Optiland's f2 is the image-side focal length, measured here in the object medium: n / power.
    optiland_efl_mm = float(optic.paraxial.f2()) / stated["immersion_n_d"]

    best_focus_by_wavelength = {
        name: (wavelength, *best_focus(objective, design, wavelength, glasses))
        for name, wavelength in CHECK_WAVELENGTHS_UM.items()
    }
    d_line_focus_mm = best_focus_by_wavelength["d"][1]
    wavelength_results = {
        name: {
            "wavelength_um": wavelength,
            "best_focus_working_distance_mm": focus_mm,
            "focus_shift_from_d_um": (focus_mm - d_line_focus_mm) * 1000,
            "rms_wavefront_error_waves": rms_waves,
            "strehl": strehl_from_rms(rms_waves),
        }
        for name, (wavelength, focus_mm, rms_waves) in best_focus_by_wavelength.items()
    }

    tube_lens_focal_length_mm = load_stated_values(objective)["tube_lens_focal_length_mm"]
    printed = [c for c in stated["conditions"] if "stated" in c]
    return {
        "embodiment": design,
        "glasses": glasses,
        "object_medium": front_medium_name(stated),
        "stated_focal_length_mm": stated["focal_length_mm"],
        "paraxial_focal_length_mm": paraxial_efl_mm,
        "optiland_focal_length_mm": optiland_efl_mm,
        "tube_lens_focal_length_mm": tube_lens_focal_length_mm,
        "magnification_with_tube_lens": -tube_lens_focal_length_mm / paraxial_efl_mm,
        "stated_numerical_aperture": stated["numerical_aperture"],
        "marginal_ray_numerical_aperture": marginal_ray_numerical_aperture(
            optic, stated["immersion_n_d"]
        ),
        "back_aperture_diameter_mm": 2 * stated["focal_length_mm"] * stated["numerical_aperture"],
        "stated_working_distance_mm": stated["working_distance_mm"],
        "rms_waves_d_line_at_stated_working_distance": on_axis_rms_wavefront_error_waves(
            optic, D_LINE_UM
        ),
        "stated_conditions": {f"condition_{c['id']}": c["stated"] for c in printed},
        "computed_conditions": patent_conditions(objective, design),
        "conditions_in_range": {
            f"condition_{c['id']}": condition_in_range(
                c, condition_value(c, surfaces, stated), surfaces, stated
            )
            for c in stated["conditions"]
            if "range" in c
        },
        "paraxial_working_distance_mm": stated_working_distance_paraxial_mm(surfaces, stated),
        "imaging_lens": imaging_lens_check(objective, design),
        "wavelengths": wavelength_results,
    }


def format_check(objective: Objective, result: dict) -> str:
    """Human-readable summary of :func:`check_embodiment` output."""
    lines = [
        f"{objective.spec['design_word']} {result['embodiment']} ({result['glasses']} glasses)",
        f"  focal length: stated {result['stated_focal_length_mm']:.3f} mm, paraxial with printed "
        "n_d "
        f"{result['paraxial_focal_length_mm']:.4f} mm, Optiland "
        f"{result['optiland_focal_length_mm']:.4f} mm with these glasses "
        f"(magnification {result['magnification_with_tube_lens']:.2f}x with "
        f"f={result['tube_lens_focal_length_mm']:g} tube)",
        f"  NA: stated {result['stated_numerical_aperture']}, real marginal ray "
        f"{result['marginal_ray_numerical_aperture']:.4f} in {result['object_medium']} for a "
        f"{result['back_aperture_diameter_mm']:.2f} mm back aperture (2 F NA)",
        "  patent conditions, stated (computed): "
        + ", ".join(
            f"({key.split('_')[1]}) {result['stated_conditions'][key]} "
            f"({result['computed_conditions'][key]:.4f})"
            for key in result["stated_conditions"]
        ),
    ]
    if result["conditions_in_range"]:
        lines.append(
            "  conditions with a printed range, computed value and whether it is inside: "
            + ", ".join(
                f"({key.split('_')[1]}) {result['computed_conditions'][key]:.4f} "
                + ("inside" if inside else "OUTSIDE")
                for key, inside in result["conditions_in_range"].items()
            )
        )
    lines += [
        f"  WD: stated {result['stated_working_distance_mm']} mm, paraxial "
        f"{result['paraxial_working_distance_mm']:.4f} mm",
    ]
    imaging = result["imaging_lens"]
    if imaging is not None:
        lines.append(
            f"  printed imaging lens: f = {imaging['focal_length_mm']:.3f} mm, giving "
            f"{imaging['magnification']:.2f}x with this design (stated {imaging['stated_magnification']}x)"
        )
    lines += [
        f"  d-line RMS WFE at the stated WD {result['stated_working_distance_mm']} mm: "
        f"{result['rms_waves_d_line_at_stated_working_distance']:.3f} waves",
        "  best focus per wavelength (on axis):",
    ]
    for name, values in result["wavelengths"].items():
        verdict = (
            "diffraction-limited"
            if values["rms_wavefront_error_waves"] < DIFFRACTION_LIMIT_RMS_WAVES
            else "NOT diffraction-limited"
        )
        lines.append(
            f"    {name:>5}: WD {values['best_focus_working_distance_mm']:.4f} mm "
            f"(shift {values['focus_shift_from_d_um']:+.1f} um), RMS "
            f"{values['rms_wavefront_error_waves']:.3f} waves, Strehl {values['strehl']:.2f}, "
            f"{verdict}"
        )
    return "\n".join(lines)


def main(folder: str) -> None:
    """Print the closure checks for every design, with model and catalogue glasses."""
    objective = load_objective(folder)
    for design in objective.designs:
        for glasses in ("model", "catalogue"):
            print(format_check(objective, check_embodiment(objective, design, glasses)))
            print()


if __name__ == "__main__":
    main(sys.argv[1])
