# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V19
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V19 preserves V1–V18. The same ParserError was reported a second time because the operator still executed the old Downloads file named `Issue22-ReadOnly-Preflight-2026-10-27.ps1`. The corrected GitHub content has a complete TCP fallback block, but the original local file was not actually replaced. To remove any ambiguity, a separate filename was published.

## 1. Start here
1. [Handoff V18 — original preflight syntax issue](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V18.md)
2. [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [NEW filename: read-only preflight v2](../scripts/Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1)
4. [PR #55 opt-in observation approval packet](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/4ea0d9a126784c4f10d795d527b4804dc726b229/10_Ops/docs/ISSUE22_RUNTIME_OBSERVATION_APPROVAL_PACKET_2026-10-24.md)

## 2. Second ParserError report — what it proves
The operator again ran:
`%USERPROFILE%\\Downloads\\Issue22-ReadOnly-Preflight-2026-10-27.ps1`
and got the same error at line 223. That means the executed local file still contains the old truncated regex line. It does not mean the corrected GitHub version failed, and it does not provide new Consumer/TCP state evidence. A PowerShell ParserError occurs before the script body runs.

The corrected GitHub file's line 223 is:
`Add-ReportLine 'TCP_STATE_QUERY_STATUS=PASS_FALLBACK'`
and the preceding lines contain a complete split-field fallback block:
`$parts = @(([string]$entry).Trim().Split([char[]]@(' ', [char]9), [System.StringSplitOptions]::RemoveEmptyEntries))`
No truncated regex is present.

## 3. Avoid overwriting ambiguity — use the new filename
Download the separate file:
[Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1](../scripts/Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1)

Save exactly as:
`%USERPROFILE%\\Downloads\\Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1`

Recommended: use the GitHub page's **Raw / Download raw file** view and save this exact new filename. Do not reuse the old filename.

Before executing, verify the local copy contains the corrected split line and no truncated regex:
```powershell
$P = "$env:USERPROFILE\\Downloads\\Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1"
Get-Item $P | Select-Object FullName, Length, LastWriteTime
Select-String -LiteralPath $P -SimpleMatch -Pattern '[System.StringSplitOptions]::RemoveEmptyEntries'
Select-String -LiteralPath $P -SimpleMatch -Pattern '$lineMatch = [regex]::Match($entry'
```
The first search should print a line; the second should print no match. If either outcome differs, do not run it and report the output.

Then run this new filename once:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\\Downloads\\Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1"
```

The script was fetched back from GitHub and statically inspected. There is no Windows PowerShell runtime available to the assistant for an actual PowerShell Parser API check; treat the next operator execution as the parser/runtime validation. If the script errors or exits nonzero, preserve the output and report folder and do not retry automatically.

## 4. Safety and remaining gates
This script performs NO HTTP requests, Provider/OAuth calls, Production DB content access, tests, GitHub Actions, process/service control, or source/config mutation. It only reads repository metadata/status, safe source/config markers, TCP rows for port 18766, safe PID fields, and known log metadata/counts; writes a new report under `D:\\chatgpr\\Issue22-ReadOnly-Preflight-<runid>`.

If no port 18766 listener is observed, skip HTTP observation and do not start/restart Consumer. Even if a listener exists, the five-GET loopback observation remains opt-in and requires separate explicit operator approval.

The prior successful tzdata retest remains valid: both persisted ka90005 rows passed integrity and normalization (94 normalized events total). Freshness was not evaluated; prior captures were stale against the unchanged 300-second reference; four earlier ka20001/ka10051 events had `source_time_quality=MISSING` / `DEGRADED`. Consumer HTTP 404 root cause and historical `events_rejected=198` remain unproven/unexplained. Integrated recovery is NOT PROVEN, decision eligibility BLOCKED, Issue #22 OPEN.

Guardrails unchanged: preserve V1–V18, keep docs work on `docs/issue22-stepwise-plan-20261026`, no Actions, no `main` changes, no PR merge/retarget, preserve the canonical checkout and prior logs, and do not change P1–P10 policy or the 300-second gate.
