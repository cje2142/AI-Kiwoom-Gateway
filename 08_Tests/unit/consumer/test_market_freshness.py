from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from ai_kiwoom_gateway.consumer.market_freshness import (
    MAX_MARKET_DATA_AGE_SECONDS,
    assess_market_snapshot,
    assess_timestamp,
    validate_max_age_seconds,
)

NOW = datetime(2026, 10, 29, 3, 0, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("age", "expected"),
    [(299.999, True), (300.0, True), (300.001, False)],
)
def test_timestamp_freshness_boundary_is_inclusive_at_300_seconds(age, expected):
    stamp = (NOW - timedelta(seconds=age)).isoformat()
    result = assess_timestamp(stamp, now=NOW)
    assert result.fresh is expected
    assert result.reason_code == ("FRESH" if expected else "SNAPSHOT_STALE")
    assert MAX_MARKET_DATA_AGE_SECONDS == 300.0


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        (None, "TIMESTAMP_MISSING"),
        ("", "TIMESTAMP_MISSING"),
        ("not-a-timestamp", "TIMESTAMP_INVALID"),
        ("2026-10-29T03:00:00", "TIMESTAMP_NAIVE"),
        ((NOW + timedelta(seconds=1)).isoformat(), "TIMESTAMP_FUTURE"),
        ((NOW - timedelta(seconds=301)).isoformat(), "SNAPSHOT_STALE"),
    ],
)
def test_timestamp_assessment_fails_closed_for_bad_or_out_of_window_values(value, reason):
    result = assess_timestamp(value, now=NOW)
    assert result.fresh is False
    assert result.reason_code == reason


@pytest.mark.parametrize("age", [301, 600, float("nan"), float("inf"), 0, -1])
def test_max_age_validator_rejects_invalid_or_over_ceiling_values(age):
    with pytest.raises(ValueError, match="<= 300 seconds"):
        validate_max_age_seconds(age)


def test_max_age_validator_accepts_exact_300_seconds():
    assert validate_max_age_seconds(300) == 300.0


def _component(source_time: str | None, received_at: str, status: str = "PARTIAL") -> dict:
    return {
        "status": status,
        "source_endpoint": "synthetic",
        "source_time": source_time,
        "received_at": received_at,
        "timestamp_basis": "SOURCE_TIME" if source_time else "RECEIVED_AT_ONLY",
    }


def test_snapshot_is_stale_when_any_present_component_is_over_300_seconds():
    snapshot = {
        "snapshot_time": (NOW - timedelta(seconds=1)).isoformat(),
        "component_status": {
            "program_flow": _component(
                (NOW - timedelta(seconds=301)).isoformat(),
                (NOW - timedelta(seconds=1)).isoformat(),
            ),
            "primary_market_index": {"status": "MISSING"},
            "breadth": {"status": "MISSING"},
            "investor_flow": {"status": "MISSING"},
        },
    }
    result = assess_market_snapshot(snapshot, now=NOW)
    assert result["status"] == "STALE"
    assert result["reason_code"] == "COMPONENT_TIMESTAMP_STALE"
    assert result["decision_eligible"] is False


def test_receipt_time_only_snapshot_is_visible_but_not_decision_eligible():
    received = (NOW - timedelta(seconds=1)).isoformat()
    snapshot = {
        "snapshot_time": received,
        "component_status": {
            "program_flow": {"status": "MISSING"},
            "primary_market_index": _component(None, received),
            "breadth": _component(None, received),
            "investor_flow": {"status": "MISSING"},
        },
    }
    result = assess_market_snapshot(snapshot, now=NOW)
    assert result["status"] == "UNVERIFIED"
    assert result["reason_code"] == "SOURCE_TIMESTAMP_UNAVAILABLE"
    assert result["decision_eligible"] is False


def test_fresh_source_timestamps_make_complete_snapshot_decision_eligible():
    stamp = (NOW - timedelta(seconds=10)).isoformat()
    snapshot = {
        "snapshot_time": stamp,
        "data_quality": {"market_snapshot_completeness": "COMPLETE"},
        "component_status": {
            "program_flow": _component(stamp, stamp, "VERIFIED"),
            "primary_market_index": _component(stamp, stamp, "VERIFIED"),
            "breadth": _component(stamp, stamp, "VERIFIED"),
            "investor_flow": _component(stamp, stamp, "VERIFIED"),
        },
    }
    result = assess_market_snapshot(snapshot, now=NOW)
    assert result["status"] == "FRESH"
    assert result["decision_eligible"] is True


def test_fresh_but_partial_snapshot_is_not_decision_eligible():
    stamp = (NOW - timedelta(seconds=10)).isoformat()
    snapshot = {
        "snapshot_time": stamp,
        "data_quality": {"market_snapshot_completeness": "PARTIAL"},
        "component_status": {
            "program_flow": _component(stamp, stamp),
            "primary_market_index": {"status": "MISSING"},
            "breadth": {"status": "MISSING"},
            "investor_flow": {"status": "MISSING"},
        },
    }
    result = assess_market_snapshot(snapshot, now=NOW)
    assert result["status"] == "PARTIAL"
    assert result["reason_code"] == "SNAPSHOT_PARTIAL"
    assert result["decision_eligible"] is False


_RUNNER_PATH = (
    Path(__file__).resolve().parents[3]
    / "09_Validation"
    / "tools"
    / "run_consumer_api.py"
)
_RUNNER_SPEC = importlib.util.spec_from_file_location(
    "issue22_test_consumer_runner", _RUNNER_PATH
)
assert _RUNNER_SPEC is not None and _RUNNER_SPEC.loader is not None
_runner = importlib.util.module_from_spec(_RUNNER_SPEC)
sys.modules[_RUNNER_SPEC.name] = _runner
_RUNNER_SPEC.loader.exec_module(_runner)


@pytest.mark.parametrize("age", ["301", "600", "nan", "inf", "0", "-1"])
def test_consumer_runner_cli_rejects_invalid_max_age_before_runtime(
    monkeypatch, age
):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_consumer_api.py",
            "--market-capture-db",
            "synthetic-not-opened.sqlite3",
            "--market-capture-max-age-sec",
            age,
            "--market-capture-start-after-sequence",
            "0",
        ],
    )
    with pytest.raises(SystemExit, match="finite, positive, and <= 300 seconds"):
        _runner.main()


def test_consumer_runner_cli_accepts_300_without_opening_db_or_starting_server(
    monkeypatch,
):
    class _NoOpPoller:
        def __init__(self, *args, **kwargs):
            pass

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_consumer_api.py",
            "--market-capture-db",
            "synthetic-not-opened.sqlite3",
            "--market-capture-max-age-sec",
            "300",
            "--market-capture-start-after-sequence",
            "0",
        ],
    )
    monkeypatch.setattr(_runner, "SQLiteMarketCapturePoller", _NoOpPoller)
    monkeypatch.setattr(_runner.uvicorn, "run", lambda *args, **kwargs: None)
    assert _runner.main() == 0


def test_complete_snapshot_with_partial_component_quality_is_not_decision_eligible():
    stamp = (NOW - timedelta(seconds=10)).isoformat()
    snapshot = {
        "snapshot_time": stamp,
        "data_quality": {"market_snapshot_completeness": "COMPLETE"},
        "component_status": {
            "program_flow": _component(stamp, stamp, "PARTIAL"),
            "primary_market_index": _component(stamp, stamp, "VERIFIED"),
            "breadth": _component(stamp, stamp, "VERIFIED"),
            "investor_flow": _component(stamp, stamp, "VERIFIED"),
        },
    }
    result = assess_market_snapshot(snapshot, now=NOW)
    assert result["status"] == "UNVERIFIED"
    assert result["reason_code"] == "COMPONENT_QUALITY_NOT_VERIFIED"
    assert result["decision_eligible"] is False
