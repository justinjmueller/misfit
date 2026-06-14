"""Tests for whitelist evaluation."""

from __future__ import annotations

from sbn_data_quality.config.schema import WhitelistConfig
from sbn_data_quality.metadata.models import RunMetadata
from sbn_data_quality.metadata.whitelist import (
    build_whitelist,
    evaluate_run,
)

GOOD = RunMetadata(
    run=100,
    start=0,
    end=3600,
    config_name="Physics_General_Majority",
    components={"tpc": 96, "pmt": 24},
)
CONFIG = WhitelistConfig(
    min_duration_s=1800.0,
    require_physics=True,
    exclude_test_configs=True,
    required_components={"tpc": 96, "pmt": 24},
)


def test_good_run_passes() -> None:
    decision = evaluate_run(GOOD, CONFIG)
    assert decision.is_good
    assert decision.reasons == ()


def test_short_run_rejected() -> None:
    short = RunMetadata(run=1, start=0, end=600, config_name="Physics")
    decision = evaluate_run(short, WhitelistConfig(min_duration_s=1800.0))
    assert not decision.is_good
    assert any("shorter than" in reason for reason in decision.reasons)


def test_missing_times_rejected() -> None:
    decision = evaluate_run(RunMetadata(run=1, start=None, end=None, config_name="Physics"), CONFIG)
    assert not decision.is_good
    assert any("start/end" in reason for reason in decision.reasons)


def test_non_physics_rejected() -> None:
    run = RunMetadata(run=1, start=0, end=3600, config_name="calibration")
    decision = evaluate_run(run, WhitelistConfig(require_physics=True))
    assert not decision.is_good
    assert any("not a physics" in reason for reason in decision.reasons)


def test_test_config_rejected() -> None:
    run = RunMetadata(run=1, start=0, end=3600, config_name="Physics_DAQTest")
    decision = evaluate_run(run, WhitelistConfig(exclude_test_configs=True))
    assert not decision.is_good
    assert any("test configuration" in reason for reason in decision.reasons)


def test_wrong_component_count_rejected() -> None:
    run = RunMetadata(run=1, start=0, end=3600, config_name="Physics", components={"tpc": 48})
    decision = evaluate_run(run, WhitelistConfig(required_components={"tpc": 96}))
    assert not decision.is_good
    assert any("do not match required" in reason for reason in decision.reasons)


def test_missing_component_rejected() -> None:
    run = RunMetadata(run=1, start=0, end=3600, config_name="Physics", components={})
    decision = evaluate_run(run, WhitelistConfig(required_components={"tpc": 96}))
    assert not decision.is_good
    assert any("unknown" in reason for reason in decision.reasons)


def test_all_reasons_collected() -> None:
    bad = RunMetadata(run=1, start=0, end=10, config_name="calib_test", components={})
    decision = evaluate_run(bad, CONFIG)
    # short, non-physics, test, and two missing components -> at least 4 reasons.
    assert len(decision.reasons) >= 4


def test_build_whitelist_returns_only_good_runs() -> None:
    runs = [
        GOOD,
        RunMetadata(run=2, start=0, end=100, config_name="Physics"),  # too short
        RunMetadata(
            run=3, start=0, end=3600, config_name="Physics", components={"tpc": 96, "pmt": 24}
        ),
    ]
    assert build_whitelist(runs, CONFIG) == {100, 3}
