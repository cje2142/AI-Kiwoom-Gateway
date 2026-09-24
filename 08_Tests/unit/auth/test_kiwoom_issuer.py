import json

import pytest
from zoneinfo import ZoneInfoNotFoundError

import ai_kiwoom_gateway.auth.kiwoom_issuer as kiwoom_issuer_module
from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.errors import AuthError
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


class Secrets:
    def get_app_key(self) -> str:
        return "app-key"

    def get_app_secret(self) -> str:
        return "app-secret"


@pytest.mark.asyncio
async def test_issuer_builds_official_token_body_and_parses_response() -> None:
    transport = FakeRestTransport()
    transport.enqueue_response(
        http_status=200,
        body_bytes=json.dumps(
            {
                "expires_dt": "20260925130000",
                "token_type": "bearer",
                "token": "token-value",
                "return_code": 0,
                "return_msg": "정상",
            }
        ).encode(),
    )

    issuer = KiwoomTokenIssuer(
        base_url="https://mockapi.kiwoom.com",
        token_path="/oauth2/token",
        transport=transport,
        secrets=Secrets(),
        timeout_sec=5,
    )

    token = await issuer.issue_token()
    sent = json.loads(
        transport.requests[0].body.decode()
    )

    assert sent == {
        "grant_type": "client_credentials",
        "appkey": "app-key",
        "secretkey": "app-secret",
    }
    assert token.token == "token-value"
    assert token.token_type == "bearer"
    assert token.expires_at.tzinfo is not None


@pytest.mark.asyncio
async def test_issuer_rejects_provider_error() -> None:
    transport = FakeRestTransport()
    transport.enqueue_response(
        http_status=200,
        body_bytes=b'{"return_code":100,"return_msg":"failed"}',
    )

    issuer = KiwoomTokenIssuer(
        base_url="https://mockapi.kiwoom.com",
        token_path="/oauth2/token",
        transport=transport,
        secrets=Secrets(),
        timeout_sec=5,
    )

    with pytest.raises(AuthError):
        await issuer.issue_token()


@pytest.mark.asyncio
async def test_issuer_reports_missing_timezone_database_clearly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transport = FakeRestTransport()
    transport.enqueue_response(
        http_status=200,
        body_bytes=json.dumps(
            {
                "expires_dt": "20260925130000",
                "token_type": "bearer",
                "token": "token-value",
                "return_code": 0,
            }
        ).encode(),
    )

    def missing_zone(key: str):
        raise ZoneInfoNotFoundError(key)

    monkeypatch.setattr(
        kiwoom_issuer_module,
        "ZoneInfo",
        missing_zone,
    )

    issuer = KiwoomTokenIssuer(
        base_url="https://mockapi.kiwoom.com",
        token_path="/oauth2/token",
        transport=transport,
        secrets=Secrets(),
        timeout_sec=5,
    )

    with pytest.raises(
        AuthError,
        match="timezone database unavailable",
    ):
        await issuer.issue_token()
