from ai_kiwoom_gateway.state.latest_events import LatestEventState


def test_latest_state_rejects_store_sequence_rollback() -> None:
    state = LatestEventState()
    newest = {
        "event_type": "TRADE_PRINT",
        "symbol": "005930",
        "lineage": {"store_sequence": 10},
    }
    old = {
        "event_type": "TRADE_PRINT",
        "symbol": "005930",
        "lineage": {"store_sequence": 9},
    }
    assert state.ingest(newest) is True
    assert state.ingest(old) is False
    assert state.get("TRADE_PRINT", "005930")["lineage"]["store_sequence"] == 10
