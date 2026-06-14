"""Smoke tests for plotting: outputs are produced and non-empty.

These exercise the rendering paths with the Agg backend; they assert that files
are written rather than checking pixels.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from sbn_data_quality.analysis import run_analysis
from sbn_data_quality.config.schema import DetectorConfig
from sbn_data_quality.metadata.models import RunMetadata
from sbn_data_quality.plotting import (
    cumulative_pot,
    save_cumulative_pot_plot,
    save_flagging_frequency_plot,
    save_variation_plot,
)


def test_save_variation_plot_sigma(
    tmp_path: Path,
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = run_analysis(synthetic_events, detector_config, metadata=synthetic_metadata)
    path = save_variation_plot(result.per_variable["nSlicePerEvent"], tmp_path / "nslc.png")
    assert path.exists()
    assert path.stat().st_size > 0


def test_save_variation_plot_window(
    tmp_path: Path,
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = run_analysis(synthetic_events, detector_config, metadata=synthetic_metadata)
    path = save_variation_plot(result.per_variable["cathodeV"], tmp_path / "cath.pdf")
    assert path.exists()
    assert path.stat().st_size > 0


def test_save_flagging_frequency_plot(
    tmp_path: Path,
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
    synthetic_metadata: dict[int, RunMetadata],
) -> None:
    result = run_analysis(synthetic_events, detector_config, metadata=synthetic_metadata)
    path = save_flagging_frequency_plot(result, tmp_path / "freq.png")
    assert path.exists()
    assert path.stat().st_size > 0


def test_cumulative_pot_accumulates_only_kept_runs() -> None:
    pot = {1: 10.0, 2: 20.0, 3: 30.0}
    runs, cumulative = cumulative_pot(pot, keep_runs={1, 3})
    assert runs == [1, 2, 3]
    # Run 2 excluded: totals are 10, 10, 40.
    assert cumulative == [10.0, 10.0, 40.0]


def test_save_cumulative_pot_plot(
    tmp_path: Path,
    synthetic_events: pd.DataFrame,
    detector_config: DetectorConfig,
) -> None:
    result = run_analysis(synthetic_events, detector_config)
    pot = result.run_metrics.pot
    all_runs = set(pot)
    good = all_runs - {999}
    path = save_cumulative_pot_plot(
        pot,
        [("all runs", all_runs), ("good runs", good)],
        tmp_path / "pot.png",
    )
    assert path.exists()
    assert path.stat().st_size > 0
