from __future__ import annotations

import os

import pytest

import ai_kiwoom_gateway.config.secrets as secrets_module
from ai_kiwoom_gateway.config.secrets import (
    ConfigError,
    EnvironmentSecretProvider,
    WindowsCredentialManagerSecretProvider,
)


def test_environment_provider_reads_only_when_consumer_requests_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TEST_KIWOOM_KEY", "test-key")
    monkeypatch.setenv("TEST_KIWOOM_SECRET", "test-secret")
    provider = EnvironmentSecretProvider(
        app_key_env="TEST_KIWOOM_KEY",
        app_secret_env="TEST_KIWOOM_SECRET",
    )

    # Provider construction is inert; values are returned only on request.
    assert isinstance(provider, EnvironmentSecretProvider)
    assert provider.get_app_key() == "test-key"
    assert provider.get_app_secret() == "test-secret"


def test_windows_provider_reads_targets_only_when_requested(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reads: list[str] = []

    def fake_read(target: str) -> str:
        reads.append(target)
        return f"fake-value-for:{target}"

    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        fake_read,
    )
    provider = WindowsCredentialManagerSecretProvider()

    assert reads == []
    assert provider.get_app_key() == f"fake-value-for:{provider.app_key_target}"
    assert reads == [provider.app_key_target]
    assert provider.get_app_secret() == f"fake-value-for:{provider.app_secret_target}"
    assert reads == [provider.app_key_target, provider.app_secret_target]


def test_windows_provider_missing_entry_fails_closed_without_environment_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KIWOOM_APP_KEY", "must-not-be-used")
    monkeypatch.setenv("KIWOOM_APP_SECRET", "must-not-be-used")

    def missing_credential(_target: str) -> str:
        raise ConfigError("fake credential unavailable")

    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        missing_credential,
    )
    provider = WindowsCredentialManagerSecretProvider()

    with pytest.raises(ConfigError, match="fake credential unavailable"):
        provider.get_app_key()


def test_environment_provider_missing_secret_raises_config_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TEST_KIWOOM_KEY", raising=False)
    monkeypatch.delenv("TEST_KIWOOM_SECRET", raising=False)
    provider = EnvironmentSecretProvider(
        app_key_env="TEST_KIWOOM_KEY",
        app_secret_env="TEST_KIWOOM_SECRET",
    )

    with pytest.raises(ConfigError, match="TEST_KIWOOM_KEY"):
        provider.get_app_key()
