import httpx
import pytest

from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
from ai_kiwoom_gateway.transport.models import TransportRequest


@pytest.mark.asyncio
async def test_httpx_transport_preserves_response_bytes() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"cont-yn": "N"},
            content=b'{"x":"001"}',
        )

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )
    transport = HttpxRestTransport(client)

    response = await transport.request(
        TransportRequest(
            "req",
            "POST",
            "https://example.test",
            body=b"{}",
        )
    )

    assert response.http_status == 200
    assert response.body_bytes == b'{"x":"001"}'
    await client.aclose()
