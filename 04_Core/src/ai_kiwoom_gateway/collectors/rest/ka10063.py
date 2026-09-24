"""ka10063 intraday-investor request builder."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest
from ai_kiwoom_gateway.errors import ConfigError


_VALID_MARKETS = {"000", "001", "101"}
_VALID_INVESTORS = {"0", "1", "2", "3", "4", "5", "6", "7"}


def build_ka10063_request(
    *,
    mrkt_tp: str,
    invsr: str,
    stex_tp: str = "1",
    amt_qty_tp: str = "1",
    frgn_all: str = "0",
    smtm_netprps_tp: str = "0",
    capture_reason: str = "MANUAL_VALIDATION",
    request_id: str | None = None,
) -> CollectorRequest:
    if mrkt_tp not in _VALID_MARKETS:
        raise ConfigError(
            "ka10063 mrkt_tp must be 000, 001, or 101"
        )
    if amt_qty_tp != "1":
        raise ConfigError(
            "ka10063 amt_qty_tp must be 1"
        )
    if invsr not in _VALID_INVESTORS:
        raise ConfigError(
            "ka10063 invsr is not a supported investor code"
        )
    if frgn_all not in {"0", "1"}:
        raise ConfigError(
            "ka10063 frgn_all must be 0 or 1"
        )
    if smtm_netprps_tp not in {"0", "1"}:
        raise ConfigError(
            "ka10063 smtm_netprps_tp must be 0 or 1"
        )
    if stex_tp not in {"1", "2", "3"}:
        raise ConfigError(
            "ka10063 stex_tp must be 1, 2, or 3"
        )

    body = {
        "mrkt_tp": mrkt_tp,
        "amt_qty_tp": amt_qty_tp,
        "invsr": invsr,
        "frgn_all": frgn_all,
        "smtm_netprps_tp": smtm_netprps_tp,
        "stex_tp": stex_tp,
    }

    return CollectorRequest(
        request_id=request_id or str(uuid4()),
        source_endpoint="ka10063",
        capture_reason=capture_reason,
        request_context=dict(body),
        body=dict(body),
        created_at=datetime.now(timezone.utc),
        symbol=None,
    )
