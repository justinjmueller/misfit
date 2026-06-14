"""Tests for per-run aggregation."""

from __future__ import annotations

import pandas as pd
import pytest

from sbn_data_quality.aggregation import aggregate_per_run


def _events() -> pd.DataFrame:
    # Run 1: two events; run 2: three events.
    return pd.DataFrame(
        {
            "run": [1, 1, 2, 2, 2],
            "nslc": [2.0, 4.0, 10.0, 20.0, 30.0],
            "POT": [1.0, 1.0, 2.0, 2.0, 2.0],
        }
    )


def test_aggregate_computes_per_run_mean() -> None:
    metrics = aggregate_per_run(_events(), variables=["nslc"])
    assert metrics.metric("nslc") == {1: 3.0, 2: 20.0}


def test_aggregate_counts_events_per_run() -> None:
    metrics = aggregate_per_run(_events(), variables=["nslc"])
    assert metrics.event_counts == {1: 2, 2: 3}


def test_aggregate_sums_pot_per_run() -> None:
    metrics = aggregate_per_run(_events(), variables=["nslc"])
    assert metrics.pot == {1: 2.0, 2: 6.0}


def test_aggregate_runs_are_sorted_ints() -> None:
    events = pd.DataFrame({"run": [5, 2, 5, 2], "x": [1.0, 2.0, 3.0, 4.0]})
    metrics = aggregate_per_run(events, variables=["x"], pot_column=None)
    assert metrics.runs == [2, 5]
    assert all(isinstance(run, int) for run in metrics.runs)


def test_aggregate_without_pot_column_yields_empty_pot() -> None:
    events = pd.DataFrame({"run": [1, 1], "x": [1.0, 3.0]})
    metrics = aggregate_per_run(events, variables=["x"])
    assert metrics.pot == {}
    assert metrics.metric("x") == {1: 2.0}


def test_metric_unknown_variable_raises() -> None:
    metrics = aggregate_per_run(_events(), variables=["nslc"])
    with pytest.raises(KeyError, match="unknown variable"):
        metrics.metric("does_not_exist")


def test_aggregate_missing_column_raises() -> None:
    events = pd.DataFrame({"run": [1], "x": [1.0]})
    with pytest.raises(KeyError, match="missing required columns"):
        aggregate_per_run(events, variables=["y"])


def test_aggregate_missing_run_column_raises() -> None:
    events = pd.DataFrame({"x": [1.0]})
    with pytest.raises(KeyError, match="missing required columns"):
        aggregate_per_run(events, variables=["x"])


def test_aggregate_empty_table_raises() -> None:
    events = pd.DataFrame({"run": [], "x": []})
    with pytest.raises(ValueError, match="empty event table"):
        aggregate_per_run(events, variables=["x"])


def test_aggregate_deduplicates_variables() -> None:
    metrics = aggregate_per_run(_events(), variables=["nslc", "nslc"])
    assert metrics.variables == ("nslc",)
