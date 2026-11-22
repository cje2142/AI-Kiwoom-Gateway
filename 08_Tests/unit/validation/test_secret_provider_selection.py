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
    PROVIDER_ENVIRONMENT,
    PROVIDER_WINDOWS_CREDENTIAL_MANAGER,
    add_secret_provider_argument,
    create_secret_provider,
)


def test_cli_provider_selection_defaults_to_environment() -> None:
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)

    args = parser.parse_args([])

    assert args.secret_provider == PROVIDER_ENVIRONMENT
    assert isinstance(create_secret_provider(args.secret_provider), EnvironmentSecretProvider)


def test_explicit_environment_provider_uses_existing_environment_names() -> None:
    provider = create_secret_provider(PROVIDER_ENVIRONMENT)

    assert isinstance(provider, EnvironmentSecretProvider)
    assert provider.app_key_env == "KIWOOM_APP_KEY"
    assert provider.app_secret_env == "KIWOOM_APP_SECRET"


def test_explicit_windows_provider_constructs_without_reading_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_read(_target: str) -> str:
        raise AssertionError("provider construction must not read credentials")

    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        unexpected_read,
    )

    provider = create_secret_provider(PROVIDER_WINDOWS_CREDENTIAL_MANAGER)

    assert isinstance(provider, WindowsCredentialManagerSecretProvider)


def test_unknown_provider_fails_closed_without_environment_fallback() -> None:
    with pytest.raises(ConfigError, match="unsupported secret provider"):
        create_secret_provider("unknown")


def test_cli_rejects_unknown_provider_choice() -> None:
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)

    with pytest.raises(SystemExit):
        parser.parse_args(["--secret-provider", "unknown"])


def test_provider_selection_does_not_read_environment_or_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_read(_target: str) -> str:
        raise AssertionError("selection must not read credentials")

    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        unexpected_read,
    )
    monkeypatch.delenv("KIWOOM_APP_KEY", raising=False)
    monkeypatch.delenv("KIWOOM_APP_SECRET", raising=False)

    env_provider = create_secret_provider(PROVIDER_ENVIRONMENT)
    win_provider = create_secret_provider(PROVIDER_WINDOWS_CREDENTIAL_MANAGER)

    assert isinstance(env_provider, EnvironmentSecretProvider)
    assert isinstance(win_provider, WindowsCredentialManagerSecretProvider)
