"""Per-variable variation plots reproducing the ICARUS sigma-band figures.

Each plot shows the per-run metric value across DAQ runs, with shaded 1/2/3-sigma
acceptance bands (or a fixed window for voltage-style variables) and flagged runs
highlighted, mirroring ``make_profiles_byStream.cc``.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # non-interactive backend; safe for headless/CI use

import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from sbn_data_quality.flagging.core import FlagStrategy, VariableFlagResult

__all__ = ["plot_variation", "save_variation_plot"]

_SIGMA_COLORS = {1: "#9ecae1", 2: "#a1d99b", 3: "#fdd0a2"}


def plot_variation(
    result: VariableFlagResult,
    ax: Axes,
) -> Axes:
    """Draw a variation plot for one variable onto a Matplotlib axis.

    Parameters
    ----------
    result : VariableFlagResult
        The per-variable flagging result to visualise.
    ax : matplotlib.axes.Axes
        The axis to draw on.

    Returns
    -------
    matplotlib.axes.Axes
        The axis that was drawn on.
    """
    values = result.values_evaluated
    runs = sorted(values)
    flagged = result.flagged

    kept_runs = [run for run in runs if run not in flagged]
    kept_values = [values[run] for run in kept_runs]
    flagged_runs = [run for run in runs if run in flagged]
    flagged_values = [values[run] for run in flagged_runs]

    if runs:
        ax.set_xlim(min(runs) - 0.5, max(runs) + 0.5)
    _draw_acceptance(result, ax, runs)

    ax.scatter(kept_runs, kept_values, s=18, color="black", label="good", zorder=3)
    if flagged_runs:
        ax.scatter(
            flagged_runs,
            flagged_values,
            s=28,
            color="red",
            label="flagged",
            zorder=4,
        )

    ax.set_xlabel("DAQ run")
    ax.set_ylabel(result.spec.title)
    ax.set_title(result.spec.name)
    ax.grid(visible=True, alpha=0.3)
    ax.legend(loc="best", fontsize="small")
    return ax


def _draw_acceptance(
    result: VariableFlagResult,
    ax: Axes,
    runs: list[int],
) -> None:
    """Shade the acceptance region (sigma bands or a fixed window)."""
    if not runs:
        return
    if result.spec.strategy is FlagStrategy.WINDOW and result.spec.window is not None:
        low, high = result.spec.window
        ax.axhspan(low, high, color=_SIGMA_COLORS[1], alpha=0.5, zorder=0)
        return

    statistics = result.statistics
    if statistics is None:
        return
    mean, sigma = statistics.mean, statistics.sigma
    for level in (3, 2, 1):
        ax.axhspan(
            mean - level * sigma,
            mean + level * sigma,
            color=_SIGMA_COLORS[level],
            alpha=0.4,
            zorder=0,
        )
    ax.axhline(mean, color="black", linestyle="--", linewidth=1, zorder=1)


def save_variation_plot(
    result: VariableFlagResult,
    path: str | Path,
    *,
    dpi: int = 120,
) -> Path:
    """Render a variation plot for one variable and save it to a file.

    Parameters
    ----------
    result : VariableFlagResult
        The per-variable flagging result to visualise.
    path : str or pathlib.Path
        Output image path (the extension selects the format, e.g. ``.pdf``,
        ``.png``).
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
        plot_variation(result, ax)
        fig.tight_layout()
        fig.savefig(out_path, dpi=dpi)
    finally:
        plt.close(fig)
    return out_path
