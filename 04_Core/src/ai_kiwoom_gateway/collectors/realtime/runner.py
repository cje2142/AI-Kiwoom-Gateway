"""Reconnect/resubscribe orchestration for 0B/0D realtime collection."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from time import monotonic
from typing import Any

from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.connection import RealtimeConnectionTracker
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
from ai_kiwoom_gateway.collectors.realtime.packets import (
    build_reg_packet,
    build_remove_packet,
)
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
        self._registration_acknowledged = False

    @property
    def tracker(self) -> RealtimeConnectionTracker:
        return self._tracker

    async def run(
        self,
        *,
        subscription: RealtimeSubscription,
        max_frames: int | None = None,
        require_registration_ack: bool = False,
    ) -> int:
        processed = 0
        reconnect_attempts = 0

        while True:
            if not self._transport.is_connected:
                await self._connect_and_subscribe(subscription)

            try:
                frame = await self._transport.receive()
                self._tracker.mark_message(at=frame.received_at)

                payload = frame.payload
                trnm = (
                    str(payload.get("trnm", "")).upper()
                    if isinstance(payload, dict)
                    else ""
                )
                if require_registration_ack and trnm == "REG":
                    if _control_return_code(payload) != 0:
                        raise RuntimeError("Realtime REG acknowledgement failed")
                    self._registration_acknowledged = True
                    continue

                is_real = trnm == "REAL"
                if is_real and require_registration_ack and not self._registration_acknowledged:
                    raise RuntimeError("Realtime data arrived before valid REG acknowledgement")

                await self._collector.process_frame(
                    frame,
                    subscription=subscription,
                )
                if is_real:
                    processed += 1
                    reconnect_attempts = 0
                    if max_frames is not None and processed >= max_frames:
                        return processed
            except (TransportError, TransportUnavailable):
                await self._transport.close()
                self._registration_acknowledged = False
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

    async def close(
        self,
        *,
        subscription: RealtimeSubscription | None = None,
        require_remove_ack: bool = False,
        cleanup_timeout_sec: float = 3.0,
    ) -> bool:
        """Unsubscribe when requested, then close transport regardless of outcome.

        Returns whether the requested REMOVE acknowledgement was observed with
        return_code=0. Legacy calls without a subscription retain close-only
        behavior and return True.
        """
        cleanup_ok = True
        try:
            if subscription is not None:
                if cleanup_timeout_sec <= 0:
                    raise ValueError("cleanup_timeout_sec must be > 0")
                if not self._transport.is_connected:
                    cleanup_ok = not require_remove_ack
                else:
                    await self._transport.send(
                        build_remove_packet(
                            list(subscription.symbols),
                            list(subscription.source_endpoints),
                            group_no=subscription.group_no,
                        )
                    )
                    if require_remove_ack:
                        cleanup_ok = await self._wait_for_remove_ack(cleanup_timeout_sec)
        except Exception:
            cleanup_ok = False
        finally:
            await self._transport.close()
            self._registration_acknowledged = False
            self._tracker.transition("DISCONNECTED", note="runner closed")
        return cleanup_ok

    async def _wait_for_remove_ack(self, timeout_sec: float) -> bool:
        deadline = monotonic() + timeout_sec
        while True:
            remaining = deadline - monotonic()
            if remaining <= 0:
                return False
            try:
                frame = await asyncio.wait_for(
                    self._transport.receive(),
                    timeout=remaining,
                )
            except Exception:
                return False
            payload = frame.payload
            if not isinstance(payload, dict):
                continue
            trnm = str(payload.get("trnm", "")).upper()
            if trnm != "REMOVE":
                # Ignore any already queued REAL/control frame without logging payloads.
                continue
            return _control_return_code(payload) == 0

    async def _connect_and_subscribe(
        self,
        subscription: RealtimeSubscription,
    ) -> None:
        self._tracker.transition("CONNECTING")
        self._registration_acknowledged = False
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


def _control_return_code(payload: dict[str, Any]) -> int | None:
    value = payload.get("return_code")
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
