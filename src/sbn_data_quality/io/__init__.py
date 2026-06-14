"""Input/output for flat per-event ntuples."""

from __future__ import annotations

from sbn_data_quality.io.event_table import (
    read_event_table,
    read_parquet_event_table,
    read_root_event_table,
)

__all__ = [
    "read_event_table",
    "read_parquet_event_table",
    "read_root_event_table",
]
