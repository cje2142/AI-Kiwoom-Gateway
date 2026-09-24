from datetime import datetime, timezone

from ai_kiwoom_gateway.capture.raw_builder import RawCaptureBuilder
from ai_kiwoom_gateway.collectors.rest.models import (
    CollectorRequest,
    EndpointSpec,
)
from ai_kiwoom_gateway.transport.models import TransportResponse


def test_raw_builder_preserves_bytes_and_sanitizes_context() -> None:
    now = datetime.now(timezone.utc)
    endpoint = EndpointSpec(
        source_endpoint="test",
        api_id="test",
        http_path="/test",
        http_method="POST",
        enabled=True,
        read_only=True,
        verification="TEST",
        request_context_allowlist=("invsr",),
        asset_class="KOREAN_EQUITY",
        market=None,
    )
    request = CollectorRequest(
        request_id="r1",
        source_endpoint="test",
        capture_reason="MANUAL_VALIDATION",
        request_context={
            "invsr": "6",
            "authorization": "secret",
        },
        body={"invsr": "6"},
        created_at=now,
    )
    response = TransportResponse(
        "r1",
        200,
        {},
        b'{"raw":"001"}',
        now,
        now,
    )

    capture = RawCaptureBuilder().build_rest_capture(
        session_id="s1",
        collector_id="c1",
        collector_sequence=1,
        request=request,
        endpoint=endpoint,
        response=response,
    )

    assert capture.payload_raw == b'{"raw":"001"}'
    assert capture.request_context == {"invsr": "6"}
    assert capture.source_time is None
    assert capture.source_time_quality == "MISSING"
