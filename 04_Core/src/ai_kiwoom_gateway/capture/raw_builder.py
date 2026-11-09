"""Raw REST capture builder."""

from __future__ import annotations

from uuid import uuid4

from ai_kiwoom_gateway.capture.hashing import sha256_bytes
from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.capture.sanitizer import sanitize_request_context
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest, EndpointSpec
from ai_kiwoom_gateway.transport.models import TransportResponse


class RawCaptureBuilder:
    def build_rest_capture(
        self,
        *,
        session_id: str,
        collector_id: str,
        collector_sequence: int,
        request: CollectorRequest,
        endpoint: EndpointSpec,
        response: TransportResponse,
    ) -> PendingRawCapture:
        payload = bytes(response.body_bytes)
        safe_context = sanitize_request_context(
            request.request_context,
            allowed_keys=endpoint.request_context_allowlist,
        )

        request_market = request.market.upper() if request.market else None
        endpoint_market = endpoint.market.upper() if endpoint.market else None
        if (
            request_market is not None
            and endpoint_market is not None
            and request_market != endpoint_market
        ):
            raise ValueError(
                "collector request market conflicts with endpoint market"
            )
        market = request_market or endpoint_market

        return PendingRawCapture(
            capture_id=str(uuid4()),
            session_id=session_id,
            collector_id=collector_id,
            collector_sequence=collector_sequence,
            source="KIWOOM",
            source_channel="KIWOOM_REST",
            source_endpoint=endpoint.source_endpoint,
            transport="REST",
            capture_type="RAW_REST_RESPONSE",
            asset_class=endpoint.asset_class,
            market=market,
            symbol=request.symbol,
            request_id=request.request_id,
            subscription_id=None,
            source_time_raw=None,
            source_time=None,
            source_time_quality="MISSING",
            received_at=response.received_at,
            capture_completed_at=response.completed_at,
            capture_fidelity="WIRE_EXACT",
            request_context=safe_context,
            payload_encoding="UTF8_TEXT",
            payload_raw=payload,
            payload_sha256=sha256_bytes(payload),
            payload_size_bytes=len(payload),
            transport_status=f"HTTP_{response.http_status}",
            validation={
                "http_status": response.http_status,
                "body_present": bool(payload),
            },
            metadata={
                "capture_reason": request.capture_reason,
                "response_headers": {
                    key: value
                    for key, value in response.headers.items()
                    if key.lower() in {"cont-yn", "next-key"}
                },
            },
        )
