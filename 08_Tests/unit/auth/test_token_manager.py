from datetime import datetime, timedelta, timezone
import asyncio

import pytest

from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.auth.token_manager import AuthStatus, TokenManager


class FakeIssuer:
    def __init__(self, now: datetime) -> None:
        self.now = now
        self.calls = 0

    async def issue_token(self) -> AccessToken:
        self.calls += 1
        await asyncio.sleep(0)
        return AccessToken(
            "secret-token",
            "Bearer",
            self.now + timedelta(hours=1),
        )


@pytest.mark.asyncio
async def test_token_manager_reuses_valid_token() -> None:
    now = datetime(2026, 9, 24, tzinfo=timezone.utc)
    issuer = FakeIssuer(now)
    manager = TokenManager(
        issuer,
        refresh_safety_margin_sec=300,
        now_fn=lambda: now,
    )

    first = await manager.get_valid_token()
    second = await manager.get_valid_token()

    assert first is second
    assert issuer.calls == 1
    assert manager.status() == AuthStatus.VALID
    assert "secret-token" not in repr(first)


@pytest.mark.asyncio
async def test_concurrent_refresh_is_single_flight() -> None:
    now = datetime(2026, 9, 24, tzinfo=timezone.utc)
    issuer = FakeIssuer(now)
    manager = TokenManager(
        issuer,
        refresh_safety_margin_sec=300,
        now_fn=lambda: now,
    )

    tokens = await asyncio.gather(
        *(manager.get_valid_token() for _ in range(10))
    )

    assert len({id(token) for token in tokens}) == 1
    assert issuer.calls == 1
