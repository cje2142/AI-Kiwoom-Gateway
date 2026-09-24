"""Connection/continuity state tracker for realtime collectors.

No source sequence exists for 0B/0D, so event silence never creates a DATA_GAP
by itself. Gap evidence is restricted to transport/reconnect facts.
"""

from __future__ import annotations

from datetime import datetime, timezone

from ai_kiwoom_gateway.collectors.realtime.models import ConnectionSnapshot


_ALLOWED_STATES = {
    "DISCONNECTED",
    "CONNECTING",
    "AUTHENTICATING",
    "HEALTHY",
    "DEGRADED",
    "RECONNECTING",
}


class RealtimeConnectionTracker:
    def __init__(self) -> None:
        self._state = "DISCONNECTED"
        self._connection_epoch = 0
        self._reconnect_count = 0
        self._last_message_at: datetime | None = None
        self._last_transition_at: datetime | None = None
        self._continuity_status = "UNKNOWN"
        self._notes: list[str] = []

    def transition(
        self,
        state: str,
        *,
        at: datetime | None = None,
        note: str | None = None,
    ) -> None:
        if state not in _ALLOWED_STATES:
            raise ValueError(f"unsupported connection state: {state}")

        now = at or datetime.now(timezone.utc)
        previous = self._state
        self._state = state
        self._last_transition_at = now

        if state == "HEALTHY" and previous != "HEALTHY":
            self._connection_epoch += 1
        if state == "RECONNECTING" and previous != "RECONNECTING":
            self._reconnect_count += 1
            self._continuity_status = "RESET_REQUIRED"
        elif state == "DISCONNECTED" and previous == "HEALTHY":
            self._continuity_status = "UNKNOWN"

        if note:
            self._notes.append(note)

    def mark_message(self, *, at: datetime | None = None) -> None:
        now = at or datetime.now(timezone.utc)
        self._last_message_at = now
        if self._state == "HEALTHY" and self._continuity_status == "UNKNOWN":
            self._continuity_status = "CONTIGUOUS"

    def snapshot(self) -> ConnectionSnapshot:
        return ConnectionSnapshot(
            state=self._state,
            connection_epoch=self._connection_epoch,
            reconnect_count=self._reconnect_count,
            last_message_at=self._last_message_at,
            last_transition_at=self._last_transition_at,
            continuity_status=self._continuity_status,
            gap_capability="HEARTBEAT_TRANSPORT_ONLY",
            notes=tuple(self._notes),
        )
