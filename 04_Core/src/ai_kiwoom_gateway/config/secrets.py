"""Secret-provider contracts and environment implementation."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol

from ai_kiwoom_gateway.errors import ConfigError


class SecretProvider(Protocol):
    def get_app_key(self) -> str: ...
    def get_app_secret(self) -> str: ...


@dataclass(frozen=True)
class EnvironmentSecretProvider:
    app_key_env: str = "KIWOOM_APP_KEY"
    app_secret_env: str = "KIWOOM_APP_SECRET"

    def _read(self, name: str) -> str:
        value = os.getenv(name, "").strip()
        if not value:
            raise ConfigError(f"required secret environment variable is missing: {name}")
        return value

    def get_app_key(self) -> str:
        return self._read(self.app_key_env)

    def get_app_secret(self) -> str:
        return self._read(self.app_secret_env)
