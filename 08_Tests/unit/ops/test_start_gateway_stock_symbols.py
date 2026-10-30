import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
LAUNCHER = REPO_ROOT / "10_Ops" / "scripts" / "start_gateway.ps1"
CONFIG = REPO_ROOT / "10_Ops" / "config" / "ops_config_v0.1.json"

START_MARKER = "# Stock realtime subscriptions are explicit opt-in."
LOGIN_LINE = (
    'if ($config.adapter.request_login_on_start '
    '-and -not $NoLoginRequest) { $args += "--login" }'
)
RESULT_MARKER = "@@RESULT@@"


def _read_sources():
    assert LAUNCHER.is_file(), f"Launcher not found: {LAUNCHER}"
    assert CONFIG.is_file(), f"Config not found: {CONFIG}"

    source = LAUNCHER.read_text(encoding="utf-8-sig")
    config = json.loads(CONFIG.read_text(encoding="utf-8-sig"))

    start = source.find(START_MARKER)
    assert start >= 0, "Stock validation block marker not found"

    start = source.rfind("\n", 0, start) + 1
    login = source.find(LOGIN_LINE, start)
    assert login >= 0, "Expected independent login flag line not found"

    block = source[start:login]
    return source, config, block


def _powershell():
    executable = shutil.which("powershell.exe") or shutil.which("powershell")
    if not executable:
        pytest.skip("Windows PowerShell is unavailable")
    return executable


def _run_harness(tmp_path, config, block, no_login=False):
    # Avoid PowerShell's automatic $args variable in the isolated harness.
    block = re.sub(r"\$args\b", "$launchArgs", block)
    login_line = re.sub(r"\$args\b", "$launchArgs", LOGIN_LINE)

    config_path = tmp_path / "input.json"
    config_path.write_text(
        json.dumps(config, ensure_ascii=True),
        encoding="utf-8",
    )

    script_path = tmp_path / "harness.ps1"
    script = r'''
param(
    [Parameter(Mandatory=$true)][string]$ConfigPath,
    [switch]$NoLoginRequest
)

try {
    $ErrorActionPreference = "Stop"
    $config = Get-Content -LiteralPath $ConfigPath -Raw |
        ConvertFrom-Json

    $launchArgs = @("--bind", "127.0.0.1", "--port", "18765")
    __VALIDATION_BLOCK__

    __LOGIN_LINE__

    $result = @{
        ok = $true
        symbols = @($stockSymbols)
        args = @($launchArgs)
    }
    Write-Output ("@@RESULT@@" + ($result | ConvertTo-Json -Depth 5 -Compress))
}
catch {
    $result = @{
        ok = $false
        error = $_.Exception.Message
    }
    Write-Output ("@@RESULT@@" + ($result | ConvertTo-Json -Compress))
}
'''

    script = (
        script.replace("__VALIDATION_BLOCK__", block)
        .replace("__LOGIN_LINE__", login_line)
    )
    # UTF-8 BOM makes the script encoding explicit for Windows PowerShell 5.1.
    script_path.write_text(script, encoding="utf-8-sig")

    command = [
        _powershell(),
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script_path),
        "-ConfigPath",
        str(config_path),
    ]
    if no_login:
        command.append("-NoLoginRequest")

    env = os.environ.copy()
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        env=env,
        check=False,
    )

    result_lines = [
        line[len(RESULT_MARKER):]
        for line in completed.stdout.splitlines()
        if line.startswith(RESULT_MARKER)
    ]
    assert result_lines, (
        "Harness produced no structured result.\n"
        f"Exit code: {completed.returncode}\n"
        f"stdout: {completed.stdout}\n"
        f"stderr: {completed.stderr}"
    )
    assert len(result_lines) == 1, completed.stdout

    return json.loads(result_lines[0])


def _config_with_symbols(value, *, include=True):
    config = {
        "adapter": {
            "request_login_on_start": True,
        }
    }
    if include:
        config["adapter"]["stock_symbols"] = value
    return config


def test_missing_stock_symbols_property_adds_no_subscription_flag(tmp_path):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path,
        _config_with_symbols(None, include=False),
        block,
    )

    assert result["ok"] is True
    assert result["symbols"] == []
    assert "--stock-symbols" not in result["args"]


def test_empty_stock_symbols_adds_no_subscription_flag(tmp_path):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path, _config_with_symbols([]), block
    )

    assert result["ok"] is True
    assert result["symbols"] == []
    assert "--stock-symbols" not in result["args"]


@pytest.mark.parametrize(
    "symbols, expected",
    [
        (["005930"], "005930"),
        (["005930", "000660"], "005930,000660"),
    ],
)
def test_valid_symbols_are_serialized_as_one_argument(
    tmp_path, symbols, expected
):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path, _config_with_symbols(symbols), block
    )

    assert result["ok"] is True
    assert result["symbols"] == symbols
    index = result["args"].index("--stock-symbols")
    assert result["args"][index + 1] == expected


@pytest.mark.parametrize(
    "value",
    [
        "005930",
        5930,
        123,
        None,
        {"symbol": "005930"},
    ],
)
def test_non_array_stock_symbols_are_rejected(tmp_path, value):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path, _config_with_symbols(value), block
    )

    assert result["ok"] is False
    assert "must be an array" in result["error"]


@pytest.mark.parametrize(
    "symbol",
    [
        "",
        "12345",
        "1234567",
        "ABC123",
        "１２３４５６",
        5930,
        None,
    ],
)
def test_invalid_symbol_format_is_rejected(tmp_path, symbol):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path, _config_with_symbols([symbol]), block
    )

    assert result["ok"] is False
    assert "six numeric digits" in result["error"]


def test_duplicate_symbols_are_rejected(tmp_path):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path,
        _config_with_symbols(["005930", "005930"]),
        block,
    )

    assert result["ok"] is False
    assert "Duplicate stock symbol" in result["error"]


def test_more_than_100_symbols_are_rejected(tmp_path):
    _, _, block = _read_sources()
    symbols = [f"{number:06d}" for number in range(100000, 100101)]
    result = _run_harness(
        tmp_path, _config_with_symbols(symbols), block
    )

    assert result["ok"] is False
    assert "more than 100" in result["error"]


@pytest.mark.parametrize(
    "request_login, no_login, expected_login",
    [
        (True, False, True),
        (True, True, False),
        (False, False, False),
    ],
)
def test_login_flag_is_independent_of_stock_subscription(
    tmp_path, request_login, no_login, expected_login
):
    _, _, block = _read_sources()
    config = _config_with_symbols(["005930"])
    config["adapter"]["request_login_on_start"] = request_login

    result = _run_harness(
        tmp_path, config, block, no_login=no_login
    )

    assert result["ok"] is True
    assert ("--login" in result["args"]) is expected_login
    assert "--stock-symbols" in result["args"]


def test_ops_config_retains_read_only_safety_contract():
    _, config, _ = _read_sources()

    assert config["mode"] == "READ_ONLY"
    assert config["auto_start"] is False
    assert config["safety"]["execution_enabled"] is False
    assert config["safety"]["orders_authorized"] is False
    assert config["adapter"]["stock_symbols"] == []
    assert config["adapter"]["bind_host"] == "127.0.0.1"
    assert config["adapter"]["port"] == 18765
    assert config["consumer"]["bind_host"] == "127.0.0.1"
    assert config["consumer"]["port"] == 18766



def test_market_capture_config_defaults_off_and_preserves_safety():
    _, config, _ = _read_sources()
    market = config["consumer"]["market_capture"]
    assert market["enabled"] is False
    assert market["database_relative_path"] == ""
    assert market["max_age_sec"] is None
    assert market["start_after_sequence"] is None
    assert market["poll_sec"] >= 0.2
    assert config["mode"] == "READ_ONLY"
    assert config["safety"]["execution_enabled"] is False
    assert config["safety"]["orders_authorized"] is False


def test_market_capture_launcher_contract_is_explicit_opt_in():
    source, _, _ = _read_sources()
    common_path = REPO_ROOT / "10_Ops" / "scripts" / "Ops.Common.ps1"
    common = common_path.read_text(encoding="utf-8-sig")
    reconnect = (REPO_ROOT / "10_Ops" / "scripts" / "restart_consumer.ps1").read_text(
        encoding="utf-8-sig"
    )

    # Both launch paths must use the single shared builder.
    shared_call = "$args = Get-ConsumerLaunchArguments -RepoRoot $repo -Config $config"
    assert shared_call in source
    assert shared_call in reconnect
    assert "function Get-ConsumerLaunchArguments {" in common

    for token in (
        'PSObject.Properties["market_capture"]',
        'market_capture.database_relative_path is required',
        'market_capture.database_relative_path must be repository-relative',
        'market_capture.max_age_sec must be positive',
        'market_capture.start_after_sequence must be non-negative',
        'market_capture.poll_sec must be at least 0.2',
        '"--market-capture-db"',
        '"--market-capture-max-age-sec"',
        '"--market-capture-start-after-sequence"',
        '"--market-capture-poll-sec"',
    ):
        assert token in common

    # A false default is enforced by the config test; this static assertion
    # ensures argument wiring stays within the opt-in conditional.
    block_start = common.index("function Get-ConsumerLaunchArguments {")
    block_end = common.index("function Get-PythonExecutable {", block_start)
    block = common[block_start:block_end]
    assert 'if ($null -ne $marketCaptureProperty -and [bool]$marketCaptureProperty.Value.enabled)' in block
    assert '$launchArgs += @(' in block


def test_market_capture_launcher_does_not_add_rest_or_order_operations():
    common_path = REPO_ROOT / "10_Ops" / "scripts" / "Ops.Common.ps1"
    common = common_path.read_text(encoding="utf-8-sig")
    block_start = common.index("function Get-ConsumerLaunchArguments {")
    block_end = common.index("function Get-PythonExecutable {", block_start)
    block = common[block_start:block_end].lower()
    assert 'http://' not in block
    assert 'invoke-webrequest' not in block
    assert 'invoke-restmethod' not in block
    assert 'order' not in block
    assert 'account' not in block
    assert 'sqlite' not in block

def test_consumer_pythonpath_restoration_remains_in_launcher():
    source, _, _ = _read_sources()

    assert "$previousPythonPath = $env:PYTHONPATH" in source
    assert "finally {" in source
    assert "$env:PYTHONPATH = $previousPythonPath" in source


@pytest.mark.parametrize("had_pythonpath", [False, True])
def test_runner_pythonpath_restoration_is_scoped_to_child_commands(tmp_path, had_pythonpath):
    """Use a harmless child process to exercise Invoke-LoggedCommand's finally."""
    source = (REPO_ROOT / "10_Ops" / "scripts" / "validate_local.ps1").read_text(
        encoding="utf-8-sig"
    )
    start = source.find("function Invoke-LoggedCommand")
    end = source.find("\nfunction Write-RunReport", start)
    assert start >= 0 and end > start, "Invoke-LoggedCommand block not found"
    function_body = source[start:end]

    powershell = _powershell()
    ps_module = tmp_path / "runner-function.ps1"
    runner_harness = r'''
$ErrorActionPreference = "Stop"
$RunDir = $env:RUNNER_TEST_LOG_DIR
$script:Results = New-Object 'System.Collections.Generic.List[object]'
$script:SourceRoot = "C:\safeoffline-test-source"
function Add-Result {
    param([string]$Name,[string]$Status,[int]$ExitCode,[string]$LogPath,[string]$Detail)
    $script:Results.Add([pscustomobject]@{name=$Name;status=$Status;exit_code=$ExitCode;log=$LogPath;detail=$Detail}) | Out-Null
}
__FUNCTION_BODY__
$beforeHad = Test-Path Env:PYTHONPATH
$beforeValue = $env:PYTHONPATH
if ($env:RUNNER_TEST_HAD_PYTHONPATH -eq "false") {
    Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
    $beforeHad = $false
    $beforeValue = $null
} else {
    $env:PYTHONPATH = "C:\existing-python-path"
    $beforeHad = $true
    $beforeValue = $env:PYTHONPATH
}
$expectedHad = $beforeHad
$expectedValue = $beforeValue
$exitArg = [int]$env:RUNNER_TEST_CHILD_EXIT
$childPath = Join-Path $RunDir "child.ps1"
"exit $exitArg" | Set-Content -LiteralPath $childPath -Encoding ASCII
Invoke-LoggedCommand -Name "env_restore_test" -Executable "powershell.exe" -Arguments @("-NoProfile","-NonInteractive","-File",$childPath) | Out-Null
$afterHad = Test-Path Env:PYTHONPATH
$afterValue = $env:PYTHONPATH
$result = @{
  before_had = $expectedHad
  after_had = $afterHad
  before_value = $expectedValue
  after_value = $afterValue
  runner_status = $script:Results[0].status
  runner_exit = $script:Results[0].exit_code
}
Write-Output ("@@RESULT@@" + ($result | ConvertTo-Json -Compress))
'''
    runner_harness = runner_harness.replace("__FUNCTION_BODY__", function_body)
    ps_module.write_text(runner_harness, encoding="utf-8-sig")

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    env = os.environ.copy()
    env["RUNNER_TEST_LOG_DIR"] = str(log_dir)
    env["RUNNER_TEST_HAD_PYTHONPATH"] = "true" if had_pythonpath else "false"
    env["RUNNER_TEST_CHILD_EXIT"] = "0"
    completed = subprocess.run(
        [powershell, "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(ps_module)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, env=env, check=False
    )
    marker = [line[len("@@RESULT@@"):] for line in completed.stdout.splitlines() if line.startswith("@@RESULT@@")]
    assert len(marker) == 1, f"exit={completed.returncode}\nstdout={completed.stdout}\nstderr={completed.stderr}"
    result = json.loads(marker[0])
    assert result["after_had"] is result["before_had"]
    assert result["after_value"] == result["before_value"]
    assert result["runner_status"] == "PASS"
    assert result["runner_exit"] == 0


@pytest.mark.parametrize("had_pythonpath", [False, True])
def test_runner_pythonpath_is_restored_after_child_failure(tmp_path, had_pythonpath):
    """A non-zero child exit must not skip Invoke-LoggedCommand cleanup."""
    source = (REPO_ROOT / "10_Ops" / "scripts" / "validate_local.ps1").read_text(
        encoding="utf-8-sig"
    )
    start = source.find("function Invoke-LoggedCommand")
    end = source.find("\nfunction Write-RunReport", start)
    assert start >= 0 and end > start, "Invoke-LoggedCommand block not found"
    function_body = source[start:end]
    powershell = _powershell()
    ps_module = tmp_path / "runner-failure-function.ps1"
    runner_harness = r'''
$ErrorActionPreference = "Stop"
$RunDir = $env:RUNNER_TEST_LOG_DIR
$script:Results = New-Object 'System.Collections.Generic.List[object]'
$script:SourceRoot = "C:\safeoffline-test-source"
function Add-Result {
    param([string]$Name,[string]$Status,[int]$ExitCode,[string]$LogPath,[string]$Detail)
    $script:Results.Add([pscustomobject]@{name=$Name;status=$Status;exit_code=$ExitCode;log=$LogPath;detail=$Detail}) | Out-Null
}
__FUNCTION_BODY__
if ($env:RUNNER_TEST_HAD_PYTHONPATH -eq "false") {
    Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
    $beforeHad = $false
    $beforeValue = $null
} else {
    $env:PYTHONPATH = "C:\existing-python-path"
    $beforeHad = $true
    $beforeValue = $env:PYTHONPATH
}
$exitArg = [int]$env:RUNNER_TEST_CHILD_EXIT
$childPath = Join-Path $RunDir "child.ps1"
"exit $exitArg" | Set-Content -LiteralPath $childPath -Encoding ASCII
Invoke-LoggedCommand -Name "env_restore_test" -Executable "powershell.exe" -Arguments @("-NoProfile","-NonInteractive","-File",$childPath) | Out-Null
$afterHad = Test-Path Env:PYTHONPATH
$afterValue = $env:PYTHONPATH
$result = @{
  before_had = $beforeHad
  after_had = $afterHad
  before_value = $beforeValue
  after_value = $afterValue
  runner_status = $script:Results[0].status
  runner_exit = $script:Results[0].exit_code
}
Write-Output ("@@RESULT@@" + ($result | ConvertTo-Json -Compress))
'''
    runner_harness = runner_harness.replace("__FUNCTION_BODY__", function_body)
    ps_module.write_text(runner_harness, encoding="utf-8-sig")

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    env = os.environ.copy()
    env["RUNNER_TEST_LOG_DIR"] = str(log_dir)
    env["RUNNER_TEST_HAD_PYTHONPATH"] = "true" if had_pythonpath else "false"
    env["RUNNER_TEST_CHILD_EXIT"] = "7"
    completed = subprocess.run(
        [powershell, "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(ps_module)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, env=env, check=False
    )
    marker = [line[len("@@RESULT@@"):] for line in completed.stdout.splitlines() if line.startswith("@@RESULT@@")]
    assert len(marker) == 1, f"exit={completed.returncode}\nstdout={completed.stdout}\nstderr={completed.stderr}"
    result = json.loads(marker[0])
    assert result["after_had"] is result["before_had"]
    assert result["after_value"] == result["before_value"]
    assert result["runner_status"] == "FAIL"
    assert result["runner_exit"] == 7
