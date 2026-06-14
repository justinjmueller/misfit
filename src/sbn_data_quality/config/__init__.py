"""Configuration schema and loading for data-quality analyses."""

from __future__ import annotations

from sbn_data_quality.config.loader import (
    load_detector_config,
    load_detector_config_from_text,
)
from sbn_data_quality.config.schema import (
    ColumnMapConfig,
    DetectorConfig,
    MetadataSourceConfig,
    VariableConfig,
    WhitelistConfig,
)

__all__ = [
    "ColumnMapConfig",
    "DetectorConfig",
    "MetadataSourceConfig",
    "VariableConfig",
    "WhitelistConfig",
    "load_detector_config",
    "load_detector_config_from_text",
]
