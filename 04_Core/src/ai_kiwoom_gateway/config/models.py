"""Typed runtime configuration models."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from ai_kiwoom_gateway.errors import ConfigError


_VALID_ENVIRONMENTS = {"MOCK", "PRODUCTION"}


@dataclass(frozen=True)
class RestAuthConfig:
    token_path: str
    refresh_safety_margin_sec: int

    def validate(self) -> None:
        if not self.token_path.startswith("/"):
            raise ConfigError("rest.auth.token_path must start with '/'")
        if self.refresh_safety_margin_sec < 0:
            raise ConfigError("refresh_safety_margin_sec must be >= 0")


@dataclass(frozen=True)
class RestConfig:
    enabled: bool
    collector_id: str
    base_urls: Mapping[str, str]
    timeout_sec: float
    auth: RestAuthConfig

    def validate(self) -> None:
        if not self.collector_id.strip():
            raise ConfigError("rest.collector_id must be non-empty")
        if self.timeout_sec <= 0:
            raise ConfigError("rest.timeout_sec must be > 0")
        missing = _VALID_ENVIRONMENTS.difference(self.base_urls)
        if missing:
            raise ConfigError(f"rest.base_urls missing: {sorted(missing)}")
        for env, url in self.base_urls.items():
            if env in _VALID_ENVIRONMENTS and not (
                url.startswith("https://") or url.startswith("http://")
            ):
                raise ConfigError(f"rest.base_urls[{env}] must be an HTTP(S) URL")
        self.auth.validate()


@dataclass(frozen=True)
class StorageConfig:
    policy_file: Path


@dataclass(frozen=True)
class ExecutionConfig:
    enabled: bool

    def validate(self) -> None:
        if self.enabled:
            raise ConfigError("execution must remain disabled in Gateway v0.1")


@dataclass(frozen=True)
class GatewayConfig:
    version: str
    mode: str
    environment: str
    timezone: str
    rest: RestConfig
    storage: StorageConfig
    execution: ExecutionConfig

    def validate(self) -> None:
        if self.mode != "READ_ONLY":
            raise ConfigError("mode must be READ_ONLY")
        if self.environment not in _VALID_ENVIRONMENTS:
            raise ConfigError(
                f"environment must be one of {sorted(_VALID_ENVIRONMENTS)}"
            )
        if self.timezone != "Asia/Seoul":
            raise ConfigError("timezone must be Asia/Seoul for v0.1")
        self.rest.validate()
        self.execution.validate()

    @property
    def rest_base_url(self) -> str:
        return self.rest.base_urls[self.environment]
