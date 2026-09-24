"""Deny-by-default registry for Kiwoom REST WebSocket realtime types."""

from __future__ import annotations

from ai_kiwoom_gateway.collectors.realtime.models import RealtimeEndpointSpec
from ai_kiwoom_gateway.errors import EndpointNotAllowedError


REALTIME_ENDPOINTS: dict[str, RealtimeEndpointSpec] = {
    "0B": RealtimeEndpointSpec(
        source_endpoint="0B",
        api_path="/api/dostk/websocket",
        enabled=False,
        read_only=True,
        verification="SPEC_VERIFIED",
        asset_class="KOREAN_EQUITY",
        source_time_fid="20",
        event_type="TRADE_PRINT",
    ),
    "0D": RealtimeEndpointSpec(
        source_endpoint="0D",
        api_path="/api/dostk/websocket",
        enabled=False,
        read_only=True,
        verification="SPEC_VERIFIED",
        asset_class="KOREAN_EQUITY",
        source_time_fid="21",
        event_type="ORDERBOOK_SNAPSHOT",
    ),
}


def get_realtime_endpoint(source_endpoint: str) -> RealtimeEndpointSpec:
    try:
        return REALTIME_ENDPOINTS[source_endpoint]
    except KeyError as exc:
        raise EndpointNotAllowedError(
            f"realtime endpoint is not in read-only registry: {source_endpoint}"
        ) from exc


def require_realtime_endpoint_allowed(
    source_endpoint: str,
    *,
    execution_enabled: bool,
) -> RealtimeEndpointSpec:
    spec = get_realtime_endpoint(source_endpoint)
    if execution_enabled:
        raise EndpointNotAllowedError(
            "execution-enabled runtime is not permitted in Gateway v0.1"
        )
    if not spec.read_only:
        raise EndpointNotAllowedError(
            f"realtime endpoint is not read-only: {source_endpoint}"
        )
    if not spec.enabled:
        raise EndpointNotAllowedError(
            f"realtime endpoint is not enabled: {source_endpoint} "
            f"(verification={spec.verification})"
        )
    return spec
