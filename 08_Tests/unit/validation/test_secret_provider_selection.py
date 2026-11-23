from __future__ import annotations

import argparse
import asyncio
import importlib.util
from pathlib import Path

import pytest


def _load_capture_module():
    repo_root = Path(__file__).resolve().parents[3]
    script = (
        repo_root
        / "09_Validation"
        / "tools"
        / "capture_market_snapshot_production_readonly.py"
    )
    spec = importlib.util.spec_from_file_location(
        "capture_market_snapshot_production_readonly_under_test",
        script,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_provider_selection_defaults_to_environment() -> None:
    from ai_kiwoom_gateway.config.secrets import EnvironmentSecretProvider
    from ai_kiwoom_gateway.validation.secret_provider_selection import (
        add_secret_provider_argument,
        create_secret_provider,
    )
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)
    args = parser.parse_args([])
    assert isinstance(create_secret_provider(args.secret_provider), EnvironmentSecretProvider)


def test_provider_selection_accepts_explicit_environment() -> None:
    from ai_kiwoom_gateway.config.secrets import EnvironmentSecretProvider
    from ai_kiwoom_gateway.validation.secret_provider_selection import create_secret_provider
    assert isinstance(create_secret_provider("environment"), EnvironmentSecretProvider)


def test_provider_selection_accepts_windows_credential_manager_without_reading(monkeypatch) -> None:
    import ai_kiwoom_gateway.config.secrets as secrets_module
    from ai_kiwoom_gateway.config.secrets import WindowsCredentialManagerSecretProvider
    from ai_kiwoom_gateway.validation.secret_provider_selection import create_secret_provider
    def unexpected_read(_target: str) -> str:
        raise AssertionError("provider construction must not read credentials")
    monkeypatch.setattr(secrets_module, "_read_windows_generic_credential", unexpected_read)
    assert isinstance(create_secret_provider("windows-credential-manager"), WindowsCredentialManagerSecretProvider)


def test_provider_selection_rejects_unknown_provider_without_fallback() -> None:
    from ai_kiwoom_gateway.errors import ConfigError
    from ai_kiwoom_gateway.validation.secret_provider_selection import create_secret_provider
    with pytest.raises(ConfigError, match="unsupported secret provider"):
        create_secret_provider("unknown")


def test_provider_selection_cli_rejects_unknown_choice() -> None:
    from ai_kiwoom_gateway.validation.secret_provider_selection import add_secret_provider_argument
    parser = argparse.ArgumentParser()
    add_secret_provider_argument(parser)
    with pytest.raises(SystemExit):
        parser.parse_args(["--secret-provider", "unknown"])


def test_missing_production_ack_fails_before_provider_or_runtime_initialization(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    module = _load_capture_module()
    calls: list[str] = []

    def forbidden(name: str):
        def fail(*_args, **_kwargs):
            calls.append(name)
            raise AssertionError(f"{name} must not run without production ack")
        return fail

    monkeypatch.setattr(module, "create_secret_provider", forbidden("create_secret_provider"))
    monkeypatch.setattr(module.HttpxRestTransport, "__init__", forbidden("HttpxRestTransport"))
    monkeypatch.setattr(module.SQLiteStore, "open", forbidden("SQLiteStore.open"))
    monkeypatch.setattr(Path, "mkdir", forbidden("Path.mkdir"))
    monkeypatch.chdir(tmp_path)

    args = argparse.Namespace(
        ack_read_only_production=False,
        secret_provider="windows-credential-manager",
        db=None,
        manifest=None,
    )
    with pytest.raises(SystemExit, match="production validation requires --ack-read-only-production"):
        asyncio.run(module.run(args))

    assert calls == []
    assert list(tmp_path.iterdir()) == []
