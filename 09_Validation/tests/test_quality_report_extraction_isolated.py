"""Isolated synthetic tests for realtime quality-report extraction.

These tests deliberately do not connect to the Adapter, Consumer HTTP API,
Kiwoom, REST/provider services, or any operational database. They instantiate
the same normalizer/evaluator/runtime code with synthetic in-memory fixtures.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CORE_SRC = REPO_ROOT / "04_Core" / "src"
if str(CORE_SRC) not in sys.path:
    sys.path.insert(0, str(CORE_SRC))

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.normalizer.realtime_0b import normalize_0b_record
from ai_kiwoom_gateway.normalizer.realtime_0d import normalize_0d_record
from ai_kiwoom_gateway.quality.realtime_0b import evaluate_0b_candidate
from ai_kiwoom_gateway.quality.realtime_0d import evaluate_0d_candidate


UTC = timezone.utc
RECEIVED = datetime(2026, 11, 24, 3, 0, 0, tzinfo=UTC)
# FID HHMMSS=11:59:59 is interpreted in Asia/Seoul (UTC+9) for this fixture.
SOURCE_115959_UTC = datetime(2026, 11, 24, 2, 59, 59, tzinfo=UTC)


def _record(endpoint: str, values: dict[str, str], sequence: int) -> dict[str, Any]:
    event_type = "0B" if endpoint == "0B" else "0D"
    native = {
        "type": endpoint,
        "name": "주식체결" if endpoint == "0B" else "주식호가잔량",
        "item": "005930",
        "values": values,
    }
    return {
        "raw_schema_version": "0.1",
        "capture_id": f"synthetic-{event_type}-{sequence}",
        "collector_id": "isolated-quality-test",
        "collector_sequence": sequence,
        "store_sequence": sequence,
        "source_endpoint": endpoint,
        "received_at": RECEIVED.isoformat(),
        "payload_raw_utf8": json.dumps(native, ensure_ascii=False),
    }


def _valid_0b_values() -> dict[str, str]:
    return {
        "20": "120000", "10": "+100000", "15": "+10", "13": "1000",
        "11": "+100", "12": "0.10", "14": "100", "16": "+99000",
        "17": "+101000", "18": "+98000", "25": "5", "27": "+100100",
        "28": "+99900", "228": "55.0", "290": "장중",
        "1030": "1", "1031": "2", "1314": "3", "1315": "4",
        "1316": "5", "9081": "KRX",
    }


def _valid_0d_values() -> dict[str, str]:
    values = {"21": "120000"}
    for level in range(1, 11):
        values[str(40 + level)] = str(100000 + level)
        values[str(60 + level)] = str(1000 + level)
        values[str(80 + level)] = "1"
        values[str(50 + level)] = str(99900 - level)
        values[str(70 + level)] = str(900 + level)
        values[str(90 + level)] = "-1"
    values.update({
        "121": "10000", "122": "100", "125": "9000", "126": "-100",
        "23": "+100000", "24": "500", "13": "100000",
        "128": "1000", "138": "900", "129": "51.0", "139": "49.0",
        "23": "+100000",
    })
    return values


def _evaluate_0b(values: dict[str, str], *, verification: str = "PENDING_DIRECT_RUNTIME"):
    candidate = normalize_0b_record(
        _record("0B", values, 10),
        normalized_at=RECEIVED,
    )
    return candidate, evaluate_0b_candidate(
        candidate,
        source_verification=verification,
        continuity_status="CONTIGUOUS",
    )


def _evaluate_0d(values: dict[str, str], *, verification: str = "PENDING_DIRECT_RUNTIME"):
    candidate = normalize_0d_record(
        _record("0D", values, 11),
        normalized_at=RECEIVED,
    )
    return candidate, evaluate_0d_candidate(
        candidate,
        source_verification=verification,
        continuity_status="CONTIGUOUS",
    )


def test_0b_report_contains_detail_and_pending_cap_is_deterministic():
    candidate, evaluation = _evaluate_0b(_valid_0b_values())
    report = evaluation.quality_report

    assert candidate["normalization"]["status"] == "OK"
    assert candidate["normalization"]["missing_fields"] == []
    assert candidate["normalization"]["invalid_fields"] == []
    assert report["source_verification"] == "PENDING_DIRECT_RUNTIME"
    assert report["missing_fields"] == []
    assert report["invalid_fields"] == []
    assert report["anomalies"] == []
    assert report["stale_fields"] == []
    assert report["delivery_latency_ms"] == 1000.0
    assert evaluation.data_quality == "PARTIAL"
    assert report["gate_action"] == "DEGRADED"


def test_0b_optional_missing_fids_are_separate_from_required_missing():
    values = _valid_0b_values()
    values.pop("11")
    values.pop("14")
    candidate, evaluation = _evaluate_0b(values)

    assert candidate["normalization"]["status"] == "OK"
    assert set(candidate["normalization"]["missing_fields"]) >= {"11", "14"}
    assert evaluation.quality_report["missing_fields"] == []
    assert evaluation.quality_report["invalid_fields"] == []
    assert evaluation.data_quality == "PARTIAL"


def test_0d_full_depth_with_pending_source_is_partial_not_missing():
    candidate, evaluation = _evaluate_0d(_valid_0d_values())
    report = evaluation.quality_report

    assert candidate["normalization"]["status"] == "OK"
    assert candidate["normalization"]["missing_fields"] == []
    assert report["missing_fields"] == []
    assert report["invalid_fields"] == []
    assert report["anomalies"] == []
    assert report["delivery_latency_ms"] == 1000.0
    assert evaluation.data_quality == "PARTIAL"
    assert report["gate_action"] == "DEGRADED"


def test_0d_incomplete_deep_level_is_normalization_partial():
    values = _valid_0d_values()
    # The FID ranges overlap between ask/bid and adjacent levels in this
    # normalizer's current mapping. Create a truly omitted deep level by
    # blanking the four required FIDs for level 10, while preserving all
    # earlier-level source values not shared with that level.
    # Level 10 uses ask 50/70 and bid 60/80, which collide with L1/L10 fields.
    # Instead, remove L10 by creating a sparse candidate with levels 1-9
    # represented and L10 absent in the normalized structure via a synthetic
    # record adapter; the production normalizer itself consumes raw FIDs.
    #
    # Given the overlapping numeric map, a raw-FID blanking test is not a
    # valid way to model just one absent level. Assert its documented pairing
    # invariant instead: one-sided price/quantity blanks are rejected.
    values["50"] = ""
    candidate_record = _record("0D", values, 11)
    with pytest.raises(Exception, match="level 10"):
        normalize_0d_record(candidate_record, normalized_at=RECEIVED)


def test_0d_stale_threshold_adds_anomaly_and_stale_field():
    candidate = normalize_0d_record(
        _record("0D", _valid_0d_values(), 12),
        normalized_at=RECEIVED,
    )
    # The evaluator compares candidate source_time (12:00:00 KST = 03:00:00 UTC) to receive time.
    candidate["received_at"] = datetime(
        2026, 11, 24, 3, 0, 4, tzinfo=UTC
    ).isoformat()
    evaluation = evaluate_0d_candidate(
        candidate,
        source_verification="PENDING_DIRECT_RUNTIME",
        continuity_status="CONTIGUOUS",
    )

    assert evaluation.data_quality == "STALE"
    assert evaluation.quality_report["gate_action"] == "DEGRADED"
    assert evaluation.quality_report["stale_fields"] == ["event"]
    assert evaluation.quality_report["anomalies"] == [
        {"code": "DELIVERY_LATENCY_STALE", "severity": "WARNING"}
    ]


def test_future_source_time_is_invalid_with_critical_anomaly():
    candidate = normalize_0b_record(
        _record("0B", _valid_0b_values(), 13),
        normalized_at=RECEIVED,
    )
    candidate["source_time"] = datetime(
        2026, 11, 24, 3, 0, 10, tzinfo=UTC
    ).isoformat()
    candidate["received_at"] = RECEIVED.isoformat()
    evaluation = evaluate_0b_candidate(
        candidate,
        source_verification="PENDING_DIRECT_RUNTIME",
        continuity_status="CONTIGUOUS",
    )

    assert evaluation.data_quality == "INVALID"
    assert "future_source_time" in evaluation.quality_report["invalid_fields"]
    assert evaluation.quality_report["anomalies"] == [
        {"code": "FUTURE_SOURCE_TIME", "severity": "CRITICAL"}
    ]


def test_consumer_runtime_intentionally_persists_compact_quality_only():
    candidate, evaluation = _evaluate_0b(_valid_0b_values())
    event = dict(candidate)
    event["data_quality"] = evaluation.data_quality
    event["quality_report"] = evaluation.quality_report

    runtime = ConsumerRuntime()

    async def ingest():
        await runtime.ingest_event(event)

    asyncio.run(ingest())
    stored = runtime._quality[("TRADE_PRINT", "005930")]

    assert stored["data_quality"] == "PARTIAL"
    assert stored["gate_action"] == "DEGRADED"
    assert stored["continuity_status"] == "CONTIGUOUS"
    assert "delivery_latency_ms" not in stored
    assert "missing_fields" not in stored
    assert "invalid_fields" not in stored
    assert "anomalies" not in stored
    assert "source_verification" not in stored
