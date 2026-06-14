"""Tests for building metadata sources from configuration."""

from __future__ import annotations

import pytest

from sbn_data_quality.config.schema import ColumnMapConfig, MetadataSourceConfig
from sbn_data_quality.metadata.factory import build_metadata_source
from sbn_data_quality.metadata.sources import (
    CsvRunMetadataSource,
    PostgresRunMetadataSource,
    SqliteRunMetadataSource,
)
from sbn_data_quality.metadata.timeparse import parse_icarus_datetime


def test_build_csv_source_with_override() -> None:
    config = MetadataSourceConfig(kind="csv")
    source = build_metadata_source(config, location="runs.csv")
    assert isinstance(source, CsvRunMetadataSource)
    assert str(source.path) == "runs.csv"


def test_build_sqlite_source_uses_icarus_parser_and_columns() -> None:
    config = MetadataSourceConfig(
        kind="sqlite",
        location="meta.db",
        table="runinfo",
        time_format="icarus",
        columns=ColumnMapConfig(components={"tpc": "tpc_components"}),
    )
    source = build_metadata_source(config)
    assert isinstance(source, SqliteRunMetadataSource)
    assert source.table == "runinfo"
    assert source.time_parser is parse_icarus_datetime
    assert source.column_map.components == {"tpc": "tpc_components"}


def test_build_postgres_source() -> None:
    config = MetadataSourceConfig(kind="postgres")
    source = build_metadata_source(
        config, location="postgresql+psycopg2://u@h:5432/db"
    )
    assert isinstance(source, PostgresRunMetadataSource)


def test_build_source_requires_location() -> None:
    with pytest.raises(ValueError, match="location is unset"):
        build_metadata_source(MetadataSourceConfig(kind="sqlite"))


def test_unknown_kind_rejected_by_config() -> None:
    with pytest.raises(ValueError, match="unknown metadata source kind"):
        MetadataSourceConfig(kind="redis")
