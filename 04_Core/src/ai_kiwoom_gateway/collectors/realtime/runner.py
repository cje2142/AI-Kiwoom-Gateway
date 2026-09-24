"""Reconnect/resubscribe orchestration for 0B/0D realtime collection."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.connection import RealtimeConnectionTracker
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
from ai_kiwoom_gateway.collectors.realtime.packets import build_reg_packet
from ai_kiwoom_gateway.errors import TransportError, TransportUnavailable
from ai_kiwoom_gateway.transport.realtime_protocol import RealtimeTransport


AccessTokenProvider = Callable[[], Awaitable[str]]


class RealtimeSubscriptionRunner:
    def __init__(
        self,
        *,
        transport: RealtimeTransport,
        collector: BaseRealtimeCollector,
        token_provider: AccessTokenProvider,
        tracker: RealtimeConnectionTracker | None = None,
        api_path: str = "/api/dostk/websocket",
        max_reconnect_attempts: int = 3,
    ) -> None:
        if max_reconnect_attempts < 0:
            raise ValueError("max_reconnect_attempts must be >= 0")
        self._transport = transport
        self._collector = collector
        self._token_provider = token_provider
        self._tracker = tracker or RealtimeConnectionTracker()
        self._api_path = api_path
        self._max_reconnect_attempts = max_reconnect_attempts

    @property
    def tracker(self) -> RealtimeConnectionTracker:
        return self._tracker

    async def run(
        self,
        *,
        subscription: RealtimeSubscription,
        max_frames: int | None = None,
    ) -> int:
        processed = 0
        reconnect_attempts = 0

        while True:
            if not self._transport.is_connected:
                await self._connect_and_subscribe(subscription)

            try:
                frame = await self._transport.receive()
                self._tracker.mark_message(at=frame.received_at)
                await self._collector.process_frame(
                    frame,
                    subscription=subscription,
                )
                is_real = (
                    isinstance(frame.payload, dict)
                    and str(frame.payload.get("trnm", "")).upper() == "REAL"
                )
                if is_real:
                    processed += 1
                    reconnect_attempts = 0
                    if max_frames is not None and processed >= max_frames:
                        return processed
            except (TransportError, TransportUnavailable):
                await self._transport.close()
                if reconnect_attempts >= self._max_reconnect_attempts:
                    self._tracker.transition(
                        "DISCONNECTED",
                        note="reconnect budget exhausted",
                    )
                    raise
                reconnect_attempts += 1
                self._tracker.transition(
                    "RECONNECTING",
                    note=f"reconnect attempt {reconnect_attempts}",
                )

    async def close(self) -> None:
        await self._transport.close()
        self._tracker.transition("DISCONNECTED", note="runner closed")

    async def _connect_and_subscribe(
        self,
        subscription: RealtimeSubscription,
    ) -> None:
        self._tracker.transition("CONNECTING")
        token = await self._token_provider()
        self._tracker.transition("AUTHENTICATING")
        await self._transport.connect(
            api_path=self._api_path,
            access_token=token,
        )
        packet = build_reg_packet(
            list(subscription.symbols),
            list(subscription.source_endpoints),
            group_no=subscription.group_no,
            refresh=subscription.refresh,
        )
        await self._transport.send(packet)
        self._tracker.transition("HEALTHY")
