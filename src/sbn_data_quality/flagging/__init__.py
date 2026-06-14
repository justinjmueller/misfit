"""Run-level data-quality flagging core.

The public API exposes both the pure statistical primitives and the higher-level
per-variable evaluation built on top of them.
"""

from __future__ import annotations

from sbn_data_quality.flagging.core import (
    FlagStrategy,
    VariableFlagResult,
    VariableSpec,
    evaluate_variable,
    select_eligible_runs,
)
from sbn_data_quality.flagging.statistics import (
    GlobalStatistics,
    compute_global_statistics,
    finite_values,
    flag_absolute_window,
    flag_sigma_outliers,
)

__all__ = [
    "FlagStrategy",
    "GlobalStatistics",
    "VariableFlagResult",
    "VariableSpec",
    "compute_global_statistics",
    "evaluate_variable",
    "finite_values",
    "flag_absolute_window",
    "flag_sigma_outliers",
    "select_eligible_runs",
]
