"""Reading flat per-event ntuples produced by the extraction stage.

The extraction stage writes a flat ROOT TTree (one entry per event, scalar
branches only). This module loads selected branches into a :class:`pandas.DataFrame`
using uproot, so no ROOT installation is required downstream. Parquet files are
also supported for environments that prefer a columnar format.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

import pandas as pd
import uproot

try:
    import pyarrow  # noqa: F401
    _PARQUET_AVAILABLE = True
except ImportError:
    _PARQUET_AVAILABLE = False

__all__ = ["read_event_table", "read_parquet_event_table", "read_root_event_table"]


def _check_required(frame: pd.DataFrame, required: Sequence[str]) -> None:
    """Raise :class:`KeyError` if any required column is missing from ``frame``.

    Parameters
    ----------
    frame : pandas.DataFrame
        The loaded table.
    required : sequence of str
        Columns that must be present.
    """
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise KeyError(f"event table is missing required columns: {missing}")


def read_root_event_table(
    path: str | Path,
    *,
    tree: str = "data_validation_tree",
    columns: Iterable[str] | None = None,
    required_columns: Sequence[str] = (),
) -> pd.DataFrame:
    """Read a flat per-event TTree from a ROOT file into a DataFrame.

    Parameters
    ----------
    path : str or pathlib.Path
        Path to the ROOT file.
    tree : str, optional
        Name of the TTree to read. Defaults to ``"data_validation_tree"``.
    columns : iterable of str, optional
        Branches to read. If ``None``, all branches are read.
    required_columns : sequence of str, optional
        Columns that must be present after loading; a :class:`KeyError` is raised
        otherwise. Defaults to an empty sequence.

    Returns
    -------
    pandas.DataFrame
        The per-event table.

    Raises
    ------
    KeyError
        If ``tree`` is absent from the file or a required column is missing.
    """
    column_list = list(columns) if columns is not None else None
    with uproot.open(path) as handle:
        if tree not in handle:
            available = [key.split(";")[0] for key in handle.keys()]
            raise KeyError(f"tree {tree!r} not found in {path}; available: {available}")
        ttree = handle[tree]
        # Read as a dict of NumPy arrays (the tree is flat: scalar branches only)
        # and assemble the DataFrame ourselves to avoid backend-dependent behaviour.
        arrays = ttree.arrays(expressions=column_list, library="np")
    # ``arrays`` is a structured ndarray (or mapping) of 1-D branch columns;
    # pandas builds a DataFrame from either form directly.
    frame = pd.DataFrame(arrays)
    _check_required(frame, required_columns)
    return frame


def read_parquet_event_table(
    path: str | Path,
    *,
    columns: Iterable[str] | None = None,
    required_columns: Sequence[str] = (),
) -> pd.DataFrame:
    """Read a flat per-event table from a Parquet file into a DataFrame.

    Parameters
    ----------
    path : str or pathlib.Path
        Path to the Parquet file.
    columns : iterable of str, optional
        Columns to read. If ``None``, all columns are read.
    required_columns : sequence of str, optional
        Columns that must be present after loading. Defaults to an empty sequence.

    Returns
    -------
    pandas.DataFrame
        The per-event table.

    Raises
    ------
    KeyError
        If a required column is missing.
    """
    if not _PARQUET_AVAILABLE:
        raise ImportError(
            "pyarrow is required for Parquet support: pip install 'sbn-data-quality[parquet]'"
        )
    column_list = list(columns) if columns is not None else None
    frame = pd.read_parquet(path, columns=column_list)
    _check_required(frame, required_columns)
    return frame


def read_event_table(
    path: str | Path,
    *,
    tree: str = "data_validation_tree",
    columns: Iterable[str] | None = None,
    required_columns: Sequence[str] = (),
) -> pd.DataFrame:
    """Read a flat per-event table, dispatching on the file extension.

    ``.root`` files are read with uproot; ``.parquet`` files with pandas.

    Parameters
    ----------
    path : str or pathlib.Path
        Path to the input file.
    tree : str, optional
        TTree name, used only for ROOT inputs. Defaults to
        ``"data_validation_tree"``.
    columns : iterable of str, optional
        Columns to read. If ``None``, all columns are read.
    required_columns : sequence of str, optional
        Columns that must be present after loading. Defaults to an empty sequence.

    Returns
    -------
    pandas.DataFrame
        The per-event table.

    Raises
    ------
    ValueError
        If the file extension is not recognised.
    """
    suffix = Path(path).suffix.lower()
    if suffix == ".root":
        return read_root_event_table(
            path, tree=tree, columns=columns, required_columns=required_columns
        )
    if suffix in {".parquet", ".pq"}:
        return read_parquet_event_table(path, columns=columns, required_columns=required_columns)
    raise ValueError(f"unsupported event-table extension {suffix!r}; expected .root or .parquet")
