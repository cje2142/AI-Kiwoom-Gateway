# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V9
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V9 records the successful execution of the focused, read-only ka90005 diagnostic. Both rows failed in timezone conversion, with the exception chain `MarketCaptureIngestionError > ZoneInfoNotFoundError > ModuleNotFoundError`. Pinned pyproject declares `tzdata; platform_system == 'Windows'`, so the working hypothesis is that the specific Python interpreter used by the local diagnostic does not have the declared Windows timezone data dependency available. This remains a hypothesis pending a same-interpreter dependency probe. No package was installed and no application/runtime action was taken.

## 1. Read first
1. [Handoff V6 — report-only triage and source findings](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V6.md)
2. [Handoff V7 — first diagnostic invocation bug](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V7.md)
3. [Handoff V8 — stale local script and version guard](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V8.md)
4. [Issue #22 latest diagnostic record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
5. [Pinned pyproject.toml](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/pyproject.toml)
6. [Pinned ka90005 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py)
7. [Read-only timezone-data probe](../scripts/Issue22-TimezoneDataProbe-ReadOnly-2026-10-27.ps1)

## 2. Actual operator result

The corrected uniquely named V2 diagnostic passed the local script-version check and completed; temp worker was removed.

- `SOURCE_PIN_CHECK=PASS`; exact HEAD `cc4d749c024caf7a659a876cbb8f28470c81b33b`; source checkout clean.
- `DB_METADATA_MATCH=PASS`; scope was limited to two ka90005 rows; no DB writes or copies.
- Both rows had request context objects, supported endpoint-specific market codes (`P00101`, `P10102`), valid YYYYMMDD date shape, accepted amount/quantity mode, and payload integrity PASS.
- Both normalizations failed with outer `MarketCaptureIngestionError` and cause chain `MarketCaptureIngestionError>ZoneInfoNotFoundError>ModuleNotFoundError`.
- Both classifier reason codes were `OTHER_NORMALIZER_VALIDATION_FAILURE`; that classifier is generic and did not recognize the specific zoneinfo failure. The exception chain provides the stronger direct evidence.
- Diagnostic completed with `TRIAGE_STATUS=TARGETED_READ_ONLY_DIAG_COMPLETE`, Python/process exit code 0. This is diagnostic-completion status only, not normalization/data/freshness pass.
- `TEMP_WORKER_CLEANUP=REMOVED`; `NETWORK_REQUESTS=0`; `CONSUMER_OR_POLLER_ACTIONS=0`.

No root exception text, raw payload, payload hashes, capture/request IDs or secrets were emitted.

## 3. Source and dependency review

At pinned source commit `cc4d749c024caf7a659a876cbb8f28470c81b33b`:
- `04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py` imports stdlib `zoneinfo.ZoneInfo` and builds source time using `ZoneInfo("Asia/Seoul")` at line 154.
- The root `pyproject.toml` already declares `tzdata; platform_system == 'Windows'` in project dependencies (line 15).
- The read-only diagnostic sets `PYTHONPATH` to the pinned source's `04_Core\src`; it does not install the project or dependencies. It invokes the active PATH-selected `python`.
- Windows Python environments commonly depend on the third-party `tzdata` package if an IANA timezone database is not otherwise available. The reported `ZoneInfoNotFoundError > ModuleNotFoundError` is consistent with missing `tzdata`, but the actual interpreter, tzdata module/distribution, and ZoneInfo lookup status still need confirmation.
- Do not conclude the dependency declaration itself is defective; first inspect the same interpreter's actual environment. This may simply be an environment/deployment dependency not installed into the Python selected by PATH.

## 4. Next step: read-only timezone dependency probe

Script:
[Issue22-TimezoneDataProbe-ReadOnly-2026-10-27.ps1](../scripts/Issue22-TimezoneDataProbe-ReadOnly-2026-10-27.ps1)

Commit that added script: `e8741c967ec1f880b33b8ab62fe7b2231c434fef`.

Save the script to Downloads as `Issue22-TimezoneDataProbe-ReadOnly-2026-10-27.ps1` and run once:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-TimezoneDataProbe-ReadOnly-2026-10-27.ps1"
```

It checks only the Python interpreter invoked by `python`, reporting:
- interpreter path and version;
- whether `tzdata` module is importable and distribution version;
- whether stdlib `zoneinfo` can resolve `Asia/Seoul`, with exception class chain only if it fails;
- no database access, no repository checkout access, no network, no package install, and no Consumer/Poller action.

It uses a temporary .py worker in `%TEMP%` and removes it in a finally block; no report/evidence files are written. Exit 0 means probe completed, not that timezone data exists. If cleanup fails, the script returns 12.

Do not install dependencies or change source as part of this probe. Share the output first. Based on evidence, the next step can be planned as an isolated environment/dependency correction, with an approved and bounded install/test step if needed. The production/runtime DB audit must not be rerun just to verify this import issue.

## 5. Gates remain closed

- Main DB audit: completed, exit 12 (normalization/coverage gate failed).
- ka90005 cause: strong evidence of ZoneInfo/tzdata lookup failure; dependency availability to be confirmed.
- Source time: four produced events had `source_time_quality=MISSING`; gate action `DEGRADED`.
- All six existing captures were older than the 300-second reference; they are stale and cannot qualify current freshness.
- Manifest NOT_FOUND; decision eligibility remains BLOCKED.
- Consumer snapshot 404 root cause / end-to-end recovery: NOT PROVEN.
- Issue #22 remains OPEN; recovery remains `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
- No GitHub Actions, main update, PR merge/retarget, provider/production/OAuth request, Consumer/Poller lifecycle action, DB write/copy, cursor/checkpoint mutation, config write or package installation was performed.
