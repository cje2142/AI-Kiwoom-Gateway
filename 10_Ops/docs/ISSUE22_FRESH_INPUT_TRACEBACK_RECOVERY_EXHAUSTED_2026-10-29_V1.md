# Issue #22 — final traceback recovery attempt exhausted; no capture evidence
Date: 2026-10-29 KST
Source: operator-provided PowerShell output from traceback-neighborhood diagnostic
Status: FRESH INPUT NOT PASSED

## New observations

- The latest command did not recover the Python traceback. The only matching retained item was a later PowerShell wrapper error: `DB 메타데이터 감사 실패. 재시도하지 말고 로그를 보존하세요.`; the diagnostic then itself hit a null-related error while formatting an error record. It did not expose the original Python exception.
- The original capture traceback is therefore unavailable from the current session's `$Error` collection.
- The only files listed in the artifact directory are `audit_metadata.py` (2,010 bytes, last write ~16:50:40 KST) and `install.log` (12,020 bytes, last write ~16:50:38 KST).
- The only file listed under the run's `runtime_data/validation` is `market_snapshot_production_20261029T075039Z/raw.sqlite3` (114,688 bytes, last write ~16:50:39 KST).
- No `capture.log`, `metadata-audit.log`, or manifest was found in those enumerated directories.
- Both Kiwoom environment variables were previously confirmed absent, and the attempt ran outside the recommended capture window.
- The DB file's existence does not prove that any capture was persisted. Do not inspect its contents or reuse it as fresh input.

## Final adjudication of this attempt

- The failed run did not pass the time or credential preflight.
- The exact Python exception is not recoverable from the supplied/current PowerShell error records.
- Whether the capture script dispatched any provider HTTP request remains unknown.
- No manifest/six-capture success or source-time freshness evidence exists in the supplied outputs.
- Current-input gate: NOT PASSED.
- Runtime 404 recovery: NOT PROVEN.

## Recommended next work unit

Stop troubleshooting the failed run's data path. Preserve the partial DB and current temporary checkout. Before any new production call, make a small offline-only PowerShell harness correction:
1. one saved script controls the entire sequence and exits on failed preflight before clone/install/capture;
2. check credentials by presence only and enforce a confirmed regular trading-day/time gate;
3. run Python capture with stdout and stderr redirected to distinct log files and capture the actual process exit code;
4. if the exit code is nonzero or the manifest is missing, terminate immediately and do not run any subsequent parsing/audit;
5. if success, verify the manifest path exists before parsing, then verify exactly six expected captures and record source-time quality separately from receipt time;
6. test the harness's failure paths offline using a dummy command or fixture, not a production capture;
7. only after the harness is validated, schedule one new capture during the next confirmed regular trading session with credentials present, using a brand-new run-scoped DB. Do not reuse the partial DB.

## Protected invariants

- Preserve canonical checkout `D:\\chatgpr\\AI-Kiwoom-Gateway` and all pre-existing tracked/untracked changes.
- No GitHub Actions; no `main` changes; no PR #56/#57 edits or merges.
- Keep PR #61 Draft/Open/Unmerged and Issue #22 open.
- Keep official market capture disabled, `execution_enabled=false`, `orders_authorized=false`, and max age 300 seconds.
- No Consumer restart/reconfiguration, no DB-content inspection, no provider call for diagnosis, and no cleanup of artifacts.
