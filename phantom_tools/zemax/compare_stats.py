"""The statistics of the Z1 comparison (``compare_sample.py``): numbers in, verdicts out.

Nothing here knows about Zemax or RayCrafter. Two kinds of comparison are made between a Zemax
run (the reference) and RayCrafter's replicate runs:

- **A fraction of the emitted power** (escape fraction, share inside a cone, share through the
  objective's front aperture). Each side gives a value and a standard error; the two are compared
  with ``compare_fraction``. The test is ``|difference| <= max(sigma * combined SE, floor)``.
  The floor is an absolute size below which a difference is not worth reporting however small the
  error bars get (a model difference such as a second Fresnel reflection is real but small).
- **A distribution** (radius at the tissue top, polar angle). The two weighted CDFs are compared
  with the Kolmogorov-Smirnov distance D (the largest ``|CDF difference|``). The values are binned
  on fixed edges as they are read, so a point of millions of rays needs no more memory than its
  histograms; D is then the largest difference at the bin edges, a lower bound on the exact D that
  is short by at most the largest bin's share (``resolution``, reported). The test is
  ``D <= max(D_sigma, floor)`` where ``D_sigma`` is the KS critical value for the same two-sided
  tail probability as ``sigma`` Gaussian standard deviations, using the Kish effective sample size
  ``(sum w)**2 / sum w**2`` for weighted samples (Zemax's split rays carry fractional weights).
  Kish treats the segments of one ray as independent; they are correlated, which only makes the
  effective size look larger. In real ``fresnel`` data the extra segments carry about 0.4 % of the
  power, so it is close to the number of rays, and the floor governs anyway.

The tolerances are *proposed* (log.md), and every comparison states the one it used.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
from scipy.stats import norm

SIGMA = 4.0  # the plan's "4 x combined SE"
FRACTION_FLOOR = 0.005  # absolute, in fractions of the emitted power: the plan's 0.5 points
CDF_FLOOR = 0.02  # absolute, in CDF units: the plan's max |dCDF| <= 0.02

PASS = "PASS"
FAIL = "FAIL"


def ks_critical_scale(sigma: float = SIGMA) -> float:
    """The constant ``c`` in the KS critical value ``D = c * sqrt(1/n1 + 1/n2)``.

    It is ``sqrt(-ln(p / 2) / 2)`` for the two-sided tail probability ``p`` that a Gaussian puts
    beyond ``sigma`` standard deviations (c = 2.28 for 4 sigma).
    """
    tail = 2.0 * float(norm.sf(sigma))
    return math.sqrt(-0.5 * math.log(tail / 2.0))


def histogram(values: np.ndarray, weights: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """The weight in each bin of ``edges``; values outside the range go to the end bins."""
    clipped = np.clip(np.asarray(values, float), edges[0], np.nextafter(edges[-1], edges[0]))
    return np.histogram(clipped, bins=edges, weights=weights)[0]


def histogram_cdf(counts: np.ndarray) -> np.ndarray:
    """The CDF at each bin's upper edge (1 at the last), from the weight in each bin."""
    total = counts.sum()
    if not total > 0:
        raise ValueError("a histogram needs a positive total weight")
    return np.cumsum(counts) / total


def histogram_quantile(counts: np.ndarray, edges: np.ndarray, quantile: float) -> float:
    """The upper edge of the first bin whose CDF reaches ``quantile`` (0 to 1)."""
    index = min(int(np.searchsorted(histogram_cdf(counts), quantile, side="left")), counts.size - 1)
    return float(edges[index + 1])


def effective_sample_size(sum_weights: float, sum_squared_weights: float) -> float:
    """Kish's effective number of samples, ``(sum w)**2 / sum w**2`` (0 for no samples)."""
    return sum_weights**2 / sum_squared_weights if sum_squared_weights > 0 else 0.0


@dataclass(frozen=True)
class FractionComparison:
    """A fraction of the emitted power, Zemax against RayCrafter (all in fractions, not percent)."""

    zemax: float
    zemax_standard_error: float
    raycrafter: float
    raycrafter_standard_error: float  # the one used: the larger of the next two
    raycrafter_binomial_error: float
    raycrafter_replicate_error: float
    difference: float  # RayCrafter minus Zemax
    combined_standard_error: float
    sigmas: float  # |difference| / combined standard error (inf if the error is 0)
    tolerance: float
    tolerance_set_by: str  # "sigma" or "floor"
    verdict: str

    def as_dict(self) -> dict:
        """Plain numbers for JSON (``inf`` becomes a string)."""
        return {
            key: ("inf" if isinstance(value, float) and math.isinf(value) else value)
            for key, value in asdict(self).items()
        }


def compare_fraction(
    zemax_per_ray: np.ndarray,
    raycrafter_per_replicate: np.ndarray,
    raycrafter_photons: int,
    *,
    sigma: float = SIGMA,
    floor: float = FRACTION_FLOOR,
) -> FractionComparison:
    """Compare a fraction of the emitted power.

    Parameters
    ----------
    zemax_per_ray : ndarray
        The power (as a fraction of one launched ray's) that each launched ray contributes,
        including the rays that contribute 0. Its mean is the fraction; its standard deviation over
        the square root of the count is the standard error (right for fractional weights too).
    raycrafter_per_replicate : ndarray
        The fraction in each RayCrafter replicate.
    raycrafter_photons : int
        Photons per replicate (for the binomial error).
    sigma, floor : float
        The tolerance is ``max(sigma * combined standard error, floor)``.

    Notes
    -----
    RayCrafter's error is the larger of the binomial error of all its photons pooled and the
    spread of the replicates over the square root of their count. The binomial one is an upper
    bound for Sobol emission; the replicate one is poorly known for a few replicates, so the
    larger protects against under-stating the error. With one replicate only the binomial error
    is available.
    """
    zemax_per_ray = np.asarray(zemax_per_ray, dtype=float)
    replicates = np.asarray(raycrafter_per_replicate, dtype=float)
    if zemax_per_ray.size < 2 or replicates.size < 1:
        raise ValueError("need at least 2 Zemax rays and 1 RayCrafter replicate")

    zemax_value = float(zemax_per_ray.mean())
    zemax_error = float(zemax_per_ray.std(ddof=1) / math.sqrt(zemax_per_ray.size))
    raycrafter_value = float(replicates.mean())
    pooled = raycrafter_photons * replicates.size
    binomial_error = math.sqrt(max(raycrafter_value * (1 - raycrafter_value), 0.0) / pooled)
    replicate_error = (
        float(replicates.std(ddof=1) / math.sqrt(replicates.size)) if replicates.size > 1 else 0.0
    )
    return fraction_verdict(
        zemax_value,
        zemax_error,
        raycrafter_value,
        binomial_error,
        replicate_error,
        sigma=sigma,
        floor=floor,
    )


def fraction_verdict(
    zemax_value: float,
    zemax_error: float,
    raycrafter_value: float,
    raycrafter_binomial_error: float,
    raycrafter_replicate_error: float,
    *,
    sigma: float = SIGMA,
    floor: float = FRACTION_FLOOR,
) -> FractionComparison:
    """The test of ``compare_fraction`` from the summary numbers: RayCrafter's error is the larger
    of its two errors, and the difference passes if ``|difference| <= max(sigma * combined
    standard error, floor)``. Z3 (``compare_z3``) uses it per place."""
    raycrafter_error = max(raycrafter_binomial_error, raycrafter_replicate_error)
    difference = raycrafter_value - zemax_value
    combined = math.hypot(zemax_error, raycrafter_error)
    sigmas = abs(difference) / combined if combined > 0 else (0.0 if difference == 0 else math.inf)
    tolerance = max(sigma * combined, floor)
    return FractionComparison(
        zemax=zemax_value,
        zemax_standard_error=zemax_error,
        raycrafter=raycrafter_value,
        raycrafter_standard_error=raycrafter_error,
        raycrafter_binomial_error=raycrafter_binomial_error,
        raycrafter_replicate_error=raycrafter_replicate_error,
        difference=difference,
        combined_standard_error=combined,
        sigmas=sigmas,
        tolerance=tolerance,
        tolerance_set_by="sigma" if sigma * combined > floor else "floor",
        verdict=PASS if abs(difference) <= tolerance else FAIL,
    )


@dataclass(frozen=True)
class DistributionComparison:
    """Two distributions compared by the largest CDF difference."""

    max_abs_cdf_difference: float  # D, at the bin edges
    at_value: float  # the edge where D occurs
    resolution: float  # the largest bin's share of either sample: D may be this much larger
    zemax_effective_samples: float
    raycrafter_effective_samples: float
    critical_distance: float  # D_sigma
    tolerance: float
    tolerance_set_by: str
    ratio_to_tolerance: float
    verdict: str

    def as_dict(self) -> dict:
        """Plain numbers for JSON."""
        return asdict(self)


def cdf_difference(zemax_counts: np.ndarray, raycrafter_counts: np.ndarray) -> np.ndarray:
    """RayCrafter's CDF minus Zemax's at every upper bin edge (each CDF is 1 at the top)."""
    return histogram_cdf(raycrafter_counts) - histogram_cdf(zemax_counts)


def compare_distribution(
    zemax_counts: np.ndarray,
    zemax_effective_samples: float,
    raycrafter_counts: np.ndarray,
    raycrafter_effective_samples: float,
    edges: np.ndarray,
    *,
    sigma: float = SIGMA,
    floor: float = CDF_FLOOR,
) -> DistributionComparison:
    """Compare two binned weighted samples by the KS distance (see the module docstring)."""
    difference = cdf_difference(zemax_counts, raycrafter_counts)
    peak = int(np.argmax(np.abs(difference)))
    critical = ks_critical_scale(sigma) * math.sqrt(
        1.0 / zemax_effective_samples + 1.0 / raycrafter_effective_samples
    )
    tolerance = max(critical, floor)
    distance = float(abs(difference[peak]))
    resolution = float(
        max(
            zemax_counts.max() / zemax_counts.sum(),
            raycrafter_counts.max() / raycrafter_counts.sum(),
        )
    )
    return DistributionComparison(
        max_abs_cdf_difference=distance,
        at_value=float(edges[peak + 1]),
        resolution=resolution,
        zemax_effective_samples=zemax_effective_samples,
        raycrafter_effective_samples=raycrafter_effective_samples,
        critical_distance=critical,
        tolerance=tolerance,
        tolerance_set_by="sigma" if critical > floor else "floor",
        ratio_to_tolerance=distance / max(tolerance, 1e-12),
        verdict=PASS if distance <= tolerance else FAIL,
    )
