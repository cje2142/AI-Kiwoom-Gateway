from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.auth.runtime_factory import create_rest_auth_runtime
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest, EndpointSpec
from ai_kiwoom_gateway.config.models import RestAuthConfig
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


class FakeSecrets:
    def __init__(self) -> None:
        self.read_count = 0

    def get_app_key(self) -> str:
        self.read_count += 1
        return "offline-app-key"

    def get_app_secret(self) -> str:
        self.read_count += 1
        return "offline-app-secret"


class CaptureWriter:
    def __init__(self) -> None:
        self.captures = []

    async def submit(self, capture):
        self.captures.append(capture)
        return type("Ack", (), {"status": "PERSISTED", "capture_id": capture.capture_id})()


@pytest.mark.asyncio
async def test_auth_runtime_wires_to_rest_collector_offline() -> None:
    transport = FakeRestTransport()
    transport.enqueue_response(
        body_bytes=json.dumps({
            "expires_dt": "20271231120000",
            "token_type": "Bearer",
            "token": "offline-fake-token",
            "return_code": 0,
            "return_msg": "success",
        }).encode("utf-8")
    )
    raw_payload = b'{"offline":"collector-response"}'
    transport.enqueue_response(http_status=200, body_bytes=raw_payload)

    secrets = FakeSecrets()
    auth_runtime = create_rest_auth_runtime(
        base_url="https://mockapi.kiwoom.com",
        config=RestAuthConfig(
            token_path="/oauth2/token",
            refresh_safety_margin_sec=60,
        ),
        secrets=secrets,
        transport=transport,
        timeout_sec=3.0,
    )

    writer = CaptureWriter()
    endpoint = EndpointSpec(
        source_endpoint="test_endpoint",
        api_id="test-api-id",
        http_path="/test/read-only",
        http_method="POST",
        enabled=True,
        read_only=True,
        verification="TEST_ONLY",
        request_context_allowlist=("market",),
        asset_class="TEST",
        market="TEST",
    )
    collector = BaseRestCollector(
        base_url="https://mockapi.kiwoom.com",
        collector_id="offline-test-collector",
        session_id="offline-test-session",
        timeout_sec=3.0,
        token_manager=auth_runtime.token_manager,
        transport=auth_runtime.transport,
        storage_writer=writer,
        endpoint_resolver=lambda endpoint_name, execution_enabled: endpoint,
        execution_enabled=False,
    )
    request = CollectorRequest(
        request_id="offline-collector-request",
        source_endpoint="test_endpoint",
        capture_reason="OFFLINE_INTEGRATION_TEST",
        request_context={"market": "TEST"},
        body={"market": "TEST"},
        created_at=datetime.now(timezone.utc),
        symbol=None,
    )

    ack = await collector.collect(request)

    assert getattr(ack, "status") == "PERSISTED"
    assert len(transport.requests) == 2
    auth_request, collector_request = transport.requests
    assert auth_request.url == "https://mockapi.kiwoom.com/oauth2/token"
    assert collector_request.url == "https://mockapi.kiwoom.com/test/read-only"
    assert collector_request.headers["authorization"] == "Bearer offline-fake-token"
    assert collector_request.headers["api-id"] == "test-api-id"
    assert len(writer.captures) == 1
    capture = writer.captures[0]
    assert capture.source_endpoint == "test_endpoint"
    assert capture.payload_raw == raw_payload
    assert capture.capture_fidelity == "WIRE_EXACT"
    assert secrets.read_count == 2
