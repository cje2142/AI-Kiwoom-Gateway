from __future__ import annotations

import argparse
from pathlib import Path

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


def test_runtime_cli_defaults_to_environment_without_reading_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reads: list[str] = []

    def tracked_getenv(name: str, default: str = "") -> str:
        reads.append(name)
        return default

    monkeypatch.setattr(secrets_module.os, "getenv", tracked_getenv)
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)
    args = parser.parse_args([])

    provider = create_secret_provider(args.secret_provider)

    assert args.secret_provider == PROVIDER_ENVIRONMENT
    assert isinstance(provider, EnvironmentSecretProvider)
    assert provider.app_key_env == "KIWOOM_APP_KEY"
    assert provider.app_secret_env == "KIWOOM_APP_SECRET"
    assert reads == []


def test_runtime_cli_allows_explicit_windows_provider_without_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reads: list[str] = []

    def unexpected_read(target: str) -> str:
        reads.append(target)
        raise AssertionError("credential access is forbidden during selection")

    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        unexpected_read,
    )
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)
    args = parser.parse_args(
        ["--secret-provider", PROVIDER_WINDOWS_CREDENTIAL_MANAGER]
    )

    provider = create_secret_provider(args.secret_provider)

    assert isinstance(provider, WindowsCredentialManagerSecretProvider)
    assert reads == []


def test_unknown_runtime_provider_is_rejected() -> None:
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)

    with pytest.raises(SystemExit):
        parser.parse_args(["--secret-provider", "unknown"])

    with pytest.raises(ConfigError, match="unsupported secret provider"):
        create_secret_provider("unknown")


def test_windows_provider_missing_entry_never_falls_back_to_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KIWOOM_APP_KEY", "sentinel-must-not-be-used")

    def missing(_target: str) -> str:
        raise ConfigError("credential missing in mocked store")

    monkeypatch.setattr(
        secrets_module,
        "_read_windows_generic_credential",
        missing,
    )
    provider = create_secret_provider(PROVIDER_WINDOWS_CREDENTIAL_MANAGER)

    with pytest.raises(ConfigError, match="credential missing"):
        provider.get_app_key()


def test_ops_runner_passes_provider_choice_without_reading_secret_values() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    runner = repo_root / "10_Ops" / "scripts" / "run_rest_shadow_series.ps1"
    source = runner.read_text(encoding="utf-8")

    assert '[string]$SecretProvider = "environment"' in source
    assert '[ValidateSet("environment", "windows-credential-manager")]' in source
    assert '$args = @(' in source
    assert '"--secret-provider", $SecretProvider' in source
    assert 'if ($SecretProvider -eq "environment")' in source
    assert "GetEnvironmentVariable" in source
