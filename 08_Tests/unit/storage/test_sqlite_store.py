from datetime import datetime, timezone
from hashlib import sha256

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


@pytest.mark.parametrize("market", ["KOSPI", "KOSDAQ"])
def test_insert_raw_capture_round_trips_market_and_payload(tmp_path, market: str) -> None:
    db_path = tmp_path / "raw-capture.sqlite3"
    store = SQLiteStore.open(db_path)
    now = datetime.now(timezone.utc)
    payload = b'{"market":"test","value":123}'

    try:
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")
        store.create_session(
            session_id="session-1",
            gateway_version="test",
            config_hash="test-config",
            host_instance_id="test-host",
            started_at=now,
        )
        capture = PendingRawCapture(
            capture_id=f"capture-{market.lower()}",
            session_id="session-1",
            collector_id="collector-1",
            collector_sequence=1,
            source="KIWOOM",
            source_channel="KIWOOM_REST",
            source_endpoint="ka20001",
            transport="REST",
            capture_type="RAW_REST_RESPONSE",
            asset_class="KOREAN_EQUITY",
            market=market,
            symbol=None,
            request_id=f"request-{market.lower()}",
            subscription_id=None,
            source_time_raw=None,
            source_time=None,
            source_time_quality="MISSING",
            received_at=now,
            capture_completed_at=now,
            capture_fidelity="WIRE_EXACT",
            request_context={"mrkt_tp": "0" if market == "KOSPI" else "1"},
            payload_encoding="UTF8_TEXT",
            payload_raw=payload,
            payload_sha256=sha256(payload).hexdigest(),
            payload_size_bytes=len(payload),
            transport_status="HTTP_200",
            validation={},
            metadata={},
        )

        store.insert_raw_capture(capture, store_sequence=1)

        row = store.fetch_raw_capture(capture.capture_id)
        assert row is not None
        assert row["market"] == market
        assert row["payload_raw"] == payload
        assert row["payload_sha256"] == sha256(payload).hexdigest()
        assert row["payload_size_bytes"] == len(payload)
    finally:
        store.close()
