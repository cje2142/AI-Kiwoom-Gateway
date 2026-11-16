from __future__ import annotations

import argparse
import asyncio
import importlib.util
from pathlib import Path

import pytest


def _load_capture_module():
    repo_root = Path(__file__).resolve().parents[4]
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

    monkeypatch.setattr(
        module,
        "create_secret_provider",
        forbidden("create_secret_provider"),
    )
    monkeypatch.setattr(
        module.HttpxRestTransport,
        "__init__",
        forbidden("HttpxRestTransport"),
    )
    monkeypatch.setattr(
        module.SQLiteStore,
        "open",
        forbidden("SQLiteStore.open"),
    )
    monkeypatch.setattr(
        Path,
        "mkdir",
        forbidden("Path.mkdir"),
    )
    monkeypatch.chdir(tmp_path)

    args = argparse.Namespace(
        ack_read_only_production=False,
        secret_provider="windows-credential-manager",
        db=None,
        manifest=None,
    )

    with pytest.raises(
        SystemExit,
        match="production validation requires --ack-read-only-production",
    ):
        asyncio.run(module.run(args))

    assert calls == []
    assert list(tmp_path.iterdir()) == []
