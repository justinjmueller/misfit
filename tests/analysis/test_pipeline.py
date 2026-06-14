"""Tests for the end-to-end analysis pipeline."""

from __future__ import annotations

import pandas as pd

from sbn_data_quality.analysis import run_analysis
from sbn_data_quality.config.schema import DetectorConfig
from sbn_data_quality.metadata.models import RunMetadata


def test_pipeline_flags_sigma_and_window_outlier(
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = run_analysis(synthetic_events, detector_config, metadata=synthetic_metadata)

    # The outlier run (999) is flagged by both the sigma and window variables.
    assert result.per_variable["nSlicePerEvent"].flagged.keys() == {999}
    assert result.per_variable["cathodeV"].flagged.keys() == {999}
    assert result.flagged_runs()[999] == {"nSlicePerEvent", "cathodeV"}


def test_pipeline_whitelist_excludes_short_run(
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = run_analysis(synthetic_events, detector_config, metadata=synthetic_metadata)
    # Run 2 is too short -> not whitelisted -> not evaluated.
    assert 2 not in result.whitelist
    assert 2 not in result.per_variable["nSlicePerEvent"].values_evaluated


def test_pipeline_without_metadata_evaluates_all_runs(
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
) -> None:
    result = run_analysis(synthetic_events, detector_config, metadata=None)
    assert result.whitelist == set()
    # With no whitelist, run 2 is still evaluated (it has enough events).
    assert 2 in result.per_variable["nSlicePerEvent"].values_evaluated
    assert result.per_variable["nSlicePerEvent"].flagged.keys() == {999}


def test_flagging_frequency_counts_each_variable(
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = run_analysis(synthetic_events, detector_config, metadata=synthetic_metadata)
    assert result.flagging_frequency() == {"nSlicePerEvent": 1, "cathodeV": 1}


def test_run_failure_counts(
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = run_analysis(synthetic_events, detector_config, metadata=synthetic_metadata)
    assert result.run_failure_counts()[999] == 2


def test_pipeline_pot_available_in_metrics(
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
) -> None:
    result = run_analysis(synthetic_events, detector_config)
    pot = result.run_metrics.pot
    assert pot[1] == 10 * 1.0e18
