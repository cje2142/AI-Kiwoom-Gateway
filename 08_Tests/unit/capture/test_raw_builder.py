from dataclasses import replace
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.raw_builder import RawCaptureBuilder
from ai_kiwoom_gateway.collectors.rest.models import (
    CollectorRequest,
    EndpointSpec,
)
from ai_kiwoom_gateway.transport.models import TransportResponse


def _inputs(
    *,
    request_market: str | None = None,
    endpoint_market: str | None = None,
):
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
        market=endpoint_market,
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
        market=request_market,
    )
    response = TransportResponse(
        "r1",
        200,
        {},
        b'{"raw":"001"}',
        now,
        now,
    )
    return request, endpoint, response


def _build(request, endpoint, response):
    return RawCaptureBuilder().build_rest_capture(
        session_id="s1",
        collector_id="c1",
        collector_sequence=1,
        request=request,
        endpoint=endpoint,
        response=response,
    )


def test_raw_builder_preserves_bytes_sanitizes_context_and_request_market() -> None:
    request, endpoint, response = _inputs(request_market="KOSPI")

    capture = _build(request, endpoint, response)

    assert capture.payload_raw == b'{"raw":"001"}'
    assert capture.request_context == {"invsr": "6"}
    assert capture.market == "KOSPI"
    assert capture.source_time is None
    assert capture.source_time_quality == "MISSING"


def test_raw_builder_falls_back_to_endpoint_market() -> None:
    request, endpoint, response = _inputs(endpoint_market="KOSDAQ")

    capture = _build(request, endpoint, response)

    assert capture.market == "KOSDAQ"


def test_raw_builder_rejects_conflicting_market_metadata() -> None:
    request, endpoint, response = _inputs(
        request_market="KOSDAQ",
        endpoint_market="KOSPI",
    )

    with pytest.raises(ValueError, match="conflicts with endpoint market"):
        _build(request, endpoint, response)
