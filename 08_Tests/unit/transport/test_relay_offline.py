from __future__ import annotations

from datetime import datetime, timezone
import pytest

from ai_kiwoom_gateway.transport.relay_offline import OfflineRelayStore


def snapshot(now: float) -> dict:
    return {
        "schema_version": "0.1",
        "generated_at_utc": datetime.fromtimestamp(now, tz=timezone.utc).isoformat(),
        "remote_safe": True,
        "transport_configured": False,
        "external_listener_enabled": False,
        "mode": "READ_ONLY",
        "overall": "READY",
        "reason_codes": [],
        "gateway": {}, "realtime": {}, "signals": {},
        "resources": {}, "runtime_health": {},
        "policy": {"execution_enabled": False, "orders_authorized": False},
        "privacy": {
            "secret_values_included": False,
            "credential_presence_included": False,
            "account_identifiers_included": False,
            "process_ids_included": False,
            "local_paths_included": False,
            "machine_identifier_included": False,
            "raw_market_payload_included": False,
        },
    }


def test_store_hash_duplicate_and_latest_state() -> None:
    now = 100000.0
    relay = OfflineRelayStore(ttl_sec=60)
    first = relay.publish(snapshot(now), now)
    assert first.verdict == "STORED"
    assert len(first.sha256) == 64
    duplicate = relay.publish(snapshot(now), now + 1)
    assert duplicate.verdict == "NOOP"
    assert duplicate.reason_code == "DUPLICATE"
    assert relay.get_latest(now + 2)["overall"] == "READY"


def test_ttl_expires_state() -> None:
    now = 100000.0
    relay = OfflineRelayStore(ttl_sec=10)
    relay.publish(snapshot(now), now)
    assert relay.get_latest(now + 11) is None


def test_stale_and_forbidden_payloads_are_rejected() -> None:
    now = 100000.0
    relay = OfflineRelayStore()
    with pytest.raises(ValueError, match="STALE_OR_FUTURE_PAYLOAD"):
        relay.publish(snapshot(now - 400), now, max_age_sec=300)
    payload = snapshot(now)
    payload["privacy"]["raw_market_payload_included"] = True
    with pytest.raises(ValueError, match="FORBIDDEN_PRIVACY_FLAG"):
        relay.publish(payload, now)


def test_execution_or_order_capability_is_rejected() -> None:
    now = 100000.0
    relay = OfflineRelayStore()
    payload = snapshot(now)
    payload["policy"]["execution_enabled"] = True
    with pytest.raises(ValueError, match="EXECUTION_ORDER_BLOCK_REQUIRED"):
        relay.publish(payload, now)


def test_unavailable_relay_is_isolated_and_retry_bounded() -> None:
    now = 100000.0
    relay = OfflineRelayStore(max_retries=2)
    relay.available = False
    result = relay.publish_with_retry(snapshot(now), now)
    assert result.verdict == "SKIPPED"
    assert result.reason_code == "RELAY_UNAVAILABLE"
    assert relay.latest is None
    assert len(relay.audits) == 3


def test_audit_contains_metadata_not_payload_body() -> None:
    now = 100000.0
    relay = OfflineRelayStore()
    audit = relay.publish(snapshot(now), now)
    assert set(audit.__dict__) == {
        "timestamp_utc", "verdict", "byte_count", "sha256", "reason_code"
    }


def test_module_has_no_network_client_imports() -> None:
    import inspect
    import ai_kiwoom_gateway.transport.relay_offline as module
    source = inspect.getsource(module)
    for token in ("requests", "httpx", "socket", "urllib"):
        assert token not in source
