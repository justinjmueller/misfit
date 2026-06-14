"""Aggregation of a flat per-event table into per-run metrics.

The C++ extraction stage emits one row per event with scalar per-event metrics.
This module reduces that table to one row per DAQ run: the mean of each variable
over the run's events, the run's event count, and (optionally) its summed POT.
Taking the per-run mean reproduces the ``TProfile`` step of the original ICARUS
pipeline, where each run's profile bin holds the mean of the metric.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import pandas as pd

__all__ = ["RunMetrics", "aggregate_per_run"]


@dataclass(frozen=True, slots=True)
class RunMetrics:
    """Per-run aggregated metrics.

    Parameters
    ----------
    table : pandas.DataFrame
        Per-run table indexed by integer run number. Contains one column per
        variable (the per-run mean), an ``n_events`` column, and, when POT is
        available, a ``pot`` column.
    variables : tuple of str
        The variable column names present in ``table`` (excluding ``n_events``
        and ``pot``).
    """

    table: pd.DataFrame
    variables: tuple[str, ...]

    @property
    def runs(self) -> list[int]:
        """Return the run numbers in ascending order."""
        return [int(run) for run in self.table.index.to_numpy()]

    def metric(self, variable: str) -> dict[int, float]:
        """Return the per-run mean of a variable as a run-to-value mapping.

        Parameters
        ----------
        variable : str
            The variable column name.

        Returns
        -------
        dict of int to float
            Mapping from run number to the run's mean value of ``variable``.

        Raises
        ------
        KeyError
            If ``variable`` is not present.
        """
        if variable not in self.table.columns:
            raise KeyError(f"unknown variable {variable!r}")
        return self._column_as_float_map(variable)

    @property
    def event_counts(self) -> dict[int, int]:
        """Return the per-run event counts as a run-to-count mapping."""
        runs = self.table.index.to_numpy()
        counts = self.table["n_events"].to_numpy()
        return {int(run): int(count) for run, count in zip(runs, counts, strict=True)}

    @property
    def pot(self) -> dict[int, float]:
        """Return the per-run summed POT, or an empty mapping if unavailable."""
        if "pot" not in self.table.columns:
            return {}
        return self._column_as_float_map("pot")

    def _column_as_float_map(self, column: str) -> dict[int, float]:
        """Return a run-to-float mapping for one column of the per-run table.

        Parameters
        ----------
        column : str
            The column to extract.

        Returns
        -------
        dict of int to float
            Mapping from run number to the column's value.
        """
        runs = self.table.index.to_numpy()
        values = self.table[column].to_numpy()
        return {int(run): float(value) for run, value in zip(runs, values, strict=True)}


def aggregate_per_run(
    events: pd.DataFrame,
    *,
    variables: Iterable[str],
    run_column: str = "run",
    pot_column: str | None = "POT",
) -> RunMetrics:
    """Aggregate a per-event table into per-run metrics.

    Parameters
    ----------
    events : pandas.DataFrame
        Per-event table. Must contain ``run_column`` and every column named in
        ``variables``.
    variables : iterable of str
        The per-event variable columns to average within each run.
    run_column : str, optional
        Name of the run-number column. Defaults to ``"run"``.
    pot_column : str or None, optional
        Name of the per-event POT column to sum per run. If ``None`` or absent
        from ``events``, no POT column is produced. Defaults to ``"POT"``.

    Returns
    -------
    RunMetrics
        The per-run aggregated metrics.

    Raises
    ------
    KeyError
        If ``run_column`` or any requested variable column is missing.
    ValueError
        If ``events`` is empty.
    """
    variable_list = list(dict.fromkeys(variables))  # de-duplicate, preserve order
    _validate_columns(events, run_column, variable_list)
    if events.empty:
        raise ValueError("cannot aggregate an empty event table")

    grouped = events.groupby(run_column, sort=True)
    table = grouped[variable_list].mean()
    table["n_events"] = grouped.size()

    if pot_column is not None and pot_column in events.columns:
        table["pot"] = grouped[pot_column].sum()

    table.index = table.index.astype("int64")
    table.index.name = "run"
    return RunMetrics(table=table, variables=tuple(variable_list))


def _validate_columns(
    events: pd.DataFrame,
    run_column: str,
    variables: list[str],
) -> None:
    """Raise :class:`KeyError` if required columns are absent.

    Parameters
    ----------
    events : pandas.DataFrame
        The per-event table being aggregated.
    run_column : str
        The required run-number column.
    variables : list of str
        The required variable columns.
    """
    missing = [column for column in [run_column, *variables] if column not in events.columns]
    if missing:
        raise KeyError(f"event table is missing required columns: {missing}")
