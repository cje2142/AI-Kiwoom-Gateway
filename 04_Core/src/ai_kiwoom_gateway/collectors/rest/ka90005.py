"""ka90005 program-trading intraday request builder."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest
from ai_kiwoom_gateway.errors import ConfigError


_MARKET_BY_STEX = {
    "1": {
        "KOSPI": "P00101",
        "KOSDAQ": "P10102",
    },
    "2": {
        "KOSPI": "P001_NX01",
        "KOSDAQ": "P101_NX02",
    },
    "3": {
        "KOSPI": "P001_AL01",
        "KOSDAQ": "P101_AL02",
    },
}


def build_ka90005_request(
    *,
    date: str,
    market: str,
    stex_tp: str = "1",
    amt_qty_tp: str = "1",
    min_tic_tp: str = "1",
    capture_reason: str = "MANUAL_VALIDATION",
    request_id: str | None = None,
) -> CollectorRequest:
    if len(date) != 8 or not date.isdigit():
        raise ConfigError(
            "ka90005 date must be YYYYMMDD"
        )
    if stex_tp not in _MARKET_BY_STEX:
        raise ConfigError(
            "ka90005 stex_tp must be 1, 2, or 3"
        )

    market_key = market.upper()
    if market_key not in _MARKET_BY_STEX[stex_tp]:
        raise ConfigError(
            "ka90005 market must be KOSPI or KOSDAQ"
        )
    if amt_qty_tp not in {"1", "2"}:
        raise ConfigError(
            "ka90005 amt_qty_tp must be 1 or 2"
        )
    if min_tic_tp not in {"0", "1"}:
        raise ConfigError(
            "ka90005 min_tic_tp must be 0 or 1"
        )

    body = {
        "date": date,
        "amt_qty_tp": amt_qty_tp,
        "mrkt_tp": _MARKET_BY_STEX[stex_tp][market_key],
        "min_tic_tp": min_tic_tp,
        "stex_tp": stex_tp,
    }

    return CollectorRequest(
        request_id=request_id or str(uuid4()),
        source_endpoint="ka90005",
        capture_reason=capture_reason,
        request_context=dict(body),
        body=dict(body),
        created_at=datetime.now(timezone.utc),
        symbol=None,
        market=market_key,
    )
