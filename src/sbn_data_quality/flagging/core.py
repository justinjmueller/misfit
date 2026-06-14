"""End-to-end evaluation of a single data-quality variable over many runs.

This layer composes the pure primitives in :mod:`sbn_data_quality.flagging.statistics`
into the full per-variable algorithm: select the eligible (whitelisted, sufficiently
populated) runs, derive the global statistics from them, and flag the outliers.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from sbn_data_quality.flagging.statistics import (
    GlobalStatistics,
    compute_global_statistics,
    flag_absolute_window,
    flag_sigma_outliers,
)

__all__ = [
    "FlagStrategy",
    "VariableFlagResult",
    "VariableSpec",
    "evaluate_variable",
    "select_eligible_runs",
]


class FlagStrategy(StrEnum):
    """How a variable's outliers are identified.

    Attributes
    ----------
    SIGMA : str
        Flag runs more than ``n_sigma`` standard deviations from the global mean.
    WINDOW : str
        Flag runs outside a fixed ``[low, high]`` acceptance window.
    """

    SIGMA = "sigma"
    WINDOW = "window"


@dataclass(frozen=True, slots=True)
class VariableSpec:
    """Specification of how a single variable is flagged.

    Parameters
    ----------
    name : str
        Machine-readable identifier of the variable (for example
        ``"nSlicePerEvent"``).
    title : str
        Human-readable description used for axis titles and reports.
    strategy : FlagStrategy, optional
        The flagging strategy to apply. Defaults to :attr:`FlagStrategy.SIGMA`.
    n_sigma : float, optional
        Deviation threshold for :attr:`FlagStrategy.SIGMA`. Defaults to 3.0.
    window : tuple of float, optional
        Inclusive ``(low, high)`` acceptance edges for
        :attr:`FlagStrategy.WINDOW`. Required for that strategy, ignored
        otherwise.

    Raises
    ------
    ValueError
        If ``strategy`` is :attr:`FlagStrategy.WINDOW` but no ``window`` is
        given, or if ``n_sigma`` is not positive.
    """

    name: str
    title: str
    strategy: FlagStrategy = FlagStrategy.SIGMA
    n_sigma: float = 3.0
    window: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        if self.n_sigma <= 0:
            raise ValueError(f"n_sigma must be positive, got {self.n_sigma}")
        if self.strategy is FlagStrategy.WINDOW and self.window is None:
            raise ValueError(
                f"variable {self.name!r} uses the WINDOW strategy but defines no window"
            )


@dataclass(frozen=True, slots=True)
class VariableFlagResult:
    """Outcome of evaluating one variable across runs.

    Parameters
    ----------
    spec : VariableSpec
        The specification that produced this result.
    flagged : dict of int to float
        Mapping from flagged run number to its per-run metric value.
    values_evaluated : dict of int to float
        The eligible per-run values the statistics and flagging were derived
        from (after whitelist and event-count selection).
    statistics : GlobalStatistics or None
        The global statistics for :attr:`FlagStrategy.SIGMA`; ``None`` for
        window-based flagging.

    Attributes
    ----------
    n_runs_evaluated : int
        The number of eligible runs that were evaluated.
    n_flagged : int
        The number of runs that were flagged.
    """

    spec: VariableSpec
    flagged: dict[int, float]
    values_evaluated: dict[int, float] = field(default_factory=dict)
    statistics: GlobalStatistics | None = None

    @property
    def n_runs_evaluated(self) -> int:
        """int: Number of eligible runs evaluated for this variable."""
        return len(self.values_evaluated)

    @property
    def n_flagged(self) -> int:
        """int: Number of runs flagged for this variable."""
        return len(self.flagged)


def select_eligible_runs(
    values: Mapping[int, float],
    *,
    whitelist: Collection[int] | None = None,
    run_event_counts: Mapping[int, int] | None = None,
    min_events: int = 0,
) -> dict[int, float]:
    """Restrict per-run values to the runs eligible for flagging.

    A run is eligible when it is on the whitelist (if one is supplied) and has
    at least ``min_events`` recorded events (if counts are supplied). Eligible
    runs are the only ones that contribute to the global statistics and the only
    ones that can be flagged, matching the ICARUS approach of excluding tagged
    and low-statistics runs entirely.

    Parameters
    ----------
    values : mapping of int to float
        Mapping from DAQ run number to the per-run metric value.
    whitelist : collection of int, optional
        Run numbers permitted to participate. If ``None``, all runs are
        permitted.
    run_event_counts : mapping of int to int, optional
        Mapping from run number to its event count. If ``None``, the event-count
        requirement is not applied.
    min_events : int, optional
        Minimum number of events a run must have to be eligible. Defaults to 0.

    Returns
    -------
    dict of int to float
        The eligible subset of ``values``.
    """
    allowed = set(whitelist) if whitelist is not None else None
    eligible: dict[int, float] = {}
    for run, value in values.items():
        if allowed is not None and run not in allowed:
            continue
        if run_event_counts is not None and run_event_counts.get(run, 0) < min_events:
            continue
        eligible[run] = value
    return eligible


def evaluate_variable(
    values: Mapping[int, float],
    spec: VariableSpec,
    *,
    whitelist: Collection[int] | None = None,
    run_event_counts: Mapping[int, int] | None = None,
    min_events: int = 0,
) -> VariableFlagResult:
    """Evaluate a single variable across runs and flag its outliers.

    Parameters
    ----------
    values : mapping of int to float
        Mapping from DAQ run number to the per-run metric value.
    spec : VariableSpec
        Specification of the flagging strategy and parameters.
    whitelist : collection of int, optional
        Run numbers permitted to participate. If ``None``, all runs are
        permitted.
    run_event_counts : mapping of int to int, optional
        Mapping from run number to its event count. If ``None``, the event-count
        requirement is not applied.
    min_events : int, optional
        Minimum number of events a run must have to be eligible. Defaults to 0.

    Returns
    -------
    VariableFlagResult
        The flagged runs together with the eligible values and, for the sigma
        strategy, the global statistics.

    Raises
    ------
    ValueError
        If the sigma strategy is requested but fewer than two eligible finite
        values are available to estimate the standard deviation.
    """
    eligible = select_eligible_runs(
        values,
        whitelist=whitelist,
        run_event_counts=run_event_counts,
        min_events=min_events,
    )

    if spec.strategy is FlagStrategy.WINDOW:
        assert spec.window is not None  # guaranteed by VariableSpec.__post_init__
        low, high = spec.window
        flagged = flag_absolute_window(eligible, low=low, high=high)
        return VariableFlagResult(
            spec=spec, flagged=flagged, values_evaluated=eligible, statistics=None
        )

    statistics = compute_global_statistics(eligible)
    flagged = flag_sigma_outliers(eligible, statistics, n_sigma=spec.n_sigma)
    return VariableFlagResult(
        spec=spec, flagged=flagged, values_evaluated=eligible, statistics=statistics
    )
