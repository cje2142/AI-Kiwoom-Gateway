"""Market-level snapshot builder using only verified market-wide inputs."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping


def _num(value: Any) -> float | None:
    if value is None:
        return None
    return float(Decimal(str(value)))


def build_market_snapshot(
    program_event: Mapping[str, Any],
) -> dict[str, Any]:
    if program_event.get("event_type") != "PROGRAM_FLOW":
        raise ValueError("program_event must be PROGRAM_FLOW")

    market = str(program_event.get("market", "")).upper()
    if market not in {"KOSPI", "KOSDAQ"}:
        raise ValueError("market must be KOSPI or KOSDAQ")

    payload = program_event.get("payload")
    if not isinstance(payload, Mapping):
        raise ValueError("PROGRAM_FLOW payload is required")

    arbitrage = payload.get("arbitrage")
    non_arbitrage = payload.get("non_arbitrage")
    total = payload.get("total")
    context = payload.get("context")
    if not all(
        isinstance(value, Mapping)
        for value in (arbitrage, non_arbitrage, total, context)
    ):
        raise ValueError("PROGRAM_FLOW canonical components are required")

    reference_name = "KOSPI200" if market == "KOSPI" else None
    reference_value = (
        _num(context.get("kospi200_index_point"))
        if reference_name == "KOSPI200"
        else None
    )

    data_quality = str(program_event.get("data_quality", "INVALID"))
    gate_action = "BLOCK"
    report = program_event.get("quality_report")
    if isinstance(report, Mapping):
        gate_action = str(report.get("gate_action", "BLOCK"))

    return {
        "market": market,
        "snapshot_time": (
            program_event.get("source_time")
            or program_event.get("received_at")
        ),
        "index": {
            "name": reference_name,
            "value": reference_value,
            "change_pct": None,
            "volume": None,
            "turnover": None,
            "role": (
                "REFERENCE_INDEX_FROM_PROGRAM_FLOW_CONTEXT"
                if reference_name
                else "MISSING_PRIMARY_MARKET_INDEX"
            ),
        },
        "breadth": {
            "advancers": None,
            "decliners": None,
            "unchanged": None,
        },
        "investor_flow": {
            "foreign_net_buy": None,
            "institution_net_buy": None,
            "individual_net_buy": None,
            "unit": None,
        },
        "program_flow": {
            "arbitrage_net_buy": arbitrage.get("net_buy_amount"),
            "non_arbitrage_net_buy": non_arbitrage.get("net_buy_amount"),
            "total_net_buy": total.get("net_buy_amount"),
            "unit": "KRW",
        },
        "component_status": {
            "program_flow": {
                "status": data_quality,
                "gate_action": gate_action,
                "source_endpoint": "ka90005",
            },
            "reference_index": {
                "status": "PARTIAL" if reference_name else "MISSING",
                "source": reference_name,
                "note": (
                    "KOSPI200 reference from ka90005 context; "
                    "not the KOSPI primary index."
                    if reference_name
                    else "No verified primary market index source connected."
                ),
            },
            "breadth": {
                "status": "MISSING",
                "reason": "NO_VERIFIED_MARKET_BREADTH_SOURCE",
            },
            "investor_flow": {
                "status": "MISSING",
                "reason": "NO_VERIFIED_MARKET_AGGREGATE_INVESTOR_SOURCE",
            },
            "primary_market_index": {
                "status": "MISSING",
                "reason": "NO_VERIFIED_PRIMARY_INDEX_SOURCE",
            },
        },
        "feature_refs": [],
        "data_quality": {
            "program_flow": data_quality,
            "continuity": (
                report.get("continuity_status", "NOT_APPLICABLE")
                if isinstance(report, Mapping)
                else "UNKNOWN"
            ),
            "market_snapshot_completeness": "PARTIAL",
        },
    }
