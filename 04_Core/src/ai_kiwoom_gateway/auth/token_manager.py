"""Concurrency-safe access-token lifecycle manager."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from enum import Enum
from typing import Callable

from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.auth.protocol import TokenIssuer
from ai_kiwoom_gateway.errors import AuthError


class AuthStatus(str, Enum):
    UNINITIALIZED = "UNINITIALIZED"
    VALID = "VALID"
    REFRESHING = "REFRESHING"
    EXPIRED = "EXPIRED"
    FAILED = "FAILED"


class TokenManager:
    def __init__(
        self,
        issuer: TokenIssuer,
        *,
        refresh_safety_margin_sec: int = 300,
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        if refresh_safety_margin_sec < 0:
            raise ValueError("refresh_safety_margin_sec must be >= 0")
        self._issuer = issuer
        self._margin = refresh_safety_margin_sec
        self._now_fn = now_fn or (lambda: datetime.now(timezone.utc))
        self._token: AccessToken | None = None
        self._status = AuthStatus.UNINITIALIZED
        self._lock = asyncio.Lock()

    def status(self) -> AuthStatus:
        if self._status == AuthStatus.VALID and self._token is not None:
            if not self._token.is_valid(
                now=self._now_fn(),
                safety_margin_sec=self._margin,
            ):
                return AuthStatus.EXPIRED
        return self._status

    async def get_valid_token(self) -> AccessToken:
        token = self._token
        if token is not None and token.is_valid(
            now=self._now_fn(),
            safety_margin_sec=self._margin,
        ):
            self._status = AuthStatus.VALID
            return token
        return await self.refresh()

    async def refresh(self) -> AccessToken:
        async with self._lock:
            token = self._token
            if token is not None and token.is_valid(
                now=self._now_fn(),
                safety_margin_sec=self._margin,
            ):
                self._status = AuthStatus.VALID
                return token

            self._status = AuthStatus.REFRESHING
            try:
                issued = await self._issuer.issue_token()
            except Exception as exc:
                self._status = AuthStatus.FAILED
                if isinstance(exc, AuthError):
                    raise
                raise AuthError("token issuance failed") from exc

            if not issued.is_valid(
                now=self._now_fn(),
                safety_margin_sec=self._margin,
            ):
                self._status = AuthStatus.FAILED
                raise AuthError("issuer returned token with insufficient validity")

            self._token = issued
            self._status = AuthStatus.VALID
            return issued
