"""Kiwoom realtime WebSocket transport with explicit LOGIN/PING handling."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from ai_kiwoom_gateway.collectors.realtime.models import RealtimeFrame
from ai_kiwoom_gateway.errors import AuthError, TransportTimeout, TransportUnavailable


ConnectFactory = Callable[..., Awaitable[Any]]


class KiwoomRealtimeWebSocketTransport:
    def __init__(
        self,
        *,
        base_url: str,
        timeout_sec: float = 30.0,
        connect_factory: ConnectFactory | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_sec = timeout_sec
        self._connect_factory = connect_factory or _default_connect
        self._websocket: Any | None = None

    @property
    def is_connected(self) -> bool:
        return self._websocket is not None

    async def connect(
        self,
        *,
        api_path: str,
        access_token: str,
    ) -> None:
        if not api_path.startswith("/"):
            raise ValueError("api_path must start with '/'")
        if not access_token:
            raise AuthError("access token is required")
        if self._websocket is not None:
            await self.close()

        uri = f"{self._base_url}{api_path}"
        try:
            self._websocket = await self._connect_factory(
                uri,
                self._timeout_sec,
            )
        except Exception as exc:
            raise TransportUnavailable("WebSocket connection failed") from exc

        try:
            await self._send_packet({"trnm": "LOGIN", "token": access_token})
            ack = await self._receive_non_ping()
        except Exception:
            await self.close()
            raise

        if not isinstance(ack, dict) or str(ack.get("trnm", "")).upper() != "LOGIN":
            await self.close()
            raise AuthError("WebSocket LOGIN acknowledgement not received")
        return_code = _return_code(ack.get("return_code"))
        if return_code != 0:
            message = str(ack.get("return_msg", "unknown login error"))
            await self.close()
            raise AuthError(
                f"WebSocket LOGIN failed code={return_code}: {message}"
            )

    async def send(self, payload: Any) -> None:
        if self._websocket is None:
            raise TransportUnavailable("WebSocket is not connected")
        await self._send_packet(payload)

    async def receive(self) -> RealtimeFrame:
        if self._websocket is None:
            raise TransportUnavailable("WebSocket is not connected")
        parsed, raw = await self._receive_non_ping_with_raw()
        now = datetime.now(timezone.utc)
        return RealtimeFrame(
            payload=parsed,
            received_at=now,
            raw_bytes=raw,
        )

    async def close(self) -> None:
        websocket = self._websocket
        self._websocket = None
        if websocket is None:
            return
        try:
            await websocket.close()
        except Exception:
            pass

    async def _send_packet(self, payload: Any) -> None:
        if self._websocket is None:
            raise TransportUnavailable("WebSocket is not connected")
        serialized = (
            payload
            if isinstance(payload, str)
            else json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        )
        try:
            await self._websocket.send(serialized)
        except Exception as exc:
            raise TransportUnavailable("WebSocket send failed") from exc

    async def _receive_wire(self) -> tuple[Any, bytes]:
        if self._websocket is None:
            raise TransportUnavailable("WebSocket is not connected")
        try:
            message = await asyncio.wait_for(
                self._websocket.recv(),
                timeout=self._timeout_sec,
            )
        except TimeoutError as exc:
            raise TransportTimeout("WebSocket receive timed out") from exc
        except Exception as exc:
            raise TransportUnavailable("WebSocket receive failed") from exc

        if isinstance(message, bytes):
            raw = bytes(message)
            text = raw.decode("utf-8")
        elif isinstance(message, str):
            text = message
            raw = message.encode("utf-8")
        else:
            text = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
            raw = text.encode("utf-8")

        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = text
        return parsed, raw

    async def _receive_non_ping(self) -> Any:
        parsed, _ = await self._receive_non_ping_with_raw()
        return parsed

    async def _receive_non_ping_with_raw(self) -> tuple[Any, bytes]:
        while True:
            parsed, raw = await self._receive_wire()
            if not _is_ping(parsed):
                return parsed, raw
            await self._send_packet(parsed)


def _is_ping(message: Any) -> bool:
    if isinstance(message, str):
        return message.strip().upper() == "PING"
    if isinstance(message, dict):
        return str(message.get("trnm", "")).upper() == "PING"
    return False


def _return_code(value: Any) -> int:
    if value in (None, ""):
        return 0
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AuthError(f"invalid LOGIN return_code: {value!r}") from exc


async def _default_connect(uri: str, timeout_sec: float) -> Any:
    try:
        from websockets.asyncio.client import connect
    except ImportError:
        try:
            from websockets.client import connect
        except ImportError as exc:
            raise TransportUnavailable(
                "websockets dependency is not installed"
            ) from exc

    return await connect(
        uri,
        open_timeout=timeout_sec,
        ping_interval=None,
    )
