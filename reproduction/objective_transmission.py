"""The Olympus objective's transmission, as a labelled extra for the curves behind it (#45).

RayCrafter's shares are geometric (no Fresnel or coating loss in Stage B). The paper's Zemax model
had "MgF2 AR coatings", so its flux behind the objective probably includes surface losses (#45,
point 1). RayCrafter's own transmission (``core.transmission.compute_transmission``) takes a lens
that is not in its catalogue, as these are, to be uncoated: its value is reported as
``uncoated_raycrafter``, and it supplies the glass absorption. RayCrafter has no way to give such a
lens a coating (raycrafter-optical-design/raycrafter#316), so the MgF2 surfaces are
estimated here, an exception to "RayCrafter owns the calculations" until it can. It estimates the
paper's model (single-layer MgF2), not the real objective (Olympus uses multilayer coatings). It
is not part of any verdict:

- **normal incidence** at every surface (real rays at NA 0.95 meet the front surfaces at larger
  angles, so the loss is underestimated there);
- **air-glass surfaces**: either uncoated (Fresnel) or a single quarter-wave MgF2 layer
  (n MGF2_INDEX) designed for WAVELENGTH_NM, which at its design wavelength reflects
  ((n_0 n_s - n_1^2) / (n_0 n_s + n_1^2))^2;
- **cemented (glass-glass) and water-glass surfaces**: bare Fresnel (an AR coating for air does
  not apply in water);
- glass absorption from RayCrafter, along the central ray; light reflected twice (ghosts)
  counted as lost;
- single-layer reflectance rises with angle for s-polarised light, so the estimate is probably
  1-3 % optimistic.
"""

from __future__ import annotations

import numpy as np
from raycrafter.core.collection import objective_last_surface, objective_only
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.scattered_collection import objective_front_element
from raycrafter.core.state import OpticalState
from raycrafter.core.transmission import compute_transmission
from raycrafter.core.windows import is_window

WAVELENGTH_NM = 520.0
MGF2_INDEX = 1.38  # MgF2 at about 520 nm
AIR_INDEX_TOLERANCE = 1e-3  # a medium within this of 1 is air


def fresnel_reflectance(index_before: float, index_after: float) -> float:
    """Normal-incidence reflectance of a bare interface."""
    return ((index_before - index_after) / (index_before + index_after)) ** 2


def quarter_wave_reflectance(index_before: float, index_after: float, layer_index: float) -> float:
    """Normal-incidence reflectance of one quarter-wave layer, at its design wavelength."""
    product = index_before * index_after
    return ((product - layer_index**2) / (product + layer_index**2)) ** 2


def surface_reflectance(index_before: float, index_after: float, coated: bool) -> float:
    """One surface's reflectance: an air-glass face coated (MgF2) or not; every other face bare.

    Parameters
    ----------
    index_before, index_after : float
        Indices on either side at WAVELENGTH_NM.
    coated : bool
        Whether air-glass faces carry the single-layer MgF2 coating.
    """
    if abs(index_before - index_after) < 1e-12:
        return 0.0
    is_air = [abs(index - 1.0) < AIR_INDEX_TOLERANCE for index in (index_before, index_after)]
    if coated and any(is_air):
        return quarter_wave_reflectance(index_before, index_after, MGF2_INDEX)
    return fresnel_reflectance(index_before, index_after)


def surface_indices(state: OpticalState) -> list[tuple[float, float]]:
    """(index before, index after) at WAVELENGTH_NM for each surface of the design's objective,
    from its front surface (the OFA) to its last (the OBA)."""
    objective = objective_only(state)
    optic = build_optic(objective)
    first = objective.surface_range(objective_front_element(objective))[0]
    last = objective_last_surface(objective)
    wavelength_um = WAVELENGTH_NM / 1000.0
    indices = []
    for surface in optic.surfaces.surfaces[first : last + 1]:
        before = float(np.ravel(surface.material_pre.n(wavelength_um))[0])
        after = float(np.ravel(surface.material_post.n(wavelength_um))[0])
        indices.append((before, after))
    return indices


def transmission(indices: list[tuple[float, float]], coated: bool) -> float:
    """The product of (1 - R) over the surfaces."""
    return float(np.prod([1.0 - surface_reflectance(a, b, coated) for a, b in indices]))


def raycrafter_lens_transmission(state: OpticalState) -> tuple[float, float]:
    """(surfaces, glass): RayCrafter's transmission of the objective's lenses along the central
    ray of the first field (uncoated, as they are not in its catalogue; windows left out)."""
    objective = objective_only(state)
    result = compute_transmission(objective, 0, None)
    if result.unavailable_reason:
        raise RuntimeError(result.unavailable_reason)
    lenses = [
        lens for lens in result.lenses if not is_window(objective.elements[lens.element_index])
    ]
    return (
        float(np.prod([lens.surfaces for lens in lenses])),
        float(np.prod([lens.glass for lens in lenses])),
    )


def objective_transmission(state: OpticalState) -> dict:
    """The objective's estimated transmission, coated and uncoated, with what it assumes."""
    indices = surface_indices(state)
    raycrafter_surfaces, raycrafter_glass = raycrafter_lens_transmission(state)
    air_glass = sum(
        1
        for before, after in indices
        if abs(before - after) > 1e-12
        and any(abs(index - 1.0) < AIR_INDEX_TOLERANCE for index in (before, after))
    )
    return {
        "mgf2_single_layer": transmission(indices, coated=True) * raycrafter_glass,
        "uncoated": transmission(indices, coated=False),
        "uncoated_raycrafter": raycrafter_surfaces * raycrafter_glass,
        "glass_raycrafter": raycrafter_glass,
        "surfaces": len(indices),
        "air_glass_surfaces": air_glass,
        "wavelength_nm": WAVELENGTH_NM,
        "mgf2_index": MGF2_INDEX,
        "assumptions": (
            "Normal incidence at every surface; air-glass faces uncoated or one quarter-wave "
            f"MgF2 layer (n {MGF2_INDEX}) at {WAVELENGTH_NM:g} nm; cemented and water-glass "
            "faces bare; glass absorption from RayCrafter. Estimates the paper's model, not the "
            "real (multilayer-coated) objective; probably 1-3 % optimistic (no angle "
            "dependence). Not part of any verdict."
        ),
    }
