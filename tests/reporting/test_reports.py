"""Tests for tabular and JSON reporting."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from sbn_data_quality.analysis import AnalysisResult, run_analysis
from sbn_data_quality.config.schema import DetectorConfig
from sbn_data_quality.metadata.models import RunMetadata
from sbn_data_quality.reporting import (
    bad_runs_dataframe,
    summary_dict,
    write_bad_runs_csv,
    write_summary_json,
)


def _result(
    events: pd.DataFrame,
    config: DetectorConfig,
    metadata: dict[int, RunMetadata],
) -> AnalysisResult:
    return run_analysis(events, config, metadata=metadata)


def test_bad_runs_dataframe_lists_outlier(
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = _result(synthetic_events, detector_config, synthetic_metadata)
    frame = bad_runs_dataframe(result)
    assert list(frame.columns) == ["run", "n_failed", "variables", "pot"]
    assert frame["run"].tolist() == [999]
    assert frame.loc[0, "n_failed"] == 2
    assert frame.loc[0, "variables"] == "cathodeV;nSlicePerEvent"


def test_write_bad_runs_csv_round_trips(
    tmp_path: Path,
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = _result(synthetic_events, detector_config, synthetic_metadata)
    path = write_bad_runs_csv(result, tmp_path / "bad_runs.csv")
    reloaded = pd.read_csv(path)
    assert reloaded["run"].tolist() == [999]


def test_summary_dict_is_json_serialisable(
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = _result(synthetic_events, detector_config, synthetic_metadata)
    summary = summary_dict(result)
    # Must round-trip through JSON without error.
    restored = json.loads(json.dumps(summary))
    assert restored["detector"] == "test"
    assert restored["flagging_frequency"] == {"nSlicePerEvent": 1, "cathodeV": 1}
    assert restored["variables"]["nSlicePerEvent"]["global_sigma"] is not None
    assert restored["variables"]["cathodeV"]["global_sigma"] is None
    assert restored["flagged_runs"]["999"] == ["cathodeV", "nSlicePerEvent"]


def test_write_summary_json(
    tmp_path: Path,
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = _result(synthetic_events, detector_config, synthetic_metadata)
    path = write_summary_json(result, tmp_path / "summary.json")
    loaded = json.loads(path.read_text())
    assert loaded["n_whitelisted"] == len(result.whitelist)


def test_bad_runs_dataframe_empty_when_nothing_flagged(
    detector_config: DetectorConfig,
) -> None:
    # All runs identical -> sigma is zero -> nothing outside the band.
    events = pd.DataFrame(
        {
            "run": [r for r in range(1, 6) for _ in range(10)],
            "nslc": [10.0] * 50,
            "cathode_v": [75000.0] * 50,
            "POT": [1.0] * 50,
        }
    )
    result = run_analysis(events, detector_config)
    frame = bad_runs_dataframe(result)
    assert frame.empty
    assert list(frame.columns) == ["run", "n_failed", "variables", "pot"]
