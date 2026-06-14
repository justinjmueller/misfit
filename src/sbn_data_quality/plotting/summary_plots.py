"""Summary plots: flagged-run frequency and cumulative-POT studies."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from sbn_data_quality.analysis.pipeline import AnalysisResult

__all__ = [
    "cumulative_pot",
    "plot_cumulative_pot",
    "plot_flagging_frequency",
    "save_cumulative_pot_plot",
    "save_flagging_frequency_plot",
]


def plot_flagging_frequency(result: AnalysisResult, ax: Axes) -> Axes:
    """Draw a bar chart of how many runs each variable flagged.

    Parameters
    ----------
    result : AnalysisResult
        The analysis outcome.
    ax : matplotlib.axes.Axes
        The axis to draw on.

    Returns
    -------
    matplotlib.axes.Axes
        The axis that was drawn on.
    """
    frequency = result.flagging_frequency()
    names = sorted(frequency, key=lambda name: frequency[name], reverse=True)
    counts = [frequency[name] for name in names]
    ax.bar(names, counts, color="#d62728")
    ax.set_ylabel("Number of flagged runs")
    ax.set_title("Flagged-run frequency by variable")
    ax.tick_params(axis="x", rotation=60)
    ax.grid(visible=True, axis="y", alpha=0.3)
    return ax


def save_flagging_frequency_plot(
    result: AnalysisResult, path: str | Path, *, dpi: int = 120
) -> Path:
    """Render the flagged-run frequency bar chart and save it.

    Parameters
    ----------
    result : AnalysisResult
        The analysis outcome.
    path : str or pathlib.Path
        Output image path.
    dpi : int, optional
        Output resolution. Defaults to 120.

    Returns
    -------
    pathlib.Path
        The path written.
    """
    out_path = Path(path)
    fig, ax = plt.subplots(figsize=(10, 6))
    try:
        plot_flagging_frequency(result, ax)
        fig.tight_layout()
        fig.savefig(out_path, dpi=dpi)
    finally:
        plt.close(fig)
    return out_path


def cumulative_pot(
    pot_by_run: Mapping[int, float], keep_runs: set[int]
) -> tuple[list[int], list[float]]:
    """Compute cumulative POT over runs, counting only kept runs.

    Parameters
    ----------
    pot_by_run : mapping of int to float
        Per-run POT.
    keep_runs : set of int
        Runs whose POT is accumulated; others contribute zero. This expresses the
        effect of a selection (for example the whitelist or a length cut) on the
        accumulated exposure.

    Returns
    -------
    tuple of (list of int, list of float)
        The sorted run numbers and the cumulative POT after each run.
    """
    runs = sorted(pot_by_run)
    cumulative: list[float] = []
    running_total = 0.0
    for run in runs:
        if run in keep_runs:
            running_total += pot_by_run[run]
        cumulative.append(running_total)
    return runs, cumulative


def plot_cumulative_pot(
    pot_by_run: Mapping[int, float],
    selections: Sequence[tuple[str, set[int]]],
    ax: Axes,
) -> Axes:
    """Draw cumulative-POT curves for a series of named selections.

    Parameters
    ----------
    pot_by_run : mapping of int to float
        Per-run POT.
    selections : sequence of (str, set of int)
        Ordered ``(label, kept_runs)`` pairs; one curve is drawn per selection,
        reproducing the cumulative-POT-versus-cut study in the analysis note.
    ax : matplotlib.axes.Axes
        The axis to draw on.

    Returns
    -------
    matplotlib.axes.Axes
        The axis that was drawn on.
    """
    for label, keep_runs in selections:
        runs, cumulative = cumulative_pot(pot_by_run, keep_runs)
        ax.plot(runs, cumulative, label=label, drawstyle="steps-post")
    ax.set_xlabel("DAQ run")
    ax.set_ylabel("Cumulative POT")
    ax.set_title("Cumulative POT by selection")
    ax.grid(visible=True, alpha=0.3)
    ax.legend(loc="best", fontsize="small")
    return ax


def save_cumulative_pot_plot(
    pot_by_run: Mapping[int, float],
    selections: Sequence[tuple[str, set[int]]],
    path: str | Path,
    *,
    dpi: int = 120,
) -> Path:
    """Render the cumulative-POT study and save it.

    Parameters
    ----------
    pot_by_run : mapping of int to float
        Per-run POT.
    selections : sequence of (str, set of int)
        Ordered ``(label, kept_runs)`` pairs.
    path : str or pathlib.Path
        Output image path.
    dpi : int, optional
        Output resolution. Defaults to 120.

    Returns
    -------
    pathlib.Path
        The path written.
    """
    out_path = Path(path)
    fig, ax = plt.subplots(figsize=(10, 6))
    try:
        plot_cumulative_pot(pot_by_run, selections, ax)
        fig.tight_layout()
        fig.savefig(out_path, dpi=dpi)
    finally:
        plt.close(fig)
    return out_path
