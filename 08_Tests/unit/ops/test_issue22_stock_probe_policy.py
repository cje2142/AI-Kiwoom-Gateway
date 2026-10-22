import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
POLICY = REPO_ROOT / "10_Ops" / "scripts" / "issue22_stock_probe_policy.ps1"
GUARD = REPO_ROOT / "10_Ops" / "scripts" / "shared_gateway_guard.ps1"
STATE = REPO_ROOT / "10_Ops" / "scripts" / "shared_gateway_state.ps1"
ACTION = REPO_ROOT / "10_Ops" / "scripts" / "controlled_gateway_action.ps1"
CONFIG = REPO_ROOT / "10_Ops" / "config" / "ops_config_v0.1.json"


def _powershell():
    exe = shutil.which("powershell.exe") or shutil.which("powershell")
    if not exe:
        pytest.skip("Windows PowerShell unavailable")
    return exe


def _run_policy(tmp_path, overrides=None):
    values = dict(
        ExecutionEnabled=False, OrdersAuthorized=False, CheckpointState="CLEAR",
        AdapterIdentity="VERIFIED", ConsumerHealth="READY",
        DownstreamCheckpointsVerified=True, FuturesRealtimeRegistered=True,
        StockStatusAvailable=True, StockEnabled=True, StockRegistered=True,
        StockSymbols=["005930"], Symbol="005930", Endpoint="0D", DurationSec=60,
        ReconnectAttempts=0, OperatorApprovedLifecycle=True,
    )
    values.update(overrides or {})

    def render(v):
        if isinstance(v, bool):
            return "$true" if v else "$false"
        if isinstance(v, list):
            return "@(" + ",".join("'" + str(x).replace("'", "''") + "'" for x in v) + ")"
        if isinstance(v, int):
            return str(v)
        return "'" + str(v).replace("'", "''") + "'"

    args = " ".join("-{0} {1}".format(k, render(v)) for k, v in values.items())
    script = tmp_path / "policy-harness.ps1"
    script.write_text(
        ". '" + str(POLICY).replace("'", "''") + "'\n"
        "Test-Issue22StockProbePolicy " + args + " | ConvertTo-Json -Compress",
        encoding="utf-8-sig",
    )
    cp = subprocess.run(
        [_powershell(), "-NoLogo", "-NoProfile", "-NonInteractive",
         "-ExecutionPolicy", "Bypass", "-File", str(script)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=20, check=False,
    )
    assert cp.returncode == 0, f"exit={cp.returncode}\n{cp.stdout}\n{cp.stderr}"
    rows = [line for line in cp.stdout.splitlines() if line.startswith("{") and "reason_code" in line]
    assert len(rows) == 1, cp.stdout
    return json.loads(rows[0])


def test_complete_preflight_passes_without_side_effects(tmp_path):
    result = _run_policy(tmp_path)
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
    ({"ConsumerHealth": "NOT_READY"}, "CONSUMER_NOT_READY_OR_UNKNOWN"),
    ({"DownstreamCheckpointsVerified": False}, "DOWNSTREAM_CHECKPOINTS_UNVERIFIED"),
    ({"FuturesRealtimeRegistered": False}, "FUTURES_BASE_NOT_READY"),
    ({"StockStatusAvailable": False}, "STOCK_STATUS_UNAVAILABLE"),
    ({"StockEnabled": False, "StockRegistered": False}, "STOCK_SUBSCRIPTION_MISSING"),
    ({"StockSymbols": []}, "STOCK_SYMBOL_SET_NOT_EXACTLY_005930"),
    ({"StockSymbols": ["005930", "000660"]}, "STOCK_SYMBOL_SET_NOT_EXACTLY_005930"),
    ({"Symbol": "000660"}, "SYMBOL_NOT_APPROVED"),
    ({"Endpoint": "0B"}, "ENDPOINT_NOT_APPROVED"),
    ({"DurationSec": 0}, "DURATION_OUT_OF_BOUNDS"),
    ({"DurationSec": 61}, "DURATION_OUT_OF_BOUNDS"),
    ({"ReconnectAttempts": 1}, "RECONNECT_RETRIES_FORBIDDEN"),
    ({"OperatorApprovedLifecycle": False}, "LIFECYCLE_APPROVAL_REQUIRED"),
])
def test_policy_fails_closed(tmp_path, overrides, reason):
    result = _run_policy(tmp_path, overrides)
    assert result["allowed"] is False
    assert result["reason_code"] == reason
    assert result["process_control_performed"] is False
    assert result["login_performed"] is False
    assert result["execution_used"] is False
    assert result["orders_used"] is False


def test_ops_guard_stock_state_and_lifecycle_contract():
    guard = GUARD.read_text(encoding="utf-8-sig")
    state = STATE.read_text(encoding="utf-8-sig")
    action = ACTION.read_text(encoding="utf-8-sig")
    config = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    assert '"/stocks/realtime/status"' in state
    assert "stock_realtime = $stockStatus" in state
    assert '$recommendedAction = "BLOCKED_NEEDS_APPROVED_LIFECYCLE_WINDOW"' in state
    assert "PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN" in guard
    assert "HEALTHY_SHARED_SESSION_REUSE_REQUIRED" in action
    assert "Stop-Process" not in action and "Start-Process" not in action
    assert config["adapter"]["stock_symbols"] == []
    assert config["consumer"]["market_capture"]["enabled"] is False
    assert config["safety"]["execution_enabled"] is False
    assert config["safety"]["orders_authorized"] is False


def test_shared_state_preserves_state_file_contract_and_reports_stock_separately():
    state = STATE.read_text(encoding="utf-8-sig")
    assert '"/stocks/realtime/status"' in state
    assert "stock_realtime = $stockStatus" in state
    assert "shared_gateway_state.json" in state
    assert "Set-Content" in state
    assert "Write-OpsLog" in state
    assert 'state = $checkpointState' in state
