# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V18
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V18 preserves V1–V17. The operator attempted the read-only preflight script but PowerShell stopped with a ParserError before script execution. The script was corrected and saved on the documentation branch; the corrected script still requires one operator run.

## 1. Start here
1. [Handoff V17](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V17.md)
2. [Issue #22 progress](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [Corrected read-only preflight script](../scripts/Issue22-ReadOnly-Preflight-2026-10-27.ps1)
4. [PR #55 opt-in runtime observation packet](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/4ea0d9a126784c4f10d795d527b4804dc726b229/10_Ops/docs/ISSUE22_RUNTIME_OBSERVATION_APPROVAL_PACKET_2026-10-24.md)

## 2. Incident evidence: preflight did not execute
Operator ran the V17 script from Downloads and received PowerShell ParserError around line 223:
- “메서드 호출에 ')'가 없습니다.”
- Unexpected token \`TCP_STATE_QUERY_STATUS=PASS_FALLBACK\`
- Subsequent errors reported unbalanced try/catch and closing braces.
The GitHub-stored version was independently fetched; the netstat fallback statement was truncated/incomplete. This is the cause of the parser failure, not an observed TCP/runtime failure.

Because PowerShell parses a script before executing its statements, this attempt did not execute the preflight body. No fresh state evidence was produced by that invocation. Do not interpret the syntax error as confirming or disproving the presence of a Consumer listener.

## 3. Corrective change
Replaced the malformed preflight file with a complete, simpler 317-line version. The netstat fallback now splits output fields using:
\`[System.StringSplitOptions]::RemoveEmptyEntries\`
instead of the malformed regex expression.

Current corrected script commit:
\`1ce78b2a1a4938f7cf6345e01ee49ed5bbfff63b\`
Current script blob SHA:
\`703e6ee1ef749794b8d66badbd50487d510a7939\`

The latest content was fetched back from GitHub and statically checked:
- Full netstat fallback statement and closing try/catch blocks are present.
- No HTTP client/request API is present.
- No process/service control commands, deletion command, or Git mutating command is present.
- Git calls are limited to read-only branch/HEAD/status/diff queries.
- It writes a new report folder under \`D:\\\\chatgpr\`; it does not write inside the repository.
- The script has NOT been executed or syntax-validated by Windows PowerShell in this assistant session. The operator's next invocation is the needed runtime/parser verification.

## 4. One next local action
Download the corrected version from:
[Issue22-ReadOnly-Preflight-2026-10-27.ps1](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/1ce78b2a1a4938f7cf6345e01ee49ed5bbfff63b/10_Ops/scripts/Issue22-ReadOnly-Preflight-2026-10-27.ps1)

Replace the old Downloads copy at:
\`%USERPROFILE%\\\\Downloads\\\\Issue22-ReadOnly-Preflight-2026-10-27.ps1\`

Then run once:
\`\`\`powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\\\\Downloads\\\\Issue22-ReadOnly-Preflight-2026-10-27.ps1"
\`\`\`

Return the complete console output. If PowerShell reports another parser error or the script returns a nonzero code, preserve the output and any created report folder; do not rerun automatically.

The script performs no HTTP requests, Provider/OAuth calls, Production DB content access, tests, GitHub Actions, source/config changes, process/service control, or repository cleanup. It reads local branch/HEAD/status metadata, selected source/config markers, port 18766 TCP state, candidate PID record metadata, and metadata/counts for known prior diagnostic logs. It never prints changed repository paths or existing log lines.

## 5. Interpretation boundaries
- This preflight is not a Consumer start/restart and does not authorize the five-GET runtime observation.
- If port 18766 has no listener, skip HTTP observation and do not start/restart Consumer.
- Even if a listener exists, the five-GET observation remains opt-in and needs separate explicit operator approval under PR #55's packet.
- The earlier successful isolated tzdata retest remains valid: both persisted ka90005 rows passed integrity and normalization, creating 94 normalized events total.
- Freshness was not evaluated. The older captures were stale against the unchanged 300-second reference; four prior events from ka20001/ka10051 had source-time quality MISSING / DEGRADED. Consumer HTTP 404 root cause, integrated recovery, and historical events_rejected=198 remain unproven/unexplained. Decision eligibility remains BLOCKED; Issue #22 remains OPEN.

## 6. Guardrails
- Preserve V1–V17 and keep docs/script changes on \`docs/issue22-stepwise-plan-20261026\`.
- No GitHub Actions, \`main\` changes, PR merge/retarget.
- Preserve the canonical local checkout and all old run folders/logs.
- No HTTP, provider/OAuth, Production DB access, process lifecycle, port/firewall/config changes, database mutation, cursor/checkpoint mutation or policy changes.
- Keep official market-capture configuration disabled, execution/order authorization false, P1–P10 unchanged, and the 300-second freshness gate unchanged.
