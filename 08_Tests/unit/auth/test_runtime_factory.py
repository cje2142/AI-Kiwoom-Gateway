from __future__ import annotations

import json

import pytest

from ai_kiwoom_gateway.auth.runtime_factory import create_rest_auth_runtime
from ai_kiwoom_gateway.auth.token_manager import AuthStatus
from ai_kiwoom_gateway.config.models import RestAuthConfig
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


class CountingSecrets:
    def __init__(self) -> None:
        self.reads = 0

    def get_app_key(self) -> str:
        self.reads += 1
        return "fake-app-key"

    def get_app_secret(self) -> str:
        self.reads += 1
        return "fake-app-secret"


def test_auth_runtime_composition_is_lazy_and_offline() -> None:
    secrets = CountingSecrets()
    transport = FakeRestTransport()

    runtime = create_rest_auth_runtime(
        base_url="https://mockapi.kiwoom.com",
        config=RestAuthConfig(
            token_path="/oauth2/token",
            refresh_safety_margin_sec=300,
        ),
        secrets=secrets,
        transport=transport,
    )

    assert runtime.transport is transport
    assert runtime.token_manager.status() == AuthStatus.UNINITIALIZED
    assert secrets.reads == 0
    assert transport.requests == []


@pytest.mark.asyncio
async def test_auth_runtime_issues_token_on_demand_and_reuses_it() -> None:
    secrets = CountingSecrets()
    transport = FakeRestTransport()
    transport.enqueue_response(
        http_status=200,
        body_bytes=json.dumps(
            {
                "expires_dt": "20271231120000",
                "token_type": "Bearer",
                "token": "fake-token-value",
                "return_code": 0,
                "return_msg": "success",
            }
        ).encode("utf-8"),
    )

    runtime = create_rest_auth_runtime(
        base_url="https://mockapi.kiwoom.com",
        config=RestAuthConfig(
            token_path="/oauth2/token",
            refresh_safety_margin_sec=300,
        ),
        secrets=secrets,
        transport=transport,
        timeout_sec=3,
    )

    assert transport.requests == []
    assert secrets.reads == 0

    first = await runtime.token_manager.get_valid_token()
    second = await runtime.token_manager.get_valid_token()

    assert first is second
    assert runtime.token_manager.status() == AuthStatus.VALID
    assert secrets.reads == 2
    assert len(transport.requests) == 1
    request = transport.requests[0]
    assert request.method == "POST"
    assert request.url == "https://mockapi.kiwoom.com/oauth2/token"
    assert request.timeout_sec == 3
    assert json.loads(request.body.decode("utf-8")) == {
        "grant_type": "client_credentials",
        "appkey": "fake-app-key",
        "secretkey": "fake-app-secret",
    }
    assert first.token == "fake-token-value"
