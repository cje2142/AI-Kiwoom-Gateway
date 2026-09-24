import pytest

from ai_kiwoom_gateway.errors import TransportTimeout
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport
from ai_kiwoom_gateway.transport.models import TransportRequest


@pytest.mark.asyncio
async def test_fake_transport_returns_raw_bytes() -> None:
    transport = FakeRestTransport()
    transport.enqueue_response(
        http_status=200,
        headers={"cont-yn": "N"},
        body_bytes=b'{"return_code":0}',
    )
    request = TransportRequest(
        request_id="req-1",
        method="POST",
        url="https://example.test",
    )
    response = await transport.request(request)
    assert response.request_id == "req-1"
    assert response.http_status == 200
    assert response.body_bytes == b'{"return_code":0}'
    assert transport.requests == [request]


@pytest.mark.asyncio
async def test_fake_transport_timeout() -> None:
    transport = FakeRestTransport()
    transport.enqueue_timeout()
    request = TransportRequest(
        request_id="req-2",
        method="POST",
        url="https://example.test",
    )
    with pytest.raises(TransportTimeout):
        await transport.request(request)
