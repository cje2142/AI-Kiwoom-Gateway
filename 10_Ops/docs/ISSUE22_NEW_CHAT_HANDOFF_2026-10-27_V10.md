# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V10
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V10 records the completed Python timezone-dependency probe. It strongly confirms why the two audited ka90005 rows cannot normalize in the currently selected Python interpreter. It does not prove Consumer 404 recovery. No installation or live/runtime action has been performed. The next stage requires explicit approval for an isolated virtual-environment dependency correction and a bounded offline retest.

## 1. Read first
1. [Handoff V8 — version-checked focused diagnostic](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V8.md)
2. [Handoff V9 — ZoneInfo failure and dependency probe](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V9.md)
3. [Issue #22 latest environment probe record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
4. [Timezone-data read-only probe script](../scripts/Issue22-TimezoneDataProbe-ReadOnly-2026-10-27.ps1)
5. [Pinned pyproject.toml](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/pyproject.toml)
6. [Pinned ka90005 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py)

## 2. Actual operator probe result

The operator ran the read-only probe. Output:
- Python executable: `C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe`
- Python version: `3.12.10`
- `TZDATA_MODULE_AVAILABLE=False`
- `TZDATA_DISTRIBUTION_VERSION=NOT_INSTALLED`
- `ZONEINFO_MODULE=AVAILABLE`
- `ZONEINFO_TZPATH_ENTRY_COUNT=0`
- `ASIA_SEOUL_ZONEINFO=FAIL`
- `ZONEINFO_EXCEPTION_CHAIN_TYPES=ZoneInfoNotFoundError>ModuleNotFoundError`
- Probe completed and removed its temporary worker; network 0, package installs 0, DB access 0, Consumer/Poller actions 0.

This matches the inner exception from both ka90005 rows:
`MarketCaptureIngestionError>ZoneInfoNotFoundError>ModuleNotFoundError`.

## 3. Evidence-based interpretation

Pinned source commit: `cc4d749c024caf7a659a876cbb8f28470c81b33b`.
- `04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py` calls `ZoneInfo("Asia/Seoul")` while deriving source time.
- Root `pyproject.toml` declares `tzdata; platform_system == 'Windows'`.
- The diagnostic runner invokes the PATH-selected system Python and only sets `PYTHONPATH` to the pinned source checkout; it does not install the project or its dependencies.
- The selected interpreter reports no tzdata package and has an empty ZoneInfo TZPATH. Thus the timezone lookup failure is confirmed in that interpreter; missing timezone-data support is the direct blocker for the two ka90005 normalizations in this diagnostic.
- This does not prove why the Consumer snapshot endpoints returned HTTP 404 or that adding tzdata alone will recover the integrated pipeline. It removes one confirmed local normalization blocker only.

## 4. Proposed next step — approval required

Recommended bounded fix/test in a **new, dedicated virtual environment**; do not install into the system Python:
1. Recheck the exact pinned source checkout HEAD/clean status and exact approved database metadata.
2. Create a unique new venv directory under a dedicated `D:\chatgpr\Issue22-Tzdata-Verification-<runid>\venv` folder, leaving all current environments and checkouts unchanged.
3. Use that venv's Python/pip to install only the declared `tzdata` dependency from the configured package index. This requires network/package download and writes to the new venv, so do not execute without separate explicit operator authorization. Do not install/update unrelated packages.
4. Before DB access, verify with that exact venv interpreter that `tzdata` distribution is present and `ZoneInfo("Asia/Seoul")` resolves.
5. Only if that passes, re-open the exact approved DB with URI `mode=ro` and `PRAGMA query_only=ON`; select just the two ka90005 rows and rerun the pinned pure normalizer. Output only integrity status, normalization status, exception class/reason code and whether a market event count was produced. Do not print payloads/hashes/IDs.
6. Remove transient worker scripts in `finally`. Preserve the venv and a sanitized result log/report under the new run directory unless the operator separately asks for cleanup; do not overwrite prior run folders.
7. Do not perform the full Consumer/Poller runtime trial or provider/API call as part of this stage. The next stage after local normalization would still require separate review/approval and evidence.

If approval is not given, stop here at the confirmed environment diagnosis. Do not silently substitute a global `pip install`, bypass the dependency declaration, change the source, or repeat the stale DB audit.

## 5. Current gates remain closed

- Original DB audit: exit 12; payload integrity 6/6, normalization 4/6, two ka90005 failures.
- Targeted diagnosis: both ka90005 request codes are supported and both payloads pass integrity; both failed at ZoneInfo lookup.
- Python environment probe: confirms tzdata absent in the selected system Python and Asia/Seoul unavailable.
- Four produced events have `source_time_quality=MISSING` and quality action `DEGRADED`.
- All six captures are about 24.6 hours old versus a 300-second reference; manifest NOT_FOUND.
- Decision eligibility: BLOCKED.
- Consumer snapshot 404 root cause/integrated recovery: NOT PROVEN.
- Issue #22 stays OPEN; recovery stays `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
- No GitHub Actions, main update, PR merge/retarget, provider/production/OAuth request, Consumer/Poller lifecycle action, DB write/copy, cursor/checkpoint mutation, configuration change, package install, or evidence cleanup has occurred.
