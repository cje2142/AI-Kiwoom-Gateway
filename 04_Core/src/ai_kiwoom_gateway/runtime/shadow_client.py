"""Bounded localhost Consumer Bundle WebSocket capture for Shadow Runtime."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from urllib.parse import urlparse

import websockets

from ai_kiwoom_gateway.runtime.shadow import ShadowRunRecorder


@dataclass(frozen=True)
class ShadowSubscription:
    asset: str
    symbol: str

    def __post_init__(self) -> None:
        if self.asset not in {"stock", "futures", "market", "sector"}:
            raise ValueError("asset must be stock, futures, market or sector")
        if not self.symbol or len(self.symbol) > 64:
            raise ValueError("symbol is required")


def build_bundle_ws_url(base_url: str, subscription: ShadowSubscription) -> str:
    parsed = urlparse(base_url)
    if parsed.scheme not in {"ws", "wss"}:
        raise ValueError("base_url must use ws or wss")
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Shadow Runtime Batch 1 is localhost-only")
    if parsed.path not in {"", "/"}:
        raise ValueError("base_url must not contain a path")
    root = base_url.rstrip("/")
    return (
        f"{root}/v1/ws/bundle/"
        f"{subscription.asset}/{subscription.symbol}"
    )


async def capture_bundle_stream(
    *,
    base_url: str,
    subscription: ShadowSubscription,
    recorder: ShadowRunRecorder,
    max_messages: int,
    timeout_seconds: float,
) -> int:
    if not 1 <= max_messages <= 10_000:
        raise ValueError("max_messages must be between 1 and 10000")
    if not 1 <= timeout_seconds <= 86_400:
        raise ValueError("timeout_seconds must be between 1 and 86400")

    url = build_bundle_ws_url(base_url, subscription)
    captured = 0
    async with websockets.connect(url, max_size=2_000_000) as websocket:
        while captured < max_messages:
            raw = await asyncio.wait_for(
                websocket.recv(),
                timeout=timeout_seconds,
            )
            message = json.loads(raw)
            if message.get("type") != "CONSUMER_BUNDLE":
                continue
            payload = message.get("payload")
            if not isinstance(payload, dict):
                continue
            recorder.record_bundle(payload)
            captured += 1
    return captured
