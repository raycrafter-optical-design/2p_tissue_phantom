"""The aplanatic virtual objective: sine-condition pupil mapping, a stigmatic focus, a true path.

PROTOTYPE (issue #6 of 2p_tissue_phantom). It moves to RayCrafter (#9) once it has been
validated against the Zemax DLL, the patent objectives and the ideal lens (#7), and is then
deleted here.

What it is
----------
A microscope objective described by what a datasheet gives: focal length ``f``, maximum NA,
the refractive index ``n`` of the medium the object sits in (air 1, water 1.33, oil 1.515),
the size and place of the back aperture, the working distance. It has no lenses. It sends every
ray through the Abbe sine condition and gives it the optical path of a perfect objective, so
that wavefront analyses (OPD, Strehl, PSF) of whatever is built around it are right.

The frame: the object (focal) plane is z = 0, the axis is z, light travels towards +z, the
objective is at z > 0; x, y, z in millimetres.

The mapping (infinite conjugate)
--------------------------------
``f`` is the objective's focal length as the manufacturer states it (tube-lens focal length
divided by the magnification): the image-side focal length, in air. In the object medium the
focal length is n f. The sine condition, n y sin(theta) = y' sin(theta'), holds for a perfect
objective. With the image side collimated it says that a ray leaving the focus at angle theta
to the axis, in the medium of index n, crosses the back aperture at the height

    h = n f sin(theta)          (a thin ideal lens would give f tan(theta))

The marginal ray has n sin(theta) = NA, so **the back-aperture radius is f NA whatever n is**,
and the diameter 2 f NA is the default of ``pupil_diameter_mm``. The index sits inside the NA;
it does not make the back aperture larger. (The same holds for the Zemax DLL of issue #5:
a sphere of radius n f about the focus; its Par 1 is f and Par 2 is n.) Example: f = 9 mm,
NA 0.94 in water (n = 1.333): h_max = f NA = 8.46 mm and theta_max = 45 degrees in the water.
At NA 0.8 in air a tangent mapping would put the marginal ray at f tan(theta) = 1.33 f
against the sine mapping's 0.8 f.

For an object point off the axis, at Y = (Y_x, Y_y) in the focal plane, a ray of direction
u = (L, M, N) (unit; angle theta to the axis, azimuth phi) leaves the objective at the
transverse position

    P_exit = Y + n f (L, M)        (n f sin(theta) from the point's own chief ray)

The chief ray (L = M = 0) is parallel to the axis in object space and leaves at Y: the
objective is telecentric on the object side, as microscope objectives are (the stop sits at
the back focal plane). Measured from the chief ray the height is n f sin(theta), and each
ray keeps its azimuth. The beam is collimated and tilted by the paraxial angle

    tan(alpha) = |Y| / f,   direction d = (-Y_x / f, -Y_y / f, 1) / norm

(the image is inverted; f tan(alpha) is the image height of a lens of focal length f, so no
distortion is added). Y is taken from the ray itself (where its line crosses z = 0), so any
ray is handled, including rays from points off the focal plane (defocus).

Two reference spheres
---------------------
1. The object-side sphere S_o: centre at the on-axis focus F = (0, 0, 0), radius
   rho = n f, vertex at z = rho: the principal plane.
2. The image-side "sphere" S_i, centred on the on-axis image point. For the infinite conjugate
   that point is at infinity, so S_i is the plane z = rho.

The path a ray gets is n times its length from its start to S_o. It is then re-launched
from S_i, at P_exit, in the direction d, at no cost in path. That is the whole construction.

The optical path
----------------
*On axis* (Y = 0) every ray crosses S_o at distance rho from F, so its path from F is n rho for
every ray; it leaves the plane z = rho parallel to the axis: the paths to any later plane are
all equal. The wavefront is a plane, exactly: **a stigmatic focus, zero OPD on axis, for every
NA** (not just paraxially). The exit height is rho sin(theta) = h above.

*Off axis*, to first order in Y. The path from Y to S_o along the ray of direction u is the
distance t with |Y + t u| = rho:

    t = rho - Y.u + [(Y.u)^2 - Y^2] / (2 rho) + ...,       Y.u = Y . (L, M).

After the re-launch the beam travels along d. Its path to a plane wavefront normal to d,
through a fixed point, is a constant minus d . P_exit, and with d_xy = -Y / f and
P_exit = Y + rho (L, M)

    -d . P_exit = Y.(Y + rho (L, M)) / f + const = Y^2 / f + n Y.u + const      (rho / f = n).

So the total, n t + (-d . P_exit), is

    n rho + n Y.u - n Y.u + ... : **the terms linear in Y cancel for every ray**.

There is no part of the wavefront linear in the field: **no coma linear in the field**. This
is the sine condition written in paths. What is left is of order Y^2 and higher:

    OPD = + (Y.u)^2 / (2 f) + O(Y^3)        (pistons dropped),

which for a field point on the y axis is (y^2 / 2 f) sin^2(theta) sin^2(phi): astigmatism and
curvature of field of the construction itself (independent of n), and coma growing as y^3.
For f = 9 mm and NA 0.8 (air) at y = 0.66 mm the OPD reaches about 30 waves at 520 nm at the
edge of the pupil. A real objective is designed to have little of it; this model is not designed,
so its off-axis wavefront far from the axis has to be reported with that said. The same is
true of the Zemax DLL of issue #5 (a sphere of radius n f; the issue says the author could not
reproduce the paper's off-axis results), so it is a thing for #7 to compare.

A thin lens with a sine-violating mapping and a field-independent path (Optiland's ideal
lens, the tangent mapping) cancels nothing: it has linear coma, about 370 waves per mm of field
(the coefficient of the (3 r^3 - 2 r) sin(p) term) for f = 9 mm, NA 0.8 (see
``tests/test_unit/test_virtual_objective.py``).

Finite conjugate
----------------
For a finite conjugate with the magnification M (a positive number: image height over object
height; the image is inverted, the image side is air) both spheres are finite and share the
vertex plane z = rho_o:

    S_o: centre F, radius rho_o = n f (1 + 1 / M)
    S_i: centre O' (the on-axis image point), radius rho_i = f (1 + M)

These come from the thin-lens equation n / rho_o + 1 / rho_i = 1 / f for the conjugates
measured from the principal plane, with the sine condition's M = n rho_i / rho_o (from
h = rho_o sin(theta) = rho_i sin(theta') and M = n sin(theta) / sin(theta')). The marginal ray
still has n sin(theta) = NA; its height at the principal plane is f NA (1 + 1 / M), and at the
back focal plane (a distance f on) f NA again. A ray leaves S_i at the transverse position
P_exit = Y + rho_o (L, M), the point of S_i of that height, and goes toward the image point
Y' = -M Y of its field point. The path is n t before and nothing between the spheres. On axis
every ray then has n rho_o before and rho_i after: stigmatic. Off axis the linear terms cancel as
above because M = n rho_i / rho_o. As M tends to infinity this is the infinite conjugate.

Limits (all must pass for a ray to be accepted)
-----------------------------------------------
It reaches S_o going forward from inside it; it passes the NA, n sin(theta) <= NA (theta the
ray's own angle to the axis); it passes the back aperture, a circle of diameter
``pupil_diameter_mm`` centred on the axis, in the plane ``pupil_distance_mm`` beyond the
principal plane; and it passes the optional field limit (``field_limit.py``, off by default).
By default the back aperture is at the back focal plane (``pupil_distance_mm = f``, where the
objective's stop sits and where the Zemax DLL's sample file puts it), and 2 f NA across; there
it cuts exactly the NA cone of every field point, so the NA clip and the back aperture are
the same set and the pure model accepts the whole NA cone from every object point (exactly
so for the infinite conjugate; for a finite one the sag of the image sphere cuts a little:
0.1 to 1 % of the cone at fields of 0.3 to 1 mm for M = 10). Move the
aperture and the beam of a field point, tilted, slides across it, and vignettes.

The working distance is the distance from the object plane to the front of the objective. The
model has no lenses, so it does not change any path. It is checked against the geometry (the
front must lie before the principal sphere) and is the default position of a front aperture.

Validity: sources near the focal plane. A ray's field point is where its line crosses z = 0, so
for an emitter well off that plane every direction gets a different "field point"; paraxially
this is the lens law, beyond it a convention. A ``FieldFalloff`` is applied to that crossing
point, not to the emitter's own height.

``field_path``. The sphere path leaves an OPD of (Y.u)^2 / (2 f) (6 waves rms at the Olympus
20x's field edge) and the rays are then not normal to the wavefront (Malus). ``field_path="plane"``
replaces it by the path n (rho - s.u) to the plane through F + rho u normal to u: on axis the same
(n rho), off axis exactly the Debye sine-condition phase n Y.u, which the beam tilt cancels,
leaving only a tilt (tan against sin) and piston. **#7 decided (log.md, 2026-12-13): the default
is "plane" for the infinite conjugate** (the sphere path's 3 to 6 waves are 20 times more than any
patent objective's and contradict the rays, which are stigmatic at every field, as the DLL's are);
"sphere" stays available, and is the only path of a finite conjugate. The rays and so the pupil
mapping are the same for both.

What the model is not (for #7)
------------------------------
It is exact for the sine condition and the on-axis focus. Its off-axis residuals are those of
the construction (order Y^2 above), not of a design. At second order the ray directions are
not exactly normal to the wavefront the paths make (Malus's law fails by about the slope of the
OPD above, a few mrad at the edge of a high-NA field): wavefront analyses use the paths, ray
spots the directions. The Herschel condition (points a little out of focus) is incompatible with
the sine condition, so through-focus behaviour is only approximate. The index is one number:
no dispersion. There is no transmission loss, apodisation or polarisation.

Optiland
--------
``optiland_model.py`` is the same mapping as an Optiland interaction model; both call
``AplanaticObjective.limits``, so there is one implementation of the physics.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np

from virtual_objective.field_limit import (
    FieldFalloff,
    FrontAperture,
    cone_directions,
    field_limit_from_dict,
)

FieldLimitType = FrontAperture | FieldFalloff


@dataclass(frozen=True)
class AplanaticObjective:
    """A microscope objective by its datasheet values, with the sine condition built in.

    Parameters
    ----------
    focal_length_mm : float
        The objective's focal length f (tube-lens focal length / magnification), as stated.
    numerical_aperture : float
        Maximum NA = n sin(theta_max); must be below ``object_index``.
    object_index : float
        Refractive index n of the medium the object sits in (1.0 air, 1.333 water, 1.515 oil).
    working_distance_mm : float, optional
        Distance from the object plane to the front of the objective. Used for the default
        position of a front aperture; checked against the geometry.
    pupil_diameter_mm : float, optional
        Diameter of the back aperture; default what the on-axis marginal ray needs at the
        back-aperture plane: 2 f NA, which follows from the sine condition (see the module
        docstring).
    pupil_distance_mm : float, optional
        Where the back aperture is, measured from the principal plane toward the image side
        (default: ``focal_length_mm``, the back focal plane, where an objective's stop is).
    magnification : float, optional
        |image height / object height| for a finite conjugate. ``None`` (default) is the
        infinite conjugate: the output is collimated.
    field_limit : FrontAperture or FieldFalloff, optional
        A limit on the field the objective accepts (default ``None``: off).
    field_path : {"plane", "sphere"}, optional
        Default (``None``): "plane" for the infinite conjugate, "sphere" for a finite one (the
        plane path exists for the infinite conjugate only). "plane" takes the path to the plane
        normal to the ray through F + n f u, n (rho - s.u) for a ray starting at s: exactly the
        Debye / sine-condition phase, so the wavefront of every field point is a plane (tilt and
        piston only) and rays and path agree (Malus). "sphere" is the two-reference-sphere path of
        the module docstring, with its second-order field aberration (Y.u)^2 / (2 f), which a
        real objective does not have (``virtual_objective/validation``, #7). The rays, and so
        the pupil mapping and acceptance, are the same for both. After construction this holds
        the path in use.
    """

    focal_length_mm: float
    numerical_aperture: float
    object_index: float = 1.0
    working_distance_mm: float | None = None
    pupil_diameter_mm: float | None = None
    pupil_distance_mm: float | None = None
    magnification: float | None = None
    field_limit: FieldLimitType | None = None
    field_path: str | None = None

    def __post_init__(self) -> None:
        if self.field_path is None:  # the decision of #7: the plane path where it exists
            object.__setattr__(
                self, "field_path", "plane" if self.magnification is None else "sphere"
            )
        if not self.focal_length_mm > 0:
            raise ValueError("focal_length_mm must be positive")
        if not 0 < self.numerical_aperture < self.object_index:
            raise ValueError("numerical_aperture must be between 0 and object_index")
        if self.field_path not in ("sphere", "plane"):
            raise ValueError("field_path must be 'sphere' or 'plane'")
        if self.field_path == "plane" and self.magnification is not None:
            raise ValueError("field_path='plane' is for the infinite conjugate only")
        if self.magnification is not None and not self.magnification > 0:
            raise ValueError("magnification must be positive (or None for an infinite conjugate)")
        if self.pupil_diameter_mm is not None and not self.pupil_diameter_mm > 0:
            raise ValueError("pupil_diameter_mm must be positive")
        if self.working_distance_mm is not None and not self.working_distance_mm > 0:
            raise ValueError("working_distance_mm must be positive")
        front_limit = self._front_limit_distance_mm
        if self.working_distance_mm is not None and self.working_distance_mm >= front_limit:
            raise ValueError(
                f"working_distance_mm {self.working_distance_mm} is not in front of the "
                f"principal sphere's rim ({front_limit:.3f} mm from the focus)"
            )
        if (
            isinstance(self.field_limit, FrontAperture)
            and self.field_limit.distance_mm >= front_limit
        ):
            raise ValueError("the front aperture must lie in front of the principal sphere")

    # ---- derived geometry -------------------------------------------------------------------

    @property
    def sin_theta_max(self) -> float:
        """sin of the largest ray angle in the object medium: NA / n."""
        return self.numerical_aperture / self.object_index

    @property
    def object_sphere_radius_mm(self) -> float:
        """Radius of the object-side reference sphere: n f (1 + 1/M); n f for the infinite conjugate."""
        factor = 1.0 if self.magnification is None else 1.0 + 1.0 / self.magnification
        return self.object_index * self.focal_length_mm * factor

    @property
    def image_sphere_radius_mm(self) -> float:
        """Radius of the image-side reference sphere: f (1 + M); infinity for the infinite conjugate."""
        if self.magnification is None:
            return np.inf
        return self.focal_length_mm * (1.0 + self.magnification)

    @property
    def maximum_pupil_height_mm(self) -> float:
        """The marginal ray's height from the chief ray at the principal plane: f NA (1 + 1/M)."""
        return self.object_sphere_radius_mm * self.sin_theta_max

    @property
    def pupil_plane_distance_mm(self) -> float:
        """Where the back aperture is, beyond the principal plane: ``pupil_distance_mm``, or f."""
        return self.focal_length_mm if self.pupil_distance_mm is None else self.pupil_distance_mm

    @property
    def back_aperture_diameter_mm(self) -> float:
        """The back aperture's diameter: ``pupil_diameter_mm``, or what the on-axis marginal ray
        needs there (2 f NA at the back focal plane, and for the infinite conjugate anywhere)."""
        if self.pupil_diameter_mm is not None:
            return self.pupil_diameter_mm
        return 2.0 * self._marginal_ray_radius_mm

    @property
    def principal_plane_z_mm(self) -> float:
        """z of the principal plane (the vertex of both spheres), in the focal-plane frame."""
        return self.object_sphere_radius_mm

    @property
    def image_point_z_mm(self) -> float:
        """z of the on-axis image point (infinity for the infinite conjugate)."""
        return self.object_sphere_radius_mm + self.image_sphere_radius_mm

    @property
    def _front_limit_distance_mm(self) -> float:
        """How far from the focus along the axis the NA cone's rim reaches the principal
        sphere: anything in object space in front of it is crossed before the sphere."""
        return self.object_sphere_radius_mm * np.sqrt(1.0 - self.sin_theta_max**2)

    @cached_property
    def _marginal_ray_radius_mm(self) -> float:
        """Radius at the back-aperture plane of the on-axis ray at the largest angle."""
        marginal = np.array([[self.sin_theta_max, 0.0, np.sqrt(1.0 - self.sin_theta_max**2)]])
        positions, directions = self._leave(np.zeros((1, 2)), marginal)
        return float(np.hypot(*self._at_pupil_plane(positions, directions)[0]))

    @property
    def _pupil_radius_mm(self) -> float:
        return self.back_aperture_diameter_mm / 2.0

    # ---- serialisation ----------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Plain-data form (round-trips through ``from_dict``)."""
        return {
            "focal_length_mm": self.focal_length_mm,
            "numerical_aperture": self.numerical_aperture,
            "object_index": self.object_index,
            "working_distance_mm": self.working_distance_mm,
            "pupil_diameter_mm": self.pupil_diameter_mm,
            "pupil_distance_mm": self.pupil_distance_mm,
            "magnification": self.magnification,
            "field_limit": None if self.field_limit is None else self.field_limit.to_dict(),
            "field_path": self.field_path,
        }

    @classmethod
    def from_dict(cls, data: dict) -> AplanaticObjective:
        """Rebuild from ``to_dict`` output."""
        data = dict(data)
        data["field_limit"] = field_limit_from_dict(data.get("field_limit"))
        return cls(**data)

    # ---- the mapping ------------------------------------------------------------------------

    def _leave(
        self, field_xy_mm: np.ndarray, directions: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """The aplanatic hand-over: where and how a ray leaves the image sphere.

        Parameters
        ----------
        field_xy_mm : numpy.ndarray
            (N, 2) the object point (focal plane, z = 0) each ray belongs to: where its line
            crosses that plane.
        directions : numpy.ndarray
            (N, 3) unit directions of the rays in object space.

        Returns
        -------
        (numpy.ndarray, numpy.ndarray)
            Exit positions (N, 3) on the image sphere (the principal plane for the infinite
            conjugate), same frame, and unit exit directions.
        """
        vertex_z = self.principal_plane_z_mm
        exit_positions = np.empty((len(directions), 3))
        # The sine condition: height n f sin(theta) from the field point's own chief ray.
        exit_positions[:, :2] = field_xy_mm + self.object_sphere_radius_mm * directions[:, :2]
        if self.magnification is None:
            exit_positions[:, 2] = vertex_z
            exit_directions = np.concatenate(
                [-field_xy_mm / self.focal_length_mm, np.ones((len(directions), 1))], axis=1
            )
        else:
            radius = self.image_sphere_radius_mm
            height = np.hypot(exit_positions[:, 0], exit_positions[:, 1])
            exit_positions[:, 2] = (
                vertex_z + radius - np.sqrt(np.maximum(radius**2 - height**2, 0.0))
            )
            exit_directions = np.empty_like(exit_positions)
            exit_directions[:, :2] = -self.magnification * field_xy_mm - exit_positions[:, :2]
            exit_directions[:, 2] = vertex_z + radius - exit_positions[:, 2]
        exit_directions = exit_directions / np.linalg.norm(exit_directions, axis=1, keepdims=True)
        return exit_positions, exit_directions

    def _at_pupil_plane(self, positions: np.ndarray, directions: np.ndarray) -> np.ndarray:
        """(N, 2) where rays that left at ``positions`` in ``directions`` cross the plane of the
        back aperture (the plane z = principal plane + ``pupil_plane_distance_mm``)."""
        plane_z = self.principal_plane_z_mm + self.pupil_plane_distance_mm
        return (
            positions[:, :2]
            + directions[:, :2] * ((plane_z - positions[:, 2]) / directions[:, 2])[:, None]
        )

    def limits(
        self, hit_points_mm: np.ndarray, directions: np.ndarray, reached: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Map rays met on the object sphere, and say which pass each limit.

        Parameters
        ----------
        hit_points_mm, directions : numpy.ndarray
            (N, 3) points on the object sphere (focal-plane frame) and unit directions there.
        reached : numpy.ndarray
            (N,) boolean: which rays really met the sphere (the others are given a placeholder
            point and are never accepted).

        Returns
        -------
        tuple
            Exit positions (N, 3), exit directions (N, 3), positions in the back-aperture plane
            (N, 2), and three boolean arrays: passes the NA, the back aperture, the field limit.
        """
        safe_hit = np.where(reached[:, None], hit_points_mm, [0.0, 0.0, self.principal_plane_z_mm])
        safe_direction = np.where(reached[:, None], directions, [0.0, 0.0, 1.0])
        # Where the ray's line crosses the focal plane z = 0: the field point it belongs to.
        field_xy = safe_hit[:, :2] - safe_direction[:, :2] * (
            safe_hit[:, 2:3] / safe_direction[:, 2:3]
        )
        exit_positions, exit_directions = self._leave(field_xy, safe_direction)
        at_pupil = self._at_pupil_plane(exit_positions, exit_directions)
        inside_na = reached & (
            self.object_index * np.hypot(safe_direction[:, 0], safe_direction[:, 1])
            <= self.numerical_aperture * (1 + 1e-12)
        )
        inside_pupil = reached & (
            np.hypot(at_pupil[:, 0], at_pupil[:, 1]) <= self._pupil_radius_mm * (1 + 1e-12)
        )
        if self.field_limit is None:
            inside_field = reached.copy()
        else:
            inside_field = reached & self.field_limit.accepts(
                field_xy, safe_direction, self.sin_theta_max
            )
        return exit_positions, exit_directions, at_pupil, inside_na, inside_pupil, inside_field

    def plane_path_correction_mm(
        self, hit_points_mm: np.ndarray, directions: np.ndarray
    ) -> np.ndarray:
        """What ``field_path="plane"`` adds to the path to the object sphere (zero for "sphere"):
        n (rho - P.u) for a ray meeting the sphere at P with unit direction u."""
        if self.field_path != "plane":
            return np.zeros(len(directions))
        return self.object_index * (
            self.object_sphere_radius_mm - np.sum(hit_points_mm * directions, axis=1)
        )

    def trace(self, positions_mm: np.ndarray, directions: np.ndarray) -> TracedRays:
        """Trace rays through the objective, from object space to the objective's output.

        Parameters
        ----------
        positions_mm : array-like
            (N, 3) starting points of the rays in object space (x, y, z in mm; the focal plane is
            z = 0, the objective at z > 0; a ray should start inside the object sphere).
        directions : array-like
            (N, 3) directions (any length; the z component must be positive to be accepted).

        Returns
        -------
        TracedRays
            Exit positions and directions, the optical path from each start to its exit point,
            and which rays were accepted and which limit stopped the others.
        """
        starts = np.atleast_2d(np.asarray(positions_mm, dtype=float))
        unit = np.atleast_2d(np.asarray(directions, dtype=float))
        unit = unit / np.linalg.norm(unit, axis=1, keepdims=True)
        radius = self.object_sphere_radius_mm
        # Forward intersection with the sphere |P| = radius, from a start inside it.
        along = np.sum(starts * unit, axis=1)
        discriminant = along**2 - (np.sum(starts**2, axis=1) - radius**2)
        reached = (unit[:, 2] > 0) & (np.sum(starts**2, axis=1) < radius**2) & (discriminant >= 0)
        distance = np.where(reached, -along + np.sqrt(np.where(reached, discriminant, 0.0)), 0.0)
        hit_points = starts + unit * distance[:, None]
        exit_positions, exit_directions, at_pupil, inside_na, inside_pupil, inside_field = (
            self.limits(hit_points, unit, reached)
        )
        optical_path = self.object_index * distance
        if self.field_path == "plane":
            optical_path = optical_path + self.plane_path_correction_mm(hit_points, unit)
        return TracedRays(
            positions_mm=exit_positions,
            directions=exit_directions,
            optical_path_mm=optical_path,
            pupil_positions_mm=at_pupil,
            reached=reached,
            inside_numerical_aperture=inside_na,
            inside_pupil=inside_pupil,
            inside_field_limit=inside_field,
        )

    def opd_mm(self, traced: TracedRays, reference_index: int | None = None) -> np.ndarray:
        """The wavefront error (OPD, mm) of traced rays against a perfect wavefront.

        The perfect wavefront is the plane normal to the reference ray (infinite conjugate), or
        the sphere about the reference ray's image point (finite conjugate), through the
        reference ray's exit point. The OPD of a ray is its optical path to that surface minus
        the reference ray's: positive when it is longer. Zero for every ray of an aberration
        free beam. Rays that were not accepted give NaN. Whatever is added after the objective
        is a separate matter; this is the objective's own wavefront.

        Parameters
        ----------
        traced : TracedRays
            From ``trace`` (all the rays of one field point).
        reference_index : int, optional
            Which ray is the reference (the chief ray). Default: the accepted ray whose position
            at the back aperture is nearest the axis.
        """
        accepted = traced.accepted
        if reference_index is None:
            radius = np.hypot(*traced.pupil_positions_mm.T)
            reference_index = int(np.argmin(np.where(accepted, radius, np.inf)))
        path = traced.optical_path_mm
        positions, directions = traced.positions_mm, traced.directions
        origin, reference_direction = positions[reference_index], directions[reference_index]
        if self.magnification is None:
            # Distance from each exit point, along its own direction, to the plane through the
            # reference ray's exit point normal to the reference direction.
            to_plane = ((origin - positions) @ reference_direction) / (
                directions @ reference_direction
            )
        else:
            focus_z = self.image_point_z_mm
            image_point = origin + reference_direction * (
                (focus_z - origin[2]) / reference_direction[2]
            )
            reference_radius = np.linalg.norm(origin - image_point)
            offset = positions - image_point
            along = np.sum(offset * directions, axis=1)
            discriminant = along**2 - (np.sum(offset**2, axis=1) - reference_radius**2)
            root = np.sqrt(np.maximum(discriminant, 0.0))
            near = np.where(
                np.abs(-along + root) < np.abs(-along - root), -along + root, -along - root
            )
            to_plane = near
        opd = path + to_plane - path[reference_index]
        return np.where(accepted, opd, np.nan)


@dataclass(frozen=True)
class TracedRays:
    """Rays after the objective (from ``AplanaticObjective.trace``), in the focal-plane frame.

    Attributes
    ----------
    positions_mm : numpy.ndarray
        (N, 3) where each ray leaves the objective: on the principal plane (infinite conjugate)
        or on the image-side sphere (finite). Meaningless for rays that did not reach.
    directions : numpy.ndarray
        (N, 3) unit directions after the objective.
    optical_path_mm : numpy.ndarray
        Optical path from the ray's start to its exit point (index times length, mm). The
        passage from the object sphere to the image sphere adds nothing.
    pupil_positions_mm : numpy.ndarray
        (N, 2) where the ray crosses the back-aperture plane.
    reached, inside_numerical_aperture, inside_pupil, inside_field_limit : numpy.ndarray
        Boolean (N,): the ray met the object sphere going forward from inside it, and passed
        the NA, the back aperture and the field limit (each includes ``reached``).
    """

    positions_mm: np.ndarray
    directions: np.ndarray
    optical_path_mm: np.ndarray
    pupil_positions_mm: np.ndarray
    reached: np.ndarray
    inside_numerical_aperture: np.ndarray
    inside_pupil: np.ndarray
    inside_field_limit: np.ndarray

    @property
    def accepted(self) -> np.ndarray:
        """The rays that passed every limit."""
        return (
            self.reached
            & self.inside_numerical_aperture
            & self.inside_pupil
            & self.inside_field_limit
        )


def trace_rays(
    objective: AplanaticObjective, positions_mm: np.ndarray, directions: np.ndarray
) -> TracedRays:
    """Trace rays (positions in mm, directions) through ``objective``: see
    ``AplanaticObjective.trace``. The entry point for comparisons (#7)."""
    return objective.trace(positions_mm, directions)


def acceptance_share(objective: AplanaticObjective, heights_mm: np.ndarray) -> np.ndarray:
    """The measured accepted share of the NA cone at each object height.

    An isotropic emitter in the focal plane at each height (on the x axis) radiates into the
    cone of half-angle asin(NA / n) about the axis; the share is the fraction of that solid angle
    traced through the whole objective (NA, back aperture and field limit). Compare with the
    field limit's own table to see what the pupil clips add.
    """
    directions, weights = cone_directions(objective.sin_theta_max)
    shares = []
    for height in np.atleast_1d(np.asarray(heights_mm, dtype=float)):
        starts = np.tile([height, 0.0, 0.0], (len(directions), 1))
        shares.append(float(np.sum(weights * objective.trace(starts, directions).accepted)))
    return np.array(shares)
