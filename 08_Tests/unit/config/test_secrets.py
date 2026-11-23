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


def test_environment_secret_provider_rejects_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KIWOOM_APP_KEY", raising=False)
    with pytest.raises(ConfigError):
        EnvironmentSecretProvider().get_app_key()


def test_generic_credential_blob_decodes_utf8() -> None:
    assert secrets_module._decode_generic_credential_blob(b"plain-ascii") == "plain-ascii"


@pytest.mark.parametrize("blob", [b"", b"   ", bytes((0xFF, 0xFE))])
def test_generic_credential_blob_rejects_empty_or_invalid_data(blob: bytes) -> None:
    with pytest.raises(ConfigError):
        secrets_module._decode_generic_credential_blob(blob)


def test_windows_provider_reads_only_named_targets(monkeypatch: pytest.MonkeyPatch) -> None:
    requested: list[str] = []

    def fake_read(target: str) -> str:
        requested.append(target)
        return "synthetic-value"

    monkeypatch.setattr(secrets_module, "_read_windows_generic_credential", fake_read)
    provider = WindowsCredentialManagerSecretProvider()
    assert provider.get_app_key() == "synthetic-value"
    assert provider.get_app_secret() == "synthetic-value"
    assert requested == [
        "AI-Kiwoom-Gateway/KIWOOM_APP_KEY",
        "AI-Kiwoom-Gateway/KIWOOM_APP_SECRET",
    ]


def test_windows_provider_does_not_fallback_to_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KIWOOM_APP_KEY", "must-not-be-used")
    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        lambda _target: (_ for _ in ()).throw(ConfigError("credential missing")),
    )
    with pytest.raises(ConfigError, match="credential missing"):
        WindowsCredentialManagerSecretProvider().get_app_key()


def test_windows_provider_rejects_non_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(secrets_module.os, "name", "posix")
    with pytest.raises(ConfigError, match="only on Windows"):
        secrets_module._read_windows_generic_credential("test/target")
