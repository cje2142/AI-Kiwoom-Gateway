# Issue #22 — fresh-input attempt failure review
Date: 2026-10-29 KST
Source: user-provided PowerShell transcript `붙여넣은 텍스트(1)(20261029-075056).txt`
Status: CAPTURE NOT VALIDATED; DO NOT REUSE AS CURRENT INPUT

## 1. Findings grounded in the supplied transcript

1. The time guard raised `권장 실행 시간은 거래일 09:05~09:10 KST입니다. 실행을 중단합니다.`. The generated artifact stamp `20261029T075009Z` corresponds to 16:50:09 KST, outside the recommended window.
2. The preflight reported both `KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` environment variables missing. The transcript then shows later command blocks being executed after these terminating errors. Therefore those guard failures did not halt the full interactive sequence.
3. `git clone` emitted the normal informational text `Cloning into ...` as a PowerShell `NativeCommandError`; `git checkout` emitted `HEAD is now at 448a83c ...` similarly. Later `pip install -e .` ran from the generated temporary checkout and succeeded. Therefore the printed PowerShell failures do not, by themselves, establish that clone/checkout failed; the error-handling flow and `$LASTEXITCODE` must be corrected before another run.
4. Editable installation succeeded for the disposable environment under `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-Kiwoom-Gateway-Issue22-FreshInput-20261029T075009Z\\.venv`.
5. The capture invocation produced a Python traceback. The submitted transcript only contains the first traceback line and does not include the exception type/message/stack frames. Since the earlier preflight found credentials missing, credential resolution is a plausible cause, but the exact cause and whether any provider HTTP request was dispatched are **UNKNOWN from this transcript**.
6. Since there was no valid capture manifest path, the subsequent manifest/capture count checks used empty or invalid variables. `CAPTURE_STATUS=`, `MANIFEST=...\\`, blank freshness fields, and the metadata audit traceback do not constitute a successful capture or valid metadata audit.
7. The commands targeted a new temporary working tree and log folder. Preserve all generated files, including partial DBs and logs; do not clean up or repurpose them. Their completeness/current freshness has not been established.

## 2. Result classification

- Fresh current-input gate: **NOT PASSED**.
- Manifest with six persisted captures: **NOT PROVEN**.
- Raw DB freshness/source-time checks: **NOT PROVEN**.
- Consumer ingestion or KOSPI/KOSDAQ snapshot generation: **NOT RUN / NOT PROVEN by this transcript**.
- No evidence from this transcript authorizes service restart, official config modification, capture activation through the official Consumer config, or automatic runtime promotion.

## 3. Recorded paths

- Temporary checkout: `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-Kiwoom-Gateway-Issue22-FreshInput-20261029T075009Z`
- Artifact/log directory: `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-Kiwoom-Gateway-Issue22-FreshInput-Logs-20261029T075009Z`
- Capture log: `...\\capture.log`
- Metadata audit log: `...\\metadata-audit.log`
- Install log: `...\\install.log`

The full traceback is not present in the uploaded transcript; inspect the preserved `capture.log` in a diagnostic-only step before choosing a fix. Do not rerun the production capture to diagnose the prior run.

## 4. Next safe step

Run a local **read-only log/preflight diagnostic only**:
- print only the presence/absence (boolean), never values, of both credential environment variables;
- inspect the saved capture log for exception type/message/stack without printing environment variables or payload contents;
- inspect whether the run-scoped manifest and Raw DB exist and list only paths/sizes/timestamps;
- inspect the temporary checkout HEAD and git status;
- do not call the provider, reopen/read DB contents, run the capture script, delete artifacts, or touch the canonical checkout.

After identifying the exact exception and preserving the artifacts, fix the PowerShell native-stderr/exit-code handling and enforce all preflight gates in a single invoked `.ps1` script that terminates before clone/install/capture when time or credentials are invalid. A future capture is a new, separately scheduled attempt during a confirmed regular session, with credentials present. It must not reuse this failed attempt's DB.

## 5. Protected invariants

- Preserve canonical checkout `D:\\chatgpr\\AI-Kiwoom-Gateway` and all pre-existing modifications/untracked files.
- No GitHub Actions, no `main` edits, no PR #56/#57 edits or merges.
- Keep PR #61 Draft / Open / Unmerged and Issue #22 Open.
- Keep `execution_enabled=false`, `orders_authorized=false`, official market-capture config disabled, and the freshness ceiling at 300 seconds.
