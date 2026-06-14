"""Construction of run-metadata sources from configuration."""

from __future__ import annotations

from sbn_data_quality.config.schema import MetadataSourceConfig
from sbn_data_quality.metadata.sources import (
    ColumnMap,
    CsvRunMetadataSource,
    PostgresRunMetadataSource,
    RunMetadataSource,
    SqliteRunMetadataSource,
)
from sbn_data_quality.metadata.timeparse import (
    parse_icarus_datetime,
    parse_unix_seconds,
)

__all__ = ["build_metadata_source"]

_TIME_PARSERS = {
    "unix": parse_unix_seconds,
    "icarus": parse_icarus_datetime,
}


def build_metadata_source(
    config: MetadataSourceConfig,
    *,
    location: str | None = None,
) -> RunMetadataSource:
    """Build a run-metadata source from its configuration.

    Parameters
    ----------
    config : MetadataSourceConfig
        The metadata-source configuration.
    location : str or None, optional
        Path or connection string overriding ``config.location``. Required when
        the config leaves ``location`` unset (as committed configs do).

    Returns
    -------
    RunMetadataSource
        A ready-to-use metadata source.

    Raises
    ------
    ValueError
        If no location is available, or the backend kind is unsupported.
    """
    resolved_location = location if location is not None else config.location
    if resolved_location is None:
        raise ValueError(
            "metadata source location is unset; pass 'location' or set it in the config"
        )

    column_map = ColumnMap(
        run=config.columns.run,
        start=config.columns.start,
        end=config.columns.end,
        config=config.columns.config,
        components=dict(config.columns.components),
        voltages=dict(config.columns.voltages),
    )
    time_parser = _TIME_PARSERS[config.time_format]

    if config.kind == "csv":
        return CsvRunMetadataSource(
            path=resolved_location, column_map=column_map, time_parser=time_parser
        )
    if config.kind == "sqlite":
        return SqliteRunMetadataSource(
            path=resolved_location,
            column_map=column_map,
            table=config.table,
            time_parser=time_parser,
        )
    if config.kind == "postgres":
        return PostgresRunMetadataSource(
            dsn=resolved_location,
            column_map=column_map,
            table=config.table,
            time_parser=time_parser,
        )
    raise ValueError(f"unsupported metadata source kind {config.kind!r}")
