"""Composite market snapshot builder from verified market-level events."""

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
        raise ValueError("market event timestamp is required")
    clock = datetime.fromisoformat(raw)
    if clock.tzinfo is None:
        raise ValueError("market event timestamp must be timezone-aware")
    return clock, raw


def build_market_snapshot(
    *,
    market: str,
    program_event: Mapping[str, Any] | None = None,
    index_breadth_event: Mapping[str, Any] | None = None,
    investor_event: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    if not any((program_event, index_breadth_event, investor_event)):
        return None
    market = market.upper()

    program = program_event.get("payload", {}) if program_event else {}
    idx = index_breadth_event.get("payload", {}) if index_breadth_event else {}
    investor = investor_event.get("payload", {}) if investor_event else {}

    index = idx.get("index", {}) if isinstance(idx, Mapping) else {}
    breadth = idx.get("breadth", {}) if isinstance(idx, Mapping) else {}
    flow = investor.get("flow", {}) if isinstance(investor, Mapping) else {}

    arbitrage = program.get("arbitrage", {}) if isinstance(program, Mapping) else {}
    non_arbitrage = program.get("non_arbitrage", {}) if isinstance(program, Mapping) else {}
    total = program.get("total", {}) if isinstance(program, Mapping) else {}
    program_context = program.get("context", {}) if isinstance(program, Mapping) else {}

    events = [x for x in (program_event, index_breadth_event, investor_event) if x]
    _, snapshot_time = max((_event_clock(x) for x in events), key=lambda item: item[0])

    return {
        "market": market,
        "snapshot_time": snapshot_time,
        "index": {
            "name": index.get("name"),
            "value": _num(index.get("value")),
            "change": _num(index.get("change")),
            "change_pct": _num(index.get("change_pct")),
            "volume_native": index.get("volume_native"),
            "turnover_native": index.get("turnover_native"),
        },
        "reference_index": {
            "name": "KOSPI200" if market == "KOSPI" and program_event else None,
            "value": (
                _num(program_context.get("kospi200_index_point"))
                if market == "KOSPI" and program_event
                else None
            ),
            "basis": (
                _num(program_context.get("basis"))
                if market == "KOSPI" and program_event
                else None
            ),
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
            "unit": investor.get("unit") if isinstance(investor, Mapping) else None,
        },
        "program_flow": {
            "arbitrage_net_buy": arbitrage.get("net_buy_amount"),
            "non_arbitrage_net_buy": non_arbitrage.get("net_buy_amount"),
            "total_net_buy": total.get("net_buy_amount"),
            "unit": "KRW" if program_event else None,
        },
        "component_status": {
            "program_flow": _component(program_event, "ka90005"),
            "primary_market_index": _component(index_breadth_event, "ka20001"),
            "breadth": _component(index_breadth_event, "ka20001"),
            "investor_flow": _component(investor_event, "ka10051"),
        },
        "feature_refs": [],
        "data_quality": {
            "program_flow": _quality(program_event),
            "index_breadth": _quality(index_breadth_event),
            "investor_flow": _quality(investor_event),
            "market_snapshot_completeness": (
                "COMPLETE" if all((program_event, index_breadth_event, investor_event))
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
    source_time = event.get("source_time")
    received_at = event.get("received_at")
    if isinstance(source_time, str) and source_time.strip():
        timestamp_basis = "SOURCE_TIME"
    elif isinstance(received_at, str) and received_at.strip():
        timestamp_basis = "RECEIVED_AT_ONLY"
    else:
        timestamp_basis = "MISSING"
    return {
        "status": str(event.get("data_quality", "INVALID")),
        "gate_action": gate,
        "source_endpoint": endpoint,
        "source_time": source_time,
        "received_at": received_at,
        "timestamp_basis": timestamp_basis,
    }
