"""Tests for the extraction runner's command construction.

The compiled binary is not available in CI, so only the pure command-building
logic and the missing-binary guard are exercised here.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sbn_data_quality.extraction import build_command, run_extraction


def test_build_command_orders_arguments() -> None:
    command = build_command("extract_caf", "out.root", ["a.root", "b.root"])
    assert command == ["extract_caf", "out.root", "a.root", "b.root"]


def test_build_command_requires_inputs() -> None:
    with pytest.raises(ValueError, match="at least one input"):
        build_command("extract_caf", "out.root", [])


def test_run_extraction_missing_binary_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="extract_caf binary not found"):
        run_extraction(tmp_path / "nope", tmp_path / "out.root", ["a.root"])
