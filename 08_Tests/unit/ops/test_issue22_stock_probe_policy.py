import json
import subprocess
import shutil
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
POLICY = REPO_ROOT / "10_Ops" / "scripts" / "issue22_stock_probe_policy.ps1"
RESULT_MARKER = "@@RESULT@@"


def _powershell():
    exe = shutil.which("powershell.exe") or shutil.which("powershell")
    if not exe:
        pytest.skip("Windows PowerShell unavailable")
    return exe


def _run(tmp_path, overrides=None):
    values = dict(
        ExecutionEnabled=False,
        OrdersAuthorized=False,
        CheckpointState="CLEAR",
        AdapterIdentity="VERIFIED",
        ConsumerHealth="READY",
        DownstreamCheckpointsVerified=True,
        FuturesRealtimeRegistered=True,
        StockStatusAvailable=True,
        StockEnabled=True,
        StockRegistered=True,
        StockSymbols=["005930"],
        Symbol="005930",
        Endpoint="0D",
        DurationSec=60,
        ReconnectAttempts=0,
        OperatorApprovedLifecycle=True,
    )
    values.update(overrides or {})
    policy = str(POLICY).replace("'", "''")
    args = []
    for name, value in values.items():
        param = "-" + name
        if isinstance(value, bool):
            rendered = "$true" if value else "$false"
        elif isinstance(value, list):
            rendered = "@(" + ",".join("'" + str(v).replace("'", "''") + "'" for v in value) + ")"
        elif isinstance(value, int):
            rendered = str(value)
        else:
            rendered = "'" + str(value).replace("'", "''") + "'"
        args.extend([param, rendered])
    # Use a temporary PowerShell script; dot-source only the pure helper.
    command_text = ". '" + policy + "'\n$r = Test-Issue22StockProbePolicy " + " ".join(
        args[i] + " " + args[i+1] for i in range(0, len(args), 2)
    ) + "\n$r | ConvertTo-Json -Compress"
    script = tmp_path / "policy-harness.ps1"
    script.write_text(command_text, encoding="utf-8-sig")
    completed = subprocess.run(
        [_powershell(), "-NoLogo", "-NoProfile", "-NonInteractive",
         "-ExecutionPolicy", "Bypass", "-File", str(script)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=20, check=False,
    )
    assert completed.returncode == 0, f"exit={completed.returncode}\n{completed.stdout}\n{completed.stderr}"
    json_lines = [line for line in completed.stdout.splitlines() if line.startswith("{") and "reason_code" in line]
    assert len(json_lines) == 1, completed.stdout
    return json.loads(json_lines[0])


def test_complete_preflight_passes_without_actions(tmp_path):
    result = _run(tmp_path)
    assert result["allowed"] is True
    assert result["reason_code"] == "PREFLIGHT_POLICY_PASS"
    assert result["process_control_performed"] is False
    assert result["execution_used"] is False
    assert result["orders_used"] is False


@pytest.mark.parametrize("overrides,reason", [
    ({"ExecutionEnabled": True}, "SAFETY_INVARIANT_VIOLATION"),
    ({"OrdersAuthorized": True}, "SAFETY_INVARIANT_VIOLATION"),
    ({"CheckpointState": "ACTIVE"}, "PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN"),
    ({"CheckpointState": "UNKNOWN"}, "PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN"),
    ({"AdapterIdentity": "UNKNOWN"}, "ADAPTER_IDENTITY_UNVERIFIED"),
    ({"AdapterIdentity": "MISMATCH"}, "ADAPTER_IDENTITY_UNVERIFIED"),
    ({"ConsumerHealth": "UNKNOWN"}, "CONSUMER_NOT_READY_OR_UNKNOWN"),
    ({"DownstreamCheckpointsVerified": False}, "DOWNSTREAM_CHECKPOINTS_UNVERIFIED"),
    ({"FuturesRealtimeRegistered": False}, "FUTURES_BASE_NOT_READY"),
    ({"StockStatusAvailable": False}, "STOCK_STATUS_UNAVAILABLE"),
    ({"StockEnabled": False, "StockRegistered": False}, "STOCK_SUBSCRIPTION_MISSING"),
    ({"StockSymbols": []}, "STOCK_SYMBOL_SET_NOT_EXACTLY_005930"),
    ({"StockSymbols": ["005930", "000660"]}, "STOCK_SYMBOL_SET_NOT_EXACTLY_005930"),
    ({"Symbol": "000660"}, "SYMBOL_NOT_APPROVED"),
    ({"Endpoint": "0B"}, "ENDPOINT_NOT_APPROVED"),
    ({"DurationSec": 61}, "DURATION_OUT_OF_BOUNDS"),
    ({"DurationSec": 0}, "DURATION_OUT_OF_BOUNDS"),
    ({"ReconnectAttempts": 1}, "RECONNECT_RETRIES_FORBIDDEN"),
    ({"OperatorApprovedLifecycle": False}, "LIFECYCLE_APPROVAL_REQUIRED"),
])
def test_preflight_fails_closed(tmp_path, overrides, reason):
    result = _run(tmp_path, overrides)
    assert result["allowed"] is False
    assert result["reason_code"] == reason
    assert result["process_control_performed"] is False
    assert result["login_performed"] is False
    assert result["execution_used"] is False
    assert result["orders_used"] is False
