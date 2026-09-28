"""Sector snapshot builder from sector index + investor flow + market reference."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Mapping


def _num(value: Any) -> float | None:
    if value is None:
        return None
    return float(Decimal(str(value)))


def _event_clock(event: Mapping[str, Any]) -> tuple[datetime, str]:
    raw = str(event.get("source_time") or event.get("received_at") or "")
    if not raw:
        raise ValueError("sector event timestamp is required")
    clock = datetime.fromisoformat(raw)
    if clock.tzinfo is None:
        raise ValueError("sector event timestamp must be timezone-aware")
    return clock, raw


def build_sector_snapshot(
    *,
    market: str,
    sector_code: str,
    index_event: Mapping[str, Any] | None = None,
    investor_event: Mapping[str, Any] | None = None,
    market_snapshot: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    if index_event is None and investor_event is None:
        return None

    index_payload = index_event.get("payload", {}) if index_event else {}
    investor_payload = investor_event.get("payload", {}) if investor_event else {}
    index = index_payload.get("index", {}) if isinstance(index_payload, Mapping) else {}
    breadth = index_payload.get("breadth", {}) if isinstance(index_payload, Mapping) else {}
    scope = investor_payload.get("scope", {}) if isinstance(investor_payload, Mapping) else {}
    flow = investor_payload.get("flow", {}) if isinstance(investor_payload, Mapping) else {}

    sector_change_pct = _num(index.get("change_pct"))
    market_change_pct = None
    if isinstance(market_snapshot, Mapping):
        market_index = market_snapshot.get("index")
        if isinstance(market_index, Mapping):
            market_change_pct = _num(market_index.get("change_pct"))

    relative_strength = (
        float(Decimal(str(sector_change_pct)) - Decimal(str(market_change_pct)))
        if sector_change_pct is not None and market_change_pct is not None
        else None
    )

    events = [x for x in (index_event, investor_event) if x is not None]
    _, snapshot_time = max((_event_clock(x) for x in events), key=lambda item: item[0])

    return {
        "market": market.upper(),
        "sector_code": sector_code,
        "sector_name": scope.get("sector_name"),
        "snapshot_time": snapshot_time,
        "index": {
            "value": _num(index.get("value")),
            "change": _num(index.get("change")),
            "change_pct": sector_change_pct,
            "volume_native": index.get("volume_native"),
            "turnover_native": index.get("turnover_native"),
        },
        "breadth": {
            "advancers": breadth.get("advancers"),
            "decliners": breadth.get("decliners"),
            "unchanged": breadth.get("unchanged"),
            "upper_limit": breadth.get("upper_limit"),
            "lower_limit": breadth.get("lower_limit"),
            "formed_stocks": breadth.get("formed_stocks"),
        },
        "investor_flow": {
            "foreign_net_buy": flow.get("foreign"),
            "institution_net_buy": flow.get("institution"),
            "individual_net_buy": flow.get("individual"),
            "unit": investor_payload.get("unit") if isinstance(investor_payload, Mapping) else None,
        },
        "relative_strength": {
            "value_pct_point": relative_strength,
            "formula": "SECTOR_CHANGE_PCT_MINUS_MARKET_CHANGE_PCT",
            "usage_class": "RESEARCH",
            "market_change_pct": market_change_pct,
        },
        "component_status": {
            "sector_index": _component(index_event, "ka20001"),
            "investor_flow": _component(investor_event, "ka10051"),
            "market_reference": {
                "status": "AVAILABLE" if market_change_pct is not None else "MISSING",
                "source": "MARKET_SNAPSHOT",
            },
        },
        "feature_refs": ["sector-relative-strength-0.1.0"],
        "data_quality": {
            "sector_index": _quality(index_event),
            "investor_flow": _quality(investor_event),
            "completeness": (
                "COMPLETE"
                if index_event is not None and investor_event is not None and market_change_pct is not None
                else "PARTIAL"
            ),
        },
    }


def _quality(event: Mapping[str, Any] | None) -> str:
    return str(event.get("data_quality", "MISSING")) if event else "MISSING"


def _component(event: Mapping[str, Any] | None, endpoint: str) -> dict[str, Any]:
    if event is None:
        return {"status": "MISSING", "source_endpoint": endpoint}
    report = event.get("quality_report")
    gate = report.get("gate_action") if isinstance(report, Mapping) else "BLOCK"
    return {
        "status": str(event.get("data_quality", "INVALID")),
        "gate_action": gate,
        "source_endpoint": endpoint,
    }
