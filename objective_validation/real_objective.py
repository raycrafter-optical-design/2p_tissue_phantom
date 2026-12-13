"""A patent objective traced as the real objective the virtual one is compared with.

The prescription, apertures and glasses are those of ``objectives/<folder>/`` (issues #4, #21),
traced with Optiland by ``phantom_tools.patent_objective_forward``. An object point at height Y in
the focal plane sends rays in directions (L, M, N); they leave the last surface (the back
aperture marker at the rear vertex) in air, nearly collimated. The virtual objective gets the same
object point and the same directions.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property

import numpy as np
from optiland.rays import RealRays
from raycrafter.core.objective import AplanaticObjective

from objective_validation.common import WAVELENGTH_UM
from phantom_tools import patent_objective as patent
from phantom_tools import patent_objective_forward as forward

# The four patent objectives, and the model variant whose NA is the stated one (the aperture
# variants are described in each objective's README; keys of ``apertures.json``).
OBJECTIVES = {
    "olympus_xlumplfln20xw": {"variant": "gauss_stop_na_094", "share_variant": "Assumed stop"},
    "nikon_cfi75_lwd16xw": {"variant": None, "share_variant": "Default"},
    "olympus_lumplfln40xw": {"variant": None, "share_variant": "Default"},
    "olympus_uplsapo10x": {"variant": None, "share_variant": "Default"},
}


@dataclass(frozen=True)
class RealTrace:
    """Rays of one object point after a real objective.

    Attributes
    ----------
    positions_mm, directions : numpy.ndarray
        (N, 3) where each ray leaves the last surface (the rear vertex plane) and its unit
        direction, in the objective's frame (z along the axis).
    path_mm : numpy.ndarray
        (N,) optical path from the object point to that surface.
    accepted : numpy.ndarray
        (N,) bool: the ray passed every aperture and surface.
    """

    positions_mm: np.ndarray
    directions: np.ndarray
    path_mm: np.ndarray
    accepted: np.ndarray


class RealObjective:
    """One patent objective with the apertures of a named variant.

    Parameters
    ----------
    folder : str
        Folder name in ``objectives/``.
    variant : str, optional
        Aperture variant key; the objective's default if None.
    """

    def __init__(self, folder: str, variant: str | None = None):
        self.folder = folder
        self.objective = patent.load_objective(folder)
        self.stated = patent.stated_design(self.objective)
        self.settings = forward.load_aperture_settings(self.objective)
        self.variant = variant or self.settings["default_variant"]
        self.variant_settings = forward.variant_settings(self.objective, self.variant)
        self.gauss_stop = bool(self.variant_settings["gauss_stop"])

    @property
    def label(self) -> str:
        """Name of the objective, as ``objective.json`` has it."""
        return self.objective.spec["name"]

    @property
    def focal_length_mm(self) -> float:
        """Stated focal length F."""
        return float(self.stated["focal_length_mm"])

    @property
    def numerical_aperture(self) -> float:
        """Stated NA."""
        return float(self.stated["numerical_aperture"])

    @property
    def object_index(self) -> float:
        """Index n_d of the object medium (1 for a dry objective)."""
        return float(self.stated.get("immersion_n_d") or 1.0)

    @property
    def working_distance_mm(self) -> float:
        """Stated working distance."""
        return float(self.stated["working_distance_mm"])

    @property
    def field_radius_mm(self) -> float:
        """Field radius of the objective's own aperture derivation (``apertures.json``)."""
        return float(self.settings["field_radius_mm"])

    @property
    def back_aperture_diameter_mm(self) -> float:
        """Diameter of the model's back aperture (at the rear vertex)."""
        return float(self.variant_settings["oba_diameter_mm"])

    @cached_property
    def optic(self):
        """The Optiland model (forward, object to rear vertex) for this variant."""
        semi_diameters = forward.semi_diameters_for_variant(self.objective, self.variant)
        return forward.build_forward_objective(
            self.objective,
            semi_diameters_mm=semi_diameters,
            gauss_stop=self.gauss_stop,
            wavelengths_um=(WAVELENGTH_UM,),
        )

    @property
    def back_focal_z_mm(self) -> float:
        """z of the paraxial back focal point F' (it may lie inside the glass): the plane where
        the virtual objective's back aperture sits."""
        last = float(self.optic.surfaces.surfaces[-1].geometry.cs.z)
        return last + float(self.optic.paraxial.F2())

    def virtual(self, **options) -> AplanaticObjective:
        """The virtual objective with this objective's stated values (``options`` as for
        ``AplanaticObjective``, e.g. ``field_limit``)."""
        return AplanaticObjective(
            focal_length_mm=self.focal_length_mm,
            numerical_aperture=self.numerical_aperture,
            object_index=self.object_index,
            working_distance_mm=self.working_distance_mm,
            **options,
        )

    def trace(
        self, height_mm: float, sines: np.ndarray, source_z_offset_mm: float = 0.0
    ) -> RealTrace:
        """Trace rays from the object point (0, ``height_mm``) in directions with the direction
        components ``sines`` (N, 2) (L, M).

        ``source_z_offset_mm`` moves the point along the axis towards the objective (a source
        out of the focal plane, for the defocus sweep).
        """
        optic = self.optic
        count = len(sines)
        third = np.sqrt(1.0 - np.sum(sines**2, axis=1))
        start_z = float(optic.surfaces.surfaces[0].geometry.cs.z) + source_z_offset_mm
        rays = RealRays(
            x=np.zeros(count),
            y=np.full(count, float(height_mm)),
            z=np.full(count, start_z),
            L=sines[:, 0],
            M=sines[:, 1],
            N=third,
            intensity=np.ones(count),
            wavelength=np.full(count, optic.primary_wavelength),
        )
        with np.errstate(invalid="ignore"):
            optic.surfaces.trace(rays)
        positions = np.column_stack([np.asarray(rays.x), np.asarray(rays.y), np.asarray(rays.z)])
        directions = np.column_stack([np.asarray(rays.L), np.asarray(rays.M), np.asarray(rays.N)])
        path = np.asarray(rays.opd, dtype=float)
        accepted = (np.asarray(rays.i) > 0) & np.isfinite(positions).all(axis=1)
        return RealTrace(positions, directions, path, accepted)

    def at_back_focal_plane(self, trace: RealTrace) -> np.ndarray:
        """(N, 2) where each ray's line crosses the plane of the back focal point F'."""
        positions, directions = trace.positions_mm, trace.directions
        along = (self.back_focal_z_mm - positions[:, 2]) / directions[:, 2]
        return positions[:, :2] + directions[:, :2] * along[:, None]

    def collected_share_by_height(self) -> tuple[np.ndarray, np.ndarray]:
        """The objective's forward-check acceptance: heights (mm) and the share of all light an
        isotropic emitter radiates that it collects, divided by the on-axis value.

        Read from ``forward_checks_results.json`` (the variant that matches this model's NA).
        """
        path = self.objective.directory / "forward_checks_results.json"
        table = json.loads(path.read_text())["collected_share"]
        wanted = OBJECTIVES[self.folder]["share_variant"]
        key = next(name for name in table if name.startswith(wanted))
        pairs = sorted((float(height), float(share)) for height, share in table[key].items())
        heights = np.array([height for height, _ in pairs])
        shares = np.array([share for _, share in pairs])
        return heights, shares / shares[0]
