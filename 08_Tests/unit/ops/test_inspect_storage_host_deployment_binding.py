"""Isolated tests for the read-only SCM/Activation deployment-binding inspector."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops/scripts/inspect_storage_host_deployment_binding.ps1"
CANDIDATE = r"C:\candidate\repo"
ENTRYPOINT = CANDIDATE + r"\04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py"
HEAD = "a" * 40
BRANCH = "feat/g1-scm-storage-host-20261208"
PYTHON = r"C:\Python313\python.exe"


def powershell() -> str:
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        pytest.skip("PowerShell is unavailable")
    return exe


def case(tmp_path: Path, *, scm_entry: str = ENTRYPOINT,
         scm_root: str = CANDIDATE, activation_root: str = CANDIDATE,
         activation_path_override: str | None = None,
         pin_match: bool = True, entry_hash_match: bool = True,
         service_count: int = 1, git_accept: bool = True,
         activation_mode: str = "valid", argument_mode: str = "normal",
         entry_mode: str = "normal", python_exists: bool = True) -> subprocess.CompletedProcess[str]:
    activation_file = tmp_path / "activation.json"
    entry_file = tmp_path / "entrypoint.py"
    entry_file.write_bytes(b"isolated candidate entrypoint")
    entry_hash = hashlib.sha256(entry_file.read_bytes()).hexdigest()
    activation_obj = {
        "repository_root": activation_root,
        "entrypoint_sha256": entry_hash if entry_hash_match else "0" * 64,
    }
    base_bytes = json.dumps(activation_obj, separators=(",", ":")).encode("utf-8")
    actual_activation_hash = hashlib.sha256(base_bytes).hexdigest()
    activation_file.write_bytes(base_bytes)
    if activation_mode == "missing":
        activation_file.unlink()
    elif activation_mode == "malformed":
        activation_file.write_text("{bad", encoding="utf-8")
    elif activation_mode == "missing_fields":
        activation_file.write_text('{"repository_root":"x"}', encoding="utf-8")

    pin = actual_activation_hash if pin_match else "f" * 64
    activation_arg = activation_path_override or str(activation_file)
    if entry_mode == "missing":
        entries = []
    elif entry_mode == "duplicate":
        entries = [f'"{scm_entry}"', f'"{scm_entry}"']
    else:
        entries = [f'"{scm_entry}"']
    args = [
        f'--activation-file "{activation_arg}"',
        f'--activation-sha256 "{pin}"',
        f'--repository-root "{scm_root}"',
    ]
    if argument_mode == "missing":
        args = args[:-1]
    elif argument_mode == "duplicate":
        args.append(f'--repository-root "{scm_root}"')
    elif argument_mode == "empty":
        args[-1] = '--repository-root ""'
    elif argument_mode == "duplicate_activation":
        args.append(f'--activation-file "{activation_arg}"')
    image_path = f'"{PYTHON}" ' + " ".join(entries + args)

    source = SCRIPT.read_text(encoding="utf-8")
    # The Inspector invokes the Git-only child before querying SCM.
    # Stub the external child invocation while preserving the native checks.
    start = '$gitOut=@(& powershell.exe'
    end = '$gitExit=$LASTEXITCODE'
    start_index, end_index = source.find(start), source.find(end)
    assert start_index >= 0 and end_index > start_index
    git_json = (
        '{"decision":"ACCEPTED","head_match":true,"clean":true,"git_checks_passed":true}'
        if git_accept else
        '{"decision":"REJECTED","head_match":false,"clean":false,"git_checks_passed":false}'
    )
    git_stub = (
        f"$gitOut=@('{git_json}'); $gitExit=0"
        if git_accept else
        f"$gitOut=@('{git_json}'); $gitExit=1"
    )
    source = source[:start_index] + git_stub + source[end_index + len(end):]

    # Redirect only the candidate EntryPoint file hash read to a tmp_path fixture.
    source = source.replace(
        '$entrypointBytes=[IO.File]::ReadAllBytes($entrypointPath)',
        "$entrypointBytes=[IO.File]::ReadAllBytes('__ENTRY_FIXTURE__')",
    ).replace("__ENTRY_FIXTURE__", str(entry_file).replace("'", "''"))

    harness = f"""
function global:Get-CimInstance {{
  if ({service_count} -ne 1) {{ return @() }}
  return [pscustomobject]@{{ PathName = '{image_path.replace("'", "''")}' }}
}}
function global:Test-Path {{
  param([string]$LiteralPath,[string]$PathType)
  if ($LiteralPath -eq '{PYTHON}') {{ return {'$true' if python_exists else '$false'} }}
  if ($LiteralPath -eq '{str(activation_file).replace("'", "''")}') {{ return {'$true' if activation_mode != 'missing' else '$false'} }}
  return $true
}}
"""
    # Add read-only diagnostics immediately before the production decision checks.
    diagnostic = r"""
Write-Output ("DIAG_IMAGEPATH=" + [string]$services[0].PathName)
Write-Output ("DIAG_TOKEN_COUNT=" + $tokens.Count)
for ($diagIndex = 0; $diagIndex -lt $tokens.Count; $diagIndex++) {
  $diagToken = [string]$tokens[$diagIndex]
  Write-Output ("DIAG_TOKEN[{0}]={1}" -f $diagIndex, $diagToken)
}
Write-Output ("DIAG_ENTRYPOINT_MATCH_COUNT=" + $entryTokens.Count)
"""
    # Inject mocks before StrictMode; command-line parameters remain at file start.
    anchor = "$ErrorActionPreference='Stop'\\nSet-StrictMode -Version Latest"
    assert source.count(anchor) == 1
    source = source.replace(anchor, harness + "\\n" + anchor, 1)

    # Diagnostic output only inspects synthetic fixture values and parser tokens.
    diagnostic = r"""
Write-Output ("DIAG_IMAGEPATH=" + [string]$services[0].PathName)
Write-Output ("DIAG_TOKEN_COUNT=" + $tokens.Count)
for ($diagIndex = 0; $diagIndex -lt $tokens.Count; $diagIndex++) {
  Write-Output ("DIAG_TOKEN[{0}]={1}" -f $diagIndex, [string]$tokens[$diagIndex])
}
Write-Output ("DIAG_ENTRYPOINT_MATCH_COUNT=" + $entryTokens.Count)
"""
    diagnostic_anchor = " $entryTokens=@($tokens|Where-Object{$_ -match '(^|[\\\\/])storage_host_service_entrypoint\\\\.py$'})"
    assert source.count(diagnostic_anchor) == 1
    source = source.replace(diagnostic_anchor, diagnostic_anchor + "\\n" + diagnostic, 1)

    ps_file = tmp_path / "deployment-binding-test.ps1"
    ps_file.write_text(source, encoding="utf-8")
    return subprocess.run(
        [
            powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-File", str(ps_file),
            "-RepositoryRoot", CANDIDATE,
            "-ExpectedHead", HEAD,
            "-ExpectedBranch", BRANCH,
            "-GitInspectorPath", str(tmp_path / "fake-git-inspector.ps1"),
            "-ServiceName", "AIKiwoomStorageHost",
            "-ActivationPath", str(activation_file),
        ],
        text=True, capture_output=True, check=False,
    )


def output(result: subprocess.CompletedProcess[str]) -> dict:
    lines = [line for line in result.stdout.splitlines() if line.strip().startswith("{")]
    assert lines, result.stdout + result.stderr
    return json.loads(lines[-1])


def expect(result: subprocess.CompletedProcess[str], decision: str) -> dict:
    payload = output(result)
    assert payload["decision"] == decision, result.stdout + result.stderr
    encoded = json.dumps(payload).lower()
    for forbidden in ("repository_root", "activation_sha256", "sourceidentity", "installation_id"):
        assert forbidden not in encoded
    return payload


def test_exact_all_bindings_accept(tmp_path: Path) -> None:
    assert expect(case(tmp_path), "ACCEPTED")["binding_match"] is True


def test_scm_entrypoint_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, scm_entry=r"C:\old\storage_host_service_entrypoint.py"), "REJECTED")


def test_scm_repository_root_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, scm_root=r"C:\old\repo"), "REJECTED")


def test_activation_root_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, activation_root=r"C:\old\repo"), "REJECTED")


def test_activation_path_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, activation_path_override=r"C:\old\activation.json"), "REJECTED")


def test_activation_file_pin_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, pin_match=False), "REJECTED")


def test_entrypoint_digest_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, entry_hash_match=False), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "malformed", "missing_fields"])
def test_activation_missing_or_invalid_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, activation_mode=mode), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "duplicate"])
def test_scm_entrypoint_missing_or_duplicate_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, entry_mode=mode), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "duplicate", "empty", "duplicate_activation"])
def test_scm_required_arguments_invalid_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, argument_mode=mode), "REJECTED")


def test_scm_service_missing_or_ambiguous_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, service_count=0), "REJECTED")
    expect(case(tmp_path, service_count=2), "REJECTED")


def test_git_candidate_rejected_fail_closed(tmp_path: Path) -> None:
    expect(case(tmp_path, git_accept=False), "REJECTED")


def test_python_executable_missing_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, python_exists=False), "REJECTED")


def _make_image_path(*, scm_entry: str, activation_arg: str,
                     activation_pin: str, scm_root: str) -> tuple[str, list[str]]:
    """Build a synthetic SCM ImagePath and its independently expected argv."""
    executable = PYTHON
    expected = [
        executable,
        scm_entry,
        "--activation-file",
        activation_arg,
        "--activation-sha256",
        activation_pin,
        "--repository-root",
        scm_root,
    ]
    # Windows command-line quoting: quote every argument and escape embedded
    # quotes/backslashes according to the CRT CommandLineToArgvW convention.
    def quote(value: str) -> str:
        result = ['"']
        slashes = 0
        for char in value:
            if char == "\\":
                slashes += 1
            elif char == '"':
                result.append("\\" * (slashes * 2 + 1))
                result.append('"')
                slashes = 0
            else:
                result.append("\\" * slashes)
                slashes = 0
                result.append(char)
        result.append("\\" * (slashes * 2))
        result.append('"')
        return "".join(result)

    return " ".join(quote(item) for item in expected), expected


def _command_line_to_argv_windows(command_line: str) -> list[str]:
    """Use the Windows API as an argv oracle; release the allocated argv block."""
    if __import__("os").name != "nt":
        pytest.skip("CommandLineToArgvW regression oracle requires Windows")
    import ctypes
    from ctypes import wintypes

    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    command_line_to_argv = shell32.CommandLineToArgvW
    command_line_to_argv.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    command_line_to_argv.restype = ctypes.POINTER(wintypes.LPWSTR)
    local_free = kernel32.LocalFree
    local_free.argtypes = [wintypes.HLOCAL]
    local_free.restype = wintypes.HLOCAL

    argc = ctypes.c_int()
    argv = command_line_to_argv(command_line, ctypes.byref(argc))
    if not argv:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return [argv[index] for index in range(argc.value)]
    finally:
        local_free(argv)


def _ps_quote(value: str) -> str:
    """Return a single-quoted PowerShell string literal."""
    return "'" + value.replace("'", "''") + "'"


def _parse_powershell(script_path: Path, executable: str) -> None:
    """Parse a synthetic script without executing it."""
    command = (
        "$tokens=$null; $errors=$null; "
        "[System.Management.Automation.Language.Parser]::ParseFile("
        + _ps_quote(str(script_path))
        + ", [ref]$tokens, [ref]$errors) | Out-Null; "
        + "if ($errors.Count -gt 0) { $errors | ForEach-Object { "
        + "Write-Error $_.ToString() }; exit 1 }"
    )
    result = subprocess.run(
        [executable, "-NoProfile", "-NonInteractive", "-Command", command],
        text=True, capture_output=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_production_tokenizer_returns_flat_string_tokens(tmp_path: Path) -> None:
    """The exact production function and call form must return individual argv tokens."""
    image_path, expected_argv = _make_image_path(
        scm_entry=ENTRYPOINT,
        activation_arg=str(tmp_path / "activation.json"),
        activation_pin="a" * 64,
        scm_root=CANDIDATE,
    )
    # The Windows API provides the independent expected argv for this fixture.
    assert _command_line_to_argv_windows(image_path) == expected_argv

    source = SCRIPT.read_text(encoding="utf-8")
    tokenizer_start = source.index("function Tokenize-CommandLine([string]$Line) {")
    tokenizer_end = source.index("\nfunction One-Arg(", tokenizer_start)
    tokenizer_function = source[tokenizer_start:tokenizer_end]
    script = (
        tokenizer_function
        + "\n$line = " + _ps_quote(image_path)
        + "\n$tokens = @(Tokenize-CommandLine ([string]$line))"
        + "\n[ordered]@{ count=$tokens.Count; "
        + "element_types=@($tokens | ForEach-Object { $_.GetType().FullName }); "
        + "tokens=@($tokens | ForEach-Object { [string]$_ }) } "
        + "| ConvertTo-Json -Compress -Depth 5\n"
    )
    diagnostic_path = tmp_path / "production-tokenizer-regression.ps1"
    diagnostic_path.write_text(script, encoding="utf-8")
    ps_exe = powershell()
    _parse_powershell(diagnostic_path, ps_exe)
    result = subprocess.run(
        [ps_exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(diagnostic_path)],
        text=True, capture_output=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    json_lines = [line for line in result.stdout.splitlines()
                  if line.strip().startswith("{")]
    assert json_lines, result.stdout + result.stderr
    payload = json.loads(json_lines[-1])
    assert payload["count"] == len(expected_argv), payload
    assert payload["tokens"] == expected_argv, payload
    assert all(kind == "System.String" for kind in payload["element_types"]), payload
})"
    assert source.count(diagnostic_anchor) == 1
    source = source.replace(
        diagnostic_anchor,
        diagnostic_anchor + "\\n" + diagnostic,
        1,
    )

    # Keep [CmdletBinding()] and param() at the top; inject mocks before StrictMode.
    anchor = "$ErrorActionPreference='Stop'\\nSet-StrictMode -Version Latest"
    assert source.count(anchor) == 1
    source = source.replace(
        anchor,
        harness + "\\n" + anchor,
        1,
    )
    ps_file = tmp_path / "deployment-binding-test.ps1"
    ps_file.write_text(source, encoding="utf-8")
    return subprocess.run(
        [
            powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-File", str(ps_file),
            "-RepositoryRoot", CANDIDATE,
            "-ExpectedHead", HEAD,
            "-ExpectedBranch", BRANCH,
            "-GitInspectorPath", str(tmp_path / "fake-git-inspector.ps1"),
            "-ServiceName", "AIKiwoomStorageHost",
            "-ActivationPath", str(activation_file),
        ],
        text=True, capture_output=True, check=False,
    )


def output(result: subprocess.CompletedProcess[str]) -> dict:
    lines = [line for line in result.stdout.splitlines() if line.strip().startswith("{")]
    assert lines, result.stdout + result.stderr
    return json.loads(lines[-1])


def expect(result: subprocess.CompletedProcess[str], decision: str) -> dict:
    payload = output(result)
    assert payload["decision"] == decision, result.stdout + result.stderr
    encoded = json.dumps(payload).lower()
    for forbidden in ("repository_root", "activation_sha256", "sourceidentity", "installation_id"):
        assert forbidden not in encoded
    return payload


def test_exact_all_bindings_accept(tmp_path: Path) -> None:
    assert expect(case(tmp_path), "ACCEPTED")["binding_match"] is True


def test_scm_entrypoint_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, scm_entry=r"C:\old\storage_host_service_entrypoint.py"), "REJECTED")


def test_scm_repository_root_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, scm_root=r"C:\old\repo"), "REJECTED")


def test_activation_root_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, activation_root=r"C:\old\repo"), "REJECTED")


def test_activation_path_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, activation_path_override=r"C:\old\activation.json"), "REJECTED")


def test_activation_file_pin_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, pin_match=False), "REJECTED")


def test_entrypoint_digest_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, entry_hash_match=False), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "malformed", "missing_fields"])
def test_activation_missing_or_invalid_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, activation_mode=mode), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "duplicate"])
def test_scm_entrypoint_missing_or_duplicate_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, entry_mode=mode), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "duplicate", "empty", "duplicate_activation"])
def test_scm_required_arguments_invalid_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, argument_mode=mode), "REJECTED")


def test_scm_service_missing_or_ambiguous_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, service_count=0), "REJECTED")
    expect(case(tmp_path, service_count=2), "REJECTED")


def test_git_candidate_rejected_fail_closed(tmp_path: Path) -> None:
    expect(case(tmp_path, git_accept=False), "REJECTED")


def test_python_executable_missing_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, python_exists=False), "REJECTED")


def _make_image_path(*, scm_entry: str, activation_arg: str,
                     activation_pin: str, scm_root: str) -> tuple[str, list[str]]:
    """Build a synthetic SCM ImagePath and its independently expected argv."""
    executable = PYTHON
    expected = [
        executable,
        scm_entry,
        "--activation-file",
        activation_arg,
        "--activation-sha256",
        activation_pin,
        "--repository-root",
        scm_root,
    ]
    # Windows command-line quoting: quote every argument and escape embedded
    # quotes/backslashes according to the CRT CommandLineToArgvW convention.
    def quote(value: str) -> str:
        result = ['"']
        slashes = 0
        for char in value:
            if char == "\\":
                slashes += 1
            elif char == '"':
                result.append("\\" * (slashes * 2 + 1))
                result.append('"')
                slashes = 0
            else:
                result.append("\\" * slashes)
                slashes = 0
                result.append(char)
        result.append("\\" * (slashes * 2))
        result.append('"')
        return "".join(result)

    return " ".join(quote(item) for item in expected), expected


def _command_line_to_argv_windows(command_line: str) -> list[str]:
    """Use the Windows API as an argv oracle; release the allocated argv block."""
    if __import__("os").name != "nt":
        pytest.skip("CommandLineToArgvW regression oracle requires Windows")
    import ctypes
    from ctypes import wintypes

    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    command_line_to_argv = shell32.CommandLineToArgvW
    command_line_to_argv.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    command_line_to_argv.restype = ctypes.POINTER(wintypes.LPWSTR)
    local_free = kernel32.LocalFree
    local_free.argtypes = [wintypes.HLOCAL]
    local_free.restype = wintypes.HLOCAL

    argc = ctypes.c_int()
    argv = command_line_to_argv(command_line, ctypes.byref(argc))
    if not argv:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return [argv[index] for index in range(argc.value)]
    finally:
        local_free(argv)


def _ps_quote(value: str) -> str:
    """Return a single-quoted PowerShell string literal."""
    return "'" + value.replace("'", "''") + "'"


def _parse_powershell(script_path: Path, executable: str) -> None:
    """Parse a synthetic script without executing it."""
    command = (
        "$tokens=$null; $errors=$null; "
        "[System.Management.Automation.Language.Parser]::ParseFile("
        + _ps_quote(str(script_path))
        + ", [ref]$tokens, [ref]$errors) | Out-Null; "
        + "if ($errors.Count -gt 0) { $errors | ForEach-Object { "
        + "Write-Error $_.ToString() }; exit 1 }"
    )
    result = subprocess.run(
        [executable, "-NoProfile", "-NonInteractive", "-Command", command],
        text=True, capture_output=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_production_tokenizer_returns_flat_string_tokens(tmp_path: Path) -> None:
    """The exact production function and call form must return individual argv tokens."""
    image_path, expected_argv = _make_image_path(
        scm_entry=ENTRYPOINT,
        activation_arg=str(tmp_path / "activation.json"),
        activation_pin="a" * 64,
        scm_root=CANDIDATE,
    )
    # The Windows API provides the independent expected argv for this fixture.
    assert _command_line_to_argv_windows(image_path) == expected_argv

    source = SCRIPT.read_text(encoding="utf-8")
    tokenizer_start = source.index("function Tokenize-CommandLine([string]$Line) {")
    tokenizer_end = source.index("\nfunction One-Arg(", tokenizer_start)
    tokenizer_function = source[tokenizer_start:tokenizer_end]
    script = (
        tokenizer_function
        + "\n$line = " + _ps_quote(image_path)
        + "\n$tokens = @(Tokenize-CommandLine ([string]$line))"
        + "\n[ordered]@{ count=$tokens.Count; "
        + "element_types=@($tokens | ForEach-Object { $_.GetType().FullName }); "
        + "tokens=@($tokens | ForEach-Object { [string]$_ }) } "
        + "| ConvertTo-Json -Compress -Depth 5\n"
    )
    diagnostic_path = tmp_path / "production-tokenizer-regression.ps1"
    diagnostic_path.write_text(script, encoding="utf-8")
    ps_exe = powershell()
    _parse_powershell(diagnostic_path, ps_exe)
    result = subprocess.run(
        [ps_exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(diagnostic_path)],
        text=True, capture_output=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    json_lines = [line for line in result.stdout.splitlines()
                  if line.strip().startswith("{")]
    assert json_lines, result.stdout + result.stderr
    payload = json.loads(json_lines[-1])
    assert payload["count"] == len(expected_argv), payload
    assert payload["tokens"] == expected_argv, payload
    assert all(kind == "System.String" for kind in payload["element_types"]), payload
