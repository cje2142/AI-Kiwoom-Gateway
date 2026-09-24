"""Allowlist-based request-context sanitizer."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any


_ALWAYS_DENIED = {
    "authorization",
    "token",
    "access_token",
    "refresh_token",
    "app_key",
    "appkey",
    "app_secret",
    "appsecret",
    "secret",
    "secretkey",
    "password",
}


def sanitize_request_context(
    context: Mapping[str, Any],
    *,
    allowed_keys: Iterable[str],
) -> dict[str, Any]:
    allowed = {key.casefold(): key for key in allowed_keys}
    sanitized: dict[str, Any] = {}

    for key, value in context.items():
        folded = key.casefold()
        if folded in _ALWAYS_DENIED:
            continue
        if folded not in allowed:
            continue
        sanitized[allowed[folded]] = value

    return sanitized
