import json

import pytest

from ai_kiwoom_gateway.errors import AuthError
from ai_kiwoom_gateway.transport.realtime_websocket import (
    KiwoomRealtimeWebSocketTransport,
)


class FakeSocket:
    def __init__(self, incoming):
        self.incoming = list(incoming)
        self.sent = []
        self.closed = False

    async def send(self, payload):
        self.sent.append(payload)

    async def recv(self):
        if not self.incoming:
            raise RuntimeError("no incoming message")
        return self.incoming.pop(0)

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
async def test_login_ping_echo_and_real_frame_preserves_wire_bytes() -> None:
    socket = FakeSocket([
        json.dumps({"trnm": "LOGIN", "return_code": 0}),
        json.dumps({"trnm": "PING"}),
        '{"trnm":"REAL","data":[]}',
    ])

    async def connect(uri, timeout):
        assert uri == "wss://api.kiwoom.com:10000/api/dostk/websocket"
        assert timeout == 5
        return socket

    transport = KiwoomRealtimeWebSocketTransport(
        base_url="wss://api.kiwoom.com:10000",
        timeout_sec=5,
        connect_factory=connect,
    )
    await transport.connect(
        api_path="/api/dostk/websocket",
        access_token="secret-token",
    )

    login = json.loads(socket.sent[0])
    assert login["trnm"] == "LOGIN"
    assert login["token"] == "secret-token"

    frame = await transport.receive()
    assert frame.payload == {"trnm": "REAL", "data": []}
    assert frame.raw_bytes == b'{"trnm":"REAL","data":[]}'
    assert json.loads(socket.sent[1])["trnm"] == "PING"

    await transport.close()
    assert socket.closed is True


@pytest.mark.asyncio
async def test_login_failure_closes_socket() -> None:
    socket = FakeSocket([
        json.dumps({"trnm": "LOGIN", "return_code": 1, "return_msg": "bad"}),
    ])

    async def connect(uri, timeout):
        return socket

    transport = KiwoomRealtimeWebSocketTransport(
        base_url="wss://mockapi.kiwoom.com:10000",
        connect_factory=connect,
    )
    with pytest.raises(AuthError):
        await transport.connect(
            api_path="/api/dostk/websocket",
            access_token="token",
        )
    assert socket.closed is True
    assert transport.is_connected is False
