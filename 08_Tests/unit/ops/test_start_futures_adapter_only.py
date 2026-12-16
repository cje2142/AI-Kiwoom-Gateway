import hashlib
import json
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
LAUNCHER = ROOT / "10_Ops" / "scripts" / "start_futures_adapter_only.ps1"


def _source():
    assert LAUNCHER.is_file(), f"Missing launcher: {LAUNCHER}"
    return LAUNCHER.read_text(encoding="utf-8-sig")


def _powershell():
    exe = shutil.which("powershell.exe") or shutil.which("powershell")
    if not exe:
        pytest.skip("Windows PowerShell is unavailable")
    return exe


def _identity():
    value = str(uuid.uuid4())
    return {
        "schema_version": "1.0",
        "purpose": "AI-Kiwoom-Gateway Adapter SourceInstallationId",
        "fingerprint_algorithm": "SHA-256",
        "source_installation_id": value,
        "source_installation_id_sha256": hashlib.sha256(value.encode()).hexdigest().upper(),
        "status": "PROVISIONED_NOT_APPLIED",
    }


def _run_ps(tmp_path, body, replacements):
    for token, value in replacements.items():
        body = body.replace(token, str(value).replace("'", "''"))
    script = tmp_path / "harness.ps1"
    script.write_text(body, encoding="utf-8-sig")
    result = subprocess.run(
        [_powershell(), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
    )
    markers = [line[len("@@RESULT@@"):] for line in result.stdout.splitlines() if line.startswith("@@RESULT@@")]
    assert len(markers) == 1, f"exit={result.returncode}\nstdout={result.stdout}\nstderr={result.stderr}"
    return markers[0], result


def _harness(expression):
    return r'''
$ErrorActionPreference = "Stop"
. '__LAUNCHER__'
try {
''' + expression + r'''
} catch {
    Write-Output ("@@RESULT@@" + "FAIL:" + $_.Exception.Message)
}
'''


def test_adapter_only_boundary_and_ordering():
    source = _source()
    lower = source.lower()
    for forbidden in ("initialize-opsruntime", "initialize-coreruntimemetrics", "remove-pidrecord",
                      "remove-item", "stop-process", "taskkill", "consumer", "market_capture",
                      "storagehost", "research-history-probe", '"--stock-symbols"', "sqlite",
                      ".db", "wal", "cursor", "activation"):
        assert forbidden not in lower
    for required in ('"--bind"', '"--port"', '"18765"', '"--source-installation-id"',
                     '"--login"', "assert-adapterlistenerowned", "get-ciminstance",
                     "sourceinstallationid mismatch", "assert-noreparsepointinpath"):
        assert required in lower
    assert source.index("Adapter PID metadata already exists; operator ownership review") < source.index("Start-Process")
    assert source.index("Adapter process image does not match selected checkout") < source.rindex("Write-AdapterPidRecord")
    assert source.rindex("Assert-AdapterListenerOwned 18765 $process.Id") < source.rindex("Write-AdapterPidRecord")


def test_valid_identity_is_accepted_without_disclosure(tmp_path):
    record = _identity()
    path = tmp_path / "identity.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    marker, result = _run_ps(tmp_path, _harness(r'''
$value = Get-ValidatedSourceInstallationId '__IDENTITY__'
Write-Output "@@RESULT@@PASS"
'''), {"__LAUNCHER__": LAUNCHER, "__IDENTITY__": path})
    assert marker == "PASS"
    assert record["source_installation_id"] not in result.stdout + result.stderr
    assert record["source_installation_id_sha256"] not in result.stdout + result.stderr


@pytest.mark.parametrize("field,value", [
    ("schema_version", "2.0"), ("purpose", "other"), ("fingerprint_algorithm", "SHA1"),
    ("source_installation_id_sha256", "0" * 64), ("status", "APPLIED"),
    ("source_installation_id", ""), ("source_installation_id", "not-a-guid"),
    ("source_installation_id", "00000000-0000-0000-0000-000000000000"),
    ("source_installation_id", "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA"),
    ("source_installation_id", "{aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa}"),
])
def test_invalid_identity_is_rejected(tmp_path, field, value):
    record = _identity()
    record[field] = value
    if field == "source_installation_id":
        record["source_installation_id_sha256"] = hashlib.sha256(value.encode()).hexdigest().upper()
    path = tmp_path / "identity.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    marker, _ = _run_ps(tmp_path, _harness(r'''
Get-ValidatedSourceInstallationId '__IDENTITY__' | Out-Null
Write-Output "@@RESULT@@PASS"
'''), {"__LAUNCHER__": LAUNCHER, "__IDENTITY__": path})
    assert marker.startswith("FAIL:")


def test_missing_and_invalid_identity_files_fail_closed(tmp_path):
    body = _harness(r'''
Get-ValidatedSourceInstallationId '__IDENTITY__' | Out-Null
Write-Output "@@RESULT@@PASS"
''')
    marker, _ = _run_ps(tmp_path, body, {"__LAUNCHER__": LAUNCHER, "__IDENTITY__": tmp_path / "missing.json"})
    assert marker.startswith("FAIL:")
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{bad", encoding="utf-8")
    marker, _ = _run_ps(tmp_path, body, {"__LAUNCHER__": LAUNCHER, "__IDENTITY__": invalid})
    assert marker.startswith("FAIL:")


def _config():
    return {
        "mode": "READ_ONLY", "auto_start": False, "openapi_login": "MANUAL_INTERACTIVE",
        "safety": {"execution_enabled": False, "orders_authorized": False},
        "adapter": {"enabled": True, "bind_host": "127.0.0.1", "port": 18765,
                    "request_login_on_start": True, "stock_symbols": [],
                    "exe_relative_path": "05_Adapters/adapter/AI.Kiwoom.OpenApi.WindowsAdapter.exe"},
    }


def _check_config(tmp_path, config):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    marker, _ = _run_ps(tmp_path, _harness(r'''
$config = Get-Content '__CONFIG__' -Raw | ConvertFrom-Json
Assert-AdapterOnlyConfig $config | Out-Null
Write-Output "@@RESULT@@PASS"
'''), {"__LAUNCHER__": LAUNCHER, "__CONFIG__": path})
    return marker


@pytest.mark.parametrize("section,field,value", [
    ("root", "mode", "LIVE"), ("root", "auto_start", True), ("root", "openapi_login", "AUTO"),
    ("safety", "execution_enabled", True), ("safety", "orders_authorized", True),
    ("adapter", "enabled", False), ("adapter", "bind_host", "0.0.0.0"),
    ("adapter", "port", 18766), ("adapter", "request_login_on_start", False),
    ("adapter", "stock_symbols", None), ("adapter", "stock_symbols", ["005930"]),
    ("adapter", "stock_symbols", "[]"),
])
def test_unsafe_config_is_rejected(tmp_path, section, field, value):
    config = _config()
    (config if section == "root" else config[section])[field] = value
    assert _check_config(tmp_path, config).startswith("FAIL:")


def test_empty_stock_array_is_accepted_and_missing_array_rejected(tmp_path):
    assert _check_config(tmp_path, _config()) == "PASS"
    config = _config()
    del config["adapter"]["stock_symbols"]
    assert _check_config(tmp_path, config).startswith("FAIL:")


def test_path_escape_is_rejected(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    marker, _ = _run_ps(tmp_path, _harness(r'''
Resolve-ContainedAdapterExecutable '__ROOT__' '..\outside\AI.Kiwoom.OpenApi.WindowsAdapter.exe' | Out-Null
Write-Output "@@RESULT@@PASS"
'''), {"__LAUNCHER__": LAUNCHER, "__ROOT__": root})
    assert marker.startswith("FAIL:")


def test_existing_pid_file_is_preserved(tmp_path):
    folder = tmp_path / "pids"
    folder.mkdir()
    pid_file = folder / "adapter.json"
    original = '{"role":"adapter","pid":321,"preserve":true}'
    pid_file.write_text(original, encoding="utf-8")
    marker, _ = _run_ps(tmp_path, _harness(r'''
Write-AdapterPidRecord '__PIDDIR__' '__PIDFILE__' 999 'C:\repo\AI.Kiwoom.OpenApi.WindowsAdapter.exe'
Write-Output "@@RESULT@@PASS"
'''), {"__LAUNCHER__": LAUNCHER, "__PIDDIR__": folder, "__PIDFILE__": pid_file})
    assert marker.startswith("FAIL:")
    assert pid_file.read_text(encoding="utf-8") == original


def test_no_automatic_process_termination_or_out_of_scope_runtime_calls():
    source = _source().lower()
    for forbidden in ("stop-process", "taskkill", "remove-item", "initialize-opsruntime",
                      "initialize-coreruntimemetrics", "invoke-sqlite", "market_capture",
                      "consumer", "storagehost", "research-history-probe", '"--stock-symbols"'):
        assert forbidden not in source
