"""Explicit C4-5B test-only token fakes.

These fakes never use environment variables, OS credentials, HTTP clients,
sockets, subprocesses, or network I/O.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ai_kiwoom_gateway.auth.models import AccessToken


class FakeTokenIssuer:
    def __init__(self, *, transport) -> None:
        from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport
        if type(transport) is not FakeRestTransport:
            raise TypeError("FakeTokenIssuer requires exact FakeRestTransport")
        self._transport = transport
        self.issue_calls = 0

    async def issue_token(self) -> AccessToken:
        # No transport call: synthetic identity only. Tests that need actual
        # REST fixture requests use the collector's independently injected fake.
        self.issue_calls += 1
        return AccessToken(
            token="c4-5b-test-token",
            token_type="Bearer",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )


class FakeTokenProvider:
    """Explicit test-only async token provider with no external dependencies."""

    __c4_5b_fake_token_provider__ = True

    async def __call__(self) -> str:
        return "c4-5b-test-token"


def fake_token_provider() -> FakeTokenProvider:
    return FakeTokenProvider()
