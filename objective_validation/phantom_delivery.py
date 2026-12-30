"""Light from the tissue phantom collected by each objective model (sections 5 and 6 of the page).

RayCrafter's scattered collection (``core.scattered_collection``: Stage A random walk in the
tissue, Stage B through the objective and the collection path) is run on the paper's Optimised
collection path with its objective replaced by each stand-in of ``phantom_designs.py``, and on the
patent model itself:

* **A point source in clear tissue** at the focus: the collection solid angle of each model, with
  nothing scattered. Compared with the geometric value from f and NA.
* **The paper's emitter in the paper's phantom** (100 x 100 x 1 µm box, l_s = 97.9 µm) at several
  depths, the objective refocused on the emitter as the reproduction does: the share of all the
  light emitted that reaches the objective's back aperture (OBA) and the detector, ballistic and
  scattered, per model. The standard error is from the replicates' spread.

What differs between the models is only the objective; the tissue, coverslip, immersion, depth
and refocusing and everything behind it are the same. Where a difference is the model's baseline
(an aplanat has the sine condition and a perfect focus, no field limit unless the stand-in has one) and
where it is the real design's residual is for the page to say.

Run: ``uv run python -m objective_validation.phantom_delivery`` (a few minutes).
"""

from __future__ import annotations

import math
import time

from raycrafter.core import scattered_collection as scattered

from objective_validation import phantom_designs as designs
from objective_validation.common import write_result
from reproduction import zinter_levene_design as design

DEPTHS_UM = (0.0, 250.0, 500.0, 750.0, 1000.0)
PHOTONS = 131_072
REPLICATES = 4
SEED = 17


def place_entry(arrival: scattered.PlaceArrival) -> dict:
    """The numbers of one place."""
    return {
        "place": arrival.place,
        "z_mm": arrival.z_mm,
        "fraction_of_emitted": arrival.fraction_of_emitted,
        "standard_error_of_emitted": arrival.standard_error_of_emitted,
        "fraction_of_oba": arrival.fraction_of_oba,
    }


def depth_entry(collected: scattered.DepthCollection) -> dict:
    """What arrives where at one depth, and the split of the OBA's light into ballistic and
    scattered photons."""
    return {
        "depth_um": collected.depth_um,
        "photons": collected.photons,
        "places": [place_entry(arrival) for arrival in collected.places],
        "scattered_share_of_oba": collected.by_kind["scattered"].share_of_oba
        if "scattered" in collected.by_kind
        else None,
        "ballistic_share_of_oba": collected.by_kind["ballistic"].share_of_oba
        if "ballistic" in collected.by_kind
        else None,
        "mean_scatter_count": collected.escape.get("mean_scatter_count"),
    }


def run_kind(kind: str) -> dict:
    """One model: the point source in clear tissue, then the phantom at every depth."""
    started = time.perf_counter()
    state = designs.stand_in_state(kind)
    point = scattered.compute_scattered_collection(
        state,
        designs.clear_phantom(state),
        designs.point_emitter(),
        depths_um=[0.0],
        photons=PHOTONS,
        replicates=REPLICATES,
        seed=SEED,
    )
    if point.unavailable_reason:
        raise RuntimeError(f"{kind}: {point.unavailable_reason}")
    phantom = designs.paper_phantom()
    depths = []
    for depth in DEPTHS_UM:
        focused = design.focused_on(state, depth)
        result = scattered.compute_scattered_collection(
            focused,
            phantom,
            designs.reproduction_emitter(),
            depths_um=[depth],
            photons=PHOTONS,
            replicates=REPLICATES,
            seed=SEED,
        )
        if result.unavailable_reason:
            raise RuntimeError(f"{kind}: {result.unavailable_reason}")
        depths.append(depth_entry(result.depths[0]))
    return {
        "kind": kind,
        "point_source": depth_entry(point.depths[0]),
        "depths": depths,
        "seconds": time.perf_counter() - started,
    }


def geometric_point_share(numerical_aperture: float, index: float, kind: str) -> float:
    """The share of all the light of a point source that each model's cone holds, from f, NA and n
    alone (no Fresnel loss): the aplanat's cone is asin(NA / n), an ideal lens of the aplanat's
    aperture has atan(NA / n), and an ideal lens that collects the same NA cone has the first."""
    sine_max = numerical_aperture / index
    if kind == "ideal_same_aperture":
        cosine = 1.0 / math.sqrt(1.0 + sine_max**2)
    else:
        cosine = math.sqrt(1.0 - sine_max**2)
    return (1.0 - cosine) / 2.0


def main() -> None:
    """Write ``results/phantom_delivery.json``."""
    values = designs.datasheet_values()
    phantom = designs.paper_phantom()
    result = {
        "objective": "Olympus XLUMPLFLN20XW (US 6,501,603, Embodiment 4, Gauss-stop variant)",
        "datasheet": {
            "focal_length_mm": values.focal_length_mm,
            "numerical_aperture": values.numerical_aperture,
            "working_distance_mm": values.working_distance_mm,
            "object_index": values.object_index,
        },
        "phantom": {
            "scattering_length_um": phantom.scattering_length_um,
            "anisotropy_g": phantom.anisotropy_g,
            "refractive_index": phantom.refractive_index,
            "wavelength_nm": phantom.wavelength_nm,
        },
        "emitter": "100 x 100 x 1 µm box (the paper's)",
        "photons_per_depth": PHOTONS,
        "replicates": REPLICATES,
        "depths_um": DEPTHS_UM,
        "geometric_point_share": {
            kind: geometric_point_share(values.numerical_aperture, values.object_index, kind)
            for kind in ("aplanatic", "ideal_same_aperture", "ideal_same_cone")
        },
        "kinds": {kind: run_kind(kind) for kind in designs.KINDS},
    }
    print(write_result("phantom_delivery", result))


if __name__ == "__main__":
    main()
