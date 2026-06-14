"""Run-metadata sources: where per-run metadata is read from.

Every source produces a ``dict[int, RunMetadata]`` keyed by run number. A
:class:`ColumnMap` describes how the physical columns of a particular back-end map
onto the logical :class:`RunMetadata` fields, and a time parser converts the raw
start/end values into Unix seconds. The CSV and SQLite back-ends use only the
standard library and pandas; the PostgreSQL back-end imports SQLAlchemy lazily so
the optional ``db`` dependency is needed only when it is actually used.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, SupportsFloat, SupportsInt, cast, runtime_checkable

import pandas as pd

from sbn_data_quality.metadata.models import RunMetadata
from sbn_data_quality.metadata.timeparse import parse_unix_seconds

__all__ = [
    "ColumnMap",
    "CsvRunMetadataSource",
    "PostgresRunMetadataSource",
    "RunMetadataSource",
    "SqliteRunMetadataSource",
    "row_to_metadata",
]

TimeParser = Callable[[object], int | None]


@dataclass(frozen=True, slots=True)
class ColumnMap:
    """Mapping from logical run-metadata fields to physical column names.

    Parameters
    ----------
    run : str, optional
        Column holding the run number. Defaults to ``"run_number"``.
    start : str or None, optional
        Column holding the run start time. Defaults to ``"start_time"``.
    end : str or None, optional
        Column holding the run end time. Defaults to ``"end_time"``.
    config : str or None, optional
        Column holding the configuration name. Defaults to ``"configuration"``.
    components : dict of str to str, optional
        Mapping from logical component name (for example ``"tpc"``) to its
        column. Defaults to empty.
    voltages : dict of str to str, optional
        Mapping from logical voltage name (for example ``"cathode"``) to its
        column. Defaults to empty.
    """

    run: str = "run_number"
    start: str | None = "start_time"
    end: str | None = "end_time"
    config: str | None = "configuration"
    components: dict[str, str] = field(default_factory=dict)
    voltages: dict[str, str] = field(default_factory=dict)


@runtime_checkable
class RunMetadataSource(Protocol):
    """Protocol for any source of per-run metadata."""

    def fetch_all(self) -> dict[int, RunMetadata]:
        """Return all available run metadata keyed by run number."""
        ...


def _coerce_int(value: object) -> int | None:
    """Return ``value`` as an int, or ``None`` if it cannot be coerced.

    Handles Python and NumPy numeric scalars (via ``SupportsInt``) as well as
    numeric strings; everything else, including ``None``, yields ``None``.
    """
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(float(text)) if text else None
        except ValueError:
            return None
    if isinstance(value, SupportsInt):
        return int(value)
    return None


def _coerce_float(value: object) -> float | None:
    """Return ``value`` as a float, or ``None`` if it cannot be coerced.

    Handles Python and NumPy numeric scalars (via ``SupportsFloat``) as well as
    numeric strings; everything else, including ``None``, yields ``None``.
    """
    if isinstance(value, str):
        text = value.strip()
        try:
            return float(text) if text else None
        except ValueError:
            return None
    if isinstance(value, SupportsFloat):
        return float(value)
    return None


def row_to_metadata(
    row: Mapping[str, Any],
    column_map: ColumnMap,
    *,
    time_parser: TimeParser = parse_unix_seconds,
) -> RunMetadata | None:
    """Convert a single back-end row into a :class:`RunMetadata`.

    Parameters
    ----------
    row : mapping of str to object
        A single record keyed by physical column name.
    column_map : ColumnMap
        How physical columns map onto logical fields.
    time_parser : callable, optional
        Function converting a raw start/end value to Unix seconds (or ``None``).
        Defaults to :func:`~sbn_data_quality.metadata.timeparse.parse_unix_seconds`.

    Returns
    -------
    RunMetadata or None
        The parsed metadata, or ``None`` if the row has no usable run number.
    """
    run = _coerce_int(row.get(column_map.run))
    if run is None:
        return None

    start = time_parser(row.get(column_map.start)) if column_map.start else None
    end = time_parser(row.get(column_map.end)) if column_map.end else None

    config_name: str | None = None
    if column_map.config and row.get(column_map.config) is not None:
        config_name = str(row[column_map.config])

    components = {
        name: count
        for name, column in column_map.components.items()
        if (count := _coerce_int(row.get(column))) is not None
    }
    voltages = {
        name: value
        for name, column in column_map.voltages.items()
        if (value := _coerce_float(row.get(column))) is not None
    }

    return RunMetadata(
        run=run,
        start=start,
        end=end,
        config_name=config_name,
        components=components,
        voltages=voltages,
    )


def _rows_to_metadata(
    rows: list[Mapping[str, Any]],
    column_map: ColumnMap,
    time_parser: TimeParser,
) -> dict[int, RunMetadata]:
    """Convert an iterable of rows into a run-keyed metadata mapping."""
    result: dict[int, RunMetadata] = {}
    for row in rows:
        metadata = row_to_metadata(row, column_map, time_parser=time_parser)
        if metadata is not None:
            result[metadata.run] = metadata
    return result


@dataclass(frozen=True, slots=True)
class CsvRunMetadataSource:
    """Run metadata read from a CSV file.

    Parameters
    ----------
    path : str or pathlib.Path
        Path to the CSV file.
    column_map : ColumnMap
        How CSV columns map onto logical fields.
    time_parser : callable, optional
        Start/end time parser. Defaults to
        :func:`~sbn_data_quality.metadata.timeparse.parse_unix_seconds`.
    """

    path: str | Path
    column_map: ColumnMap
    time_parser: TimeParser = parse_unix_seconds

    def fetch_all(self) -> dict[int, RunMetadata]:
        """Read and parse all rows from the CSV file."""
        frame = pd.read_csv(self.path)
        # Column names are strings; cast away pandas' Hashable key typing.
        rows = cast(
            "list[Mapping[str, Any]]",
            frame.to_dict(orient="records"),
        )
        return _rows_to_metadata(rows, self.column_map, self.time_parser)


@dataclass(frozen=True, slots=True)
class SqliteRunMetadataSource:
    """Run metadata read from a SQLite database.

    Parameters
    ----------
    path : str or pathlib.Path
        Path to the SQLite database file.
    column_map : ColumnMap
        How table columns map onto logical fields.
    table : str, optional
        Table name to query. Defaults to ``"runinfo"``.
    time_parser : callable, optional
        Start/end time parser. Defaults to
        :func:`~sbn_data_quality.metadata.timeparse.parse_unix_seconds`.
    """

    path: str | Path
    column_map: ColumnMap
    table: str = "runinfo"
    time_parser: TimeParser = parse_unix_seconds

    def fetch_all(self) -> dict[int, RunMetadata]:
        """Read and parse all rows from the configured table."""
        connection = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
        try:
            connection.row_factory = sqlite3.Row
            cursor = connection.execute(f'SELECT * FROM "{self.table}"')
            rows: list[Mapping[str, Any]] = [dict(row) for row in cursor.fetchall()]
        finally:
            connection.close()
        return _rows_to_metadata(rows, self.column_map, self.time_parser)


@dataclass(frozen=True, slots=True)
class PostgresRunMetadataSource:
    """Run metadata read from a PostgreSQL database.

    Requires the optional ``db`` dependency (SQLAlchemy). This back-end cannot be
    exercised without a live database, so its query logic is intentionally thin.

    Parameters
    ----------
    dsn : str
        SQLAlchemy connection URL, for example
        ``"postgresql+psycopg2://user@host:5432/dbname"``.
    column_map : ColumnMap
        How table columns map onto logical fields.
    table : str, optional
        Table name to query. Defaults to ``"runinfo"``.
    time_parser : callable, optional
        Start/end time parser. Defaults to
        :func:`~sbn_data_quality.metadata.timeparse.parse_unix_seconds`.
    """

    dsn: str
    column_map: ColumnMap
    table: str = "runinfo"
    time_parser: TimeParser = parse_unix_seconds

    def fetch_all(self) -> dict[int, RunMetadata]:
        """Read and parse all rows from the configured table.

        Raises
        ------
        ImportError
            If SQLAlchemy (the optional ``db`` extra) is not installed.
        """
        try:
            from sqlalchemy import create_engine, text
        except ImportError as exc:  # pragma: no cover - exercised only without the extra
            raise ImportError(
                "PostgresRunMetadataSource requires the 'db' extra "
                "(pip install 'sbn-data-quality[db]')"
            ) from exc

        engine = create_engine(self.dsn)
        try:
            with engine.connect() as connection:
                result = connection.execute(text(f'SELECT * FROM "{self.table}"'))
                rows: list[Mapping[str, Any]] = [dict(row) for row in result.mappings()]
        finally:
            engine.dispose()
        return _rows_to_metadata(rows, self.column_map, self.time_parser)
