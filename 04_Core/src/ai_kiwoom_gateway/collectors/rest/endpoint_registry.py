"""Deny-by-default read-only REST endpoint registry."""

from __future__ import annotations

from ai_kiwoom_gateway.collectors.rest.models import EndpointSpec
from ai_kiwoom_gateway.errors import EndpointNotAllowedError


ENDPOINTS: dict[str, EndpointSpec] = {
    "ka90005": EndpointSpec(
        source_endpoint="ka90005",
        api_id="ka90005",
        http_path="/api/dostk/mrkcond",
        http_method="POST",
        enabled=False,
        read_only=True,
        verification="SPEC_VERIFIED",
        request_context_allowlist=(
            "date",
            "amt_qty_tp",
            "mrkt_tp",
            "min_tic_tp",
            "stex_tp",
        ),
        asset_class="KOREAN_MARKET",
        market=None,
    ),
    "ka20001": EndpointSpec(
        source_endpoint="ka20001",
        api_id="ka20001",
        http_path="/api/dostk/sect",
        http_method="POST",
        enabled=False,
        read_only=True,
        verification="SPEC_VERIFIED",
        request_context_allowlist=("mrkt_tp", "inds_cd"),
        asset_class="KOREAN_MARKET",
        market=None,
    ),
    "ka10051": EndpointSpec(
        source_endpoint="ka10051",
        api_id="ka10051",
        http_path="/api/dostk/sect",
        http_method="POST",
        enabled=False,
        read_only=True,
        verification="SPEC_VERIFIED",
        request_context_allowlist=(
            "mrkt_tp", "amt_qty_tp", "stex_tp", "base_dt",
        ),
        asset_class="KOREAN_MARKET",
        market=None,
    ),
    "ka10063": EndpointSpec(
        source_endpoint="ka10063",
        api_id="ka10063",
        http_path="/api/dostk/mrkcond",
        http_method="POST",
        enabled=False,
        read_only=True,
        verification="SPEC_VERIFIED",
        request_context_allowlist=(
            "mrkt_tp",
            "amt_qty_tp",
            "invsr",
            "frgn_all",
            "smtm_netprps_tp",
            "stex_tp",
        ),
        asset_class="KOREAN_EQUITY",
        market=None,
    ),
}


def get_endpoint(source_endpoint: str) -> EndpointSpec:
    try:
        return ENDPOINTS[source_endpoint]
    except KeyError as exc:
        raise EndpointNotAllowedError(
            f"endpoint is not in read-only registry: {source_endpoint}"
        ) from exc


def require_endpoint_allowed(
    source_endpoint: str,
    *,
    execution_enabled: bool,
) -> EndpointSpec:
    spec = get_endpoint(source_endpoint)

    if execution_enabled:
        raise EndpointNotAllowedError(
            "execution-enabled runtime is not permitted in Gateway v0.1"
        )
    if not spec.read_only:
        raise EndpointNotAllowedError(
            f"endpoint is not read-only: {source_endpoint}"
        )
    if not spec.enabled:
        raise EndpointNotAllowedError(
            f"endpoint is not enabled: {source_endpoint} "
            f"(verification={spec.verification})"
        )
    if not spec.http_path:
        raise EndpointNotAllowedError(
            f"endpoint path is not directly verified: {source_endpoint}"
        )

    return spec
