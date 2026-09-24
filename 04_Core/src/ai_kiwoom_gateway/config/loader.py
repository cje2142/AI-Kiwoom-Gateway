"""JSON configuration loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.config.models import (
    ExecutionConfig,
    GatewayConfig,
    RestAuthConfig,
    RestConfig,
    StorageConfig,
)
from ai_kiwoom_gateway.errors import ConfigError


def _require_mapping(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{name} must be an object")
    return value


def load_gateway_config(path: str | Path) -> GatewayConfig:
    config_path = Path(path)
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {config_path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON config: {config_path}") from exc

    root = _require_mapping(raw, "config")
    rest_raw = _require_mapping(root.get("rest"), "rest")
    auth_raw = _require_mapping(rest_raw.get("auth"), "rest.auth")
    storage_raw = _require_mapping(root.get("storage"), "storage")
    execution_raw = _require_mapping(root.get("execution"), "execution")
    base_urls = _require_mapping(rest_raw.get("base_urls"), "rest.base_urls")

    try:
        config = GatewayConfig(
            version=str(root["version"]),
            mode=str(root["mode"]),
            environment=str(root["environment"]).upper(),
            timezone=str(root["timezone"]),
            rest=RestConfig(
                enabled=bool(rest_raw["enabled"]),
                collector_id=str(rest_raw["collector_id"]),
                base_urls={str(k).upper(): str(v) for k, v in base_urls.items()},
                timeout_sec=float(rest_raw["timeout_sec"]),
                auth=RestAuthConfig(
                    token_path=str(auth_raw["token_path"]),
                    refresh_safety_margin_sec=int(
                        auth_raw["refresh_safety_margin_sec"]
                    ),
                ),
            ),
            storage=StorageConfig(
                policy_file=Path(str(storage_raw["policy_file"]))
            ),
            execution=ExecutionConfig(
                enabled=bool(execution_raw["enabled"])
            ),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigError("missing or invalid gateway configuration field") from exc

    config.validate()
    return config
