from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

import ai_kiwoom_gateway.config.secrets as secrets_module
from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.auth.token_manager import AuthStatus, TokenManager
from ai_kiwoom_gateway.validation.secret_provider_selection import (
    PROVIDER_WINDOWS_CREDENTIAL_MANAGER,
    create_secret_provider,
)
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


@pytest.mark.asyncio
async def test_credential_provider_issuer_token_manager_offline_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Mock Credential Manager values; no Windows store access or real secrets.
    def fake_credential(target: str) -> str:
        if target.endswith("KIWOOM_APP_KEY"):
            return "mock-app-key"
        if target.endswith("KIWOOM_APP_SECRET"):
            return "mock-app-secret"
        raise AssertionError("unexpected credential target")

    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        fake_credential,
    )

    transport = FakeRestTransport()
    transport.enqueue_response(
        http_status=200,
        body_bytes=json.dumps(
            {
                "expires_dt": "20991231235959",
                "token_type": "bearer",
                "token": "mock-token-value",
                "return_code": 0,
                "return_msg": "mock-success",
            }
        ).encode("utf-8"),
    )

    provider = create_secret_provider(PROVIDER_WINDOWS_CREDENTIAL_MANAGER)
    issuer = KiwoomTokenIssuer(
        base_url="https://mockapi.invalid",
        token_path="/oauth2/token",
        transport=transport,
        secrets=provider,
        timeout_sec=1,
    )
    manager = TokenManager(
        issuer,
        refresh_safety_margin_sec=0,
        now_fn=lambda: datetime(2026, 11, 22, tzinfo=timezone.utc),
    )

    token = await manager.get_valid_token()

    assert manager.status() == AuthStatus.VALID
    assert token.token_type.lower() == "bearer"
    assert token.expires_at.year == 2099
    assert len(transport.requests) == 1
    assert transport.requests[0].url == "https://mockapi.invalid/oauth2/token"
    assert "mock-token-value" not in repr(manager)
