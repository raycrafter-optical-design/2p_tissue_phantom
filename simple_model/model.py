"""A simple model of the light from a scattering phantom, scored as the full model is (issue #74).

The question it answers: does the full Monte Carlo (RayCrafter's Stage A random walk) tell a
designer anything that a back-of-envelope model of the scattered light does not?

**The simple model** (every choice logged in ``log.md``, 2026-12-09). The emitter sends its light
evenly in all directions (4 pi). Nothing in it comes from the full model's results:

- **Downward half:** lost (the simple model has no light scattered back up from below).
- **Ballistic light:** a photon heading up at angle theta to the axis, from depth z, reaches the
  top unscattered with probability exp(-z / (l_s cos theta)) (its straight path through the
  tissue), and leaves where that path meets the top, in its own direction.
- **The glow:** every other upward photon (the scattered remainder, 0.5 minus the ballistic share
  of all light emitted) leaves from a uniform disc on the tissue top, centred on the axis, of
  radius ``glow_radius_um``: the emitter's own radius plus its depth (a 45 degree spread). Its
  directions are Lambertian (cosine-weighted) in the medium in front of the objective, so all of
  it gets out: the simple model has no Fresnel loss and no total internal reflection for the glow.
  (In a medium denser than the tissue, the Lambertian fills only the cone that light from the
  tissue can reach.)

**How it is scored.** The photons are handed to RayCrafter's own Stage B, exactly as the Stage A
photons of ``scattered_collection`` are: refracted into the layers above the tissue (coverslip,
immersion), traced through the objective, then through the rest of the design, and counted at
each place. So the two models differ only in the light leaving the tissue. Stage B is reached
through ``scattered_collection``'s private ``_traced_replicate`` and ``_depth_collection``: this
repository does not reimplement it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from raycrafter.core import scattered_collection as scattered
from raycrafter.core.collection import objective_only
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.state import OpticalState
from raycrafter.core.tissue_scattering import (
    UM_PER_MM,
    Emitter,
    EscapedPhotons,
    TissuePhantom,
    _emit,
)

# ``EscapedPhotons.scatter_count`` of a glow photon: the simple model does not count scatters,
# it only marks a photon as scattered (1) or ballistic (0).
GLOW_MARK = 1


@dataclass
class SimplePhotons:
    """The light leaving the tissue top in the simple model, for one replicate.

    ``escaped`` is in the form of the full model's Stage A output, ballistic and glow photons
    together; ``ballistic`` marks the ballistic ones.
    """

    escaped: EscapedPhotons
    ballistic: np.ndarray


def emitter_radius_um(emitter: Emitter) -> float:
    """The emitter's radius; for a box, the radius of the disc of the same area."""
    if emitter.shape == "disc":
        return emitter.radius_um
    if emitter.shape == "box":
        return math.sqrt(emitter.size_x_um * emitter.size_y_um / math.pi)
    return 0.0  # a pencil beam


def glow_radius_um(emitter: Emitter) -> float:
    """The glow's radius on the tissue top: the emitter's radius plus its depth."""
    return emitter_radius_um(emitter) + emitter.depth_um


def ballistic_share(depth_um: float, scattering_length_um: float, samples: int = 200_001) -> float:
    """The share of all light emitted (4 pi) that reaches the top unscattered from ``depth_um``:
    the integral of exp(-z / (l_s mu)) over mu = cos theta from 0 to 1, halved (the expected
    value of what ``simple_photons`` draws)."""
    if depth_um == 0.0:
        return 0.5
    mu = np.linspace(1e-9, 1.0, samples)
    return 0.5 * float(np.trapezoid(np.exp(-depth_um / (scattering_length_um * mu)), mu))


def simple_photons(
    phantom: TissuePhantom,
    emitter: Emitter,
    layers_above: tuple[tuple[float, float], ...],
    photons: int,
    seed: int,
) -> SimplePhotons:
    """Draw ``photons`` photons of the simple model (see the module's description).

    Parameters
    ----------
    phantom, emitter : TissuePhantom, Emitter
        The tissue (its l_s and index are used) and the emitter (shape, size, depth).
    layers_above : tuple of (index, thickness in mm)
        ``TissueTop.layers_above``: the last is the medium in front of the objective, in which
        the glow is Lambertian.
    photons : int
        Emitted (4 pi).
    seed : int
        Of the random draws.
    """
    if math.isfinite(phantom.absorption_length_um):
        raise ValueError("the simple model has no absorption")
    rng = np.random.default_rng(seed)
    x_mm, y_mm, depth_mm, _, _, _ = _emit(emitter, photons, rng, "random")

    # Isotropic directions; N > 0 is up, out of the tissue (as ``EscapedPhotons``)
    N = 2.0 * rng.random(photons) - 1.0
    azimuth = 2.0 * np.pi * rng.random(photons)
    sin_theta = np.sqrt(1.0 - N**2)
    L, M = sin_theta * np.cos(azimuth), sin_theta * np.sin(azimuth)
    upward = N > 0.0

    # Ballistic: survives its straight path of depth / cos theta
    path_um = np.where(upward, depth_mm * UM_PER_MM / np.where(upward, N, 1.0), np.inf)
    ballistic = upward & (rng.random(photons) < np.exp(-path_um / phantom.scattering_length_um))
    glow = upward & ~ballistic

    # Ballistic photons leave where their path meets the top
    exit_x = x_mm + depth_mm * L / np.where(upward, N, 1.0)
    exit_y = y_mm + depth_mm * M / np.where(upward, N, 1.0)

    # Glow: uniform on the disc, Lambertian in the objective's medium, carried back into the
    # tissue by Snell's law (n sin theta is the same in every flat layer)
    count = int(glow.sum())
    radius_mm = glow_radius_um(emitter) / UM_PER_MM * np.sqrt(rng.random(count))
    place_angle = 2.0 * np.pi * rng.random(count)
    # Cosine-weighted (sin^2 theta uniform), only at angles that exist in the tissue: in a
    # medium denser than the tissue (water at 520 nm, slightly) light from the tissue fills a cone
    to_tissue = layers_above[-1][0] / phantom.refractive_index
    sin_outside = np.sqrt(rng.random(count) * min(1.0, 1.0 / to_tissue**2))
    direction_angle = 2.0 * np.pi * rng.random(count)
    glow_L = to_tissue * sin_outside * np.cos(direction_angle)
    glow_M = to_tissue * sin_outside * np.sin(direction_angle)
    exit_x[glow] = radius_mm * np.cos(place_angle)
    exit_y[glow] = radius_mm * np.sin(place_angle)
    L[glow], M[glow] = glow_L, glow_M
    N[glow] = np.sqrt(1.0 - glow_L**2 - glow_M**2)

    escaped = EscapedPhotons(
        x_mm=exit_x[upward],
        y_mm=exit_y[upward],
        L=L[upward],
        M=M[upward],
        N=N[upward],
        scatter_count=np.where(glow[upward], GLOW_MARK, 0),
        emitted=photons,
        escaped_top=int(upward.sum()),
        lost_side=0,
        lost_bottom=int((~upward).sum()),
        absorbed=0,
        event_cap=0,
    )
    return SimplePhotons(escaped, ballistic[upward])


def _only(photons: SimplePhotons, keep: np.ndarray) -> EscapedPhotons:
    """The escaped photons with only ``keep`` (the others counted as lost), same ``emitted``."""
    escaped = photons.escaped
    return replace(
        escaped,
        x_mm=escaped.x_mm[keep],
        y_mm=escaped.y_mm[keep],
        L=escaped.L[keep],
        M=escaped.M[keep],
        N=escaped.N[keep],
        scatter_count=escaped.scatter_count[keep],
        origin_x_mm=escaped.origin_x_mm[keep],
        origin_y_mm=escaped.origin_y_mm[keep],
        escaped_top=int(keep.sum()),
        lost_bottom=escaped.lost_bottom + int((~keep).sum()),
    )


def objective_traces(
    state: OpticalState,
    phantom: TissuePhantom,
    emitter: Emitter,
    photons: int,
    replicates: int,
    seed: int,
) -> dict[str, list[scattered.PhantomObjectiveRays]]:
    """Each replicate's simple-model photons traced through the design's objective by
    RayCrafter's Stage B: "all" (ballistic and glow) and "glow" (the ballistic light left
    out; the ballistic part is the difference, as deep down too few ballistic photons are drawn
    to trace on their own).

    ``photons`` is per depth, all replicates together (rounded up as RayCrafter does); replicate
    r draws with seed ``seed + r``.
    """
    state = scattered._with_objective(state)
    objective = objective_only(state)
    optic = build_optic(objective)
    top = scattered.tissue_top(objective, optic, phantom.wavelength_nm, phantom.refractive_index)
    per_replicate = scattered.photons_per_replicate(photons, replicates)
    traces: dict[str, list[scattered.PhantomObjectiveRays]] = {"all": [], "glow": []}
    for replicate in range(replicates):
        drawn = simple_photons(phantom, emitter, top.layers_above, per_replicate, seed + replicate)
        for part, escaped in (
            ("all", drawn.escaped),
            ("glow", _only(drawn, ~drawn.ballistic)),
        ):
            traces[part].append(
                scattered._traced_replicate(objective, optic, phantom, escaped, top)
            )
    return traces


def depth_collection(
    state: OpticalState, depth_um: float, traced: list[scattered.PhantomObjectiveRays]
) -> scattered.DepthCollection:
    """Arrivals at each place of ``state`` (whose objective ``traced`` went through), as the
    full model's ``compute_scattered_collection`` counts them."""
    if any(each.at_back == 0 for each in traced):
        raise ValueError("a replicate has no light at the objective's back aperture: draw more")
    state = scattered._with_objective(state)
    return scattered._depth_collection(state, build_optic(state), depth_um, traced)
