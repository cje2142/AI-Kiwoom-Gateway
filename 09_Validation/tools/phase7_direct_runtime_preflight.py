"""Phase 7 DIRECT_RUNTIME preflight. No broker market-data request is performed."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime, time, timezone
from pathlib import Path
from typing import Mapping
from zoneinfo import ZoneInfo

SEOUL = ZoneInfo("Asia/Seoul")
REPO_ROOT = Path(__file__).resolve().parents[2]
OPENAPI_EXE = REPO_ROOT / "05_Adapters" / "kiwoom_openapi_windows" / "bin" / "Release" / "net6.0-windows" / "win-x86" / "publish" / "AI.Kiwoom.OpenApi.WindowsAdapter.exe"
REQUIRED_TOOLS = (
    "09_Validation/tools/run_ka90005_production_series.py",
    "09_Validation/tools/capture_ka10063_production_readonly.py",
    "09_Validation/tools/capture_realtime_0b0d_production_readonly.py",
)


def credential_presence(environ: Mapping[str, str]) -> dict[str, bool]:
    return {
        "KIWOOM_APP_KEY_present": bool(environ.get("KIWOOM_APP_KEY")),
        "KIWOOM_APP_SECRET_present": bool(environ.get("KIWOOM_APP_SECRET")),
    }


def krx_clock_window(now: datetime | None = None) -> dict[str, object]:
    current = (now or datetime.now(timezone.utc)).astimezone(SEOUL)
    weekday = current.weekday() < 5
    in_clock_window = time(9, 0) <= current.time().replace(tzinfo=None) <= time(15, 30)
    eligible = weekday and in_clock_window
    return {
        "clock_window_eligible": eligible,
        "seoul_time": current.isoformat(),
        "note": "Clock-window check only; exchange holidays are not inferred.",
    }


def _git_clean() -> tuple[bool, str]:
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    if proc.returncode != 0:
        return False, "GIT_STATUS_FAILED"
    return not bool(proc.stdout.strip()), "CLEAN" if not proc.stdout.strip() else "DIRTY"


def _openapi_self_test(run_test: bool) -> dict[str, object]:
    exists = OPENAPI_EXE.exists()
    result: dict[str, object] = {"exe_present": exists, "self_test": "SKIPPED"}
    if not exists or not run_test:
        return result
    proc = subprocess.run(
        [str(OPENAPI_EXE), "--self-test"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        timeout=20,
        check=False,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    result["self_test"] = "PASS" if proc.returncode == 0 and "OPENAPI_ADAPTER_SELF_TEST_PASS" in output else "FAIL"
    result["execution_disabled_confirmed"] = "execution_enabled=false" in output
    result["localhost_only_confirmed"] = "localhost_only=true" in output
    return result


def build_preflight(*, run_openapi_self_test: bool = True) -> dict[str, object]:
    creds = credential_presence(os.environ)
    tools = {rel: (REPO_ROOT / rel).exists() for rel in REQUIRED_TOOLS}
    git_clean, git_state = _git_clean()
    openapi = _openapi_self_test(run_openapi_self_test)
    clock = krx_clock_window()

    structural_ready = (
        all(tools.values())
        and git_clean
        and bool(openapi["exe_present"])
        and openapi["self_test"] in ("PASS", "SKIPPED")
    )
    credentials_ready = all(creds.values())
    runtime_ready = structural_ready and credentials_ready and bool(clock["clock_window_eligible"])

    if not structural_ready:
        next_action = "FIX_PREFLIGHT_FAILURES"
    elif not credentials_ready:
        next_action = "SET_KIWOOM_CREDENTIAL_ENV_AND_RERUN"
    elif not clock["clock_window_eligible"]:
        next_action = "RERUN_DURING_NORMAL_KRX_SESSION"
    else:
        next_action = "READY_FOR_BOUNDED_READ_ONLY_RUNTIME_VALIDATION"

    return {
        "schema_version": "0.1",
        "stage": "PHASE7_DIRECT_RUNTIME_PREFLIGHT",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "safety": {
            "read_only": True,
            "execution_enabled": False,
            "production_request_performed": False,
            "secret_values_emitted": False,
        },
        "credentials": creds,
        "required_tools": tools,
        "git": {"clean": git_clean, "state": git_state},
        "openapi": openapi,
        "market_time": clock,
        "structural_ready": structural_ready,
        "runtime_ready": runtime_ready,
        "next_action": next_action,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Phase 7 DIRECT_RUNTIME read-only preflight.")
    parser.add_argument("--skip-openapi-self-test", action="store_true")
    parser.add_argument("--require-runtime-ready", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = build_preflight(run_openapi_self_test=not args.skip_openapi_self_test)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["structural_ready"]:
        return 2
    if args.require_runtime_ready and not result["runtime_ready"]:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
