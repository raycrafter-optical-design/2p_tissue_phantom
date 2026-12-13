"""The virtual objective against the Zemax reference of the MRC-LMB DLL (issue #7, item 1).

Reference: ``zemax_runs/objective_dll/Zemax_reference_output/20261208_174139/`` (issue #5, the
medium ``immersion``: the image space has the index n, so ray directions are those in the object
medium the virtual objective uses). Per system it holds, for five field angles, 217 rays through
the stop (a plane f in front of the DLL's sphere of radius n f) and the same rays leaving the
DLL surface towards the focus. The DLL is traced as Zemax does, from the collimated side; the
virtual objective emits from the focus. The two are the same rays run the other way, so each DLL
ray is turned round (a ray's direction reversed and the focus side numbered from the focus) and
given to the virtual objective, whose back-aperture position and direction are compared with the
DLL's stop position and direction.

Only rays are compared. Zemax's OPD for the DLL is its sag divided by the wavelength (the DLL adds
no path term, log.md 2026-12-08), so its wavefront, Strehl and Zernikes are not used. The M1
tolerances for Strehl and wavefront therefore cannot be applied to the DLL; the transverse
tolerances of ``tolerances.py`` are used instead.

One thing the rays do fix: the DLL's rays all pass through one point of the focal plane (its RMS
spot is 1e-12 mm at every field), so by the Malus-Dupin theorem the wavefront they imply is a
plane, whatever the DLL's own path term. ``field_path="plane"`` has that wavefront;
``field_path="sphere"`` has the second-order field term (Y.u)^2 / (2 f). Both are listed
(the rays, and so every number below, are the same for the two paths: only the OPD differs).

Run: ``uv run python -m virtual_objective.validation.dll``.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from virtual_objective import AplanaticObjective
from virtual_objective.validation import tolerances
from virtual_objective.validation.common import WAVELENGTH_UM, rms_waves_after_fit, write_result

REPOSITORY = Path(__file__).resolve().parents[2]
DLL_RUN = REPOSITORY / "zemax_runs" / "objective_dll" / "Zemax_reference_output" / "20261208_174139"
SYSTEMS = (
    "olympus_xlumplfln20xw",
    "olympus_xlumplfln20xw_datasheet_na1",
    "nikon_cfi75_lwd16xw",
    "olympus_lumplfln40xw",
)
MEDIUM = "immersion"


def read_rays(path: Path) -> dict[str, np.ndarray]:
    """Columns of a Zemax ray CSV as arrays (strings kept for none)."""
    with path.open() as file:
        rows = list(csv.DictReader(file))
    return {key: np.array([float(row[key]) for row in rows]) for key in rows[0]}


def two_sphere_pupil_positions(
    focal_length_mm: float, index: float, starts: np.ndarray, directions: np.ndarray
) -> np.ndarray:
    """Where the literal two-sphere rule (what the DLL does) puts the rays in the stop plane.

    A ray from the focal-plane point Y meets the sphere of radius n f about the on-axis focus at H;
    the beam it belongs to is collimated, tilted by tan(alpha) = |Y| / f, and crosses the stop
    plane (f beyond the sphere's vertex) at H plus the beam's line. The prototype virtual
    objective instead puts the ray on the vertex plane at Y + n f (L, M) (log.md 2026-12-13, #6).

    Parameters
    ----------
    starts, directions : numpy.ndarray
        (N, 3) object points (focal plane, z = 0) and unit directions, as for ``trace_rays``.

    Returns
    -------
    numpy.ndarray
        (N, 2) positions in the stop plane.
    """
    radius = index * focal_length_mm
    along = np.sum(starts * directions, axis=1)
    to_sphere = -along + np.sqrt(along**2 - (np.sum(starts**2, axis=1) - radius**2))
    hit = starts + directions * to_sphere[:, None]
    beam = np.column_stack([-starts[:, :2] / focal_length_mm, np.ones(len(starts))])
    beam /= np.linalg.norm(beam, axis=1, keepdims=True)
    to_stop = (radius + focal_length_mm - hit[:, 2]) / beam[:, 2]
    return hit[:, :2] + beam[:, :2] * to_stop[:, None]


def compare_system(key: str) -> dict:
    """Compare the virtual objective with one DLL reference system."""
    folder = DLL_RUN / key / MEDIUM
    summary = json.loads((folder / "summary.json").read_text())
    values = summary["objective"]
    focal_length = float(values["focal_length_mm"])
    numerical_aperture = float(values["numerical_aperture"])
    index = float(values["immersion_index"])
    thickness = float(summary["readback"]["surface_thickness_mm"])
    stop = read_rays(folder / "footprint_stop.csv")
    surface = read_rays(folder / "footprint_dll_surface.csv")
    for column in ("hy", "px", "py"):  # the two files list the same rays in the same order
        np.testing.assert_array_equal(stop[column], surface[column])
    good = (
        (stop["ErrorCode"] == 0)
        & (stop["vignetteCode"] == 0)
        & (surface["ErrorCode"] == 0)
        & (surface["vignetteCode"] == 0)
    )
    # Where each DLL ray crosses the focal plane (the plane through the sphere's centre).
    along = (thickness - surface["Z"]) / surface["N"]
    focal_x = surface["X"] + surface["L"] * along
    focal_y = surface["Y"] + surface["M"] * along
    # Turn the rays round: from the focus outwards, z counted from the focus.
    starts = np.column_stack([focal_x, focal_y, np.zeros_like(focal_x)])
    directions = np.column_stack([-surface["L"], -surface["M"], surface["N"]])
    marginal = focal_length * numerical_aperture
    objectives = {
        path: AplanaticObjective(
            focal_length_mm=focal_length,
            numerical_aperture=numerical_aperture,
            object_index=index,
            field_path=path,
        )
        for path in ("sphere", "plane")
    }
    traced = {path: objective.trace(starts, directions) for path, objective in objectives.items()}
    sphere = traced["sphere"]
    same_rays = bool(
        np.array_equal(sphere.pupil_positions_mm, traced["plane"].pupil_positions_mm)
        and np.array_equal(sphere.directions, traced["plane"].directions)
    )
    two_sphere = two_sphere_pupil_positions(focal_length, index, starts, directions)
    two_sphere_error = np.hypot(*(two_sphere - np.column_stack([stop["X"], stop["Y"]])).T)
    stop_directions = np.column_stack([-stop["L"], -stop["M"], stop["N"]])
    position_error = sphere.pupil_positions_mm - np.column_stack([stop["X"], stop["Y"]])
    direction_error = sphere.directions[:, :2] - stop_directions[:, :2]
    fields = []
    for field_value in np.unique(stop["hy"]):
        reached = good & (stop["hy"] == field_value)
        # Every statistic is over the rays the virtual objective also passes (inside its NA cone);
        # the DLL passes some rays beyond it off axis, counted as rays_outside_virtual_na.
        chosen = reached & sphere.accepted
        height = float(np.hypot(focal_x[chosen], focal_y[chosen]).mean())
        tilt = height / focal_length
        error = np.hypot(*position_error[chosen].T)
        # Diagnosis (#7 follow-up): every ray of a field has the same direction in both, so
        # propagating both to a common plane shifts all rays of the field by one vector. What
        # is left after that shift is what no plane can remove.
        difference = position_error[chosen]  # virtual minus DLL
        mean_shift = difference.mean(axis=0)
        residual = np.hypot(*(difference - mean_shift).T)
        # The DLL puts a ray where it meets the sphere of radius n f about the ON-AXIS focus (at
        # distance t along the ray); the prototype puts it n f along the ray from its OWN field
        # point, so that term alone is (n f - t) (L, M).
        field_xy = np.column_stack([focal_x[chosen], focal_y[chosen]])
        along = np.sum(starts[chosen] * directions[chosen], axis=1)
        distance = -along + np.sqrt(
            along**2 - (np.sum(starts[chosen] ** 2, axis=1) - (index * focal_length) ** 2)
        )
        centre_term = (index * focal_length - distance)[:, None] * directions[chosen][:, :2]
        # The DLL's beam then runs on from the sphere point (height distance * N above the focal
        # plane) with the field's tilt, the prototype's from the plane z = n f: a second term,
        # tilt * (n f - distance * N) with the tilt of the field (Y / f, the beam leaving
        # tilted towards -Y; the sign is fixed by the residual being zero).
        run_on = (index * focal_length - distance * directions[chosen][:, 2])[:, None] * (
            field_xy / focal_length
        )
        predicted = centre_term + run_on
        unexplained = np.hypot(*(difference - predicted).T)
        direction = np.hypot(*direction_error[chosen].T)
        entry = {
            "field_fraction": float(field_value),
            "height_mm": height,
            "rays": int(chosen.sum()),
            "focal_plane_spread_rms_mm": float(
                np.sqrt(
                    np.mean(
                        (focal_x[chosen] - focal_x[chosen].mean()) ** 2
                        + (focal_y[chosen] - focal_y[chosen].mean()) ** 2
                    )
                )
            ),
            "position_error_max_mm": float(error.max()),
            "position_error_rms_mm": float(np.sqrt(np.mean(error**2))),
            "position_error_max_over_f_na": float(error.max() / marginal),
            "position_error_after_common_shift_max_over_f_na": float(residual.max() / marginal),
            "common_shift_over_f_na": float(np.hypot(*mean_shift) / marginal),
            "sphere_centre_term_max_over_f_na": float(np.hypot(*centre_term.T).max() / marginal),
            "run_on_term_max_over_f_na": float(np.hypot(*run_on.T).max() / marginal),
            "position_error_beyond_both_terms_max_over_f_na": float(unexplained.max() / marginal),
            "two_sphere_rule_error_max_mm": float(two_sphere_error[chosen].max()),
            "direction_error_max_mrad": float(1e3 * direction.max()),
            "direction_error_max_over_tan_alpha": float(direction.max() / tilt)
            if tilt > 1e-9
            else None,
            "edge_ray_sine_in_dll": float(
                np.hypot(surface["L"][chosen], surface["M"][chosen]).max()
            ),
        }
        # The OPD the virtual paths give at this field (piston and tilt removed), against the one
        # the DLL's own rays imply (zero; see the module docstring). Only the rays inside the NA
        # cone have a path in the virtual objective; the DLL passes rays beyond it off axis.
        inside = np.flatnonzero(chosen)
        entry["rays_outside_virtual_na"] = int(reached.sum() - len(inside))
        entry["implied_by_dll_rays_waves"] = 0.0
        for path, objective in objectives.items():
            opd = objective.opd_mm(_subset(traced[path], inside))
            entry[f"rms_wavefront_waves_{path}"] = rms_waves_after_fit(
                opd, traced[path].pupil_positions_mm[inside], WAVELENGTH_UM
            )
        fields.append(entry)
    worst_position = max(entry["position_error_max_over_f_na"] for entry in fields)
    on_axis = fields[0]
    return {
        "label": values["label"],
        "values": {
            "focal_length_mm": focal_length,
            "numerical_aperture": numerical_aperture,
            "object_index": index,
            "wavelength_um": WAVELENGTH_UM,
        },
        "rays_identical_for_both_field_paths": same_rays,
        "two_sphere_rule_reproduces_dll_max_mm": float(
            max(entry["two_sphere_rule_error_max_mm"] for entry in fields)
        ),
        "fields": fields,
        "on_axis_position_error_max_over_f_na": on_axis["position_error_max_over_f_na"],
        "worst_position_error_over_f_na": worst_position,
        "worst_direction_error_over_tan_alpha": max(
            entry["direction_error_max_over_tan_alpha"] or 0.0 for entry in fields
        ),
        "dll_edge_ray_sine_on_axis": on_axis["edge_ray_sine_in_dll"],
        "virtual_edge_ray_sine": numerical_aperture / index,
    }


def _subset(traced, rows: np.ndarray):
    """A ``TracedRays`` of the chosen rows (arrays indexed alike)."""
    from dataclasses import fields as dataclass_fields

    return type(traced)(
        **{field.name: getattr(traced, field.name)[rows] for field in dataclass_fields(traced)}
    )


def main() -> None:
    """Write ``results/dll.json``."""
    result = {
        "reference_run": str(DLL_RUN.relative_to(REPOSITORY)),
        "medium": MEDIUM,
        "tolerances": {
            "pupil_mapping_relative": tolerances.PUPIL_MAPPING_RELATIVE,
            "direction_relative": tolerances.DIRECTION_RELATIVE,
            "wavefront_absolute_waves": tolerances.WAVEFRONT_ABSOLUTE_WAVES,
        },
        "systems": {key: compare_system(key) for key in SYSTEMS},
    }
    print(write_result("dll", result))


if __name__ == "__main__":
    main()
