"""Kiwoom OAuth token issuer bound to the official token contract."""

from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.config.secrets import SecretProvider
from ai_kiwoom_gateway.errors import AuthError
from ai_kiwoom_gateway.transport.models import TransportRequest
from ai_kiwoom_gateway.transport.protocol import RestTransport


class KiwoomTokenIssuer:
    def __init__(
        self,
        *,
        base_url: str,
        token_path: str,
        transport: RestTransport,
        secrets: SecretProvider,
        timeout_sec: float,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token_path = token_path
        self._transport = transport
        self._secrets = secrets
        self._timeout_sec = timeout_sec

    async def issue_token(self) -> AccessToken:
        body = json.dumps(
            {
                "grant_type": "client_credentials",
                "appkey": self._secrets.get_app_key(),
                "secretkey": self._secrets.get_app_secret(),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        response = await self._transport.request(
            TransportRequest(
                request_id="oauth-token",
                method="POST",
                url=f"{self._base_url}{self._token_path}",
                headers={
                    "Content-Type": "application/json;charset=UTF-8"
                },
                body=body,
                timeout_sec=self._timeout_sec,
            )
        )

        if response.http_status < 200 or response.http_status >= 300:
            raise AuthError(
                f"token endpoint HTTP status {response.http_status}"
            )

        try:
            payload = json.loads(
                response.body_bytes.decode("utf-8")
            )
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AuthError(
                "token endpoint returned invalid JSON"
            ) from exc

        return_code = payload.get("return_code", 0)
        if return_code != 0:
            msg = str(
                payload.get(
                    "return_msg",
                    "provider token error",
                )
            )
            raise AuthError(
                f"provider token error code={return_code}: {msg}"
            )

        try:
            expires_raw = str(payload["expires_dt"])
            token_type = str(payload["token_type"])
            token = str(payload["token"])
        except (KeyError, TypeError) as exc:
            raise AuthError(
                "token response missing required fields"
            ) from exc

        try:
            expires_naive = datetime.strptime(
                expires_raw,
                "%Y%m%d%H%M%S",
            )
        except ValueError as exc:
            raise AuthError(
                "token response has invalid expires_dt"
            ) from exc

        try:
            seoul_tz = ZoneInfo("Asia/Seoul")
        except ZoneInfoNotFoundError as exc:
            raise AuthError(
                "timezone database unavailable for Asia/Seoul; "
                "install project dependencies including tzdata"
            ) from exc

        expires_at = expires_naive.replace(tzinfo=seoul_tz)

        return AccessToken(
            token=token,
            token_type=token_type,
            expires_at=expires_at,
        )
