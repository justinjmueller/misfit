"""Loading and validation of detector configuration from YAML."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from sbn_data_quality.config.schema import DetectorConfig

__all__ = ["load_detector_config", "load_detector_config_from_text"]


def load_detector_config_from_text(text: str) -> DetectorConfig:
    """Parse and validate a detector configuration from a YAML string.

    Parameters
    ----------
    text : str
        The YAML document.

    Returns
    -------
    DetectorConfig
        The validated configuration.

    Raises
    ------
    TypeError
        If the YAML document is not a mapping.
    pydantic.ValidationError
        If the document does not satisfy the schema.
    """
    data: Any = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise TypeError(f"configuration must be a YAML mapping, got {type(data).__name__}")
    return DetectorConfig.model_validate(data)


def load_detector_config(path: str | Path) -> DetectorConfig:
    """Load and validate a detector configuration from a YAML file.

    Parameters
    ----------
    path : str or pathlib.Path
        Path to the YAML configuration file.

    Returns
    -------
    DetectorConfig
        The validated configuration.

    Raises
    ------
    FileNotFoundError
        If ``path`` does not exist.
    """
    config_path = Path(path)
    return load_detector_config_from_text(config_path.read_text(encoding="utf-8"))
