"""Tests for the configuration schema and loader."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from sbn_data_quality.config import (
    DetectorConfig,
    VariableConfig,
    load_detector_config,
    load_detector_config_from_text,
)
from sbn_data_quality.flagging.core import FlagStrategy

CONFIG_DIR = Path(__file__).resolve().parents[2] / "configs"

MINIMAL_YAML = """
detector: sbnd
whitelist:
  min_duration_s: 1200
variables:
  - name: nslc
    title: Slices per event
    column: nslc
"""


def test_variable_config_to_spec_round_trips() -> None:
    cfg = VariableConfig(name="nslc", title="Slices", column="nslc", n_sigma=2.5)
    spec = cfg.to_spec()
    assert spec.name == "nslc"
    assert spec.n_sigma == 2.5
    assert spec.strategy is FlagStrategy.SIGMA


def test_variable_config_window_requires_window() -> None:
    with pytest.raises(ValidationError, match="defines no window"):
        VariableConfig(name="v", title="V", column="v", strategy=FlagStrategy.WINDOW)


def test_variable_config_window_rejects_inverted() -> None:
    with pytest.raises(ValidationError, match="exceeds upper edge"):
        VariableConfig(
            name="v",
            title="V",
            column="v",
            strategy=FlagStrategy.WINDOW,
            window=(10.0, 1.0),
        )


def test_variable_config_rejects_non_positive_sigma() -> None:
    with pytest.raises(ValidationError):
        VariableConfig(name="v", title="V", column="v", n_sigma=0.0)


def test_detector_config_rejects_duplicate_variable_names() -> None:
    with pytest.raises(ValidationError, match="duplicate variable names"):
        DetectorConfig.model_validate(
            {
                "detector": "sbnd",
                "whitelist": {"min_duration_s": 1200},
                "variables": [
                    {"name": "x", "title": "X", "column": "a"},
                    {"name": "x", "title": "X2", "column": "b"},
                ],
            }
        )


def test_detector_config_requires_at_least_one_variable() -> None:
    with pytest.raises(ValidationError):
        DetectorConfig.model_validate(
            {
                "detector": "sbnd",
                "whitelist": {"min_duration_s": 1200},
                "variables": [],
            }
        )


def test_detector_config_forbids_unknown_keys() -> None:
    with pytest.raises(ValidationError):
        load_detector_config_from_text(MINIMAL_YAML + "\nunexpected_key: 1\n")


def test_required_columns_includes_run_and_variable_columns() -> None:
    config = load_detector_config_from_text(MINIMAL_YAML)
    assert config.required_columns == ("nslc", "run")


def test_load_from_text_rejects_non_mapping() -> None:
    with pytest.raises(TypeError, match="YAML mapping"):
        load_detector_config_from_text("- just\n- a\n- list\n")


@pytest.mark.parametrize("name", ["sbnd", "icarus"])
def test_shipped_configs_are_valid(name: str) -> None:
    config = load_detector_config(CONFIG_DIR / f"{name}.yaml")
    assert config.detector == name
    assert len(config.variables) >= 1
    # Every variable must yield a usable flagging spec.
    for variable in config.variables:
        variable.to_spec()


def test_icarus_config_has_voltage_windows() -> None:
    config = load_detector_config(CONFIG_DIR / "icarus.yaml")
    window_vars = [v for v in config.variables if v.strategy is FlagStrategy.WINDOW]
    assert {"cathodeV", "ECollV"}.issubset({v.name for v in window_vars})
