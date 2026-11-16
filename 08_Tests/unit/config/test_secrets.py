import pytest

import ai_kiwoom_gateway.config.secrets as secrets_module
from ai_kiwoom_gateway.config.secrets import (
    EnvironmentSecretProvider,
    WindowsCredentialManagerSecretProvider,
)
from ai_kiwoom_gateway.errors import ConfigError


def test_environment_secret_provider_reads_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KIWOOM_APP_KEY", "key-value")
    monkeypatch.setenv("KIWOOM_APP_SECRET", "secret-value")
    provider = EnvironmentSecretProvider()
    assert provider.get_app_key() == "key-value"
    assert provider.get_app_secret() == "secret-value"


def test_environment_secret_provider_rejects_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("KIWOOM_APP_KEY", raising=False)
    provider = EnvironmentSecretProvider()
    with pytest.raises(ConfigError):
        provider.get_app_key()


def test_windows_credential_manager_provider_reads_named_targets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values = {
        "AI-Kiwoom-Gateway/KIWOOM_APP_KEY": "test-key",
        "AI-Kiwoom-Gateway/KIWOOM_APP_SECRET": "test-secret",
    }
    requested: list[str] = []

    def fake_read(target: str) -> str:
        requested.append(target)
        return values[target]

    monkeypatch.setattr(secrets_module, "_read_windows_generic_credential", fake_read)
    provider = WindowsCredentialManagerSecretProvider()

    assert provider.get_app_key() == "test-key"
    assert provider.get_app_secret() == "test-secret"
    assert requested == list(values)


def test_windows_credential_manager_provider_rejects_missing_credential(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        lambda target: "",
    )
    provider = WindowsCredentialManagerSecretProvider()

    with pytest.raises(ConfigError, match="missing or empty"):
        provider.get_app_key()


def test_windows_credential_manager_provider_uses_explicit_targets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requested: list[str] = []
    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        lambda target: requested.append(target) or "test-value",
    )
    provider = WindowsCredentialManagerSecretProvider(
        app_key_target="custom/key",
        app_secret_target="custom/secret",
    )

    assert provider.get_app_key() == "test-value"
    assert provider.get_app_secret() == "test-value"
    assert requested == ["custom/key", "custom/secret"]
