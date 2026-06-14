"""Thin Python wrapper around the compiled ``extract_caf`` C++ tool.

The CAF reduction itself is implemented in C++ (``extraction/cpp/extract_caf.cc``)
because it depends on the sbnanaobj StandardRecord dictionary. This module only
builds and launches the command, so the rest of the pipeline can drive extraction
without embedding any ROOT dependency.
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path

__all__ = ["build_command", "run_extraction"]


def build_command(
    executable: str | Path,
    output: str | Path,
    inputs: Sequence[str | Path],
) -> list[str]:
    """Build the ``extract_caf`` command line.

    Parameters
    ----------
    executable : str or pathlib.Path
        Path to the compiled ``extract_caf`` binary.
    output : str or pathlib.Path
        Destination flat-ntuple ROOT file.
    inputs : sequence of str or pathlib.Path
        One or more input CAF files.

    Returns
    -------
    list of str
        The argument vector ``[executable, output, *inputs]``.

    Raises
    ------
    ValueError
        If no input files are given.
    """
    if not inputs:
        raise ValueError("at least one input CAF file is required")
    return [str(executable), str(output), *(str(path) for path in inputs)]


def run_extraction(
    executable: str | Path,
    output: str | Path,
    inputs: Sequence[str | Path],
    *,
    check: bool = True,
) -> subprocess.CompletedProcess[bytes]:
    """Run the ``extract_caf`` tool as a subprocess.

    Parameters
    ----------
    executable : str or pathlib.Path
        Path to the compiled ``extract_caf`` binary.
    output : str or pathlib.Path
        Destination flat-ntuple ROOT file.
    inputs : sequence of str or pathlib.Path
        One or more input CAF files.
    check : bool, optional
        If true, raise :class:`subprocess.CalledProcessError` on a non-zero exit.
        Defaults to True.

    Returns
    -------
    subprocess.CompletedProcess
        The completed process.

    Raises
    ------
    FileNotFoundError
        If ``executable`` does not exist.
    """
    executable_path = Path(executable)
    if not executable_path.exists():
        raise FileNotFoundError(
            f"extract_caf binary not found at {executable_path}; build it first "
            "(see extraction/README.md)"
        )
    command = build_command(executable_path, output, inputs)
    return subprocess.run(command, check=check)
