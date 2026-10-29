"""Consumer data-readiness evaluation. This is not a trading decision."""

from __future__ import annotations

from typing import Any, Mapping


READINESS_VERSION = "0.1"

_REQUIRED_EVENTS = {
    "stock": ("TRADE_PRINT", "ORDERBOOK_SNAPSHOT"),
    "futures": (
        "FUTURES_TRADE_PRINT",
        "FUTURES_ORDERBOOK_SNAPSHOT",
    ),
    "market": (
        "PROGRAM_FLOW",
        "MARKET_INDEX_BREADTH",
        "MARKET_INVESTOR_FLOW",
    ),
    "sector": ("SECTOR_INDEX", "SECTOR_INVESTOR_FLOW"),
}


def evaluate_readiness(
    *,
    asset: str,
    snapshot: Mapping[str, Any] | None,
    quality_state: Mapping[str, Any],
    freshness_reason: str | None = None,
) -> dict[str, Any]:
    required = _REQUIRED_EVENTS.get(asset)
    if required is None:
        raise ValueError("asset must be stock, futures, market or sector")

    rows_raw = quality_state.get("events", [])
    rows = [
        row for row in rows_raw
        if isinstance(row, Mapping)
    ] if isinstance(rows_raw, list) else []
    by_type = {
        str(row.get("event_type")): row
        for row in rows
        if row.get("event_type")
    }

    missing = [event_type for event_type in required if event_type not in by_type]
    blocked = [
        event_type
        for event_type, row in by_type.items()
        if row.get("gate_action") == "BLOCK"
    ]
    degraded = [
        event_type
        for event_type, row in by_type.items()
        if row.get("gate_action") == "DEGRADED"
    ]

    feature = quality_state.get("feature")
    continuity = (
        str(feature.get("continuity_status", "UNKNOWN"))
        if isinstance(feature, Mapping)
        else "UNKNOWN"
    )

    reasons: list[str] = []
    if snapshot is None:
        reasons.append(freshness_reason or "SNAPSHOT_MISSING")
    elif freshness_reason:
        reasons.append(freshness_reason)
    reasons.extend(f"{event_type}_BLOCKED" for event_type in blocked)
    if continuity in {"RESET_REQUIRED", "GAP_DETECTED"}:
        reasons.append(f"CONTINUITY_{continuity}")

    if reasons:
        state = "HOLD"
    else:
        reasons.extend(f"{event_type}_MISSING" for event_type in missing)
        reasons.extend(f"{event_type}_DEGRADED" for event_type in degraded)
        if continuity not in {"CONTIGUOUS", "NOT_APPLICABLE"}:
            reasons.append(f"CONTINUITY_{continuity}")

        if asset == "market" and isinstance(snapshot, Mapping):
            component_status = snapshot.get("component_status")
            if isinstance(component_status, Mapping):
                for name in (
                    "breadth",
                    "investor_flow",
                    "primary_market_index",
                    "program_flow",
                ):
                    component = component_status.get(name)
                    if (
                        isinstance(component, Mapping)
                        and component.get("status") != "VERIFIED"
                    ):
                        reasons.append(
                            f"MARKET_COMPONENT_{name.upper()}_"
                            f"{component.get('status', 'MISSING')}"
                        )

        if asset == "sector" and isinstance(snapshot, Mapping):
            component_status = snapshot.get("component_status")
            market_reference = (
                component_status.get("market_reference")
                if isinstance(component_status, Mapping)
                else None
            )
            if (
                not isinstance(market_reference, Mapping)
                or market_reference.get("status") != "AVAILABLE"
            ):
                reasons.append("SECTOR_COMPONENT_MARKET_REFERENCE_MISSING")

        state = "DEGRADED" if reasons else "READY"

    return {
        "readiness_version": READINESS_VERSION,
        "state": state,
        "meaning": "DATA_READINESS_ONLY_NOT_TRADING_ACTION",
        "reasons": reasons,
        "required_event_types": list(required),
        "latest_event_gates": {
            event_type: (
                by_type[event_type].get("gate_action")
                if event_type in by_type
                else "MISSING"
            )
            for event_type in required
        },
        "continuity_status": continuity,
    }
