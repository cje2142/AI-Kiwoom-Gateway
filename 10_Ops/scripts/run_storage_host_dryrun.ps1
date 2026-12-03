[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ConfigPath,
    [Parameter(Mandatory = $true)]
    [string]$RuntimeRoot,
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$scriptDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
$repositoryRoot = (Resolve-Path (Join-Path $scriptDirectory "..\.." )).Path
$sourceRoot = Join-Path $repositoryRoot "04_Core\src"

if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
    throw "Config file does not exist: $ConfigPath"
}
if (-not (Test-Path -LiteralPath $RuntimeRoot -PathType Container)) {
    throw "Runtime root does not exist: $RuntimeRoot"
}

if ($env:PYTHONPATH) {
    $env:PYTHONPATH = "$sourceRoot;$env:PYTHONPATH"
} else {
    $env:PYTHONPATH = $sourceRoot
}

& $Python -m ai_kiwoom_gateway.runtime.storage_host_entrypoint --config $ConfigPath --runtime-root $RuntimeRoot --dry-run
exit $LASTEXITCODE
