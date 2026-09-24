from ai_kiwoom_gateway.consumer.readiness import evaluate_readiness


def _quality(*, gates, continuity="CONTIGUOUS"):
    return {
        "events": [
            {
                "event_type": event_type,
                "gate_action": gate,
            }
            for event_type, gate in gates
        ],
        "feature": {
            "continuity_status": continuity,
        },
    }


def test_ready_requires_snapshot_all_required_accept_and_contiguous() -> None:
    result = evaluate_readiness(
        asset="futures",
        snapshot={"symbol": "A016C000"},
        quality_state=_quality(gates=[
            ("FUTURES_TRADE_PRINT", "ACCEPT"),
            ("FUTURES_ORDERBOOK_SNAPSHOT", "ACCEPT"),
        ]),
    )
    assert result["state"] == "READY"
    assert result["reasons"] == []
    assert result["meaning"] == "DATA_READINESS_ONLY_NOT_TRADING_ACTION"


def test_degraded_when_required_component_missing() -> None:
    result = evaluate_readiness(
        asset="stock",
        snapshot={"symbol": "005930"},
        quality_state=_quality(gates=[
            ("TRADE_PRINT", "ACCEPT"),
        ]),
    )
    assert result["state"] == "DEGRADED"
    assert "ORDERBOOK_SNAPSHOT_MISSING" in result["reasons"]


def test_hold_when_latest_event_blocked_even_if_snapshot_exists() -> None:
    result = evaluate_readiness(
        asset="futures",
        snapshot={"symbol": "A016C000"},
        quality_state=_quality(gates=[
            ("FUTURES_TRADE_PRINT", "BLOCK"),
            ("FUTURES_ORDERBOOK_SNAPSHOT", "ACCEPT"),
        ]),
    )
    assert result["state"] == "HOLD"
    assert "FUTURES_TRADE_PRINT_BLOCKED" in result["reasons"]


def test_hold_when_continuity_reset_required() -> None:
    result = evaluate_readiness(
        asset="futures",
        snapshot={"symbol": "A016C000"},
        quality_state=_quality(
            gates=[
                ("FUTURES_TRADE_PRINT", "ACCEPT"),
                ("FUTURES_ORDERBOOK_SNAPSHOT", "ACCEPT"),
            ],
            continuity="RESET_REQUIRED",
        ),
    )
    assert result["state"] == "HOLD"
    assert "CONTINUITY_RESET_REQUIRED" in result["reasons"]
