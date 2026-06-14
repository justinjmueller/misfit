"""Tests for run-metadata sources and time parsing."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from sbn_data_quality.metadata.sources import (
    ColumnMap,
    CsvRunMetadataSource,
    SqliteRunMetadataSource,
    row_to_metadata,
)
from sbn_data_quality.metadata.timeparse import (
    parse_icarus_datetime,
    parse_unix_seconds,
)

ICARUS_MAP = ColumnMap(
    run="run_number",
    start="start_time",
    end="end_time",
    config="configuration",
    components={"tpc": "tpc_components", "pmt": "pmt_components"},
    voltages={"cathode": "cathodehv"},
)


def test_parse_unix_seconds() -> None:
    assert parse_unix_seconds(1700000000) == 1700000000
    assert parse_unix_seconds("1700000000") == 1700000000
    assert parse_unix_seconds(1700000000.0) == 1700000000
    assert parse_unix_seconds(-1) is None
    assert parse_unix_seconds("") is None
    assert parse_unix_seconds(None) is None
    assert parse_unix_seconds("not-a-number") is None


def test_parse_icarus_datetime_round_trip() -> None:
    # CST is UTC-6; compare against an independently constructed aware datetime.
    expected_cst = int(
        datetime(2020, 1, 15, 14, 7, 4, tzinfo=timezone(timedelta(hours=-6))).timestamp()
    )
    assert parse_icarus_datetime("Wed Jan 15 14:07:04 CST 2020") == expected_cst
    # CDT is UTC-5, one hour later in UTC offset than CST for the same wall time.
    expected_cdt = int(
        datetime(2020, 7, 15, 14, 7, 4, tzinfo=timezone(timedelta(hours=-5))).timestamp()
    )
    assert parse_icarus_datetime("Wed Jul 15 14:07:04 CDT 2020") == expected_cdt
    assert parse_icarus_datetime("---") is None
    assert parse_icarus_datetime("") is None
    assert parse_icarus_datetime("garbage string here now") is None
    assert parse_icarus_datetime(None) is None


def test_row_to_metadata_maps_fields() -> None:
    row = {
        "run_number": 42,
        "start_time": 0,
        "end_time": 3600,
        "configuration": "Physics_General",
        "tpc_components": 96,
        "pmt_components": 24,
        "cathodehv": 75000.0,
    }
    meta = row_to_metadata(row, ICARUS_MAP)
    assert meta is not None
    assert meta.run == 42
    assert meta.duration_s == 3600.0
    assert meta.components == {"tpc": 96, "pmt": 24}
    assert meta.voltages == {"cathode": 75000.0}


def test_row_to_metadata_without_run_returns_none() -> None:
    assert row_to_metadata({"configuration": "x"}, ICARUS_MAP) is None


def test_csv_source(tmp_path: Path) -> None:
    path = tmp_path / "runs.csv"
    pd.DataFrame(
        {
            "run_number": [1, 2],
            "start_time": [0, 0],
            "end_time": [3600, 100],
            "configuration": ["Physics", "Physics"],
            "tpc_components": [96, 96],
            "pmt_components": [24, 24],
            "cathodehv": [75000.0, 75000.0],
        }
    ).to_csv(path, index=False)

    source = CsvRunMetadataSource(path=path, column_map=ICARUS_MAP)
    runs = source.fetch_all()
    assert set(runs) == {1, 2}
    assert runs[1].duration_s == 3600.0
    assert runs[2].components == {"tpc": 96, "pmt": 24}


def _make_icarus_sqlite(path: Path) -> None:
    connection = sqlite3.connect(path)
    connection.execute(
        """
        CREATE TABLE runinfo (
            run_number INTEGER PRIMARY KEY,
            start_time TEXT, end_time TEXT, configuration TEXT,
            cathodehv REAL, tpc_components INTEGER, pmt_components INTEGER
        )
        """
    )
    connection.executemany(
        "INSERT INTO runinfo VALUES (?,?,?,?,?,?,?)",
        [
            (
                8460,
                "Wed Jan 15 14:00:00 CST 2020",
                "Wed Jan 15 15:00:00 CST 2020",
                "Physics_General",
                75000.0,
                96,
                24,
            ),
            (2, "---", "---", "standard", 0.0, 1, 0),
        ],
    )
    connection.commit()
    connection.close()


def test_sqlite_source_parses_icarus_dates(tmp_path: Path) -> None:
    db_path = tmp_path / "icarus_metadata.db"
    _make_icarus_sqlite(db_path)
    source = SqliteRunMetadataSource(
        path=db_path, column_map=ICARUS_MAP, time_parser=parse_icarus_datetime
    )
    runs = source.fetch_all()
    assert set(runs) == {8460, 2}
    assert runs[8460].duration_s == 3600.0
    assert runs[8460].components == {"tpc": 96, "pmt": 24}
    # The sentinel "---" times parse as missing, yielding an unknown duration.
    assert runs[2].duration_s is None
