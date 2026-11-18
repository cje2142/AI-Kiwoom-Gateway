from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "10_Ops" / "config" / "shared_gateway_runtime_v0.1.json"
SCRIPTS = ROOT / "10_Ops" / "scripts"


def test_shared_runtime_config_freezes_three_project_boundary() -> None:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    assert cfg["lifecycle_owner"] == "AI-Kiwoom-Gateway"
    assert cfg["known_consumers"] == [
        "AI-Futures-Trading-Master",
        "AI-Trading-Market-Master",
    ]
    assert cfg["execution_enabled"] is False
    assert cfg["orders_authorized"] is False
    assert cfg["protected_window_minutes"] == 10
    assert cfg["protected_checkpoints_kst"] == [
        "10:00", "11:00", "13:00", "14:00", "15:00", "15:30"
    ]


def test_shared_state_and_guard_scripts_exist_and_preserve_fail_closed_rules() -> None:
    state = (SCRIPTS / "shared_gateway_state.ps1").read_text(encoding="utf-8-sig")
    guard = (SCRIPTS / "shared_gateway_guard.ps1").read_text(encoding="utf-8-sig")

    for token in (
        "shared_gateway_state.json",
        "lowest_failed_layer",
        "CONSUMER_RECONNECT",
        "protected_checkpoint",
        "reusable_session",
    ):
        assert token in state

    for token in (
        "HEALTHY_SHARED_SESSION_REUSE_REQUIRED",
        "CONSUMER_HEALTHY_RECONNECT_NOT_REQUIRED",
        "PROTECTED_CHECKPOINT_WINDOW",
        "LOWEST_FAILED_LAYER_REQUIRES_LIFECYCLE_RECOVERY",
        "process_control_performed = $false",
        "login_performed = $false",
    ):
        assert token in guard

def test_consumer_reconnect_scopes_pythonpath_to_canonical_core_source() -> None:
    restart = (SCRIPTS / "restart_consumer.ps1").read_text(encoding="utf-8-sig")

    core_src = restart.index('$coreSrc = Join-Path $repo "04_Core\\src"')
    previous_path = restart.index("$previousPythonPath = $env:PYTHONPATH", core_src)
    scoped_path = restart.index("$env:PYTHONPATH = if", previous_path)
    try_start = restart.index("try {", scoped_path)
    process_start = restart.index(
        "$consumer = Start-Process -FilePath $python", try_start
    )
    finally_start = restart.index("} finally {", process_start)
    remove_path = restart.index("Remove-Item Env:PYTHONPATH", finally_start)
    restore_path = restart.index(
        "$env:PYTHONPATH = $previousPythonPath", remove_path
    )
    post_spawn = restart.index("Start-Sleep -Milliseconds 1000", restore_path)

    assert core_src < previous_path < scoped_path < try_start
    assert try_start < process_start < finally_start
    assert finally_start < remove_path < restore_path < post_spawn
    assert '$coreSrc + [IO.Path]::PathSeparator + $previousPythonPath' in restart

