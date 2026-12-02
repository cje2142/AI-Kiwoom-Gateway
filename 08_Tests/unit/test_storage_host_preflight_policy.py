from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY = REPO_ROOT / "10_Ops" / "config" / "storage_ingestion_host_v0.1.json"
SCRIPT = REPO_ROOT / "10_Ops" / "scripts" / "test_storage_host_preflight.ps1"


def _run(tmp_path: Path, policy: dict) -> subprocess.CompletedProcess[str]:
    policy_path = tmp_path / "policy.json"
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    return subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT),
            "-PolicyPath",
            str(policy_path),
        ],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


@pytest.mark.skipif(__import__("shutil").which("powershell.exe") is None, reason="Windows PowerShell required")
def test_storage_host_policy_preflight_accepts_only_disabled_synthetic_policy(tmp_path):
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    result = _run(tmp_path, policy)
    assert result.returncode == 0, result.stderr + result.stdout
    payload = json.loads(result.stdout)
    assert payload["verdict"] == "POLICY_VALID_DISABLED"
    assert payload["enabled"] is False
    assert payload["activation_authorized"] is False
    assert payload["network_start_performed"] is False
    assert payload["database_opened"] is False


@pytest.mark.skipif(__import__("shutil").which("powershell.exe") is None, reason="Windows PowerShell required")
@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda p: p.update(enabled=True), "ACTIVATION_FLAG_INVALID"),
        (lambda p: p.update(activation_authorized=True), "ACTIVATION_FLAG_INVALID"),
        (lambda p: p.update(mode="PRODUCTION"), "MODE_NOT_SYNTHETIC"),
        (lambda p: p.update(network_start_allowed=True), "SAFETY_INVARIANT_CHANGED"),
        (lambda p: p.update(execution_enabled=True), "SAFETY_INVARIANT_CHANGED"),
        (lambda p: p.update(database_relative_path="C:\\production\\db.sqlite"), "ABSOLUTE_PATH_REJECTED"),
        (lambda p: p.update(queue_maxsize=0), "CAPACITY_INVALID"),
        (lambda p: p.update(disk_free_floor_bytes=1), "DISK_FLOOR_TOO_LOW"),
    ],
)
def test_storage_host_policy_preflight_blocks_unsafe_values(tmp_path, mutate, reason):
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    mutate(policy)
    result = _run(tmp_path, policy)
    assert result.returncode == 2
    payload = json.loads(result.stdout)
    assert payload["verdict"] == "BLOCKED"
    assert payload["reason_code"] == reason
    assert payload["enabled"] is False
    assert payload["activation_authorized"] is False
    assert payload["network_start_performed"] is False
    assert payload["database_opened"] is False
