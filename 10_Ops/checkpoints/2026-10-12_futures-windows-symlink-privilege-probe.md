# Futures Windows Symlink Privilege Probe

**Date:** 2026-10-12 KST  
**Source:** User-provided PowerShell output from a disposable symlink probe.

## Observed output

- `SymlinkCreated: False`
- `ReparsePoint: False`
- `TargetReadable: False`
- `ErrorCode: 5`
- Message: `이 작업에는 관리자 권한이 필요합니다.` (“This operation requires administrator privileges.”)

The probe failed at symlink creation. It does not establish that the two pytest skip helpers would see Windows error 1314 in this specific attempt, because the PowerShell probe reported HRESULT-derived code 5. The pytest run separately reported that symlink-dependent tests were skipped because Windows symlink privilege was unavailable.

## Interpretation

- The current non-elevated process cannot create the disposable symbolic link under the tested conditions.
- No ACL, execution policy, Developer Mode, or elevation setting was changed.
- The probe's temporary directory was removed by the script's `finally` cleanup.
- The existing local test evidence remains `552 passed, 3 skipped`; the skipped symlink cases remain unverified on this host.
- This probe does not justify rerunning PowerShell as Administrator without explicit user approval, and does not prove that enabling Developer Mode is necessary or appropriate.

## Safe next options

1. Keep the current workstation unchanged and record the limitation (default, safest).
2. Ask an administrator to provide a separate approved validation environment with symbolic-link creation permitted, then run only the targeted tests there.
3. If the user explicitly wants to investigate local configuration, first inspect Windows version and Developer Mode status read-only; do not change settings automatically.

Trading invariants remain: `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
