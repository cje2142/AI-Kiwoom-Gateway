"""Explicit secret-provider selection for the bounded Production capture tool.

The default remains process-environment credentials. Windows Credential Manager
is available only through an explicit CLI selection and is never auto-fallback.
"""

from __future__ import annotations

import argparse

from ai_kiwoom_gateway.config.secrets import (
    EnvironmentSecretProvider,
    SecretProvider,
    WindowsCredentialManagerSecretProvider,
)
from ai_kiwoom_gateway.errors import ConfigError


def add_secret_provider_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--secret-provider",
        choices=("environment", "windows-credential-manager"),
        default="environment",
        help=(
            "Credential source. The default is process environment; "
            "Windows Credential Manager must be selected explicitly."
        ),
    )


def create_secret_provider(provider_name: str) -> SecretProvider:
    """Create the selected provider without reading any credential values."""
    if provider_name == "environment":
        return EnvironmentSecretProvider(
            app_key_env="KIWOOM_APP_KEY",
            app_secret_env="KIWOOM_APP_SECRET",
        )
    if provider_name == "windows-credential-manager":
        return WindowsCredentialManagerSecretProvider()
    raise ConfigError(f"unsupported secret provider: {provider_name!r}")
