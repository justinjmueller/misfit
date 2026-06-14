"""Command-line interface for the SBN data-quality analysis.

Subcommands
-----------
``validate-config``
    Load a configuration file and report what it contains.
``run``
    Run the full analysis on a per-event ntuple and write reports and plots.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from sbn_data_quality import __version__
from sbn_data_quality.analysis import AnalysisResult, run_analysis
from sbn_data_quality.config import DetectorConfig, load_detector_config
from sbn_data_quality.io import read_event_table
from sbn_data_quality.metadata.factory import build_metadata_source
from sbn_data_quality.metadata.models import RunMetadata
from sbn_data_quality.reporting import write_bad_runs_csv, write_summary_json

__all__ = ["build_parser", "main"]


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level argument parser.

    Returns
    -------
    argparse.ArgumentParser
        The configured parser with the ``validate-config`` and ``run``
        subcommands.
    """
    parser = argparse.ArgumentParser(
        prog="sbn-dq",
        description="Run-level data-quality analysis for SBND and ICARUS.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser(
        "validate-config", help="Validate a configuration file and summarise it."
    )
    validate.add_argument("--config", required=True, type=Path, help="Path to YAML config.")

    run = subparsers.add_parser("run", help="Run the analysis and write reports and plots.")
    run.add_argument("--config", required=True, type=Path, help="Path to YAML config.")
    run.add_argument(
        "--input", required=True, type=Path, help="Per-event ntuple (.root or .parquet)."
    )
    run.add_argument("--output-dir", required=True, type=Path, help="Directory for outputs.")
    run.add_argument(
        "--metadata-location",
        default=None,
        help="Override the metadata source location (path or DSN).",
    )
    run.add_argument(
        "--no-metadata",
        action="store_true",
        help="Skip whitelist construction even if the config defines a source.",
    )
    run.add_argument("--no-plots", action="store_true", help="Write reports only, no plots.")
    return parser


def _load_metadata(
    config: DetectorConfig,
    *,
    location: str | None,
    skip: bool,
) -> dict[int, RunMetadata] | None:
    """Load per-run metadata from the configured source, if any.

    Returns ``None`` when metadata is skipped or no source is configured.
    """
    if skip or config.metadata_source is None:
        return None
    source = build_metadata_source(config.metadata_source, location=location)
    return dict(source.fetch_all())


def _command_validate_config(args: argparse.Namespace) -> int:
    """Handle the ``validate-config`` subcommand."""
    config = load_detector_config(args.config)
    print(f"Configuration is valid: detector={config.detector} source={config.source}")
    print(f"  variables ({len(config.variables)}):")
    for variable in config.variables:
        print(f"    - {variable.name} [{variable.strategy.value}] <- {variable.column}")
    print(f"  min_events: {config.min_events}")
    print(f"  whitelist.min_duration_s: {config.whitelist.min_duration_s}")
    if config.metadata_source is not None:
        print(f"  metadata source: {config.metadata_source.kind}")
    return 0


def _command_run(args: argparse.Namespace) -> int:
    """Handle the ``run`` subcommand."""
    config = load_detector_config(args.config)

    events = read_event_table(
        args.input,
        tree=config.event_tree,
        required_columns=config.required_columns,
    )
    metadata = _load_metadata(config, location=args.metadata_location, skip=args.no_metadata)

    result = run_analysis(events, config, metadata=metadata)

    output_dir: Path = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    write_bad_runs_csv(result, output_dir / "bad_runs.csv")
    write_summary_json(result, output_dir / "summary.json")
    if not args.no_plots:
        _write_plots(result, output_dir)

    _print_run_summary(result)
    return 0


def _write_plots(result: AnalysisResult, output_dir: Path) -> None:
    """Write variation plots and the flagging-frequency plot."""
    from sbn_data_quality.plotting import (
        save_flagging_frequency_plot,
        save_variation_plot,
    )

    plot_dir = output_dir / "plots"
    plot_dir.mkdir(parents=True, exist_ok=True)
    for name, variable_result in result.per_variable.items():
        save_variation_plot(variable_result, plot_dir / f"{name}.pdf")
    save_flagging_frequency_plot(result, plot_dir / "flagging_frequency.pdf")


def _print_run_summary(result: AnalysisResult) -> None:
    """Print a short human-readable summary of the analysis."""
    flagged = result.flagged_runs()
    print(f"Analysed {len(result.run_metrics.runs)} runs for {result.config.detector}.")
    print(f"Whitelisted runs: {len(result.whitelist)}")
    print(f"Flagged runs: {len(flagged)}")
    for run, variables in flagged.items():
        print(f"  run {run}: {', '.join(sorted(variables))}")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line interface.

    Parameters
    ----------
    argv : sequence of str, optional
        Argument vector. Defaults to ``sys.argv[1:]``.

    Returns
    -------
    int
        Process exit code (0 on success).
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate-config":
        return _command_validate_config(args)
    if args.command == "run":
        return _command_run(args)
    parser.error(f"unknown command {args.command!r}")  # pragma: no cover
    return 2  # pragma: no cover


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
