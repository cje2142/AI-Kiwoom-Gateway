"""Isolated tests for the read-only SCM/Activation deployment-binding inspector."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Sequence

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops/scripts/inspect_storage_host_deployment_binding.ps1"
CANDIDATE = r"C:\candidate\repo"
ENTRYPOINT = CANDIDATE + r"\04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py"
HEAD = "a" * 40
BRANCH = "feat/g1-scm-storage-host-20261208"
PYTHON = r"C:\Program Files\Python313\python.exe"


def powershell() -> str:
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        pytest.skip("PowerShell is unavailable")
    return exe


def _quote_windows_argv_argument(argument: str) -> str:
    """Quote one argv item using CommandLineToArgvW/MS CRT backslash rules."""
    if not argument or any(char in argument for char in ' \t\n\v"'):
        result = ['"']
        backslashes = 0
        for char in argument:
            if char == "\\":
                backslashes += 1
            elif char == '"':
                result.append("\\" * (backslashes * 2 + 1))
                result.append('"')
                backslashes = 0
            else:
                result.append("\\" * backslashes)
                result.append(char)
                backslashes = 0
        result.append("\\" * (backslashes * 2))
        result.append('"')
        return "".join(result)
    return argument


def _windows_command_line(arguments: Sequence[str]) -> str:
    return " ".join(_quote_windows_argv_argument(argument) for argument in arguments)


def _command_line_to_argv_windows(command_line: str) -> list[str]:
    """Use the Windows API as an independent oracle for SCM ImagePath argv."""
    if os.name != "nt":
        pytest.skip("CommandLineToArgvW oracle requires Windows")
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    shell32.CommandLineToArgvW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.POINTER(ctypes.c_int),
    ]
    shell32.CommandLineToArgvW.restype = ctypes.POINTER(ctypes.c_wchar_p)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    argc = ctypes.c_int()
    argv_ptr = shell32.CommandLineToArgvW(command_line, ctypes.byref(argc))
    if not argv_ptr:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return [argv_ptr[index] for index in range(argc.value)]
    finally:
        kernel32.LocalFree(ctypes.cast(argv_ptr, ctypes.c_void_p))


def _ps_quote(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _parse_powershell(path: Path, executable: str) -> None:
    command = (
        "$tokens=$null; $errors=$null; "
        "[System.Management.Automation.Language.Parser]::ParseFile("
        + _ps_quote(path)
        + ",[ref]$tokens,[ref]$errors) | Out-Null; "
        "if ($errors.Count -gt 0) { "
        "$errors | Format-List | Out-String | Write-Output; exit 1 }"
    )
    result = subprocess.run(
        [executable, "-NoProfile", "-NonInteractive", "-Command", command],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"PowerShell syntax error in {path.name}:\n"
            f"{result.stdout}\n{result.stderr}"
        )


def _make_image_path(
    *,
    scm_entry: str,
    activation_arg: str,
    activation_pin: str,
    scm_root: str,
    python_executable: str = PYTHON,
    entry_mode: str = "normal",
    argument_mode: str = "normal",
) -> tuple[str, list[str]]:
    entries = [] if entry_mode == "missing" else [scm_entry]
    if entry_mode == "duplicate":
        entries.append(scm_entry)
    arguments = [
        "--activation-file",
        activation_arg,
        "--activation-sha256",
        activation_pin,
        "--repository-root",
        scm_root,
    ]
    if argument_mode == "missing":
        arguments = arguments[:-2]
    elif argument_mode == "duplicate":
        arguments.extend(["--repository-root", scm_root])
    elif argument_mode == "empty":
        arguments[-1] = ""
    elif argument_mode == "duplicate_activation":
        arguments.extend(["--activation-file", activation_arg])
    argv = [python_executable, *entries, *arguments]
    return _windows_command_line(argv), argv


def case(
    tmp_path: Path,
    *,
    scm_entry: str = ENTRYPOINT,
    scm_root: str = CANDIDATE,
    activation_root: str = CANDIDATE,
    activation_path_override: str | None = None,
    pin_match: bool = True,
    entry_hash_match: bool = True,
    service_count: int = 1,
    git_accept: bool = True,
    activation_mode: str = "valid",
    argument_mode: str = "normal",
    entry_mode: str = "normal",
    python_exists: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run an instrumented Inspector copy with child-process-only fakes."""
    activation_file = tmp_path / "activation.json"
    entry_file = tmp_path / "entrypoint.py"
    fake_git_file = tmp_path / "fake-git-inspector.ps1"

    entry_file.write_bytes(b"isolated candidate entrypoint")
    entry_hash = hashlib.sha256(entry_file.read_bytes()).hexdigest()
    activation_obj = {
        "repository_root": activation_root,
        "entrypoint_sha256": entry_hash if entry_hash_match else "0" * 64,
    }
    activation_bytes = json.dumps(
        activation_obj, separators=(",", ":")
    ).encode("utf-8")
    activation_file.write_bytes(activation_bytes)
    if activation_mode == "missing":
        activation_file.unlink()
    elif activation_mode == "malformed":
        activation_file.write_text("{bad", encoding="utf-8")
    elif activation_mode == "missing_fields":
        activation_file.write_text('{"repository_root":"x"}', encoding="utf-8")

    activation_pin = (
        hashlib.sha256(activation_bytes).hexdigest()
        if pin_match
        else "f" * 64
    )
    activation_arg = activation_path_override or str(activation_file)
    image_path, expected_argv = _make_image_path(
        scm_entry=scm_entry,
        activation_arg=activation_arg,
        activation_pin=activation_pin,
        scm_root=scm_root,
        entry_mode=entry_mode,
        argument_mode=argument_mode,
    )
    # The Windows API is the oracle for SCM ImagePath's actual argv.
    actual_argv = _command_line_to_argv_windows(image_path)
    assert actual_argv == expected_argv

    # Isolate the PowerShell tokenizer from the Inspector's Git/CIM/Activation
    # flow so a tokenization defect is reported with the exact argv values.
    tokenizer = r"""
function Tokenize-CommandLine([string]$Line) {
 $list=New-Object 'System.Collections.Generic.List[string]'
 $buf=New-Object System.Text.StringBuilder
 $quoted=$false
 $i=0
 while($i -lt $Line.Length) {
  if(-not $quoted -and [char]::IsWhiteSpace($Line[$i])) {
   if($buf.Length -gt 0){[void]$list.Add($buf.ToString());[void]$buf.Clear()}
   $i++;continue
  }
  if($Line[$i] -eq [char]92) {
   $start=$i
   while($i -lt $Line.Length -and $Line[$i] -eq [char]92){$i++}
   $n=$i-$start
   if($i -lt $Line.Length -and $Line[$i] -eq '"') {
    if(($n%2)-eq 1) {
     if($n -gt 1){[void]$buf.Append(('\' * [int][Math]::Floor($n/2)))}
     [void]$buf.Append('"');$i++
    } else {
     if($n -gt 0){[void]$buf.Append(('\' * [int]($n/2)))}
     $quoted=-not $quoted;$i++
    }
   } else {if($n -gt 0){[void]$buf.Append(('\' * $n))}}
   continue
  }
  if($Line[$i] -eq '"'){$quoted=-not $quoted;$i++;continue}
  [void]$buf.Append($Line[$i]);$i++
 }
 if($quoted){throw 'SCM_IMAGEPATH_INVALID'}
 if($buf.Length -gt 0){[void]$list.Add($buf.ToString())}
 return ,$list.ToArray()
}
"""
    # The diagnostic PowerShell receives the exact ImagePath string. It
    # executes no SCM/CIM, filesystem, Git, service, or Activation operations.
    tokenizer_path = tmp_path / "tokenizer-diagnostic.ps1"
    tokenizer_script = (
        tokenizer
        + "\n$line = "
        + _ps_quote(image_path)
        + "\ntry {\n"
        + "  $tokens = @(Tokenize-CommandLine $line)\n"
        + "  [ordered]@{ decision='TOKENIZED'; tokens=@($tokens | ForEach-Object { [string]$_ }) } | ConvertTo-Json -Compress -Depth 4\n"
        + "} catch {\n"
        + "  [ordered]@{ decision='TOKENIZE_ERROR'; error_code=[string]$_.Exception.Message; input_length=$line.Length } | ConvertTo-Json -Compress\n"
        + "  exit 1\n"
        + "}\n"
    )
    tokenizer_path.write_text(tokenizer_script, encoding="utf-8")
    ps_exe = powershell()
    _parse_powershell(tokenizer_path, ps_exe)
    diagnostic = subprocess.run(
        [ps_exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(tokenizer_path)],
        text=True, capture_output=True, check=False,
    )
    diagnostic_lines = [
        line for line in diagnostic.stdout.splitlines()
        if line.strip().startswith("{")
    ]
    if not diagnostic_lines:
        raise AssertionError(
            "PowerShell tokenizer diagnostic emitted no JSON.\\n"
            + diagnostic.stdout + diagnostic.stderr
        )
    tokenizer_result = json.loads(diagnostic_lines[-1])
    if diagnostic.returncode != 0 or tokenizer_result.get("decision") != "TOKENIZED":
        raise AssertionError(
            "PowerShell tokenizer rejected the Windows API ImagePath: "
            + json.dumps(tokenizer_result, ensure_ascii=False)
            + "\\nINPUT=" + repr(image_path)
        )
    if tokenizer_result.get("tokens") != expected_argv:
        raise AssertionError(
            "PowerShell tokenizer argv mismatch.\\n"
            + "EXPECTED=" + json.dumps(expected_argv, ensure_ascii=False)
            + "\\nACTUAL=" + json.dumps(tokenizer_result.get("tokens"), ensure_ascii=False)
            + "\\nINPUT=" + repr(image_path)
        )

    source = SCRIPT.read_text(encoding="utf-8")
    git_start = "$gitOut=@(& powershell.exe"
    git_end = "$gitExit=$LASTEXITCODE"
    git_json = (
        '{"decision":"ACCEPTED","head_match":true,"clean":true,"git_checks_passed":true}'
        if git_accept
        else '{"decision":"REJECTED","head_match":false,"clean":false,"git_checks_passed":false}'
    )
    source_lines = source.splitlines()
    git_call_indexes = [
        index for index, line in enumerate(source_lines) if git_start in line
    ]
    git_exit_indexes = [
        index for index, line in enumerate(source_lines) if line.strip() == git_end
    ]
    if len(git_call_indexes) != 1 or len(git_exit_indexes) != 1:
        raise AssertionError("Inspector Git invocation boundary is missing or ambiguous.")
    git_call_index = git_call_indexes[0]
    git_exit_index = git_exit_indexes[0]
    if git_exit_index != git_call_index + 1:
        raise AssertionError("Inspector Git call and exit-code read are no longer adjacent.")
    call_indent = source_lines[git_call_index][:len(source_lines[git_call_index]) - len(source_lines[git_call_index].lstrip())]
    exit_indent = source_lines[git_exit_index][:len(source_lines[git_exit_index]) - len(source_lines[git_exit_index].lstrip())]
    source_lines[git_call_index] = call_indent + f"$gitOut=@('{git_json}')"
    source_lines[git_exit_index] = exit_indent + "$gitExit=0"
    source = "\n".join(source_lines) + "\n"

    entry_hash_anchor = "$entryBytes=[IO.File]::ReadAllBytes($entrypoint)"
    if source.count(entry_hash_anchor) != 1:
        raise AssertionError("Inspector EntryPoint hash-read anchor is missing or ambiguous.")
    entry_hash_replacement = (
        "$entryBytes=[IO.File]::ReadAllBytes("
        + _ps_quote(entry_file)
        + ")"
    )
    source = source.replace(entry_hash_anchor, entry_hash_replacement, 1)

    isolated_script = tmp_path / "inspector-isolated.ps1"
    isolated_script.write_text(source, encoding="utf-8")
    fake_git_file.write_text("# synthetic placeholder; never executed\n", encoding="utf-8")

    python_exists_literal = "$true" if python_exists else "$false"
    activation_exists_literal = "$true" if activation_mode != "missing" else "$false"
    harness = f"""$ErrorActionPreference = 'Stop'

function Get-CimInstance {{
    [CmdletBinding()]
    param([string]$ClassName, [string]$Filter)
    if ($ClassName -cne 'Win32_Service') {{ throw 'UNEXPECTED_CIM_CLASS' }}
    if ($Filter -cne "Name='AIKiwoomStorageHost'") {{ throw 'UNEXPECTED_CIM_FILTER' }}
    if ({service_count} -eq 0) {{ return @() }}
    if ({service_count} -eq 2) {{
        return @(
            [pscustomobject]@{{ PathName = {_ps_quote(image_path)} }},
            [pscustomobject]@{{ PathName = {_ps_quote(image_path)} }}
        )
    }}
    return [pscustomobject]@{{ PathName = {_ps_quote(image_path)} }}
}}

function Test-Path {{
    [CmdletBinding()]
    param([string]$LiteralPath, [string]$PathType)
    if ($LiteralPath -ceq {_ps_quote(fake_git_file)}) {{ return $true }}
    if ($LiteralPath -ceq {_ps_quote(PYTHON)}) {{ return {python_exists_literal} }}
    if ($LiteralPath -ceq {_ps_quote(activation_file)}) {{
        return {activation_exists_literal}
    }}
    throw 'UNEXPECTED_PATH_CHECK'
}}

& {_ps_quote(isolated_script)} -RepositoryRoot {_ps_quote(CANDIDATE)} -ExpectedHead {_ps_quote(HEAD)} -ExpectedBranch {_ps_quote(BRANCH)} -GitInspectorPath {_ps_quote(fake_git_file)} -ServiceName 'AIKiwoomStorageHost' -ActivationPath {_ps_quote(activation_file)}
"""
    harness_path = tmp_path / "deployment-binding-test.ps1"
    harness_path.write_text(harness, encoding="utf-8")

    ps_exe = powershell()
    _parse_powershell(isolated_script, ps_exe)
    _parse_powershell(harness_path, ps_exe)
    return subprocess.run(
        [
            ps_exe,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(harness_path),
        ],
        text=True,
        capture_output=True,
        check=False,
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


@pytest.mark.parametrize(
    "arguments",
    [
        ["plain"],
        [r"C:\Program Files\Python313\python.exe", ENTRYPOINT, "--flag", "value"],
        [r"C:\path with spaces\entry.py", "--name", 'a"b'],
        ["", "C:\\ends\\with\\\\", "--empty", ""],
        ["C:\\ends\\with\\\\", "--activation-file", r"D:\folder with spaces\activation.json"],
    ],
)
def test_windows_argv_quote_round_trip(arguments: list[str]) -> None:
    command_line = _windows_command_line(arguments)
    assert _command_line_to_argv_windows(command_line) == arguments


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
