"""Pure statistical primitives for run-level outlier flagging.

This module is intentionally free of any I/O, configuration, or detector-specific
logic. Every function operates on plain Python / NumPy values so that the core
data-quality algorithm can be unit-tested in isolation, exactly mirroring the
methodology of the ICARUS oscillation analysis (DocDB 42799): for each variable
the per-DAQ-run mean is computed, then a global mean and standard deviation are
derived, and runs whose metric deviates by more than ``n_sigma`` from the global
mean are flagged.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

__all__ = [
    "GlobalStatistics",
    "compute_global_statistics",
    "finite_values",
    "flag_absolute_window",
    "flag_sigma_outliers",
]


class GlobalStatistics:
    """Container for the global mean and standard deviation of a metric.

    Parameters
    ----------
    mean : float
        The global mean of the per-run metric values.
    sigma : float
        The (sample) standard deviation of the per-run metric values.
    n_runs : int
        The number of runs that contributed to the statistics.

    Attributes
    ----------
    mean : float
        The global mean of the per-run metric values.
    sigma : float
        The standard deviation of the per-run metric values.
    n_runs : int
        The number of runs that contributed to the statistics.
    """

    __slots__ = ("mean", "n_runs", "sigma")

    def __init__(self, mean: float, sigma: float, n_runs: int) -> None:
        self.mean = mean
        self.sigma = sigma
        self.n_runs = n_runs

    def band(self, n_sigma: float) -> tuple[float, float]:
        """Return the acceptance interval ``[mean - n_sigma*sigma, mean + n_sigma*sigma]``.

        Parameters
        ----------
        n_sigma : float
            The half-width of the band in units of the standard deviation.

        Returns
        -------
        tuple of float
            The lower and upper edges of the acceptance band.
        """
        half_width = n_sigma * self.sigma
        return self.mean - half_width, self.mean + half_width

    def __repr__(self) -> str:
        return f"GlobalStatistics(mean={self.mean!r}, sigma={self.sigma!r}, n_runs={self.n_runs!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, GlobalStatistics):
            return NotImplemented
        return self.mean == other.mean and self.sigma == other.sigma and self.n_runs == other.n_runs


def finite_values(values: Mapping[int, float]) -> dict[int, float]:
    """Drop runs whose metric is not finite (``NaN`` or infinite).

    Aggregated metrics can be non-finite when a per-run ratio has a zero
    denominator (for example hits-per-track in a run with no reconstructed
    tracks). Such runs carry no usable information and are removed before any
    statistics are computed.

    Parameters
    ----------
    values : mapping of int to float
        Mapping from DAQ run number to the per-run metric value.

    Returns
    -------
    dict of int to float
        The subset of ``values`` whose entries are finite.
    """
    return {run: value for run, value in values.items() if math.isfinite(value)}


def compute_global_statistics(
    values: Mapping[int, float],
    *,
    ddof: int = 1,
) -> GlobalStatistics:
    """Compute the global mean and standard deviation of per-run metric values.

    Non-finite values are ignored. The standard deviation uses ``ddof`` degrees
    of freedom in the denominator (``ddof=1`` gives the sample standard
    deviation, matching the ICARUS implementation which divides by ``n - 1``).

    Parameters
    ----------
    values : mapping of int to float
        Mapping from DAQ run number to the per-run metric value.
    ddof : int, optional
        Delta degrees of freedom. The divisor used in the variance is
        ``n - ddof`` where ``n`` is the number of finite values. Defaults to 1.

    Returns
    -------
    GlobalStatistics
        The global mean, standard deviation, and contributing run count.

    Raises
    ------
    ValueError
        If fewer than ``ddof + 1`` finite values are available, so the standard
        deviation is undefined.
    """
    finite = finite_values(values)
    n = len(finite)
    if n <= ddof:
        raise ValueError(f"need more than ddof={ddof} finite values to compute statistics, got {n}")

    metric_values = list(finite.values())
    mean = math.fsum(metric_values) / n
    sum_sq = math.fsum((value - mean) ** 2 for value in metric_values)
    sigma = math.sqrt(sum_sq / (n - ddof))
    return GlobalStatistics(mean=mean, sigma=sigma, n_runs=n)


def flag_sigma_outliers(
    values: Mapping[int, float],
    statistics: GlobalStatistics,
    *,
    n_sigma: float = 3.0,
) -> dict[int, float]:
    """Flag runs whose metric lies more than ``n_sigma`` from the global mean.

    Parameters
    ----------
    values : mapping of int to float
        Mapping from DAQ run number to the per-run metric value.
    statistics : GlobalStatistics
        The global mean and standard deviation against which runs are compared.
    n_sigma : float, optional
        The deviation threshold in units of the standard deviation. Defaults to
        3.0, the value used in the ICARUS analysis.

    Returns
    -------
    dict of int to float
        Mapping from flagged run number to its metric value, in ascending run
        order. Non-finite values are ignored.
    """
    lower, upper = statistics.band(n_sigma)
    return {
        run: value
        for run, value in sorted(values.items())
        if math.isfinite(value) and (value < lower or value > upper)
    }


def flag_absolute_window(
    values: Mapping[int, float],
    *,
    low: float,
    high: float,
) -> dict[int, float]:
    """Flag runs whose metric falls outside a fixed ``[low, high]`` window.

    This mirrors the ICARUS treatment of detector voltages, where a hardcoded
    acceptance window is used instead of a data-driven sigma band.

    Parameters
    ----------
    values : mapping of int to float
        Mapping from DAQ run number to the per-run metric value.
    low : float
        Inclusive lower edge of the acceptance window.
    high : float
        Inclusive upper edge of the acceptance window.

    Returns
    -------
    dict of int to float
        Mapping from flagged run number to its metric value, in ascending run
        order. Non-finite values are ignored.

    Raises
    ------
    ValueError
        If ``low`` is greater than ``high``.
    """
    if low > high:
        raise ValueError(f"window lower edge {low} exceeds upper edge {high}")
    return {
        run: value
        for run, value in sorted(values.items())
        if math.isfinite(value) and (value < low or value > high)
    }
