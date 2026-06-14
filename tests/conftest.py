"""Shared synthetic fixtures for the higher-level analysis tests.

None of these depend on real CAF-derived data: events, configuration, and run
metadata are all generated in-process so the full pipeline can be exercised.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sbn_data_quality.config.schema import (
    DetectorConfig,
    VariableConfig,
    WhitelistConfig,
)
from sbn_data_quality.flagging.core import FlagStrategy
from sbn_data_quality.metadata.models import RunMetadata

NORMAL_RUNS = list(range(1, 21))
OUTLIER_RUN = 999
EVENTS_PER_RUN = 10


@pytest.fixture
def synthetic_events() -> pd.DataFrame:
    """Return a per-event table: 20 normal runs plus one clear outlier run.

    The ``nslc`` metric is ~10 for normal runs and ~100 for the outlier run, so a
    3-sigma cut flags exactly the outlier. ``cathode_v`` sits inside the ICARUS
    acceptance window for all runs except the outlier.
    """
    rng = np.random.default_rng(seed=1234)
    rows: list[dict[str, float]] = []
    for run in NORMAL_RUNS:
        for _ in range(EVENTS_PER_RUN):
            rows.append(
                {
                    "run": run,
                    "nslc": float(rng.normal(10.0, 0.5)),
                    "cathode_v": 75000.0,
                    "POT": 1.0e18,
                }
            )
    for _ in range(EVENTS_PER_RUN):
        rows.append(
            {
                "run": OUTLIER_RUN,
                "nslc": float(rng.normal(100.0, 0.5)),
                "cathode_v": 70000.0,  # outside the window
                "POT": 1.0e18,
            }
        )
    return pd.DataFrame(rows)


@pytest.fixture
def detector_config() -> DetectorConfig:
    """Return a small config with one sigma variable and one window variable."""
    return DetectorConfig(
        detector="test",
        min_events=5,
        variables=[
            VariableConfig(name="nSlicePerEvent", title="Slices/event", column="nslc"),
            VariableConfig(
                name="cathodeV",
                title="Cathode Voltage",
                column="cathode_v",
                strategy=FlagStrategy.WINDOW,
                window=(74959.0, 75311.0),
            ),
        ],
        whitelist=WhitelistConfig(min_duration_s=1800.0, require_physics=True),
    )


@pytest.fixture
def synthetic_metadata() -> dict[int, RunMetadata]:
    """Return metadata marking every run good except run 2 (too short)."""
    metadata: dict[int, RunMetadata] = {}
    for run in [*NORMAL_RUNS, OUTLIER_RUN]:
        duration = 600 if run == 2 else 3600
        metadata[run] = RunMetadata(
            run=run,
            start=0,
            end=duration,
            config_name="Physics_General",
        )
    return metadata
