"""The aplanatic objective as an Optiland interaction model (issue #6).

Optiland lets a surface carry its own ``BaseInteractionModel``: after the surface has moved a
ray to its own geometry (and added the optical path of the way there, ``n * distance``) the
model changes the ray's direction, and may change its position and intensity. This model sits
on a **sphere of radius -n f (n f (1 + 1/M) for a finite conjugate) about the object focus**:
the object-side reference sphere of ``aplanatic.py``. Optiland finds where each ray meets it,
and so adds exactly the optical path the module docstring derives; the model then re-launches
the ray from the image-side reference sphere (the plane through the vertex, for the infinite
conjugate) in the direction of the image point, by the same function that ``trace`` uses
(``AplanaticObjective.limits``): there is one implementation of the physics. Re-launching
adds no path. Rays that fail the NA, the back aperture or the field limit get intensity 0, as
Optiland's own aperture clipping does.

Use ``make_optic`` for a ready system, or ``add_aplanatic_surface`` to put the surface in a
larger one. The object space must be a medium of the objective's index (``IdealMaterial``) and
the focus must be one radius in front of the surface (the object surface's ``thickness``).

Optiland's own thin-lens path (its ideal lens) is not used: that one depends only on where a ray
crosses the lens, which is right only for rays from the point one focal length away, and gives
the near-linear growth of wavefront error with field that the sine condition does not (see
``aplanatic.py``).

Paraxially the surface is an ideal lens of focal length f: n' u' = n u - y / f, with the object
focus at the front focal point (finite conjugate: the same, with the conjugates it implies).
"""

from __future__ import annotations

import numpy as np
import optiland.backend as be
from optiland.interactions.base import BaseInteractionModel
from optiland.materials import IdealMaterial
from optiland.optic import Optic

from virtual_objective.aplanatic import AplanaticObjective


class AplanaticInteractionModel(BaseInteractionModel):
    """Interaction model of the aplanatic virtual objective (see the module docstring)."""

    interaction_type = "aplanatic"

    def __init__(
        self,
        parent_surface,
        objective: AplanaticObjective | dict,
        is_reflective: bool = False,
        coating=None,
        bsdf=None,
    ):
        super().__init__(
            parent_surface=parent_surface, is_reflective=is_reflective, coating=coating, bsdf=bsdf
        )
        if is_reflective:
            raise ValueError("the aplanatic interaction model is refractive only")
        self.objective = (
            objective
            if isinstance(objective, AplanaticObjective)
            else AplanaticObjective.from_dict(objective)
        )
        # Optiland's paraxial tracer (EFL, ray aiming) reads the focal length of a surface of
        # type "paraxial" from its interaction model's ``f``.
        self.f = be.array(self.objective.focal_length_mm)

    def to_dict(self):
        """Dictionary form (the objective's parameters included)."""
        data = super().to_dict()
        data["objective"] = self.objective.to_dict()
        return data

    def flip(self):
        """Not supported: the model has a direction (object side to image side)."""
        raise NotImplementedError("an aplanatic objective cannot be flipped")

    def interact_real_rays(self, rays):
        """Re-launch each ray from the image-side sphere, toward its field point's image.

        The rays arrive on the object sphere (the surface geometry); this surface's local frame
        has its origin at the sphere's vertex, the object focus ``radius`` behind it.
        """
        radius = self.objective.object_sphere_radius_mm
        hit = np.stack(
            [be.to_numpy(rays.x), be.to_numpy(rays.y), be.to_numpy(rays.z) + radius], axis=1
        )
        incoming = np.stack([be.to_numpy(c) for c in (rays.L, rays.M, rays.N)], axis=1)
        reached = np.all(np.isfinite(hit), axis=1) & (incoming[:, 2] > 0)
        # What the path to the sphere lacks for field_path="plane" (zero for "sphere").
        rays.opd = rays.opd + be.array(
            self.objective.plane_path_correction_mm(np.where(reached[:, None], hit, 0.0), incoming)
        )
        exit_positions, exit_directions, _, inside_na, inside_pupil, inside_field = (
            self.objective.limits(hit, incoming, reached)
        )
        accepted = inside_na & inside_pupil & inside_field
        rays.x = be.array(exit_positions[:, 0])
        rays.y = be.array(exit_positions[:, 1])
        rays.z = be.array(exit_positions[:, 2] - radius)
        rays.L = be.array(exit_directions[:, 0])
        rays.M = be.array(exit_directions[:, 1])
        rays.N = be.array(exit_directions[:, 2])
        rays.i = rays.i * be.array(accepted.astype(float))
        rays.update()
        return rays

    def interact_paraxial_rays(self, rays):
        """The paraxial rays see an ideal lens of focal length f: n' u' = n u - y / f."""
        n1 = self.material_pre.n(rays.w)
        n2 = self.material_post.n(rays.w)
        rays.u = (n1 * rays.u - rays.y / self.objective.focal_length_mm) / n2
        return rays

    @classmethod
    def _deserialize_init_data(cls, data):
        init_data = super()._deserialize_init_data(data)
        init_data["objective"] = AplanaticObjective.from_dict(data["objective"])
        return init_data


def add_aplanatic_surface(
    optic: Optic, objective: AplanaticObjective, *, index: int, thickness: float = 0.0
) -> None:
    """Add the objective's surface to ``optic`` at ``index``.

    The surface is a sphere of radius ``-objective.object_sphere_radius_mm`` (its centre, the
    focus, in front of it), with air behind it and the aplanatic interaction model. The previous
    surface must leave a medium of index ``objective.object_index`` there, with the focus one
    radius in front of this surface.

    Parameters
    ----------
    optic : optiland.optic.Optic
    objective : AplanaticObjective
    index : int
        Surface number to insert at.
    thickness : float
        Distance to the next surface (mm): the image distance for a finite conjugate.
    """
    optic.surfaces.add(
        index=index,
        radius=-objective.object_sphere_radius_mm,
        thickness=thickness,
        material=IdealMaterial(1.0),
    )
    surface = optic.surfaces.surfaces[index]
    surface.interaction_model = AplanaticInteractionModel(surface, objective)
    # Optiland's first-order tools (focal lengths, ray aiming) treat only surfaces of this type
    # as ideal lenses; the sphere geometry still decides where real rays meet the surface.
    surface.surface_type = "paraxial"


def make_optic(objective: AplanaticObjective, *, after_distance_mm: float = 100.0) -> Optic:
    """A small Optiland system: the object plane (the focus, in a medium of index n), the
    objective, and an image plane ``after_distance_mm`` behind it (one wavelength, 0.55 um; the
    model has no dispersion) (set to the image distance
    ``objective.image_sphere_radius_mm`` for a finite conjugate).

    Trace rays with ``optic.surfaces.trace(rays)``; the surfaces record the rays.
    """
    optic = Optic()
    optic.surfaces.add(
        index=0,
        radius=np.inf,
        thickness=objective.object_sphere_radius_mm,
        material=IdealMaterial(objective.object_index),
    )
    add_aplanatic_surface(optic, objective, index=1, thickness=after_distance_mm)
    optic.surfaces.add(index=2)
    optic.wavelengths.add(value=0.55, is_primary=True)
    return optic
