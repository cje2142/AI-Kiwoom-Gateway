from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from ai_kiwoom_gateway.capture import windows_target_context as target


def _fake_windows(monkeypatch):
    monkeypatch.setattr(target.sys, "platform", "win32")
    monkeypatch.setattr(target.platform, "python_implementation", lambda: "CPython")
    monkeypatch.setattr(target.platform, "python_version", lambda: "3.12.10")
    monkeypatch.setattr(target.sysconfig, "get_config_var", lambda _name: "cp312-win_amd64")
    monkeypatch.setattr(target.sysconfig, "get_platform", lambda: "win_amd64")
    monkeypatch.setattr(target.sys, "getwindowsversion", lambda: SimpleNamespace(build=22631))


def test_observer_rejects_non_windows(monkeypatch, tmp_path):
    monkeypatch.setattr(target.sys, "platform", "linux")
    with pytest.raises(target.WindowsTargetContextError, match="requires Windows"):
        target.observe_windows_target(tmp_path)


def test_observer_reports_runtime_and_explicitly_unproven_filesystem_identity(
    monkeypatch, tmp_path
):
    _fake_windows(monkeypatch)
    result = target.observe_windows_target(tmp_path)
    assert result.expected_target == {
        "python_implementation": "CPython",
        "python_version": "3.12.10",
        "abi": "cp312-win_amd64",
        "platform": "win_amd64",
    }
    assert result.expected_inventory_target == {
        **result.expected_target,
        "os_build": "22631",
        "filesystem_identity": "UNPROVEN",
    }
    assert len(result.install_root_observation) == 64
    assert result.install_root_observation != "UNPROVEN"


def test_observer_requires_existing_absolute_directory(monkeypatch, tmp_path):
    _fake_windows(monkeypatch)
    with pytest.raises(target.WindowsTargetContextError, match="directory"):
        target.observe_windows_target(tmp_path / "missing")
    with pytest.raises(target.WindowsTargetContextError, match="absolute"):
        target.observe_windows_target(Path("."))


def test_authenticated_root_id_rejects_unproven_or_noncanonical_values():
    with pytest.raises(target.WindowsTargetContextError, match="independently authenticated"):
        target.require_authenticated_install_root_id("UNPROVEN")
    with pytest.raises(target.WindowsTargetContextError, match="unavailable"):
        target.require_authenticated_install_root_id(" root-id ")
    assert target.require_authenticated_install_root_id("root-id-verified") == "root-id-verified"
