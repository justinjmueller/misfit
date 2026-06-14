"""Matplotlib plots for data-quality results (non-interactive Agg backend)."""

from __future__ import annotations

from sbn_data_quality.plotting.summary_plots import (
    cumulative_pot,
    plot_cumulative_pot,
    plot_flagging_frequency,
    save_cumulative_pot_plot,
    save_flagging_frequency_plot,
)
from sbn_data_quality.plotting.variation import plot_variation, save_variation_plot

__all__ = [
    "cumulative_pot",
    "plot_cumulative_pot",
    "plot_flagging_frequency",
    "plot_variation",
    "save_cumulative_pot_plot",
    "save_flagging_frequency_plot",
    "save_variation_plot",
]
