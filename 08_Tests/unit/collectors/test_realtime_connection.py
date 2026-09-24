from datetime import datetime, timezone

from ai_kiwoom_gateway.collectors.realtime.connection import (
    RealtimeConnectionTracker,
)


def test_reconnect_forces_sequential_reset_without_inventing_source_gap() -> None:
    tracker = RealtimeConnectionTracker()
    t = datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc)

    tracker.transition("CONNECTING", at=t)
    tracker.transition("AUTHENTICATING", at=t)
    tracker.transition("HEALTHY", at=t)
    tracker.mark_message(at=t)

    first = tracker.snapshot()
    assert first.state == "HEALTHY"
    assert first.continuity_status == "CONTIGUOUS"
    assert first.connection_epoch == 1

    tracker.transition("RECONNECTING", at=t)
    second = tracker.snapshot()
    assert second.reconnect_count == 1
    assert second.continuity_status == "RESET_REQUIRED"
    assert second.gap_capability == "HEARTBEAT_TRANSPORT_ONLY"
