"""A patent objective in the forward direction, with apertures (issue #21; generalised in #53).

``patent_objective`` builds the patent prescription reversed (collimated light in at the rear,
focus in water) to check that it closes. Collection needs the other way round: the emitter in
water at the working distance on the left, light travelling through the objective to the right,
leaving the rear collimated. That is the patent's own surface order, so nothing is reversed here.

The patent gives no apertures, so these are added, all from the objective's ``apertures.json``
(inputs) and its derived-apertures CSV (the result of the derivation, one row per surface, with
the reason for each number):

- a **back aperture (OBA)** at the rear vertex, the aperture stop of the default variant;
- optionally (the Olympus 20x only) a **Gauss stop** in an air gap of the rear group, sized to the
  on-axis marginal ray of the patent's NA. Off axis it gives the same collection as the OBA;
- a **clear semi-diameter** on every lens surface, from real ray traces of the cone from object
  points out to the field radius, plus a mechanical margin, limited so that no lens has less than
  the minimum edge thickness, and optionally capped where the housing limits a surface (the Nikon
  16x front face inside the nose tip). This is the geometric limit of the patent's lenses: the
  field radius and the margin do not change collection (see each README).

The variants are named in ``apertures.json``. ``python -m phantom_tools.patent_objective_forward
<folder> --derive`` rewrites the CSV from the JSON; the unit tests check that the committed CSV is
what the JSON gives. Every function takes the :class:`~phantom_tools.patent_objective.Objective`
first; ``design`` None means its default design.
"""

import csv
import dataclasses
import functools
import json
import math
from dataclasses import dataclass

import numpy as np
from optiland.optic import Optic
from optiland.physical_apertures import RadialAperture
from optiland.rays import RealRays

from phantom_tools import patent_objective as patent
from phantom_tools.patent_objective import Objective

STOP_LABEL = "stop"  # the optional Gauss stop
OBA_LABEL = "oba"
# A dry objective's cover glass is two plane rows after the object (in air, touching the glass's
# back face): the back face, then the glass's thickness to the front face, then the working
# distance of air to the first lens.
COVER_BACK_LABEL = "cover_back"
COVER_FRONT_LABEL = "cover_front"
COVER_LABELS = (COVER_BACK_LABEL, COVER_FRONT_LABEL)
# Rays per ring of the object cone, and rings. Rings are equal in solid angle and each ray sits at
# the middle of its ring, so the acceptance converges from either side (see the unit test).
CONE_AZIMUTHS = 72
CONE_RINGS = 200


@dataclass(frozen=True)
class Row:
    """One surface of the forward prescription, object side first.

    ``label`` is the patent surface number as text, ``"stop"`` or ``"oba"``. ``material`` is the
    (n_d, v_d) of the glass after the surface, or None for air.
    """

    label: str
    radius_mm: float
    thickness_mm: float
    material: tuple[float, float] | None


def load_aperture_settings(objective: Objective) -> dict:
    """Return the inputs of the aperture derivation (``apertures.json``)."""
    with objective.file("apertures").open() as file:
        return json.load(file)


def variant_settings(objective: Objective, variant: str | None = None) -> dict:
    """The settings of one aperture variant (the default if None): ``gauss_stop`` (bool),
    ``oba_diameter_mm`` (mm) and optionally ``apply_caps`` (False ignores the housing caps) and
    ``derivation_numerical_aperture`` (sizes the lens apertures for another cone)."""
    settings = load_aperture_settings(objective)
    return settings["variants"][variant or settings["default_variant"]]


def load_derived_semi_diameters(objective: Objective) -> dict[str, float]:
    """The clear semi-diameter in mm of each lens surface (keys: patent surface numbers as text)
    and of the Gauss stop (``"stop"``), from the CSV.

    The JSON's ``overrides_semi_diameter_mm`` replace the derived value.
    """
    with objective.file("derived_apertures").open() as file:
        derived = {row["surface"]: float(row["semi_diameter_mm"]) for row in csv.DictReader(file)}
    for label, value in load_aperture_settings(objective)["overrides_semi_diameter_mm"].items():
        derived[label] = float(value)
    return derived


def semi_diameters_for_variant(
    objective: Objective, variant: str | None = None
) -> dict[str, float]:
    """Clear semi-diameter by surface label for one variant: the lens surfaces, the back aperture
    (``oba``) and, if the variant has one, the Gauss stop.

    The lens apertures are the CSV's (derived for the default variant's back aperture). A variant
    with another back aperture diameter has its lens apertures derived for that one, as a lens
    maker would size them to the beam that gets through.
    """
    settings = load_aperture_settings(objective)
    chosen = variant_settings(objective, variant)
    default_diameter = settings["variants"][settings["default_variant"]]["oba_diameter_mm"]
    diameter = float(chosen["oba_diameter_mm"])
    apply_caps = chosen.get("apply_caps", True)
    derivation_na = chosen.get("derivation_numerical_aperture")
    if diameter == float(default_diameter) and apply_caps and derivation_na is None:
        derived = load_derived_semi_diameters(objective)
    else:
        derived = {
            row["surface"]: row["semi_diameter_mm"]
            for row in _derive_cached(objective, diameter, apply_caps, derivation_na)
        }
        if "gauss_stop" in settings:
            derived[STOP_LABEL] = load_derived_semi_diameters(objective)[STOP_LABEL]
    semi_diameters = {label: value for label, value in derived.items() if label.isdigit()}
    semi_diameters[OBA_LABEL] = diameter / 2.0
    if chosen["gauss_stop"]:
        semi_diameters[STOP_LABEL] = derived[STOP_LABEL]
    return semi_diameters


@functools.lru_cache(maxsize=None)
def _derive_cached(
    objective: Objective,
    oba_diameter_mm: float,
    apply_caps: bool,
    derivation_numerical_aperture: float | None,
) -> tuple[dict, ...]:
    return tuple(
        derive_semi_diameters(
            objective, None, oba_diameter_mm, apply_caps, derivation_numerical_aperture
        )
    )


def forward_rows(
    objective: Objective,
    design: int | None = None,
    gauss_stop: bool = False,
    with_cover_glass: bool = True,
) -> list[Row]:
    """The prescription in the forward direction, with the OBA marker (and the Gauss stop).

    The patent table runs from the object side, so its radii and spacings are used as printed. The
    Gauss stop, if wanted, splits the air gap after the surface named in ``apertures.json``; the
    OBA marker follows the last surface at zero distance. A design with a cover glass starts with
    its two plane faces (``COVER_LABELS``; the working distance is the spacing after the second,
    put in by ``build_forward_objective``) unless ``with_cover_glass`` is False: then the working
    distance is the object's own spacing.
    """
    stop = load_aperture_settings(objective).get("gauss_stop")
    if gauss_stop and stop is None:
        raise ValueError("This objective has no Gauss stop in apertures.json")
    surfaces = patent.load_patent_table(objective, design)
    rows: list[Row] = []
    cover = patent.cover_glass(patent.stated_design(objective, design))
    if with_cover_glass and cover:
        rows.append(
            Row(
                COVER_BACK_LABEL, math.inf, cover["thickness_mm"], (cover["n_d"], cover["abbe_v_d"])
            )
        )
        rows.append(Row(COVER_FRONT_LABEL, math.inf, 0.0, None))  # thickness: the working distance
    for surface in surfaces:
        glass = (surface["n_d"], surface["abbe_v_d"]) if surface["n_d"] else None
        number = surface["surface"]
        spacing = surface["spacing_mm"] or 0.0
        if gauss_stop and number == stop["after_surface"]:
            if glass is not None or not 0.0 < stop["distance_mm"] < spacing:
                raise ValueError("The stop must sit inside the air gap after its surface")
            rows.append(Row(str(number), surface["radius_mm"], stop["distance_mm"], None))
            rows.append(Row(STOP_LABEL, math.inf, spacing - stop["distance_mm"], None))
        else:
            rows.append(Row(str(number), surface["radius_mm"], spacing, glass))
    rows.append(Row(OBA_LABEL, math.inf, 0.0, None))
    return rows


def surface_labels(
    objective: Objective,
    design: int | None = None,
    gauss_stop: bool = False,
    with_cover_glass: bool = True,
) -> list[str]:
    """Labels of the surfaces after the object, in order (the last is the OBA marker)."""
    return [row.label for row in forward_rows(objective, design, gauss_stop, with_cover_glass)]


def build_forward_objective(
    objective: Objective,
    design: int | None = None,
    glasses: str = "catalogue",
    semi_diameters_mm: dict[str, float] | None = None,
    wavelengths_um: tuple = (patent.PAPER_WAVELENGTH_UM,),
    working_distance_mm: float | None = None,
    field_heights_mm: tuple = (0.0,),
    gauss_stop: bool = False,
    stop_label: str | None = None,
    with_cover_glass: bool = True,
) -> Optic:
    """Build the objective sample to back aperture, the object in water at the working distance.

    A dry objective with a cover glass has its object (in air) on the glass's back face and the
    working distance is the air gap after the glass; ``with_cover_glass=False`` leaves the glass
    out: the object is in air at the working distance (the catalogue file).

    The fields are object heights, as in a Zemax file of a microscope objective. The aperture stop
    is the Gauss stop if ``gauss_stop``, else the OBA marker (``stop_label`` overrides that).

    Parameters
    ----------
    objective : Objective
    design : int, optional
        Patent design (apertures exist for the objective's default design only).
    glasses : {"catalogue", "model"}
        As in ``patent_objective.build_reversed_objective``.
    semi_diameters_mm : dict of str to float, optional
        Clear semi-diameter by surface label. Surfaces left out, and every surface if None, have
        no aperture.
    wavelengths_um : tuple of float
        Wavelengths in micrometres; the first is primary.
    working_distance_mm : float, optional
        Object (in water) to the first surface. Defaults to the patent's.
    field_heights_mm : tuple of float
        Object heights (y) of the fields.
    gauss_stop : bool
        Put the Gauss stop in its air gap (``gauss_stop`` in ``apertures.json``).
    with_cover_glass : bool
        Include the design's cover glass, if it has one.

    Returns
    -------
    optiland.optic.Optic
        Surface 0 is the object, 1..n the rows of ``forward_rows``, n + 1 the image (a plane in
        air at the rear vertex; the output is collimated, so it is not an image).
    """
    stated = patent.stated_design(objective, design)
    if working_distance_mm is None:
        working_distance_mm = stated["working_distance_mm"]
    substitutions = patent.load_glass_substitutions(objective)
    water = patent.immersion_material(stated)
    semi_diameters_mm = semi_diameters_mm or {}
    stop_label = stop_label or (STOP_LABEL if gauss_stop else OBA_LABEL)

    optic = Optic()
    rows = forward_rows(objective, design, gauss_stop, with_cover_glass)
    has_cover = rows[0].label == COVER_BACK_LABEL
    optic.surfaces.add(
        index=0, radius=np.inf, thickness=0.0 if has_cover else working_distance_mm, material=water
    )
    if has_cover:
        rows[1] = dataclasses.replace(rows[1], thickness_mm=working_distance_mm)
    for position, row in enumerate(rows, start=1):
        if row.label == COVER_BACK_LABEL:
            material = patent.cover_glass_material(stated)  # always a model glass, as the water
        else:
            material = (
                "air"
                if row.material is None
                else patent.make_material(*row.material, glasses, substitutions)
            )
        settings = {}
        if row.label in semi_diameters_mm:
            settings["aperture"] = RadialAperture(r_max=semi_diameters_mm[row.label])
        optic.surfaces.add(
            index=position,
            radius=row.radius_mm,
            thickness=row.thickness_mm,
            material=material,
            is_stop=(row.label == stop_label),
            **settings,
        )
    optic.surfaces.add(index=len(rows) + 1, material="air")

    optic.set_aperture("objectNA", stated["numerical_aperture"])
    optic.fields.set_type("object_height")
    for height in field_heights_mm:
        optic.fields.add(y=height)
    for index, wavelength in enumerate(wavelengths_um):
        optic.wavelengths.add(wavelength, is_primary=(index == 0))
    return optic


# ---------------------------------------------------------------------------------------------
# Rays from the object


def launch_rays(
    optic: Optic,
    field_radius_mm: float,
    sine_theta: np.ndarray,
    azimuth_rad: np.ndarray,
    wavelength_um: float,
) -> RealRays:
    """Rays from an object point ``field_radius_mm`` above the axis, in the object medium.

    ``sine_theta`` is sin(theta) in the object space (water, or air) and ``azimuth_rad`` the azimuth of
    each ray's direction about the axis; the two arrays have the same length.
    """
    sine_theta = np.asarray(sine_theta, dtype=float)
    azimuth_rad = np.asarray(azimuth_rad, dtype=float)
    count = sine_theta.size
    return RealRays(
        x=np.zeros(count),
        y=np.full(count, field_radius_mm),
        z=np.full(count, float(optic.surfaces.surfaces[0].geometry.cs.z)),
        L=sine_theta * np.cos(azimuth_rad),
        M=sine_theta * np.sin(azimuth_rad),
        N=np.sqrt(1.0 - sine_theta**2),
        intensity=np.ones(count),
        wavelength=np.full(count, wavelength_um),
    )


def object_cone(
    optic: Optic,
    field_radius_mm: float,
    numerical_aperture: float,
    immersion_index: float,
    rings: int = CONE_RINGS,
) -> RealRays:
    """Rays that fill the cone of ``numerical_aperture`` evenly in solid angle (isotropic light).

    The cone is cut into ``rings`` bands of equal solid angle, and each of ``CONE_AZIMUTHS`` rays
    in a band is at the middle of its band, so the sampling is not biased towards the edge. One
    object point per field radius is enough for a rotationally symmetric objective.
    """
    cosine_limit = math.sqrt(1.0 - (numerical_aperture / immersion_index) ** 2)
    cosine = 1.0 - (1.0 - cosine_limit) * (np.arange(rings) + 0.5) / rings
    azimuth = (np.arange(CONE_AZIMUTHS) + 0.5) * 2 * np.pi / CONE_AZIMUTHS
    cosine_grid, azimuth_grid = (each.ravel() for each in np.meshgrid(cosine, azimuth))
    return launch_rays(
        optic,
        field_radius_mm,
        np.sqrt(1.0 - cosine_grid**2),
        azimuth_grid,
        optic.primary_wavelength,
    )


def ray_radii_at_surfaces(optic: Optic, rays: RealRays) -> np.ndarray:
    """Trace the rays through every surface and return each ray's distance from the axis there.

    The surfaces' own apertures are not applied by this function (their rays are not removed
    from the trace, so a ray's radius at a later surface is where it would be if nothing stopped
    it); NaN marks a ray that misses a surface.

    Returns
    -------
    numpy.ndarray
        Shape (surfaces after the object, rays).
    """
    radii = []
    with np.errstate(invalid="ignore"):
        for surface in optic.surfaces.surfaces[1:]:
            surface.trace(rays, record=False)
            radii.append(np.hypot(np.asarray(rays.x), np.asarray(rays.y)))
    return np.array(radii)[:-1]  # without the image plane: one row per label of ``surface_labels``


def stop_radius_mm(objective: Objective, design: int | None = None) -> float:
    """Radius of the Gauss stop that lets through the on-axis cone of the stated NA and no more.

    It is the radius at the stop of the on-axis marginal ray, the ray at n sin(theta) = NA, so
    the NA of that variant equals the patent's by construction (rounded up by under a micrometre).
    """
    stated = patent.stated_design(objective, design)
    optic = build_forward_objective(objective, design, gauss_stop=True)
    marginal_sine = stated["numerical_aperture"] / stated["immersion_n_d"]
    rays = launch_rays(optic, 0.0, [marginal_sine], [0.0], optic.primary_wavelength)
    radii = ray_radii_at_surfaces(optic, rays)
    marginal_radius = float(radii[surface_labels(objective, design, True).index(STOP_LABEL)][0])
    # Rounded up to a micrometre, so that the marginal ray itself passes a clear aperture of
    # exactly this size in Zemax too.
    return math.ceil(marginal_radius / 0.001) * 0.001


def passing(
    radii: np.ndarray, semi_diameters_mm: dict[str, float], labels: list[str]
) -> np.ndarray:
    """Which rays (columns of ``radii``) reach every surface and pass every aperture in
    ``semi_diameters_mm`` (surfaces without one are open)."""
    limits = np.array([semi_diameters_mm.get(label, np.inf) for label in labels])
    with np.errstate(invalid="ignore"):
        return np.isfinite(radii).all(axis=0) & (radii <= limits[:, None] * (1 + 1e-9)).all(axis=0)


# ---------------------------------------------------------------------------------------------
# Edge thickness


def sag_mm(radius_mm: float, height_mm: float) -> float:
    """Sag of a sphere of radius ``radius_mm`` at ``height_mm`` from the axis (NaN if beyond it)."""
    if math.isinf(radius_mm):
        return 0.0
    if abs(height_mm) > abs(radius_mm):
        return math.nan
    return radius_mm - math.copysign(math.sqrt(radius_mm**2 - height_mm**2), radius_mm)


def physical_layers(objective: Objective, design: int | None = None) -> list[dict]:
    """The layers between neighbouring physical surfaces (the stop and OBA marker are skipped).

    Each is a glass piece or an air gap: ``first`` and ``second`` are the labels of its two
    surfaces, ``centre_mm`` its thickness on axis, ``is_glass`` whether it is glass.
    """
    rows = forward_rows(objective, design)
    layers = []
    pending_gap = 0.0
    previous = None
    for row in rows:
        if row.label in (STOP_LABEL, OBA_LABEL, *COVER_LABELS):
            continue
        if previous is not None:
            layers.append(
                {
                    "first": previous.label,
                    "second": row.label,
                    "centre_mm": pending_gap,
                    "is_glass": previous.material is not None,
                    "radii_mm": (previous.radius_mm, row.radius_mm),
                }
            )
        previous = row
        pending_gap = 0.0
        # The spacing after this surface, with a stop in it added to the next row's own
        pending_gap = _gap_after(rows, row)
    return layers


def _gap_after(rows: list[Row], row: Row) -> float:
    """Distance from a physical surface to the next physical surface (through any stop)."""
    index = rows.index(row)
    gap = row.thickness_mm
    while index + 1 < len(rows) and rows[index + 1].label in (STOP_LABEL, OBA_LABEL):
        index += 1
        gap += rows[index].thickness_mm
    return gap


def clamped_sag_mm(radius_mm: float, height_mm: float, semi_diameter_mm: float) -> float:
    """Sag of a surface at ``height_mm``, flat beyond its clear semi-diameter.

    A lens is made with its edge outside the clear aperture, so beyond the semi-diameter the
    glass is taken as flat at the sag it has there. A sphere reaches no further than its radius.
    """
    reach = 0.999 * abs(radius_mm)
    return sag_mm(radius_mm, min(height_mm, semi_diameter_mm, reach))


def edge_thickness_mm(
    layer: dict, height_mm: float, semi_diameters_mm: tuple[float, float]
) -> float:
    """Thickness of a layer at ``height_mm`` from the axis, the surfaces flat beyond their
    clear semi-diameters (``semi_diameters_mm``, first surface then second)."""
    first_radius, second_radius = layer["radii_mm"]
    first_cap, second_cap = semi_diameters_mm
    return (
        layer["centre_mm"]
        + clamped_sag_mm(second_radius, height_mm, second_cap)
        - clamped_sag_mm(first_radius, height_mm, first_cap)
    )


def layer_edge_thicknesses(
    objective: Objective, semi_diameters_mm: dict[str, float], design: int | None = None
) -> list[dict]:
    """Edge thickness of every glass piece and air gap at its surfaces' semi-diameters.

    Each layer is measured at the larger of its two surfaces' clear semi-diameters, the surfaces
    flat beyond their own (``clamped_sag_mm``).

    Returns
    -------
    list of dict
        Keys ``first``, ``second`` (surface labels), ``is_glass``, ``centre_mm``, ``edge_mm`` and
        ``measured_at_mm``.
    """
    edges = []
    for layer in physical_layers(objective, design):
        pair = (semi_diameters_mm[layer["first"]], semi_diameters_mm[layer["second"]])
        edges.append(
            {
                "first": layer["first"],
                "second": layer["second"],
                "is_glass": layer["is_glass"],
                "centre_mm": layer["centre_mm"],
                "edge_mm": edge_thickness_mm(layer, max(pair), pair),
                "measured_at_mm": max(pair),
            }
        )
    return edges


def fit_to_edge_thickness(
    objective: Objective, wanted_mm: dict[str, float], design: int | None, settings: dict
) -> tuple[dict[str, float], dict[str, str]]:
    """Reduce semi-diameters until every glass piece and air gap has its minimum edge thickness.

    A layer's thickness is measured at the larger of its two surfaces' semi-diameters, each
    surface taken as flat beyond its own (``clamped_sag_mm``). Where it is too thin, both
    surfaces are cut back to the widest height that is not, in 1 micrometre steps, and the
    layer is rechecked until nothing changes.

    Returns
    -------
    dict, dict
        The semi-diameters, and for each surface that was cut back the reason.
    """
    caps = dict(wanted_mm)
    reasons: dict[str, str] = {}
    for _ in range(50):
        changed = False
        for layer in physical_layers(objective, design):
            first, second = layer["first"], layer["second"]
            minimum = (
                settings["min_edge_thickness_mm"]
                if layer["is_glass"]
                else settings["min_edge_gap_mm"]
            )
            pair = (caps[first], caps[second])
            widest = max(pair)
            if edge_thickness_mm(layer, widest, pair) >= minimum:
                continue
            height = 0.0
            while edge_thickness_mm(layer, height + 0.001, pair) >= minimum and height < widest:
                height += 0.001
            for label in (first, second):
                if caps[label] > height + 1e-9:
                    caps[label] = round(height, 3)
                    kind = "glass edge" if layer["is_glass"] else "air gap at the edge"
                    reasons[label] = f"{kind} of surfaces {first}-{second}"
                    changed = True
        if not changed:
            break
    return caps, reasons


# ---------------------------------------------------------------------------------------------
# The derivation


def apply_semi_diameter_caps(
    objective: Objective, semi_diameters_mm: dict[str, float]
) -> dict[str, float]:
    """The semi-diameters with the housing caps of ``apertures.json`` applied (the smaller wins).

    ``semi_diameter_caps_mm`` maps a surface label to the widest clear semi-diameter the housing
    allows there (for the Nikon 16x, the front face inside the Ø6.0 mm nose tip).
    """
    caps = load_aperture_settings(objective).get("semi_diameter_caps_mm", {})
    return {label: min(value, caps.get(label, value)) for label, value in semi_diameters_mm.items()}


def derive_semi_diameters(
    objective: Objective,
    design: int | None = None,
    oba_diameter_mm: float | None = None,
    apply_caps: bool = True,
    derivation_numerical_aperture: float | None = None,
) -> list[dict]:
    """Derive the clear semi-diameter of every lens surface from ray traces, as ``apertures.json``
    says, and the radius of the Gauss stop.

    For each radius in ``field_radii_mm`` the cone of ``derivation_numerical_aperture`` (the
    argument, else ``apertures.json``'s) from an
    object point there is traced through the objective with only the default variant's back
    aperture in place. The rays that pass it set each surface's needed radius (the largest of any
    field). The mechanical margin is added and the result rounded up to ``rounding_mm``; then each
    glass piece is held to its minimum edge thickness and each air gap to its minimum edge gap, and
    the surfaces on either side take the smaller value if the piece cannot be that wide. Finally the
    housing caps (``semi_diameter_caps_mm``) are applied, unless ``apply_caps`` is False.

    Returns
    -------
    list of dict
        One per lens surface, then the Gauss stop if the objective has one, with the keys of the
        CSV.
    """
    settings = load_aperture_settings(objective)
    stated = patent.stated_design(objective, design)
    optic = build_forward_objective(objective, design)
    labels = surface_labels(objective, design)
    if oba_diameter_mm is None:
        oba_diameter_mm = float(
            settings["variants"][settings["default_variant"]]["oba_diameter_mm"]
        )
    oba_radius = oba_diameter_mm / 2.0
    field_radii = settings["field_radii_mm"]

    needed_by_field = []
    for field_radius in field_radii:
        rays = object_cone(
            optic,
            field_radius,
            derivation_numerical_aperture or settings["derivation_numerical_aperture"],
            stated["immersion_n_d"],
        )
        radii = ray_radii_at_surfaces(optic, rays)
        alive = passing(radii, {OBA_LABEL: oba_radius}, labels)
        with np.errstate(invalid="ignore"):
            needed_by_field.append(np.where(alive[None, :], radii, 0.0).max(axis=1))
    needed_by_field = np.array(needed_by_field)  # fields x surfaces

    margin = settings["mechanical_margin_mm"]
    rounding = settings["rounding_mm"]
    # The cover glass's two plane faces have no aperture of ours: no row for them.
    lens_labels = [label for label in labels[:-1] if label not in COVER_LABELS]
    needed = {label: float(needed_by_field[:, labels.index(label)].max()) for label in lens_labels}
    wanted = {
        label: math.ceil((needed[label] + margin) / rounding - 1e-9) * rounding
        for label in lens_labels
    }
    chosen, cut_back = fit_to_edge_thickness(objective, wanted, design, settings)
    if apply_caps:
        capped = apply_semi_diameter_caps(objective, chosen)
        for label, value in capped.items():
            if value < chosen[label]:
                cut_back[label] = settings["semi_diameter_caps_reason"]
        chosen = capped

    radius_by_label = {row.label: row.radius_mm for row in forward_rows(objective, design)}
    derived = []
    for label in lens_labels:
        position = labels.index(label)
        derived.append(
            {
                "surface": label,
                "radius_mm": radius_by_label[label],
                **{
                    f"needed_at_field_{field:g}_mm": needed_by_field[index, position]
                    for index, field in enumerate(field_radii)
                },
                "needed_mm": needed[label],
                "wanted_mm": wanted[label],
                "semi_diameter_mm": chosen[label],
                "set_by": cut_back.get(label, "ray trace plus margin"),
            }
        )
    if "gauss_stop" in settings:
        derived.append(
            {
                "surface": STOP_LABEL,
                "radius_mm": math.inf,
                **{f"needed_at_field_{field:g}_mm": math.nan for field in field_radii},
                "needed_mm": math.nan,
                "wanted_mm": math.nan,
                "semi_diameter_mm": stop_radius_mm(objective, design),
                "set_by": "Gauss stop variant: radius of the on-axis marginal ray of the stated NA",
            }
        )
    return derived


def write_derived_semi_diameters(objective: Objective, design: int | None = None) -> list[dict]:
    """Derive and write the derived-apertures CSV; return the rows."""
    derived = derive_semi_diameters(objective, design)
    with objective.file("derived_apertures").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(derived[0]))
        writer.writeheader()
        for row in derived:
            writer.writerow(
                {
                    key: (
                        (
                            "inf"
                            if math.isinf(value)
                            else ""
                            if math.isnan(value)
                            else f"{value:.4f}"
                        )
                        if isinstance(value, float)
                        else value
                    )
                    for key, value in row.items()
                }
            )
    return derived


def edge_limited_semi_diameters(
    objective: Objective,
    design: int | None = None,
    min_edge_thickness_mm: float | None = None,
    min_edge_gap_mm: float | None = None,
    as_wide_as_allowed: bool = False,
) -> dict[str, float]:
    """Lens semi-diameters under other edge rules than the JSON's (for the sensitivity checks).

    With ``as_wide_as_allowed`` every surface is first asked to be 0.99 of its radius of
    curvature (``wide_plane_semi_diameter_mm`` of ``apertures.json`` if flat, default 12 mm), so
    the edge rule alone decides its size; else the derived ``wanted`` values are used. The edge
    limits default to the JSON's; 0 gives the geometric limit (the two surfaces of a piece just
    meet at the rim). The housing caps still apply.
    """
    settings = dict(load_aperture_settings(objective))
    if min_edge_thickness_mm is not None:
        settings["min_edge_thickness_mm"] = min_edge_thickness_mm
    if min_edge_gap_mm is not None:
        settings["min_edge_gap_mm"] = min_edge_gap_mm
    with objective.file("derived_apertures").open() as file:
        rows = [row for row in csv.DictReader(file) if row["surface"].isdigit()]
    if as_wide_as_allowed:
        wide_plane_mm = settings.get("wide_plane_semi_diameter_mm", 12.0)
        wanted = {
            row["surface"]: wide_plane_mm
            if math.isinf(float(row["radius_mm"]))
            else 0.99 * abs(float(row["radius_mm"]))
            for row in rows
        }
    else:
        wanted = {row["surface"]: float(row["wanted_mm"]) for row in rows}
    fitted = fit_to_edge_thickness(objective, wanted, design, settings)[0]
    return apply_semi_diameter_caps(objective, fitted)


# ---------------------------------------------------------------------------------------------
# Collection


def collected_share_by_field(
    objective: Objective,
    semi_diameters_mm: dict[str, float],
    field_radii_mm: list[float],
    design: int | None = None,
    gauss_stop: bool = False,
    rings: int = CONE_RINGS,
) -> dict[float, float]:
    """Share of all the light an isotropic emitter radiates that the objective collects, by the
    emitter's distance from the axis.

    Light from the object point is traced in a cone of ``launch_numerical_aperture`` (wider than
    any NA the objective accepts) and the share that passes every aperture, times the cone's share
    of the sphere, is the collected share. For a cone of half-angle theta that share is
    (1 - cos(theta)) / 2, so an on-axis emitter with NA 0.8 in water has 0.1000.

    Parameters
    ----------
    semi_diameters_mm : dict of str to float
        Clear semi-diameter by surface label, as ``semi_diameters_for_variant`` gives.
    field_radii_mm : list of float
        Distances of the emitter from the axis.
    gauss_stop : bool
        Whether the surfaces include the Gauss stop.
    rings : int
        Solid-angle bands of the cone (see ``object_cone``).

    Returns
    -------
    dict
        Distance in mm to the collected share.
    """
    stated = patent.stated_design(objective, design)
    launch_na = load_aperture_settings(objective)["launch_numerical_aperture"]
    index = stated["immersion_n_d"]
    cone_share = (1 - math.sqrt(1 - (launch_na / index) ** 2)) / 2
    optic = build_forward_objective(objective, design, gauss_stop=gauss_stop)
    labels = surface_labels(objective, design, gauss_stop)
    shares = {}
    for field_radius in field_radii_mm:
        rays = object_cone(optic, field_radius, launch_na, index, rings)
        radii = ray_radii_at_surfaces(optic, rays)
        shares[field_radius] = float(passing(radii, semi_diameters_mm, labels).mean()) * cone_share
    return shares


def disc_averaged_share(
    objective: Objective,
    semi_diameters_mm: dict[str, float],
    disc_radius_mm: float,
    design: int | None = None,
    gauss_stop: bool = False,
    points: int = 12,
) -> float:
    """``collected_share_by_field`` averaged over a disc of emitters (uniform in area).

    RayCrafter's collection spreads its object points evenly over the disc of the object field,
    so this is the number to compare with it. The disc is cut into ``points`` rings of equal
    area, each represented by its middle radius.
    """
    if disc_radius_mm == 0.0:
        return collected_share_by_field(objective, semi_diameters_mm, [0.0], design, gauss_stop)[
            0.0
        ]
    radii = [disc_radius_mm * math.sqrt((index + 0.5) / points) for index in range(points)]
    shares = collected_share_by_field(objective, semi_diameters_mm, radii, design, gauss_stop)
    return float(np.mean(list(shares.values())))


if __name__ == "__main__":
    import sys

    if "--derive" in sys.argv:
        for row in write_derived_semi_diameters(patent.load_objective(sys.argv[1])):
            print(
                row["surface"],
                f"{row['needed_mm']:.3f}",
                f"{row['semi_diameter_mm']:.3f}",
                row["set_by"],
            )
    else:
        print(__doc__)
