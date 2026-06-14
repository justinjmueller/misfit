"""Unit tests for the per-variable flagging orchestration."""

from __future__ import annotations

import math

import pytest

from sbn_data_quality.flagging.core import (
    FlagStrategy,
    VariableSpec,
    evaluate_variable,
    select_eligible_runs,
)


def test_variable_spec_rejects_non_positive_sigma() -> None:
    with pytest.raises(ValueError, match="n_sigma"):
        VariableSpec(name="x", title="X", n_sigma=0.0)


def test_variable_spec_window_requires_edges() -> None:
    with pytest.raises(ValueError, match="no window"):
        VariableSpec(name="v", title="V", strategy=FlagStrategy.WINDOW)


def test_select_eligible_runs_applies_whitelist() -> None:
    values = {1: 1.0, 2: 2.0, 3: 3.0}
    assert select_eligible_runs(values, whitelist={1, 3}) == {1: 1.0, 3: 3.0}


def test_select_eligible_runs_applies_event_floor() -> None:
    values = {1: 1.0, 2: 2.0, 3: 3.0}
    counts = {1: 50, 2: 100, 3: 200}
    eligible = select_eligible_runs(values, run_event_counts=counts, min_events=100)
    assert eligible == {2: 2.0, 3: 3.0}


def test_select_eligible_runs_missing_count_treated_as_zero() -> None:
    eligible = select_eligible_runs({1: 1.0, 2: 2.0}, run_event_counts={1: 100}, min_events=100)
    assert eligible == {1: 1.0}


def test_evaluate_variable_sigma_flags_outlier() -> None:
    # Twenty runs near 10, one clear high outlier.
    values = {run: 10.0 for run in range(1, 21)}
    values[21] = 100.0
    spec = VariableSpec(name="nslc", title="slices/event", n_sigma=3.0)
    result = evaluate_variable(values, spec)

    assert result.flagged == {21: 100.0}
    assert result.n_flagged == 1
    assert result.n_runs_evaluated == 21
    assert result.statistics is not None
    assert result.statistics.mean == pytest.approx(math.fsum(values.values()) / 21)


def test_evaluate_variable_window_strategy_ignores_sigma() -> None:
    values = {1: 245.0, 2: 250.0, 3: 255.0}
    spec = VariableSpec(
        name="ECollV",
        title="East Collection Voltage",
        strategy=FlagStrategy.WINDOW,
        window=(247.0, 253.0),
    )
    result = evaluate_variable(values, spec)
    assert result.statistics is None
    assert result.flagged == {1: 245.0, 3: 255.0}


def test_evaluate_variable_whitelist_excludes_run_from_stats_and_flags() -> None:
    # Run 99 is a wild outlier but not whitelisted: it must not be flagged,
    # and must not inflate the global sigma.
    values = {run: 10.0 for run in range(1, 11)}
    values[99] = 1.0e6
    spec = VariableSpec(name="m", title="metric")

    whitelist = set(range(1, 11))
    result = evaluate_variable(values, spec, whitelist=whitelist)
    assert 99 not in result.values_evaluated
    assert result.flagged == {}


def test_evaluate_variable_event_floor_excludes_low_stat_run() -> None:
    values = {run: 10.0 for run in range(1, 11)}
    values[11] = 1000.0  # outlier, but only 5 events
    counts = {run: 500 for run in range(1, 11)}
    counts[11] = 5
    spec = VariableSpec(name="m", title="metric")

    result = evaluate_variable(values, spec, run_event_counts=counts, min_events=100)
    assert 11 not in result.values_evaluated
    assert result.flagged == {}


def test_evaluate_variable_sigma_needs_two_points() -> None:
    spec = VariableSpec(name="m", title="metric")
    with pytest.raises(ValueError, match="finite values"):
        evaluate_variable({1: 1.0}, spec)
