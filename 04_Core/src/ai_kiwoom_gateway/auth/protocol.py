"""Token issuer protocol."""

from __future__ import annotations

from typing import Protocol

from ai_kiwoom_gateway.auth.models import AccessToken


class TokenIssuer(Protocol):
    async def issue_token(self) -> AccessToken:
        ...
