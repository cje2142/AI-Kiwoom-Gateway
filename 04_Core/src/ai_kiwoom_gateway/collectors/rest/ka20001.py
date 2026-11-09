"""ka20001 market index/breadth request builder."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest
from ai_kiwoom_gateway.errors import ConfigError


_MARKETS = {
    "KOSPI": ("0", "001"),
    "KOSDAQ": ("1", "101"),
}


def build_ka20001_request(
    *,
    market: str,
    sector_code: str | None = None,
    capture_reason: str = "MANUAL_VALIDATION",
    request_id: str | None = None,
) -> CollectorRequest:
    key = market.upper()
    if key not in _MARKETS:
        raise ConfigError("ka20001 market must be KOSPI or KOSDAQ")
    mrkt_tp, aggregate_code = _MARKETS[key]
    inds_cd = sector_code or aggregate_code
    if len(inds_cd) != 3 or not inds_cd.isdigit():
        raise ConfigError("ka20001 sector_code must be a 3-digit industry code")
    body = {"mrkt_tp": mrkt_tp, "inds_cd": inds_cd}
    return CollectorRequest(
        request_id=request_id or str(uuid4()),
        source_endpoint="ka20001",
        capture_reason=capture_reason,
        request_context=dict(body),
        body=dict(body),
        created_at=datetime.now(timezone.utc),
        symbol=None if inds_cd == aggregate_code else inds_cd,
        market=key,
    )
