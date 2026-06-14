"""Tests for the flat per-event table readers.

Synthetic ROOT and Parquet files are generated on the fly so the readers can be
exercised with no access to real CAF-derived data.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import uproot

from sbn_data_quality.io import (
    read_event_table,
    read_parquet_event_table,
    read_root_event_table,
)

TREE = "data_validation_tree"


def _payload() -> dict[str, np.ndarray]:
    return {
        "run": np.array([1, 1, 2, 2, 2], dtype=np.int64),
        "nslc": np.array([2.0, 4.0, 10.0, 20.0, 30.0], dtype=np.float64),
        "POT": np.array([1.0, 1.0, 2.0, 2.0, 2.0], dtype=np.float64),
    }


def _write_root(path: Path, tree: str = TREE) -> Path:
    with uproot.recreate(path) as handle:
        handle[tree] = _payload()
    return path


def _write_parquet(path: Path) -> Path:
    pd.DataFrame(_payload()).to_parquet(path)
    return path


def test_read_root_event_table_loads_all_columns(tmp_path: Path) -> None:
    frame = read_root_event_table(_write_root(tmp_path / "events.root"), tree=TREE)
    assert set(frame.columns) == {"run", "nslc", "POT"}
    assert len(frame) == 5
    assert frame["nslc"].tolist() == [2.0, 4.0, 10.0, 20.0, 30.0]


def test_read_root_event_table_selects_columns(tmp_path: Path) -> None:
    frame = read_root_event_table(
        _write_root(tmp_path / "events.root"), tree=TREE, columns=["run", "nslc"]
    )
    assert set(frame.columns) == {"run", "nslc"}


def test_read_root_event_table_missing_tree_raises(tmp_path: Path) -> None:
    path = _write_root(tmp_path / "events.root", tree="other_tree")
    with pytest.raises(KeyError, match="not found"):
        read_root_event_table(path, tree=TREE)


def test_read_root_event_table_required_column_missing_raises(tmp_path: Path) -> None:
    path = _write_root(tmp_path / "events.root")
    with pytest.raises(KeyError, match="missing required columns"):
        read_root_event_table(path, tree=TREE, required_columns=["absent"])


def test_read_parquet_event_table(tmp_path: Path) -> None:
    frame = read_parquet_event_table(_write_parquet(tmp_path / "events.parquet"))
    assert set(frame.columns) == {"run", "nslc", "POT"}
    assert len(frame) == 5


def test_read_event_table_dispatches_on_extension(tmp_path: Path) -> None:
    root_frame = read_event_table(_write_root(tmp_path / "e.root"), tree=TREE)
    parquet_frame = read_event_table(_write_parquet(tmp_path / "e.parquet"))
    pd.testing.assert_frame_equal(
        root_frame.reset_index(drop=True),
        parquet_frame.reset_index(drop=True),
        check_like=True,  # ignore column ordering, which is backend-dependent
    )


def test_read_event_table_unknown_extension_raises(tmp_path: Path) -> None:
    bad = tmp_path / "events.txt"
    bad.write_text("nope")
    with pytest.raises(ValueError, match="unsupported event-table extension"):
        read_event_table(bad)
