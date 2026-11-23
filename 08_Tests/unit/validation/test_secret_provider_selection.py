from __future__ import annotations

import argparse

import pytest

import ai_kiwoom_gateway.config.secrets as secrets_module
from ai_kiwoom_gateway.config.secrets import (
    EnvironmentSecretProvider,
    WindowsCredentialManagerSecretProvider,
)
from ai_kiwoom_gateway.errors import ConfigError
from ai_kiwoom_gateway.validation.secret_provider_selection import (
    add_secret_provider_argument,
    create_secret_provider,
)


def test_provider_selection_defaults_to_environment() -> None:
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)
    args = parser.parse_args([])
    provider = create_secret_provider(args.secret_provider)
    assert isinstance(provider, EnvironmentSecretProvider)


def test_provider_selection_accepts_explicit_environment() -> None:
    provider = create_secret_provider("environment")
    assert isinstance(provider, EnvironmentSecretProvider)


def test_provider_selection_accepts_windows_credential_manager_without_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_read(_target: str) -> str:
        raise AssertionError("provider construction must not read credentials")

    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        unexpected_read,
    )
    provider = create_secret_provider("windows-credential-manager")
    assert isinstance(provider, WindowsCredentialManagerSecretProvider)


def test_provider_selection_rejects_unknown_provider_without_fallback() -> None:
    with pytest.raises(ConfigError, match="unsupported secret provider"):
        create_secret_provider("unknown")


def test_provider_selection_cli_rejects_unknown_choice() -> None:
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)
    with pytest.raises(SystemExit):
        parser.parse_args(["--secret-provider", "unknown"])
