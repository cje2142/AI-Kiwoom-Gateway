# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V12
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V12 replaces the one-local-task plan in V11 with the reviewed script revision after two static-review fixes: the timezone probe now writes a sanitized JSON result and the event-quality output call has correct arguments; the script now clears/restores ambient PYTHONPATH/PYTHONHOME/PYTHONNOUSERSITE during venv creation, pip, and timezone verification. The local script remains not executed by the assistant; operator execution is the next step.

## 1. Read first
1. [Handoff V10 — environment probe and bounded installation gate](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V10.md)
2. [Handoff V11 — consolidated script scope](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V11.md)
3. [Issue #22 current record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
4. [Consolidated isolated install/retest script](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)
5. [Pinned pyproject.toml](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/pyproject.toml)

## 2. Current established findings
- System Python observed: `C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe`, version 3.12.10.
- `tzdata` not installed; `zoneinfo.TZPATH` has zero entries; `ZoneInfo("Asia/Seoul")` fails with `ZoneInfoNotFoundError>ModuleNotFoundError`.
- Pinned `pyproject.toml` declares `tzdata; platform_system == 'Windows'`.
- Both target `ka90005` captures have supported market codes `P00101` and `P10102`, payload integrity PASS, but normalize failure caused by the zoneinfo lookup.
- This confirms the local normalization blocker; it does not prove Consumer snapshot 404 recovery.
- Four other normalized events (from ka20001/ka10051) still have source_time quality MISSING and gate action DEGRADED. Existing captures are approximately 24.6 hours old, failing the 300-second reference. Manifest is absent. The decision gate remains BLOCKED.

## 3. Latest consolidated local script
Path:
[Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)

Latest commit containing reviewed content:
`3ddbcb87d847a3801eb1832f957764c830c16679`.
The content was fetched back from GitHub and static checks confirmed:
- no multiline `python -c` use;
- only `tzdata` is passed to pip, with `--no-deps --only-binary=:all:`;
- selected base Python path and version are checked;
- ambient `PYTHONPATH` and `PYTHONHOME` are cleared during venv creation/pip/timezone probe, then restored; source path is only set for the pinned offline normalizer invocation;
- package installation and `Asia/Seoul` probe must succeed before DB access;
- exact DB size and last-write UTC are rechecked, and pinned source HEAD/clean status checked twice;
- DB query is fixed to `WHERE source_endpoint = 'ka90005'`, under URI `mode=ro` and `PRAGMA query_only=ON`;
- the two-row report contains only sanitized statuses/counts/reason classes, no payload/hash/request/capture IDs;
- worker temp file is removed in `finally`, and sanitized probe/retest report plus transcript are retained under a new run folder;
- no provider/runtime/Consumer/Poller/cursor/config operation or GitHub Actions execution exists in the script.

The script is a local operation bundle for the explicitly requested next step. It has NOT been executed on the operator's machine in this session.

## 4. Single local command
Download the script at the GitHub link above and save it to:
`%USERPROFILE%\Downloads\Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1`

Run once:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1"
```

Expected checkpoints:
- `VENV_CREATION=PASS`
- `TZDATA_INSTALL=PASS` and `TZDATA_PROBE_STATUS=PASS`
- `PRE_DB_METADATA_AND_SOURCE_PIN_RECHECK=PASS`
- `AUDIT_STATUS=TWO_ROW_RETEST_COMPLETE`
- integrity/normalization summaries and two sanitized row lines
- `TEMP_WORKER_CLEANUP=REMOVED`
- final `EXIT_CODE` and report paths.

The script creates a fresh venv and downloads/install only `tzdata` into it. This makes network requests for package installation only. It does not install into the system Python and does not install other runtime dependencies. If venv bootstrap, package installation, timezone check, import, or DB preflight fails, the script stops and preserves the unique run folder and any outputs for diagnosis. Do not rerun automatically. The unique venv is intentionally preserved; only the transient worker is deleted.

Exit 0 means the bounded retest completed with integrity/normalization success. It is NOT proof of current freshness or recovery. A successful normalization result only clears the local ka90005 timezone lookup failure for the existing historical rows.

## 5. Gates/safeguards
- Original DB audit exit 12; payload integrity 6/6, normalization 4/6; only two ka90005 rows failed due the timezone lookup.
- This targeted venv retest does not re-run Consumer/Poller or request new provider data.
- Four emitted non-ka90005 events remain DEGRADED with source_time MISSING.
- Historical rows remain stale versus the unchanged 300-second gate. No current data freshness/source_time proof; decision eligibility stays BLOCKED.
- Consumer snapshot HTTP 404 root cause/end-to-end recovery remains NOT PROVEN.
- Keep Issue #22 OPEN; recovery `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
- No GitHub Actions, main update, PR merge/retarget, provider/production/OAuth call, Consumer/Poller lifecycle operation, DB write/copy, cursor/checkpoint mutation, source change, global pip install, or prior-evidence cleanup.
