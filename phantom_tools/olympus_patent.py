"""Olympus 20x/0.94 water objective transcribed from US 6,501,603 B2: load, build and check.

The patent prints each design as a table of surfaces in order from the object side: radius R,
on-axis spacing D to the next surface, and the d-line index n_d and Abbe number v_d of the glass
that follows. The raw tables live in ``objectives/olympus_xlumplfln20xw/`` exactly as printed;
corrections (none so far) are applied from a separate file, each with a reason.

To check a design closes, it is built in Optiland **reversed**: a collimated beam enters the rear
lens (surface 27 of embodiment 3) and focuses into water at the patent's working distance. This is
the usual way to evaluate an infinity objective, and on axis it is equivalent to the forward
direction (sample to back aperture). The forward, light-from-the-sample model with apertures is
issue #21.

Run ``uv run python -m phantom_tools.olympus_patent`` to print the checks.
"""

import csv
import json
import math
from pathlib import Path

import numpy as np
from optiland import wavefront
from optiland.materials import AbbeMaterial, Material
from optiland.optic import Optic
from scipy.optimize import minimize_scalar

OBJECTIVE_DIR = Path(__file__).resolve().parents[1] / "objectives" / "olympus_xlumplfln20xw"
STATED_VALUES_FILE = OBJECTIVE_DIR / "us6501603_stated_values.json"
CORRECTIONS_FILE = OBJECTIVE_DIR / "corrections.csv"
GLASS_SUBSTITUTIONS_FILE = OBJECTIVE_DIR / "glass_substitutions.csv"

EMBODIMENTS = (3, 4)  # the two 20x / NA 0.94 water-immersion designs in the patent
# Embodiment 4 is the suggested default: the element layout in Zinter & Levene's Fig. 2 fits it
# better (see the README). This is a judgement for Rob to confirm, not a fact from the paper.
DEFAULT_EMBODIMENT = 4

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


def load_stated_values() -> dict:
    """Return the values the patent states (magnification, NA, focal length, WD, immersion).

    Returns
    -------
    dict
        The contents of ``us6501603_stated_values.json``.
    """
    with STATED_VALUES_FILE.open() as file:
        return json.load(file)


def load_patent_table(embodiment: int, apply_corrections: bool = True) -> list[dict]:
    """Load one embodiment's surface table, object side first.

    Parameters
    ----------
    embodiment : int
        Patent embodiment number (3 or 4).
    apply_corrections : bool
        Apply the rows of ``corrections.csv`` for this embodiment. False gives the table exactly
        as printed.

    Returns
    -------
    list of dict
        One dict per surface with keys ``surface`` (int), ``radius_mm`` (float, inf for plane),
        ``spacing_mm`` (float, None after the last surface), ``n_d`` and ``abbe_v_d`` (float, or
        None when the space after the surface is air).
    """
    table_name = load_stated_values()["embodiments"][str(embodiment)]["table"]
    with (OBJECTIVE_DIR / table_name).open() as file:
        printed_rows = list(csv.DictReader(file))

    if apply_corrections:
        printed_rows = _apply_corrections(printed_rows, embodiment)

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


def _apply_corrections(printed_rows: list[dict], embodiment: int) -> list[dict]:
    """Return a copy of the printed rows with this embodiment's corrections applied."""
    corrected_rows = [dict(row) for row in printed_rows]
    with CORRECTIONS_FILE.open() as file:
        for correction in csv.DictReader(file):
            if int(correction["embodiment"]) != embodiment:
                continue
            row = corrected_rows[int(correction["surface"]) - 1]
            if row[correction["column"]] != correction["printed_value"]:
                raise ValueError(f"Correction does not match the printed table: {correction}")
            row[correction["column"]] = correction["corrected_value"]
    return corrected_rows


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
        Index of the medium in front of the first surface (the patent's water, n_d = 1.333;
        use 1.0 for a sub-group inside the objective).

    Returns
    -------
    float
        Effective focal length in mm. For an immersion objective imaging to infinity this is the
        focal length in the air (image) space: magnification = -f_tube / EFL.
    """
    return float(-1.0 / paraxial_system_matrix(surfaces, immersion_index)[1, 0])


def paraxial_working_distance_mm(surfaces: list[dict], immersion_index: float = 1.333) -> float:
    """Object distance in water in front of surface 1 that is imaged to infinity (paraxially).

    An axial object point at distance WD gives height y = WD * (n*u) / n at surface 1; the
    output ray is collimated when C*y + D*(n*u) = 0, so WD = -n * D / C.
    """
    matrix = paraxial_system_matrix(surfaces, immersion_index)
    return float(-immersion_index * matrix[1, 1] / matrix[1, 0])


def _surface_range(surfaces: list[dict], first_and_last: list[int]) -> list[dict]:
    """Rows for surfaces first..last inclusive (patent numbering)."""
    first, last = first_and_last
    return surfaces[first - 1 : last]


def patent_conditions(embodiment: int) -> dict:
    """Compute the patent's Conditions (1), (6), (7) and (8) from the transcribed table.

    (1) D/F: object to last surface over F. (6) r_n/r_p of the meniscus nearest the object.
    (7) F/F_g2a and (8) F/F_g2c: focal length over that of each Gauss lens set (in air).
    The surface numbers of each group are in ``us6501603_stated_values.json``. F is the
    printed focal length, as in the patent.

    Returns
    -------
    dict
        Keys ``condition_1``, ``condition_6``, ``condition_7``, ``condition_8``.
    """
    stated = load_stated_values()["embodiments"][str(embodiment)]
    surfaces = load_patent_table(embodiment)
    concave_surface, convex_surface = stated["condition_6_meniscus_surfaces"]
    focal_length_mm = stated["focal_length_mm"]
    return {
        "condition_1": total_length_mm(surfaces, stated["working_distance_mm"]) / focal_length_mm,
        "condition_6": surfaces[concave_surface - 1]["radius_mm"]
        / surfaces[convex_surface - 1]["radius_mm"],
        "condition_7": float(
            focal_length_mm
            / paraxial_focal_length_mm(_surface_range(surfaces, stated["g2a_surfaces"]), 1.0)
        ),
        "condition_8": float(
            focal_length_mm
            / paraxial_focal_length_mm(_surface_range(surfaces, stated["g2c_surfaces"]), 1.0)
        ),
    }


def total_length_mm(surfaces: list[dict], working_distance_mm: float) -> float:
    """Object-to-last-surface length (the patent's D in Condition (1), D/F)."""
    return working_distance_mm + sum(s["spacing_mm"] for s in surfaces if s["spacing_mm"])


def _load_glass_substitutions() -> dict:
    """Map (n_d, v_d) as printed to (catalogue, glass name)."""
    with GLASS_SUBSTITUTIONS_FILE.open() as file:
        return {
            (float(row["patent_n_d"]), float(row["patent_abbe_v_d"])): (
                row["catalogue"],
                row["glass"],
            )
            for row in csv.DictReader(file)
        }


def _make_material(n_d: float, abbe_v_d: float, glasses: str, substitutions: dict):
    """Model glass from (n_d, v_d), or the catalogue glass recorded for that pair."""
    if glasses == "model":
        return AbbeMaterial(n_d, abbe_v_d, model="buchdahl")
    catalogue, glass_name = substitutions[(n_d, abbe_v_d)]
    return Material(glass_name, reference=catalogue.upper())


def build_reversed_objective(
    embodiment: int = DEFAULT_EMBODIMENT,
    glasses: str = "model",
    wavelengths_um: tuple = (D_LINE_UM,),
    working_distance_mm: float | None = None,
) -> Optic:
    """Build the objective reversed: collimated light in at the rear, focus in water.

    The stop is the rear lens surface with an entrance pupil diameter of 2 * F * NA (the back
    aperture an aplanatic objective of the stated focal length and NA needs). Semi-diameters are
    left to Optiland, because the patent gives none.

    Parameters
    ----------
    embodiment : int
        Patent embodiment number (3 or 4).
    glasses : {"model", "catalogue"}
        "model": glasses from the printed n_d and v_d (Buchdahl model). "catalogue": the Ohara or
        Schott glass recorded in ``glass_substitutions.csv``. Water is the patent's model liquid
        (n_d 1.333, v_d 55.79) in both cases.
    wavelengths_um : tuple of float
        Wavelengths in micrometres; the first is primary.
    working_distance_mm : float, optional
        Last lens surface to image plane, in water. Defaults to the patent's WD.

    Returns
    -------
    optiland.optic.Optic
    """
    stated = load_stated_values()["embodiments"][str(embodiment)]
    if working_distance_mm is None:
        working_distance_mm = stated["working_distance_mm"]
    surfaces = load_patent_table(embodiment)
    substitutions = _load_glass_substitutions()
    water = AbbeMaterial(stated["immersion_n_d"], stated["immersion_abbe_v_d"], model="buchdahl")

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
                _make_material(previous["n_d"], previous["abbe_v_d"], glasses, substitutions)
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

    # Image surface in water too, so ray directions there are read in water.
    optic.surfaces.add(index=len(reversed_surfaces) + 1, material=water)

    back_aperture_diameter_mm = 2 * stated["focal_length_mm"] * stated["numerical_aperture"]
    optic.set_aperture("EPD", back_aperture_diameter_mm)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    for index, wavelength in enumerate(wavelengths_um):
        optic.wavelengths.add(wavelength, is_primary=(index == 0))
    return optic


def marginal_ray_numerical_aperture(optic: Optic, immersion_index: float) -> float:
    """Real n * sin(theta) of the full-aperture on-axis ray at the focus (in water)."""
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
    embodiment: int = DEFAULT_EMBODIMENT, wavelength_um: float = D_LINE_UM, glasses: str = "model"
) -> tuple:
    """Working distance that minimises the on-axis RMS wavefront error at one wavelength.

    Returns
    -------
    tuple of float
        (working distance in mm, RMS wavefront error in waves there).
    """
    stated_wd_mm = load_stated_values()["embodiments"][str(embodiment)]["working_distance_mm"]

    def rms_at(working_distance_mm):
        optic = build_reversed_objective(
            embodiment, glasses, (wavelength_um,), working_distance_mm=working_distance_mm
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


def check_embodiment(embodiment: int = DEFAULT_EMBODIMENT, glasses: str = "model") -> dict:
    """Run the closure checks for one embodiment and glass set.

    Returns
    -------
    dict
        Stated and computed focal length, NA, working distance and Condition (1), and the
        on-axis RMS wavefront error and Strehl at best focus for the d, F, C, g lines and
        520 nm, with the focus shift from the d-line best focus.
    """
    stated = load_stated_values()["embodiments"][str(embodiment)]
    surfaces = load_patent_table(embodiment)
    optic = build_reversed_objective(embodiment, glasses)

    paraxial_efl_mm = paraxial_focal_length_mm(surfaces, stated["immersion_n_d"])
    # Optiland's f2 is the image-side focal length, measured here in water: n_water / power.
    optiland_efl_mm = float(optic.paraxial.f2()) / stated["immersion_n_d"]

    best_focus_by_wavelength = {
        name: (wavelength, *best_focus(embodiment, wavelength, glasses))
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

    return {
        "embodiment": embodiment,
        "glasses": glasses,
        "stated_focal_length_mm": stated["focal_length_mm"],
        "paraxial_focal_length_mm": paraxial_efl_mm,
        "optiland_focal_length_mm": optiland_efl_mm,
        "magnification_with_180mm_tube_lens": -load_stated_values()["tube_lens_focal_length_mm"]
        / paraxial_efl_mm,
        "stated_numerical_aperture": stated["numerical_aperture"],
        "marginal_ray_numerical_aperture": marginal_ray_numerical_aperture(
            optic, stated["immersion_n_d"]
        ),
        "back_aperture_diameter_mm": 2 * stated["focal_length_mm"] * stated["numerical_aperture"],
        "stated_working_distance_mm": stated["working_distance_mm"],
        "rms_waves_d_line_at_stated_working_distance": on_axis_rms_wavefront_error_waves(
            optic, D_LINE_UM
        ),
        "stated_conditions": {
            "condition_1": stated["condition_1_total_length_over_focal_length"],
            "condition_6": stated["condition_6_rn_over_rp"],
            "condition_7": stated["condition_7_f_over_f_g2a"],
            "condition_8": stated["condition_8_f_over_f_g2c"],
        },
        "computed_conditions": patent_conditions(embodiment),
        "paraxial_working_distance_mm": paraxial_working_distance_mm(
            surfaces, stated["immersion_n_d"]
        ),
        "wavelengths": wavelength_results,
    }


def format_check(result: dict) -> str:
    """Human-readable summary of :func:`check_embodiment` output."""
    lines = [
        f"Embodiment {result['embodiment']} ({result['glasses']} glasses)",
        f"  focal length: stated {result['stated_focal_length_mm']:.3f} mm, paraxial with printed "
        "n_d "
        f"{result['paraxial_focal_length_mm']:.4f} mm, Optiland "
        f"{result['optiland_focal_length_mm']:.4f} mm with these glasses "
        f"(magnification {result['magnification_with_180mm_tube_lens']:.2f}x with f=180 tube)",
        f"  NA: stated {result['stated_numerical_aperture']}, real marginal ray "
        f"{result['marginal_ray_numerical_aperture']:.4f} in water for a "
        f"{result['back_aperture_diameter_mm']:.2f} mm back aperture (2 F NA)",
        "  patent conditions, stated (computed): "
        + ", ".join(
            f"({key.split('_')[1]}) {result['stated_conditions'][key]} "
            f"({result['computed_conditions'][key]:.4f})"
            for key in result["stated_conditions"]
        ),
        f"  WD: stated {result['stated_working_distance_mm']} mm, paraxial "
        f"{result['paraxial_working_distance_mm']:.4f} mm",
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


def main() -> None:
    """Print the closure checks for both embodiments, with model and catalogue glasses."""
    for embodiment in EMBODIMENTS:
        for glasses in ("model", "catalogue"):
            print(format_check(check_embodiment(embodiment, glasses)))
            print()


if __name__ == "__main__":
    main()
