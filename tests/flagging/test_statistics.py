"""Unit tests for the pure statistical primitives."""

from __future__ import annotations

import math

import pytest

from sbn_data_quality.flagging.statistics import (
    GlobalStatistics,
    compute_global_statistics,
    finite_values,
    flag_absolute_window,
    flag_sigma_outliers,
)


def test_finite_values_drops_nan_and_inf() -> None:
    values = {1: 1.0, 2: math.nan, 3: math.inf, 4: -math.inf, 5: 2.0}
    assert finite_values(values) == {1: 1.0, 5: 2.0}


def test_compute_global_statistics_matches_known_sample() -> None:
    # Sample {2, 4, 4, 4, 5, 5, 7, 9}: mean 5, sample std (ddof=1) = sqrt(32/7).
    values = dict(enumerate([2, 4, 4, 4, 5, 5, 7, 9]))
    stats = compute_global_statistics(values)
    assert stats.mean == pytest.approx(5.0)
    assert stats.sigma == pytest.approx(math.sqrt(32 / 7))
    assert stats.n_runs == 8


def test_compute_global_statistics_ignores_non_finite() -> None:
    clean = compute_global_statistics({1: 1.0, 2: 2.0, 3: 3.0})
    with_nan = compute_global_statistics({1: 1.0, 2: 2.0, 3: 3.0, 4: math.nan})
    assert with_nan == clean


def test_compute_global_statistics_ddof_zero_is_population() -> None:
    stats = compute_global_statistics({1: 1.0, 2: 3.0}, ddof=0)
    assert stats.mean == pytest.approx(2.0)
    assert stats.sigma == pytest.approx(1.0)


def test_compute_global_statistics_requires_enough_points() -> None:
    with pytest.raises(ValueError, match="finite values"):
        compute_global_statistics({1: 1.0})
    with pytest.raises(ValueError, match="finite values"):
        compute_global_statistics({1: 1.0, 2: math.nan})


def test_band_is_symmetric_about_mean() -> None:
    stats = GlobalStatistics(mean=10.0, sigma=2.0, n_runs=5)
    assert stats.band(3.0) == (4.0, 16.0)


def test_flag_sigma_outliers_selects_only_runs_beyond_band() -> None:
    stats = GlobalStatistics(mean=0.0, sigma=1.0, n_runs=10)
    values = {1: 0.0, 2: 2.9, 3: 3.0, 4: 3.1, 5: -3.5}
    # Boundary (exactly 3 sigma) is kept; strictly outside is flagged.
    flagged = flag_sigma_outliers(values, stats, n_sigma=3.0)
    assert flagged == {4: 3.1, 5: -3.5}


def test_flag_sigma_outliers_is_sorted_by_run() -> None:
    stats = GlobalStatistics(mean=0.0, sigma=1.0, n_runs=3)
    flagged = flag_sigma_outliers({9: 10.0, 3: -10.0, 7: 20.0}, stats)
    assert list(flagged) == [3, 7, 9]


def test_flag_absolute_window_flags_outside_inclusive_edges() -> None:
    values = {1: 246.0, 2: 247.0, 3: 250.0, 4: 253.0, 5: 254.0}
    flagged = flag_absolute_window(values, low=247.0, high=253.0)
    assert flagged == {1: 246.0, 5: 254.0}


def test_flag_absolute_window_rejects_inverted_window() -> None:
    with pytest.raises(ValueError, match="lower edge"):
        flag_absolute_window({1: 1.0}, low=10.0, high=1.0)
