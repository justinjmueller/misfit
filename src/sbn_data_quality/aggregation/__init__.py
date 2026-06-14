"""Aggregation of per-event tables into per-run metrics."""

from __future__ import annotations

from sbn_data_quality.aggregation.per_run import RunMetrics, aggregate_per_run

__all__ = ["RunMetrics", "aggregate_per_run"]
