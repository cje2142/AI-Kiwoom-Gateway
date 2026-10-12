# Futures Windows OS and Developer Mode Status Check

**Date:** 2026-10-12 KST  
**Source:** User-provided PowerShell output.

## Observed

- `WindowsProductName`: Windows 10 Pro
- `WindowsVersion`: 2009
- `OsBuildNumber`: 26100
- The registry path `HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock` existed, but `Select-Object AllowDevelopmentWithoutDevLicense` printed no value.

## Interpretation

- Microsoft lists OS build 26100 as Windows 11 version 24H2. The `WindowsProductName` output conflicts with that build identification; verify with `winver` or `Get-ComputerInfo | Select-Object WindowsProductName, WindowsEditionId, WindowsInstallationType, OsName, OsVersion, OsBuildNumber` before concluding which product name is authoritative.
- Because the selected registry property produced no displayed value, the supplied output does not establish that `AllowDevelopmentWithoutDevLicense` is set to 1. The property may be absent or unset; inspect the exact property with `Get-ItemProperty -Path $regPath -Name AllowDevelopmentWithoutDevLicense -ErrorAction SilentlyContinue` or view Settings > System > For developers.
- Developer Mode is not equivalent to an unconditional guarantee that a symlink can be created in every process/environment.
- No registry, ACL, Developer Mode, execution policy, or elevation state was changed.

## Current test evidence

The user's non-elevated symbolic-link probe failed with HRESULT-derived code 5 and an administrator-privilege message. The earlier pytest output was `552 passed, 3 skipped`; the skipped cases require symlink creation and remain unverified on this host.

## Safe next step

Read-only confirmation of OS identity and Developer Mode status is appropriate. Do not change the machine-wide Developer Mode registry values or rerun elevated without explicit approval. If symbolic-link tests are mandatory, use a separately approved validation environment with the needed privilege.

Trading invariants remain: `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
