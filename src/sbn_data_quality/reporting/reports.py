"""Tabular and JSON reports derived from an :class:`AnalysisResult`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from sbn_data_quality.analysis.pipeline import AnalysisResult

__all__ = [
    "bad_runs_dataframe",
    "summary_dict",
    "write_bad_runs_csv",
    "write_summary_json",
]


def bad_runs_dataframe(result: AnalysisResult) -> pd.DataFrame:
    """Build a table of flagged runs and the variables that flagged them.

    Parameters
    ----------
    result : AnalysisResult
        The analysis outcome.

    Returns
    -------
    pandas.DataFrame
        One row per flagged run with columns ``run``, ``n_failed`` (number of
        variables), ``variables`` (semicolon-separated names), and ``pot`` (the
        run's POT, or ``NaN`` when unavailable), sorted by run number.
    """
    pot = result.run_metrics.pot
    records: list[dict[str, Any]] = []
    for run, variables in result.flagged_runs().items():
        records.append(
            {
                "run": run,
                "n_failed": len(variables),
                "variables": ";".join(sorted(variables)),
                "pot": pot.get(run, float("nan")),
            }
        )
    columns = ["run", "n_failed", "variables", "pot"]
    return pd.DataFrame(records, columns=columns)


def write_bad_runs_csv(result: AnalysisResult, path: str | Path) -> Path:
    """Write the flagged-run table to a CSV file.

    Parameters
    ----------
    result : AnalysisResult
        The analysis outcome.
    path : str or pathlib.Path
        Destination CSV path.

    Returns
    -------
    pathlib.Path
        The path written.
    """
    out_path = Path(path)
    bad_runs_dataframe(result).to_csv(out_path, index=False)
    return out_path


def summary_dict(result: AnalysisResult) -> dict[str, Any]:
    """Build a JSON-serialisable summary of an analysis.

    Parameters
    ----------
    result : AnalysisResult
        The analysis outcome.

    Returns
    -------
    dict
        A nested mapping describing the detector, run counts, whitelist size,
        per-variable statistics and flagged runs, and the overall flagged runs.
    """
    variables: dict[str, Any] = {}
    for name, variable_result in result.per_variable.items():
        statistics = variable_result.statistics
        variables[name] = {
            "strategy": variable_result.spec.strategy.value,
            "n_runs_evaluated": variable_result.n_runs_evaluated,
            "n_flagged": variable_result.n_flagged,
            "global_mean": None if statistics is None else statistics.mean,
            "global_sigma": None if statistics is None else statistics.sigma,
            "flagged_runs": sorted(variable_result.flagged),
        }

    return {
        "detector": result.config.detector,
        "source": result.config.source,
        "n_runs": len(result.run_metrics.runs),
        "n_whitelisted": len(result.whitelist),
        "min_events": result.config.min_events,
        "flagged_runs": {str(run): sorted(names) for run, names in result.flagged_runs().items()},
        "flagging_frequency": result.flagging_frequency(),
        "variables": variables,
    }


def write_summary_json(result: AnalysisResult, path: str | Path, *, indent: int = 2) -> Path:
    """Write the analysis summary to a JSON file.

    Parameters
    ----------
    result : AnalysisResult
        The analysis outcome.
    path : str or pathlib.Path
        Destination JSON path.
    indent : int, optional
        JSON indentation. Defaults to 2.

    Returns
    -------
    pathlib.Path
        The path written.
    """
    out_path = Path(path)
    out_path.write_text(
        json.dumps(summary_dict(result), indent=indent, sort_keys=True),
        encoding="utf-8",
    )
    return out_path
