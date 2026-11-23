"""Explicit secret-provider selection for offline composition and tests.

The default remains EnvironmentSecretProvider. Windows Credential Manager
must be selected explicitly. Construction does not read credential values.
This module performs no network, OAuth, or persistence operations.
"""

from __future__ import annotations

import argparse

from ai_kiwoom_gateway.config.secrets import (
    EnvironmentSecretProvider,
    SecretProvider,
    WindowsCredentialManagerSecretProvider,
)
from ai_kiwoom_gateway.errors import ConfigError


PROVIDER_ENVIRONMENT = "environment"
PROVIDER_WINDOWS_CREDENTIAL_MANAGER = "windows-credential-manager"


def add_secret_provider_argument(parser: argparse.ArgumentParser) -> None:
    """Register a fail-closed provider selector; environment remains default."""
    parser.add_argument(
        "--secret-provider",
        choices=(PROVIDER_ENVIRONMENT, PROVIDER_WINDOWS_CREDENTIAL_MANAGER),
        default=PROVIDER_ENVIRONMENT,
        help=(
            "Credential source (default: environment). "
            "Windows Credential Manager requires explicit selection."
        ),
    )


def create_secret_provider(provider_name: str) -> SecretProvider:
    """Construct the selected provider without fetching any secret values."""
    if provider_name == PROVIDER_ENVIRONMENT:
        return EnvironmentSecretProvider(
            app_key_env="KIWOOM_APP_KEY",
            app_secret_env="KIWOOM_APP_SECRET",
        )
    if provider_name == PROVIDER_WINDOWS_CREDENTIAL_MANAGER:
        return WindowsCredentialManagerSecretProvider()
    raise ConfigError(f"unsupported secret provider: {provider_name!r}")
