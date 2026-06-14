"""Tests for the command-line interface."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd
import pytest
import uproot

from sbn_data_quality.cli import main

CONFIG_YAML = """
detector: test
event_tree: data_validation_tree
run_column: run
pot_column: POT
min_events: 5
whitelist:
  min_duration_s: 1800
  require_physics: true
variables:
  - name: nSlicePerEvent
    title: Slices per event
    column: nslc
  - name: cathodeV
    title: Cathode Voltage
    column: cathode_v
    strategy: window
    window: [74959.0, 75311.0]
metadata_source:
  kind: sqlite
  table: runinfo
  time_format: unix
  columns:
    run: run_number
    start: start_time
    end: end_time
    config: configuration
"""


def _write_inputs(tmp_path: Path, events: pd.DataFrame) -> tuple[Path, Path, Path]:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(CONFIG_YAML)

    root_path = tmp_path / "events.root"
    with uproot.recreate(root_path) as handle:
        handle["data_validation_tree"] = {
            "run": events["run"].to_numpy(),
            "nslc": events["nslc"].to_numpy(),
            "cathode_v": events["cathode_v"].to_numpy(),
            "POT": events["POT"].to_numpy(),
        }

    db_path = tmp_path / "runinfo.db"
    connection = sqlite3.connect(db_path)
    connection.execute(
        "CREATE TABLE runinfo (run_number INTEGER, start_time INTEGER, "
        "end_time INTEGER, configuration TEXT)"
    )
    runs = sorted(set(int(r) for r in events["run"]))
    connection.executemany(
        "INSERT INTO runinfo VALUES (?,?,?,?)",
        [(run, 0, 3600, "Physics_General") for run in runs],
    )
    connection.commit()
    connection.close()
    return config_path, root_path, db_path


def test_version_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0


def test_validate_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(CONFIG_YAML)
    assert main(["validate-config", "--config", str(config_path)]) == 0
    out = capsys.readouterr().out
    assert "Configuration is valid" in out
    assert "nSlicePerEvent" in out


def test_run_writes_reports_and_plots(
    tmp_path: Path,
    synthetic_events: pd.DataFrame,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config_path, root_path, db_path = _write_inputs(tmp_path, synthetic_events)
    out_dir = tmp_path / "out"

    code = main(
        [
            "run",
            "--config",
            str(config_path),
            "--input",
            str(root_path),
            "--output-dir",
            str(out_dir),
            "--metadata-location",
            str(db_path),
        ]
    )
    assert code == 0

    summary = json.loads((out_dir / "summary.json").read_text())
    assert "999" in summary["flagged_runs"]
    assert (out_dir / "bad_runs.csv").exists()
    assert (out_dir / "plots" / "nSlicePerEvent.pdf").exists()
    assert (out_dir / "plots" / "flagging_frequency.pdf").exists()
    assert "Flagged runs:" in capsys.readouterr().out


def test_run_without_metadata(
    tmp_path: Path,
    synthetic_events: pd.DataFrame,
) -> None:
    config_path, root_path, _ = _write_inputs(tmp_path, synthetic_events)
    out_dir = tmp_path / "out_nometa"
    code = main(
        [
            "run",
            "--config",
            str(config_path),
            "--input",
            str(root_path),
            "--output-dir",
            str(out_dir),
            "--no-metadata",
            "--no-plots",
        ]
    )
    assert code == 0
    summary = json.loads((out_dir / "summary.json").read_text())
    assert summary["n_whitelisted"] == 0
    assert not (out_dir / "plots").exists()
