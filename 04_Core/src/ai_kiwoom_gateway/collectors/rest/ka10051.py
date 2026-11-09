"""ka10051 sector/market investor-flow request builder."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest
from ai_kiwoom_gateway.errors import ConfigError


_MARKETS = {"KOSPI": "0", "KOSDAQ": "1"}


def build_ka10051_request(
    *,
    market: str,
    basis: str = "amount",
    stex_tp: str = "1",
    base_dt: str | None = None,
    capture_reason: str = "MANUAL_VALIDATION",
    request_id: str | None = None,
) -> CollectorRequest:
    key = market.upper()
    if key not in _MARKETS:
        raise ConfigError("ka10051 market must be KOSPI or KOSDAQ")
    if basis not in {"amount", "quantity"}:
        raise ConfigError("ka10051 basis must be amount or quantity")
    if stex_tp not in {"1", "2", "3"}:
        raise ConfigError("ka10051 stex_tp must be 1, 2, or 3")
    if base_dt is not None and (len(base_dt) != 8 or not base_dt.isdigit()):
        raise ConfigError("ka10051 base_dt must be YYYYMMDD")

    body = {
        "mrkt_tp": _MARKETS[key],
        "amt_qty_tp": "0" if basis == "amount" else "1",
        "stex_tp": stex_tp,
    }
    if base_dt is not None:
        body["base_dt"] = base_dt

    return CollectorRequest(
        request_id=request_id or str(uuid4()),
        source_endpoint="ka10051",
        capture_reason=capture_reason,
        request_context=dict(body),
        body=dict(body),
        created_at=datetime.now(timezone.utc),
        symbol=None,
        market=key,
    )
