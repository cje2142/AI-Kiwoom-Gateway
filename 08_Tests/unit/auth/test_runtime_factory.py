from __future__ import annotations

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
