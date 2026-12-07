"""The statistics of the Z1 comparison (``compare_sample.py``): numbers in, verdicts out.

Nothing here knows about Zemax or RayCrafter. Two kinds of comparison are made between a Zemax
run (the reference) and RayCrafter's replicate runs:

- **A fraction of the emitted power** (escape fraction, share inside a cone, share through the
  objective's front aperture). Each side gives a value and a standard error; the two are compared
  with ``compare_fraction``. The test is ``|difference| <= max(sigma * combined SE, floor)``.
  The floor is an absolute size below which a difference is not worth reporting however small the
  error bars get (a model difference such as a second Fresnel reflection is real but small).
- **A distribution** (radius at the tissue top, polar angle). The two weighted empirical CDFs are
  compared with the Kolmogorov-Smirnov distance D (the largest ``|CDF difference|``). The test is
  ``D <= max(D_sigma, floor)`` where ``D_sigma`` is the KS critical value for the same two-sided
  tail probability as ``sigma`` Gaussian standard deviations, using the Kish effective sample size
  ``(sum w)**2 / sum w**2`` for weighted samples (Zemax's split rays carry fractional weights).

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


def effective_sample_size(weights: np.ndarray) -> float:
    """Kish's effective number of samples, ``(sum w)**2 / sum w**2`` (0 for no samples)."""
    weights = np.asarray(weights, dtype=float)
    squares = float(np.sum(weights**2))
    return float(np.sum(weights) ** 2 / squares) if squares > 0 else 0.0


def weighted_cdf_difference(
    values_a: np.ndarray, weights_a: np.ndarray, values_b: np.ndarray, weights_b: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """The CDF of sample b minus that of sample a, at every value of either sample.

    Each CDF is normalised to 1 at the top, so the comparison is of shape (the amount is compared
    by the fractions). Both samples must be non-empty with a positive total weight.

    Returns
    -------
    grid, difference : ndarray
        The sorted values and ``CDF_b - CDF_a`` there (right-continuous, as an ECDF is).
    """
    values_a, values_b = np.asarray(values_a, float), np.asarray(values_b, float)
    weights_a, weights_b = np.asarray(weights_a, float), np.asarray(weights_b, float)
    if values_a.size == 0 or values_b.size == 0:
        raise ValueError("both samples need at least one value")
    if not (weights_a.sum() > 0 and weights_b.sum() > 0):
        raise ValueError("both samples need a positive total weight")

    def cdf_at(grid: np.ndarray, values: np.ndarray, weights: np.ndarray) -> np.ndarray:
        order = np.argsort(values, kind="stable")
        cumulative = np.concatenate(([0.0], np.cumsum(weights[order]))) / weights.sum()
        return cumulative[np.searchsorted(values[order], grid, side="right")]

    grid = np.unique(np.concatenate((values_a, values_b)))
    return grid, cdf_at(grid, values_b, weights_b) - cdf_at(grid, values_a, weights_a)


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
    raycrafter_error = max(binomial_error, replicate_error)

    difference = raycrafter_value - zemax_value
    combined = math.hypot(zemax_error, raycrafter_error)
    sigmas = abs(difference) / combined if combined > 0 else (0.0 if difference == 0 else math.inf)
    tolerance = max(sigma * combined, floor)
    return FractionComparison(
        zemax=zemax_value,
        zemax_standard_error=zemax_error,
        raycrafter=raycrafter_value,
        raycrafter_standard_error=raycrafter_error,
        raycrafter_binomial_error=binomial_error,
        raycrafter_replicate_error=replicate_error,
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

    max_abs_cdf_difference: float  # D
    at_value: float  # where D occurs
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


def compare_distribution(
    zemax_values: np.ndarray,
    zemax_weights: np.ndarray,
    raycrafter_values: np.ndarray,
    raycrafter_weights: np.ndarray,
    *,
    sigma: float = SIGMA,
    floor: float = CDF_FLOOR,
) -> DistributionComparison:
    """Compare two weighted samples by the KS distance (see the module docstring)."""
    grid, difference = weighted_cdf_difference(
        zemax_values, zemax_weights, raycrafter_values, raycrafter_weights
    )
    peak = int(np.argmax(np.abs(difference)))
    effective_zemax = effective_sample_size(zemax_weights)
    effective_raycrafter = effective_sample_size(raycrafter_weights)
    critical = ks_critical_scale(sigma) * math.sqrt(
        1.0 / effective_zemax + 1.0 / effective_raycrafter
    )
    tolerance = max(critical, floor)
    distance = float(abs(difference[peak]))
    return DistributionComparison(
        max_abs_cdf_difference=distance,
        at_value=float(grid[peak]),
        zemax_effective_samples=effective_zemax,
        raycrafter_effective_samples=effective_raycrafter,
        critical_distance=critical,
        tolerance=tolerance,
        tolerance_set_by="sigma" if critical > floor else "floor",
        ratio_to_tolerance=distance / tolerance,
        verdict=PASS if distance <= tolerance else FAIL,
    )


def weighted_quantile(values: np.ndarray, weights: np.ndarray, quantile: float) -> float:
    """The smallest value whose weighted CDF reaches ``quantile`` (0 to 1)."""
    values, weights = np.asarray(values, float), np.asarray(weights, float)
    order = np.argsort(values, kind="stable")
    cumulative = np.cumsum(weights[order]) / weights.sum()
    index = min(int(np.searchsorted(cumulative, quantile, side="left")), values.size - 1)
    return float(values[order][index])
