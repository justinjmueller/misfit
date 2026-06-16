"""Pydantic configuration schema for a data-quality analysis.

A single YAML document describes one detector (SBND or ICARUS) and the variables,
whitelist criteria, and run-metadata source it uses. Configuration is the only
place where detector-specific choices (variable lists, voltage windows, component
counts, branch/column names, database coordinates) are encoded; the rest of the
package is detector-agnostic.
"""

from __future__ import annotations

from typing import Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, model_validator

from sbn_data_quality.flagging.core import FlagStrategy, VariableSpec

__all__ = [
    "ColumnMapConfig",
    "DetectorConfig",
    "MetadataSourceConfig",
    "VariableConfig",
    "WhitelistConfig",
]


class VariableConfig(BaseModel):
    """Configuration for a single data-quality variable.

    Parameters
    ----------
    name : str
        Machine-readable identifier of the variable.
    title : str
        Human-readable description used for axis titles and reports.
    column : str
        Name of the column in the flat per-event ntuple that holds this
        variable's per-event value.
    strategy : FlagStrategy, optional
        The flagging strategy. Defaults to :attr:`FlagStrategy.SIGMA`.
    n_sigma : float, optional
        Deviation threshold for the sigma strategy. Defaults to 3.0.
    window : tuple of float, optional
        Inclusive ``(low, high)`` acceptance edges for the window strategy.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    title: str
    column: str
    strategy: FlagStrategy = FlagStrategy.SIGMA
    n_sigma: float = Field(default=3.0, gt=0.0)
    window: Optional[Tuple[float, float]] = None

    @model_validator(mode="after")
    def _check_window(self) -> VariableConfig:
        """Validate that window-strategy variables define a valid window."""
        if self.strategy is FlagStrategy.WINDOW:
            if self.window is None:
                raise ValueError(
                    f"variable {self.name!r} uses the 'window' strategy but defines no window"
                )
            low, high = self.window
            if low > high:
                raise ValueError(
                    f"variable {self.name!r} window lower edge {low} exceeds upper edge {high}"
                )
        return self

    def to_spec(self) -> VariableSpec:
        """Build the flagging-core :class:`VariableSpec` for this variable.

        Returns
        -------
        VariableSpec
            The specification consumed by
            :func:`sbn_data_quality.flagging.core.evaluate_variable`.
        """
        return VariableSpec(
            name=self.name,
            title=self.title,
            strategy=self.strategy,
            n_sigma=self.n_sigma,
            window=self.window,
        )


class WhitelistConfig(BaseModel):
    """Criteria a run must satisfy to be whitelisted ("good by exception").

    A run is good only if it is long enough, uses a valid physics configuration,
    and has all required DAQ components. This mirrors the conservative ICARUS
    policy that a run is bad by default.

    Parameters
    ----------
    min_duration_s : float, optional
        Minimum run duration in seconds. Defaults to 1800 (30 minutes), the
        ICARUS value.
    require_physics : bool, optional
        If true, the run configuration name must contain ``"physics"``
        (case-insensitive). Defaults to True.
    exclude_test_configs : bool, optional
        If true, a configuration name containing ``"test"`` (case-insensitive)
        marks the run bad. Defaults to True.
    required_components : dict of str to int, optional
        Mapping from DAQ component name (for example ``"tpc"``, ``"pmt"``) to the
        exact count required. Defaults to an empty mapping (no requirement).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    min_duration_s: float = Field(default=1800.0, ge=0.0)
    require_physics: bool = True
    exclude_test_configs: bool = True
    required_components: dict[str, int] = Field(default_factory=dict)


class ColumnMapConfig(BaseModel):
    """Mapping from logical run-metadata fields to physical column names.

    Parameters
    ----------
    run : str, optional
        Column holding the run number. Defaults to ``"run_number"``.
    start : str or None, optional
        Column holding the run start time. Defaults to ``"start_time"``.
    end : str or None, optional
        Column holding the run end time. Defaults to ``"end_time"``.
    config : str or None, optional
        Column holding the configuration name. Defaults to ``"configuration"``.
    components : dict of str to str, optional
        Mapping from logical component name to its column. Defaults to empty.
    voltages : dict of str to str, optional
        Mapping from logical voltage name to its column. Defaults to empty.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    run: str = "run_number"
    start: Optional[str] = "start_time"
    end: Optional[str] = "end_time"
    config: Optional[str] = "configuration"
    components: dict[str, str] = Field(default_factory=dict)
    voltages: dict[str, str] = Field(default_factory=dict)


class MetadataSourceConfig(BaseModel):
    """Configuration of where per-run metadata is read from.

    Parameters
    ----------
    kind : str
        Source backend identifier: ``"csv"``, ``"sqlite"``, or ``"postgres"``.
    location : str, optional
        Path (csv/sqlite) or connection string (postgres). May be left unset in
        committed configs and supplied at run time.
    table : str, optional
        Table name for database backends. Defaults to ``"runinfo"``.
    time_format : str, optional
        How start/end times are stored: ``"unix"`` for integer seconds or
        ``"icarus"`` for ICARUS date strings. Defaults to ``"unix"``.
    columns : ColumnMapConfig, optional
        How physical columns map onto logical metadata fields. Defaults to the
        ICARUS ``runinfo`` column names.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: str
    location: Optional[str] = None
    table: str = "runinfo"
    time_format: str = "unix"
    columns: ColumnMapConfig = Field(default_factory=ColumnMapConfig)

    @model_validator(mode="after")
    def _check_known(self) -> MetadataSourceConfig:
        """Validate the backend kind and the time format."""
        if self.kind not in {"csv", "sqlite", "postgres"}:
            raise ValueError(
                f"unknown metadata source kind {self.kind!r}; "
                "expected 'csv', 'sqlite', or 'postgres'"
            )
        if self.time_format not in {"unix", "icarus"}:
            raise ValueError(
                f"unknown time_format {self.time_format!r}; expected 'unix' or 'icarus'"
            )
        return self


class DetectorConfig(BaseModel):
    """Top-level configuration for one detector's data-quality analysis.

    Parameters
    ----------
    detector : str
        Detector name, for example ``"sbnd"`` or ``"icarus"``.
    source : str, optional
        Reconstruction source label, for example ``"pandora"`` or ``"spine"``.
        Defaults to ``"pandora"``.
    event_tree : str, optional
        Name of the flat per-event TTree produced by the extraction stage.
        Defaults to ``"data_validation_tree"``.
    run_column : str, optional
        Column holding the DAQ run number. Defaults to ``"run"``.
    pot_column : str, optional
        Column holding the per-event POT, if present. Defaults to ``"POT"``.
    min_events : int, optional
        Minimum number of events a run must have to be evaluated. Defaults to
        100, the ICARUS value.
    variables : list of VariableConfig
        The variables to evaluate. Must be non-empty and uniquely named.
    whitelist : WhitelistConfig
        The whitelist criteria.
    metadata_source : MetadataSourceConfig or None, optional
        Where to read per-run metadata. Defaults to None.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    detector: str
    source: str = "pandora"
    event_tree: str = "data_validation_tree"
    run_column: str = "run"
    pot_column: str = "POT"
    min_events: int = Field(default=100, ge=0)
    variables: list[VariableConfig] = Field(min_length=1)
    whitelist: WhitelistConfig
    metadata_source: Optional[MetadataSourceConfig] = None

    @model_validator(mode="after")
    def _check_unique_names(self) -> DetectorConfig:
        """Ensure variable names and columns are unique."""
        names = [variable.name for variable in self.variables]
        if len(names) != len(set(names)):
            duplicates = sorted({name for name in names if names.count(name) > 1})
            raise ValueError(f"duplicate variable names: {duplicates}")
        return self

    @property
    def required_columns(self) -> tuple[str, ...]:
        """Return all event-table columns this configuration needs, sorted."""
        columns = {self.run_column, *(variable.column for variable in self.variables)}
        return tuple(sorted(columns))
