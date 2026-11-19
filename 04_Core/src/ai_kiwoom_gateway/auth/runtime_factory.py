"""Lazy composition for the REST OAuth token lifecycle."""

from __future__ import annotations

from dataclasses import dataclass

from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.config.models import RestAuthConfig
from ai_kiwoom_gateway.config.secrets import SecretProvider
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
from ai_kiwoom_gateway.transport.protocol import RestTransport


@dataclass(frozen=True)
class RestAuthRuntime:
    """Constructed auth components; construction itself performs no I/O."""

    transport: RestTransport
    issuer: KiwoomTokenIssuer
    token_manager: TokenManager


def create_rest_auth_runtime(
    *,
    base_url: str,
    config: RestAuthConfig,
    secrets: SecretProvider,
    transport: RestTransport | None = None,
    timeout_sec: float = 10.0,
) -> RestAuthRuntime:
    """Compose REST auth components without reading secrets or requesting a token.

    Token issuance remains lazy and occurs only when TokenManager is asked for a
    valid token. Supplying a transport allows deterministic offline testing.
    """
    config.validate()
    selected_transport = transport or HttpxRestTransport()
    issuer = KiwoomTokenIssuer(
        base_url=base_url,
        token_path=config.token_path,
        transport=selected_transport,
        secrets=secrets,
        timeout_sec=timeout_sec,
    )
    manager = TokenManager(
        issuer,
        refresh_safety_margin_sec=config.refresh_safety_margin_sec,
    )
    return RestAuthRuntime(
        transport=selected_transport,
        issuer=issuer,
        token_manager=manager,
    )
