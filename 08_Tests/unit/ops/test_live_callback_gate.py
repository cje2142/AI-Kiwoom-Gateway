from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "10_Ops" / "scripts"
DOC = ROOT / "01_Docs" / "MARKET_EVENT_CLASSIFICATION_v0.1.md"


def _read_script() -> str:
    return (SCRIPTS / "validate_live_callback.ps1").read_text(
        encoding="utf-8-sig"
    )


def test_live_callback_gate_requires_ready_production_registration() -> None:
    source = _read_script()
    assert '[string]$status.overall -eq "READY"' in source
    assert '[string]$status.adapter.server_type -eq "PRODUCTION"' in source
    assert "[bool]$status.adapter.realtime_registered" in source
    assert "$status.safety.execution_enabled -eq $false" in source
    assert "$status.safety.orders_authorized -eq $false" in source


def test_live_callback_gate_uses_fresh_sequence_boundary() -> None:
    source = _read_script()
    assert "$baselineSequence = [long]$cursor.latest_sequence" in source
    assert "$currentSequence = $baselineSequence" in source
    assert "$currentSequence -gt $baselineSequence" in source

def test_live_callback_gate_requires_both_callback_types() -> None:
    source = _read_script()
    assert "$tradeCount -gt 0" in source
    assert "$orderbookCount -gt 0" in source
    assert '"PARTIAL_CALLBACK_TYPES"' in source
    assert '"NO_CALLBACK_OBSERVED"' in source


def test_live_callback_gate_fails_closed_on_collection_gaps() -> None:
    source = _read_script()
    assert "$delta.overflow_detected" in source
    assert "$delta.truncated" in source
    assert '"EVENT_BUFFER_OVERFLOW"' in source
    assert '"EVENT_COLLECTION_INCOMPLETE"' in source


def test_live_callback_gate_does_not_infer_market_failure() -> None:
    source = _read_script()
    assert "market_activity_inferred = $false" in source
    assert "no_callback_means_system_failure = $false" in source
    assert "raw_payload_persisted = $false" in source
    assert "execution_used = $false" in source


def test_market_event_policy_keeps_no_callback_non_authoritative() -> None:
    doc = DOC.read_text(encoding="utf-8-sig")
    assert "No realtime callback alone is not sufficient evidence of system failure." in doc
    assert "UNKNOWN_REVIEW_REQUIRED" in doc
    assert "wall-clock guess" in doc
    assert "No speculative inference is permitted." in doc
