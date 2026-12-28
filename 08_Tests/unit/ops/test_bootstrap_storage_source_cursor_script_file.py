from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "bootstrap_storage_source_cursor.ps1"


def _source() -> str:
    assert SCRIPT.is_file(), f"Missing Bootstrap script: {SCRIPT}"
    return SCRIPT.read_text(encoding="utf-8-sig")


def _python_writer_block(source: str) -> str:
    match = re.search(
        r"(?ms)^\$tempPythonScript\s*=\s*Join-Path\s+\$env:TEMP\b"
        r".*?(?=^\$verified\s*=\s*Get-ReadOnlyMetadata\b)",
        source,
    )
    assert match is not None, "Temporary Python writer block was not found."
    return match.group(0)


def test_preflight_return_precedes_apply_and_writer_gates() -> None:
    source = _source()
    preflight_return = source.index("if (-not $Apply)")
    return_after_preflight = source.index(
        "return", preflight_return
    )
    should_process = source.index(
        "if (-not $PSCmdlet.ShouldProcess"
    )
    writer = source.index(
        "$tempPythonScript = Join-Path $env:TEMP"
    )

    assert preflight_return < return_after_preflight < should_process < writer
    assert "PREFLIGHT_ONLY_BOOTSTRAP_ELIGIBLE" in source


def test_writer_is_after_shouldprocess_and_apply_gate() -> None:
    source = _source()
    apply_gate = source.index("if (-not $Apply)")
    preflight_return = source.index("return", apply_gate)
    should_process = source.index(
        "if (-not $PSCmdlet.ShouldProcess"
    )
    writer = source.index(
        "$tempPythonScript = Join-Path $env:TEMP"
    )

    assert apply_gate < preflight_return < should_process < writer
    assert "SupportsShouldProcess = $true" in source
    assert "[switch]$Apply" in source


def test_writer_uses_unique_temp_script_and_utf8_without_bom() -> None:
    source = _source()
    block = _python_writer_block(source)

    assert "$env:TEMP" in block
    assert "[guid]::NewGuid().ToString('N')" in block
    assert "New-Object System.Text.UTF8Encoding($false)" in block
    assert "[IO.File]::WriteAllText($tempPythonScript, $pythonWrite, $utf8NoBom)" in block


def test_writer_passes_mutable_values_as_separate_arguments() -> None:
    source = _source()
    block = _python_writer_block(source)

    assert (
        "& $python $tempPythonScript $database $sourceIdentity "
        "$collectorId '0'"
    ) in block
    assert "& $python -c $pythonWrite" not in source
    assert "$database" not in source[source.index("$pythonWrite = @'"):source.index("'@", source.index("$pythonWrite = @'"))]


def test_writer_captures_native_exit_code_immediately_and_fails_closed() -> None:
    source = _source()
    block = _python_writer_block(source)

    invocation = block.index("& $python $tempPythonScript")
    capture = block.index("$pythonExitCode = $LASTEXITCODE")
    nonzero_check = block.index("if ($pythonExitCode -ne 0)")
    assert invocation < capture < nonzero_check
    assert 'throw "Bootstrap write failed (exit=$pythonExitCode)' in block


def test_cleanup_targets_only_the_generated_temp_script() -> None:
    source = _source()
    block = _python_writer_block(source)

    assert "Test-Path -LiteralPath $tempPythonScript -PathType Leaf" in block
    assert (
        "Remove-Item -LiteralPath $tempPythonScript "
        "-Force -ErrorAction Stop"
    ) in block
    assert "Get-ChildItem" not in block
    assert "Remove-Item -Recurse" not in block
    assert "Remove-Item -LiteralPath $tempPythonScript -Force -ErrorAction Stop" in block


def test_execution_and_cleanup_failures_are_both_reported() -> None:
    source = _source()
    block = _python_writer_block(source)

    assert "if ($executionFailure -and $cleanupFailure)" in block
    assert "additionally failed to remove temporary Python script" in block
    assert "if ($executionFailure) { throw $executionFailure }" in block
    assert "Bootstrap Python script completed but temporary file cleanup failed" in block


def test_bootstrap_identity_and_retention_guards_remain_present() -> None:
    source = _source()

    assert "$collectorId = 'kiwoom-openapi-windows-futures'" in source
    assert "$maxRetainedWindow = [int64]4096" in source
    assert "New Epoch has exceeded the 4096 retained event window; Bootstrap refused." in source
    assert "Adapter SourceInstallationId does not match the Owner IdentityFile." in source
    assert "Adapter SourceIdentity does not match its InstallationId/StreamEpochId pair." in source
    assert "Existing exact-identity cursor is missing or invalid; refusing." in source


def test_sql_transaction_cursor_key_and_raw_preservation_contract_remain_present() -> None:
    source = _source()
    python_match = re.search(
        r"(?ms)^\$pythonWrite\s*=\s*@'\r?\n(.*?)\r?\n'@",
        source,
    )
    assert python_match is not None
    python_source = python_match.group(1)

    assert 'connection.execute("BEGIN IMMEDIATE")' in python_source
    assert "source_identity=? AND collector_id=?" in python_source
    assert "last_adapter_sequence" in python_source
    assert "connection.execute(\"COMMIT\")" in python_source
    assert "connection.execute(\"ROLLBACK\")" in python_source
    assert "BOOTSTRAP_INSERTED_AND_READ_BACK" in python_source
    assert "ALREADY_BOOTSTRAPPED_NO_CHANGE" in python_source
    assert "raw_count" in source
    assert "Post-write read-only verification failed." in source


def test_script_declares_read_only_bootstrap_boundary() -> None:
    source = _source()
    lower = source.lower()

    assert "# Bootstrap-only. Default mode is read-only." in source
    assert "No Raw payload insertion, history recovery, cursor reset" in source
    assert "ExecutionEnabled" not in source[source.index("$pythonWrite = @'"):]
    assert "Start-Process" not in source
    assert "Stop-Process" not in source
    assert "Market Capture" not in source
    assert "ShouldProcess" in source
    assert "market_capture" not in lower
    assert "taskkill" not in lower
