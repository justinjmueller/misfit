"""Whitelist evaluation: deciding which runs are good enough to use.

A run is "bad by default" and becomes good only by satisfying every criterion in
:class:`~sbn_data_quality.config.schema.WhitelistConfig`: a long-enough duration,
a valid physics (non-test) configuration, and all required DAQ components. This
reproduces the ICARUS ``isRunTagged`` policy in a detector-agnostic, testable form.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from sbn_data_quality.config.schema import WhitelistConfig
from sbn_data_quality.metadata.models import RunMetadata

__all__ = ["WhitelistDecision", "build_whitelist", "evaluate_run"]


@dataclass(frozen=True, slots=True)
class WhitelistDecision:
    """The outcome of evaluating one run against the whitelist criteria.

    Parameters
    ----------
    run : int
        DAQ run number.
    is_good : bool
        Whether the run satisfies every criterion.
    reasons : tuple of str
        Human-readable reasons the run was rejected. Empty when ``is_good`` is
        true.
    """

    run: int
    is_good: bool
    reasons: tuple[str, ...]


def evaluate_run(metadata: RunMetadata, config: WhitelistConfig) -> WhitelistDecision:
    """Evaluate a single run against the whitelist criteria.

    All criteria are checked so that every failing reason is reported, not just
    the first.

    Parameters
    ----------
    metadata : RunMetadata
        The run's metadata.
    config : WhitelistConfig
        The whitelist criteria.

    Returns
    -------
    WhitelistDecision
        Whether the run is good and, if not, why.
    """
    reasons: list[str] = []

    duration = metadata.duration_s
    if duration is None:
        reasons.append("missing or invalid start/end time")
    elif duration < config.min_duration_s:
        reasons.append(
            f"duration {duration:.0f} s shorter than required {config.min_duration_s:.0f} s"
        )

    config_name = metadata.config_name
    if config.require_physics:
        if config_name is None:
            reasons.append("configuration name unknown; cannot confirm physics run")
        elif "physics" not in config_name.lower():
            reasons.append(f"configuration {config_name!r} is not a physics configuration")

    if config.exclude_test_configs and config_name is not None and "test" in config_name.lower():
        reasons.append(f"configuration {config_name!r} is a test configuration")

    for component, required in config.required_components.items():
        present = metadata.components.get(component)
        if present is None:
            reasons.append(f"component count for {component!r} unknown")
        elif present != required:
            reasons.append(f"{component!r} components {present} do not match required {required}")

    return WhitelistDecision(run=metadata.run, is_good=not reasons, reasons=tuple(reasons))


def build_whitelist(metadata: Iterable[RunMetadata], config: WhitelistConfig) -> set[int]:
    """Return the set of run numbers that satisfy the whitelist criteria.

    Parameters
    ----------
    metadata : iterable of RunMetadata
        Metadata for the runs to evaluate.
    config : WhitelistConfig
        The whitelist criteria.

    Returns
    -------
    set of int
        Run numbers deemed good.
    """
    return {item.run for item in metadata if evaluate_run(item, config).is_good}
