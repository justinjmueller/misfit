"""The end-to-end data-quality analysis pipeline.

Given a per-event table, a detector configuration, and (optionally) per-run
metadata, the pipeline aggregates to per-run metrics, builds the whitelist, and
flags outliers for every configured variable, collecting the results into a single
:class:`AnalysisResult`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from sbn_data_quality.aggregation import RunMetrics, aggregate_per_run
from sbn_data_quality.config.schema import DetectorConfig
from sbn_data_quality.flagging.core import VariableFlagResult, evaluate_variable
from sbn_data_quality.metadata.models import RunMetadata
from sbn_data_quality.metadata.whitelist import build_whitelist

__all__ = ["AnalysisResult", "run_analysis"]


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    """The complete outcome of a data-quality analysis.

    Parameters
    ----------
    config : DetectorConfig
        The configuration the analysis was run with.
    run_metrics : RunMetrics
        The per-run aggregated metrics.
    whitelist : set of int
        Run numbers that satisfied the whitelist criteria (empty when no
        metadata was supplied, meaning every run was eligible).
    per_variable : dict of str to VariableFlagResult
        Flagging result keyed by variable name.
    """

    config: DetectorConfig
    run_metrics: RunMetrics
    whitelist: set[int]
    per_variable: dict[str, VariableFlagResult]

    def flagged_runs(self) -> dict[int, set[str]]:
        """Return each flagged run with the set of variables that flagged it.

        Returns
        -------
        dict of int to set of str
            Mapping from run number to the names of the variables for which the
            run was an outlier, in ascending run order.
        """
        result: dict[int, set[str]] = {}
        for name, variable_result in self.per_variable.items():
            for run in variable_result.flagged:
                result.setdefault(run, set()).add(name)
        return {run: result[run] for run in sorted(result)}

    def flagging_frequency(self) -> dict[str, int]:
        """Return the number of runs flagged by each variable.

        Returns
        -------
        dict of str to int
            Mapping from variable name to its flagged-run count, including
            variables that flagged nothing.
        """
        return {
            name: variable_result.n_flagged for name, variable_result in self.per_variable.items()
        }

    def run_failure_counts(self) -> Counter[int]:
        """Return how many variables flagged each run.

        Returns
        -------
        collections.Counter
            Mapping from run number to the count of variables that flagged it.
        """
        return Counter({run: len(variables) for run, variables in self.flagged_runs().items()})


def run_analysis(
    events: pd.DataFrame,
    config: DetectorConfig,
    *,
    metadata: Mapping[int, RunMetadata] | None = None,
) -> AnalysisResult:
    """Run the full data-quality analysis.

    Parameters
    ----------
    events : pandas.DataFrame
        The flat per-event table.
    config : DetectorConfig
        The detector configuration describing variables, whitelist, and columns.
    metadata : mapping of int to RunMetadata, optional
        Per-run metadata used to build the whitelist. If ``None``, no whitelist
        is applied and every run with enough events is eligible.

    Returns
    -------
    AnalysisResult
        The aggregated metrics, whitelist, and per-variable flagging results.
    """
    run_metrics = aggregate_per_run(
        events,
        variables=[variable.column for variable in config.variables],
        run_column=config.run_column,
        pot_column=config.pot_column,
    )

    if metadata is not None:
        whitelist = build_whitelist(metadata.values(), config.whitelist)
    else:
        whitelist = set()
    whitelist_filter = whitelist if metadata is not None else None

    event_counts = run_metrics.event_counts
    per_variable: dict[str, VariableFlagResult] = {}
    for variable in config.variables:
        values = run_metrics.metric(variable.column)
        per_variable[variable.name] = evaluate_variable(
            values,
            variable.to_spec(),
            whitelist=whitelist_filter,
            run_event_counts=event_counts,
            min_events=config.min_events,
        )

    return AnalysisResult(
        config=config,
        run_metrics=run_metrics,
        whitelist=whitelist,
        per_variable=per_variable,
    )
