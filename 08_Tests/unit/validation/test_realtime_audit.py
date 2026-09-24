from datetime import datetime, timedelta, timezone

import pytest

from ai_kiwoom_gateway.validation.realtime_audit import (
    audit_realtime_records,
    validate_runtime_plan,
)


def _record(endpoint: str, source_time: str, received_at: str, payload_hash: str):
    return {
        "source_endpoint": endpoint,
        "source_time_raw": source_time,
        "received_at": received_at,
        "payload_sha256": payload_hash,
    }


def test_runtime_audit_pass_candidate_requires_both_endpoint_progression() -> None:
    records = [
        _record("0B", "100000", "2026-09-24T10:00:01+09:00", "a" * 64),
        _record("0D", "100000", "2026-09-24T10:00:01+09:00", "b" * 64),
        _record("0B", "100001", "2026-09-24T10:00:02+09:00", "c" * 64),
        _record("0D", "100001", "2026-09-24T10:00:02+09:00", "d" * 64),
    ]
    result = audit_realtime_records(records, expected_endpoints=("0B", "0D"))
    assert result["status"] == "REALTIME_RUNTIME_AUDIT_PASS_CANDIDATE"
    assert result["direct_runtime_candidate"] is True
    assert result["direct_runtime_auto_promotion"] is False


def test_runtime_audit_rejects_future_source_time() -> None:
    records = [
        _record("0B", "100030", "2026-09-24T10:00:00+09:00", "a" * 64),
        _record("0B", "100031", "2026-09-24T10:00:01+09:00", "b" * 64),
    ]
    result = audit_realtime_records(
        records,
        expected_endpoints=("0B",),
        future_tolerance_sec=5,
    )
    assert result["status"] == "REALTIME_RUNTIME_AUDIT_FAIL"
    assert result["future_violations"] == 2


def test_runtime_audit_marks_missing_endpoint_inconclusive() -> None:
    records = [
        _record("0B", "100000", "2026-09-24T10:00:01+09:00", "a" * 64),
        _record("0B", "100001", "2026-09-24T10:00:02+09:00", "b" * 64),
    ]
    result = audit_realtime_records(records, expected_endpoints=("0B", "0D"))
    assert result["status"] == "REALTIME_RUNTIME_AUDIT_INCONCLUSIVE_MISSING_ENDPOINT"


@pytest.mark.parametrize(
    "frames,timeout,runtime",
    [(0, 10, 60), (501, 10, 60), (20, 1, 60), (20, 10, 4), (20, 10, 601)],
)
def test_runtime_plan_bounds(frames, timeout, runtime) -> None:
    with pytest.raises(ValueError):
        validate_runtime_plan(
            real_frames=frames,
            timeout_sec=timeout,
            max_runtime_sec=runtime,
        )
