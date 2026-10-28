# Issue #22 — R3 Operations Policy Approval Interview (2026-10-27 KST)

Status: **I-01/I-02/I-03/I-04 DECIDED; I-05 OPEN — NO RUNTIME/LOCAL AUTHORIZATION IMPLIED**
Repository: `cje2142/AI-Kiwoom-Gateway`
Tracking branch: `docs/issue22-stepwise-plan-20261026`
Issue #22 remains OPEN.
Canonical local path to preserve: `D:\\chatgpr\\AI-Kiwoom-Gateway`

## Interview method

Record one decision at a time. A reply applies only to the stated decision; it does not approve adjacent policy, runtime activation, database access, a probe, or a local run. Recommendation text is advisory until the operator explicitly selects it. Blank/unknown input stays BLOCKED.

## Interview 1 — error, freshness and persistence stop behavior (R3-06/R3-07)

### Decision request

Choose a default response when any of the following is encountered in a future, separately authorized bounded run:
- source timestamp/received_at is missing, malformed or older than the approved max age;
- payload is malformed, schema is incompatible, or a sequence is duplicated, regresses or has an unexplained gap;
- SQLite/storage lock, persistence failure, or cursor state is uncertain;
- provider response indicates HTTP 429, authentication/authorization failure, or unclear request outcome.

### Recommended choice A — fail closed (recommended)

1. Stop the bounded run on stale/missing required timestamp, malformed payload/schema mismatch, or sequence/cursor inconsistency.
2. On HTTP 429 or authentication/authorization failure, stop without automatic retry. Preserve a redacted status/error classification only; make no provider/OAuth call as part of this approval interview.
3. On SQLite/storage lock or persistence uncertainty, stop and preserve diagnostics; do not skip data, reset/move the cursor, backfill, retry writes, or alter the database automatically.
4. Do not publish or label a stale or incomplete snapshot as fresh. Keep capture disabled until separate approvals and entry gates pass.
5. Resume only after operator review and a separate explicit approval, with evidence recorded. No automated service start/restart.
6. Preserve the official P1–P10 rules and non-waivable maximum freshness of 300 seconds.

Benefits: smallest risk of false-fresh market state, silent data loss, uncontrolled provider load, and accidental backfill. Cost: a transient problem can stop collection and require manual review.

### Alternative B — bounded automatic retry for transient storage/network faults

Would require a separately sourced retry/backoff budget, provider/OAuth budget, retryable-error list, idempotency proof and monitoring owner. It is **not recommended at this stage**, because those budgets and source semantics remain unapproved. It would still stop for stale/missing timestamp, auth failure, 429 unless authoritative guidance explicitly says otherwise, schema mismatch, sequence/cursor uncertainty and unknown persistence outcome.

### Alternative C — defer

No policy decision; R3 remains BLOCKED.

## Operator reply format

Reply with one of:
- `R3-06/07: A` — accept the fail-closed recommendation;
- `R3-06/07: B` — request design of bounded retries, without authorizing activation;
- `R3-06/07: C` — defer.

Optional note: provide the rationale or the authoritative policy/document reference. Do not include credentials, tokens, private payloads, production DB contents, or personal data.

## Scope and safety boundary

This interview records only the policy preference for the named error/freshness/persistence conditions. Selecting A does not approve the Raw SQLite path/cursor/max age (R2), source/config/runtime identity (R1), operating calendar/budgets/monitoring owner, collector activation, service lifecycle, HTTP probe or local batch. Those decisions remain separate.

No local commands, GitHub Actions, DB reads, HTTP/provider/OAuth calls, config edits, process/service/port/PID operations, PR merges/retargets, `main` changes or Issue closure were performed to create this interview record.


## Interview I-01 — recorded decision (2026-10-27 KST)

**Operator decision: `R3-06/R3-07: A` — ACCEPTED, LIMITED TO THE NAMED POLICY.**

The operator explicitly selected fail-closed handling for error, freshness and persistence-integrity uncertainty. Record only this decision:
- Stop the bounded run when required timestamp/freshness, payload/schema, sequence/cursor, or storage/persistence integrity is uncertain.
- Stop on HTTP 429 or authentication/authorization failure; no automatic retry.
- Do not silently skip records, reset/move the cursor, backfill, automatically retry uncertain writes, or label stale/incomplete data as fresh.
- Preserve redacted diagnostics; resume only after operator review and a separate explicit approval.
- Preserve official P1–P10 rules and the 300-second maximum freshness limit.

**Scope restriction:** this is an approved policy preference only. It does not prove the policy has been implemented or tested, and does not authorize a database read, provider/OAuth call, collector/capture activation, service/process lifecycle, HTTP probe, config change, or local command. R1 and R2 remain blocked; R3 as a whole remains BLOCKED pending all other decisions and source evidence.

## Interview I-02 — official trading-session/holiday calendar source (OPEN)

### Decision requested — source only

Choose the authoritative calendar source that future policy design must consult. This is not approval of operating hours, a collection schedule, an automated calendar fetch, or runtime activation.

**Recommended choice A:** Use the official KRX holiday/trading calendar as the primary authority, with applicable official KRX market notices checked for exceptional changes. Do not infer open/closed status from weekdays alone or treat an unsourced third-party calendar as authoritative. The KRX holiday page is: https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp

Alternative B: require the official KRX calendar plus a named internal calendar owner/reconciliation record before any future use; defer if no owner is identified.

Alternative C: defer calendar-source selection; R3 remains blocked.

### Operator reply

Reply with exactly one:
- `I-02: A` — accept official KRX holiday/trading calendar as primary source, with applicable official notices checked;
- `I-02: B` — require KRX source plus a named internal owner/reconciliation record;
- `I-02: C` — defer.

Optional note: specify the responsible owner or authoritative source reference. Do not supply credentials or private data.

After I-02 is recorded, the next interview will address the allowed operating window separately. No operating hours are decided by I-02.


## Interview I-02 — recorded decision (2026-10-27 KST)

**Operator decision: `I-02: A` — ACCEPTED, LIMITED TO THE CALENDAR SOURCE.**

Use the official KRX holiday/trading calendar as the primary authority and check applicable official KRX notices for exceptional changes. Do not infer open/closed status from weekdays alone and do not treat an unsourced third-party calendar as authoritative.

Reference selected in the interview: https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp

**Scope restriction:** this is a calendar-source decision only. It does not designate an internal owner, set allowed operating hours, approve an automated calendar fetch, select request budgets, enable collection, authorize runtime/service operations, authorize a probe, or authorize a local batch. R3 overall remains BLOCKED pending the remaining decisions/evidence.

## Interview I-03 — allowed operating window (OPEN)

### Decision requested — time window only

Select the proposed clock-time window during which a future, separately approved market-data collection process may be permitted to operate on official KRX trading days. This interview does not authorize the process to run, specify request frequency/budget, change the 300-second freshness maximum, or approve runtime activation.

Official KRX market guidance lists the regular equity-market trading session as **09:00–15:30 KST** and regular-session order receipt from **08:30–15:30 KST**:
- KRX trading hours: https://global.krx.co.kr/contents/GLB/06/0602/0602010201/GLB0602010201T1.jsp
- KRX holiday/trading calendar: https://open.krx.co.kr/contents/MKD/01/0110/01100305/MKD01100305.jsp

### Recommended choice A — regular-session-only window

Proposed allowed window: **09:00–15:30 KST, only on trading days confirmed by the official KRX calendar**. No collection before 09:00, after 15:30, on holidays, or on an ambiguous/exceptional calendar state. Check official notices for exceptions. This deliberately excludes pre-market order-receipt time and after-hours sessions to reduce scope. The actual implementation must still satisfy the unchanged 300-second freshness gate and separately approved request/OAuth budgets; the recorded 600-second cadence remains incompatible and is not changed or approved by this interview.

### Alternative B — include official regular-session order-receipt window

Proposed allowed window: **08:30–15:30 KST**, only on official KRX trading days, because KRX lists 08:30 as regular-session order-receipt start. This is broader than A and requires evidence that the source is meaningful/available during that time and the freshness design can meet 300 seconds. It does not include off-hours trading.

### Alternative C — defer

Do not decide the window; keep R3 blocked.

### Operator reply

Reply with exactly one:
- `I-03: A` — 09:00–15:30 KST regular trading session only (recommended);
- `I-03: B` — 08:30–15:30 KST including the regular-session order-receipt window;
- `I-03: C` — defer.

Optional note: include the reason or an authoritative source reference. This decision is limited to the proposed clock-time window. It does not grant a service start/restart, collection activation, HTTP probe, provider/OAuth calls, database access, or local execution.

No local commands, GitHub Actions, DB/HTTP/provider/OAuth operation, config edits, process/service/port/PID changes, PR merge/retarget, `main` change or Issue closure were performed as part of this record.


## Interview I-03 — recorded decision (2026-10-27 KST)

**Operator decision: `I-03: A` — ACCEPTED, LIMITED TO THE PROPOSED OPERATING WINDOW.**

For a future, separately approved bounded collection run, the proposed allowed clock-time window is **09:00–15:30 KST on trading days confirmed by the official KRX holiday/trading calendar**, checking applicable official KRX exception notices. No collection outside that window is included in this decision.

**Scope restriction:** this is a policy time-window decision only. It does not authorize an actual run, recurring schedule, collector/capture activation, provider/OAuth calls, DB access, service/process lifecycle, HTTP probe, config mutation, or local command. Request limits and OAuth budget remain separate decisions. R3 overall remains BLOCKED.

## Interview I-04 — provider/data request limits (OPEN)

### Official provider limits identified — do not conflate API variants

The applicable maximum must be identified from the exact API type used by the approved producer/runtime; the figures below are provider-published ceilings, not the recommended application budget:

- **Kiwoom Open API+ (OCX/TR):** official Kiwoom page lists up to **5 TR calls/second, 100/minute, and 1,000/hour**; it warns that excessive/abnormal queries can cause access blocking. Source: https://www3.kiwoom.com/h/customer/download/VOpenApiInfoView?dummyVal=0 (page section “키움 Open API+”, TR call limit).
- **Kiwoom REST API, domestic stocks:** official service page lists **5 order TR/s and 5 inquiry TR/s per account/token**; the same page specifies **1 TR/s per account/token for domestic-stock mock-trading requests**. Source: https://openapi.kiwoom.com/intro (section “API 호출 횟수 제한”).
- These are different API products with different documented quota semantics. Do not combine them into one assumed cap. The provider/runtime API identity is still not independently approved in R1. The Kiwoom REST API access token is described as valid for 24 hours; token issuance/refresh budget remains a separate interview and is not decided here: https://openapi.kiwoom.com/intro/serviceInfo.

### Existing project design constraint

The current Issue #22/PR #55 design notes model six data targets per pass and at most six passes in a 60-minute bounded run (36 data requests). The same notes state that a 240-second cadence would imply 15 passes/hour or 90 data requests/hour for six targets/pass. The existing 600-second cadence conflicts with the unchanged 300-second freshness maximum; 240 seconds remains unapproved. Thus the current 36-request model cannot by itself resolve the freshness/cadence gate. Do not alter cadence or the request ledger as part of this interview.

### Recommended choice A — provider-specific hard ceiling + fail-closed application budget (recommended)

1. First pin and independently review the exact provider/API type and its current official rate-limit documentation; do not apply REST API figures to Open API+ or vice versa.
2. Treat the applicable official provider limit as an absolute outer ceiling, never as the target rate. Serialize requests and use a provisional pacing of **no more than 1 request/second**, with no bursts and no parallel requests, until exact source/runtime identity and required throughput are approved. If the applicable provider rules are stricter, the stricter limit wins.
3. Keep the app-level per-hour/per-run quota **NOT APPROVED / unset** until the target count, source timestamp/received_at semantics, cadence compatible with 300 seconds, allowed session window and provider identity are reconciled. Do not treat the existing 36 or proposed 90 requests/hour as approved.
4. Automatic retries remain zero under I-01. On HTTP 429 or authentication/authorization error, stop and require operator review.
5. No provider or OAuth calls, collector activation, runtime action, DB access or local work is authorized by choosing this policy.

Why recommended: it recognizes the official product-specific ceilings without inventing a quota, avoids overloading the provider, and refuses to treat a rate-limit choice as solving the independent freshness/cadence conflict.

### Alternative B — retain the current design draft cap (design-only)

Accept **at most 36 data requests per 60-minute bounded run**, six configured targets per pass, no more than six passes/run, no retries. This remains a draft internal budget only. It does not authorize execution and does not satisfy the 300-second freshness gate with the recorded 600-second cadence. Do not silently increase this to 90/hour.

### Alternative C — defer all request-limit decisions

Leave rate/pacing and application quotas unset until R1 provider/API identity and cadence/freshness evidence are complete. R3 remains blocked.

### Operator reply

Reply with exactly one:
- `I-04: A` — provider-specific official outer ceiling plus provisional serial pacing ≤1 request/second; keep internal hourly/run quota unset until R1 and the freshness design are resolved (recommended);
- `I-04: B` — retain the draft cap of 36 data requests per 60-minute bounded run, for design only;
- `I-04: C` — defer all request-limit decisions.

Optional note: specify the exact provider/API type or official policy reference if already known. Do not include credentials, token values, account numbers, or private payloads. **This interview does not decide OAuth issuance/refresh budget**, which remains a later separate interview.

No local commands, GitHub Actions, DB reads, provider/OAuth calls, HTTP requests, config edits, process/service/port/PID operations, PR merges/retargets, `main` changes or Issue closure were performed to add this interview.


## Interview I-04 — recorded decision (2026-10-27 KST)

**Operator decision: `I-04: A` — ACCEPTED, LIMITED TO REQUEST-PACING POLICY DESIGN.**

Record the following policy choice only:
1. For any future approved run, first pin and independently review the exact provider/API variant and then apply only that variant's current official documented hard limits. Do not conflate Open API+ (OCX/TR) limits with REST API limits.
2. Use a provisional serialized pacing ceiling of **no more than 1 data request/second**, with no bursts or parallel requests, unless the applicable official limit is stricter (in which case the stricter limit wins).
3. Keep internal per-hour/per-run request quotas **unset/not approved** until R1 provider/runtime identity and the 300-second freshness/cadence design are reconciled.
4. Preserve I-01's zero automatic retries and stop-on-429/authentication-failure behavior.

**Scope restriction:** this is request-pacing policy design only. It does not prove the runtime API variant, choose an internal hourly/run quota, authorize provider requests, authorize token issuance/refresh, activate collection, authorize DB access, service lifecycle, HTTP observation, config changes, or local commands. Existing 600-second cadence remains incompatible with the unchanged 300-second freshness maximum; 240 seconds remains unapproved.

## Interview I-05 — OAuth token issuance/renewal budget (OPEN)

### Official documentation check

Kiwoom's REST API service guide describes OAuth 2.0 Client Credentials authentication, the token endpoint `POST /oauth2/token` (`au10001`), and an `expires_dt` field. It states the access token is valid for 24 hours and must be reissued every 24 hours:
- Service guide: https://openapi.kiwoom.com/intro/serviceInfo
- Token endpoint specification: https://openapi.kiwoom.com/guide/apiguide

The pages reviewed document token validity and the request/response schema, but **do not specify a numeric issuance/renewal request limit in the content reviewed**. This is not proof that no separate contractual/platform restriction exists; do not invent an official OAuth quota. Also, R1 has not independently confirmed whether the runtime provider variant is REST API or Open API+; this interview concerns only the REST OAuth 2.0 flow as described above, and must be revisited if R1 identifies a different auth model.

### Recommended choice A — single-flight, reuse, one planned renewal, fail closed (recommended)

Proposed internal policy, not an official Kiwoom-issued rate limit:
1. Use one shared token manager per approved environment/credential identity; concurrent workers must share the same in-memory token acquisition/renewal result rather than each requesting a token.
2. Reuse the active token and its recorded `expires_dt`; do not issue a token per market, endpoint, poll, or retry.
3. Plan one renewal attempt at most per token lifecycle, **5 minutes before the recorded `expires_dt`** as a provisional safety margin, only after the applicable environment/API identity and secret-handling approach are approved. The five-minute margin is a design proposal, not a provider-mandated value.
4. No automatic token-request retry. If token issuance/renewal returns an error, 429, auth failure, malformed response, or ambiguous result, stop dependent collection and require operator review. Do not spin in a refresh loop.
5. Never log App Key, App Secret, or token. Do not store token material in the Issue, ledger, validation transcript or other unapproved artifact.
6. Do not run a token request as part of this interview. This choice does not authorize a provider/OAuth call or collection/runtime activation.

No numeric official issuance quota is inferred. With a continuously running process and a 24-hour token, the design intent is approximately one initial acquisition and then one scheduled renewal per token lifecycle, not an extra token call for each request. Restarts, concurrent instances and provider-specific rules must be addressed in implementation review before approval.

### Alternative B — acquire only on startup/expired token

Reuse a valid cached token; request a new token only at startup when no valid token exists or once the current token expires. One attempt per event, no automatic retry. This has a lower proactive-refresh assumption but may interrupt collection at expiry; no token call is authorized by selecting this design.

### Alternative C — defer

Leave OAuth issuance/renewal budget unset until R1 confirms the auth model and the responsible operator obtains any applicable official OAuth quota/contract guidance. R3 remains blocked.

### Operator reply

Reply with exactly one:
- `I-05: A` — single-flight token reuse, one planned renewal 5 minutes before `expires_dt`, no automatic retry, stop dependent collection on auth/token uncertainty (recommended);
- `I-05: B` — reuse token and acquire only at startup when missing/invalid or after expiry, one attempt per event, no automatic retry;
- `I-05: C` — defer all OAuth budget decisions.

Optional note: provide an official policy reference or approved internal credential/token handling design. Never include secret/token values, account numbers, or private payloads. **I-05 is a policy choice only; it does not authorize any OAuth call, credential access, token storage/config change, service lifecycle, collection activation, DB access, HTTP observation, or local execution.**

No local commands, GitHub Actions, DB reads, provider/OAuth calls, HTTP requests, config edits, process/service/port/PID operations, PR merges/retargets, `main` changes or Issue closure were performed to add this interview.


## Interview I-05 — recorded decision (2026-10-27 KST)

**Operator decision: `I-05: A` — ACCEPTED, LIMITED TO TOKEN-POLICY DESIGN.**

The operator selected this recommended policy:
1. One token manager per approved environment/credential identity; coordinate concurrent workers so only one issuance/renewal attempt is in flight for that identity.
2. Reuse the currently valid token; do not request a token for each market, endpoint, poll or worker.
3. Plan at most one renewal attempt five minutes before recorded `expires_dt` as a **provisional internal design value**. This is not a Kiwoom-mandated interval, has not been exercised, and must be reviewed against the approved API/auth model before implementation.
4. Automatic token-request retries remain disabled. If token issuance/renewal returns an error, 429, authentication failure, malformed response, or ambiguous outcome, stop dependent collection and require operator review.
5. Never print or commit App Key, App Secret or token values; no token material may be added to the Issue, ledger, transcript, or other unapproved artifact.

**Scope restriction:** I-05 records policy design only. It does not authorize an OAuth call, credential access, token issuance or storage change, API variant selection, service start/restart, collector activation, database access, HTTP observation, config edits or local commands. The actual API/auth model remains a separate R1 gate; R3 overall remains BLOCKED until the remaining decisions and evidence are complete.

## Interview I-06 — monitoring responsibility and log-retention policy (DECIDED: A)

### Decision requested — owner and evidence-retention policy only

Choose a governance arrangement for a future separately authorized run. This interview does not start monitoring, configure alert integrations, select an unapproved path or retention duration, or authorize any local/runtime operation.

### Recommended choice A — run-invoking operator accountable; preserve redacted evidence through review

**Monitoring responsibility**
- The human operator who explicitly invokes an approved bounded run is accountable for watching its result, responding to fail-closed stops, and ensuring the evidence record is complete.
- A stop does not auto-resume. Resume/rollback requires a separate explicit decision and record.
- Before any execution, the actual operator/reviewer identity and approved alert/contact route must be recorded. No individual is named or assigned by this recommendation.

**Log/evidence retention**
- Keep a redacted run manifest, stdout/stderr transcript, timestamps, pinned source/config identity, result summary and gate matrix together in the explicitly approved isolated-run evidence location.
- Preserve evidence at least through Issue #22 final review/closure; do not delete evidence before review. After closure, apply the organization's existing retention/deletion policy. If no such policy or approved location is identified, leave retention/path BLOCKED and do not guess a duration or location.
- Do not store credentials, tokens, unredacted private payloads, or Production DB contents in GitHub issue comments, committed repository files, or run transcripts.
- This recommendation names an accountable role, not a specific person; a real operator and the approved storage destination must still be supplied before a run.

### Alternative B — named monitoring owner and explicit retention standard

The operator provides the actual accountable person/role, backup contact, approved alert route, approved evidence path, retention duration or governing policy reference, and deletion authority. These values must be explicit before any run; do not invent them.

### Alternative C — defer

Leave monitoring owner, alert route, evidence path and retention rules unassigned; R3 remains blocked.

### Operator reply

**Recorded operator decision: `I-06: A` (2026-10-27 KST).** The operator accepted role-based accountability and evidence preservation through Issue #22 review/closure, followed by existing organizational retention policy. If no approved evidence path or retention policy is provided, the relevant field remains BLOCKED.

Reply with exactly one:
- `I-06: A` — accept the role-based accountability and preserve redacted evidence through Issue #22 review/closure; after closure follow an existing organizational retention policy, and remain blocked if no approved path/policy is provided (recommended);
- `I-06: B` — provide/require an explicitly named owner, backup/alert route, approved evidence path and retention-policy reference/duration before any run;
- `I-06: C` — defer.

Optional note: provide a non-secret owner/role, approved path or existing retention-policy reference. Do not include credentials, tokens, personal contact details not intended for the record, or Production data.

**This interview only decides governance/retention policy.** It grants no permission for monitoring automation, alerts integration, local commands, service/process lifecycle, collector/capture activation, DB reads, provider/OAuth calls, HTTP requests, config changes, GitHub Actions, PR merges/retargets, `main` changes or Issue closure.

No local commands, GitHub Actions, DB reads, provider/OAuth calls, HTTP requests, config edits, process/service/port/PID operations, PR merges/retargets, `main` changes or Issue closure were performed to record I-05 or open I-06.


## Interview I-07 — approved evidence destination and retention-policy reference (OPEN; governance only)

Date: 2026-10-27 KST. Scope: identify the approved location for redacted run evidence and the existing organizational retention/deletion policy reference required by the already-recorded I-06:A choice. This interview does not authorize a local run, database read, runtime access, probe, credential access, service lifecycle, or monitoring automation.

### Why this is the next gate
I-06:A is recorded, but it explicitly leaves the evidence path and retention policy BLOCKED if no approved path/policy is identified. R1–R3/R4/R5/R6 remain blocked independently. Do not infer a destination from historical report folders or issue comments.

### Recommended choice A — use only an already-approved isolated evidence location and existing retention policy
Provide the exact approved evidence root and the identifier/link/name of the existing retention/deletion policy. If either is unknown, leave it BLOCKED and do not run. This is recommended because it completes the governance handoff without inventing a destination or duration.

### Alternative B — require formal approval first
No destination or retention policy is usable until the environment owner explicitly approves both in writing; record approving role/date and scope, then reassess the gate.

### Alternative C — defer
Leave the path and retention reference BLOCKED; no local execution until resolved.

### Operator reply
Reply with one:
- `I-07: A — approved evidence root: <path>; retention policy reference: <policy ID/link/name>` (use only non-secret approved information);
- `I-07: B` — require an explicit owner approval before any path/policy is adopted;
- `I-07: C` — defer.

Do not include credentials, tokens, personal contact details, private market payloads or Production DB contents. An I-07 answer covers evidence-destination governance only. It does not authorize R5 local batch, R6 HTTP observation, service lifecycle, provider/OAuth calls, capture activation, or Issue closure.



## Follow-up interview I-08 — API/runtime identity and remaining operating-budget evidence (OPEN; no activation)

I-07 remains unanswered, so its evidence destination/retention fields remain BLOCKED. This follow-up requests one distinct R1/R3 input bundle only; it does not approve a run or supersede the R1/R2/R3 entry gates.

### Purpose
R1 has a code-review candidate (PR #56 HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`) but no independently verified loaded runtime/config identity. Without the actual API/auth variant and operating-budget evidence, it is not safe to assign provider request/OAuth quotas or choose a polling cadence. The prior 600-second cadence conflicts with the unchanged 300-second freshness maximum; 240 seconds remains unapproved.

### Recommended choice A — provide an evidence bundle before numerical approval
Provide non-secret evidence references and explicit decisions for:
1. The actual API/auth variant used by this deployment (REST API versus Open API+), with source/config revision evidence and a method to independently identify any loaded runtime. Candidate PR SHA alone is not sufficient.
2. The provider-published hard limit applicable to that exact variant and any account/token-specific restrictions; separate source reference from the internal pacing design.
3. Proposed maximum requests per bounded run/session/hour and OAuth issuance/renewal budget, including rationale and evidence. Leave numeric limits BLOCKED if the API/auth variant or provider rules are uncertain.
4. Source-time and received-at semantics, target count, request/normalization latency evidence and a feasible schedule consistent with max freshness 300 seconds. Do not select 240 seconds or retain 600 seconds by default.
5. An accountable run operator/monitoring role, approved stop/runbook route, approved evidence root and retention policy reference. I-07 must be answered separately; this interview does not replace it.

### Alternative B — defer numeric operating limits
Keep the internal request/OAuth budgets and cadence unset until an authorized reviewer supplies the exact source/config/runtime and provider evidence.

### Alternative C — stop this approval track
Leave R1/R3 fields BLOCKED and do not proceed to R4.

### Operator reply
Reply with one:
- `I-08: A` — supply the evidence references and exact non-secret values above (missing items remain BLOCKED);
- `I-08: B` — defer numeric budgets/cadence until runtime/provider identity is independently evidenced (recommended when evidence is not at hand);
- `I-08: C` — stop this approval track.

No secrets, App Key/App Secret/token, private payload, Production DB content or personal contact details should be included. An I-08 response is an evidence/policy decision only; it does not authorize local commands, DB access, HTTP observation, provider/OAuth calls, service lifecycle, capture activation, config changes, GitHub Actions, PR changes, `main` changes or Issue closure.


## Follow-up interview decisions recorded by applying the documented safe recommendation (2026-10-27 KST)

The operator asked to proceed with the recommendations. Because no approved destination or retention-policy reference was supplied, the safe recommendation for I-07 is recorded as **C — defer; keep both fields BLOCKED**. This does not claim that the operator provided a storage path or policy.

Because no independently reviewed runtime/API identity or applicable provider-budget evidence was supplied, the safe recommendation for I-08 is recorded as **B — defer numeric limits/cadence until runtime/provider identity is independently evidenced**. Do not invent a quota, token budget, API variant, or cadence.

Scope of these records: documentation/policy sequencing only. They authorize no local batch, DB access, HTTP probe, provider/OAuth call, Consumer/Adapter lifecycle, collector/capture activation, configuration change, GitHub Actions, PR merge/retarget, `main` change, or Issue closure.

## Interview I-09 — explicit non-backfill starting cursor (OPEN; R2 input gate)

The previous bounded audit observed historical sequences, but those observations do not establish a safe cursor for future collection. No cursor may be inferred from the highest sequence seen in a prior audit.

### Recommended choice A — obtain the source owner's explicit cursor and provenance
Provide the exact non-negative `start_after_sequence`, the source/run identity to which that sequence belongs, and the evidence/reviewer confirming that this does not silently backfill, skip required data, or overlap prior persisted work. Leave the field BLOCKED until those exact items are available.

### Alternative B — keep cursor unset and defer
Do not configure or run the poller until the source owner supplies a reviewed cursor and provenance.

### Alternative C — stop/defer R2
Leave R2 BLOCKED until the input provenance and cursor question is addressed through a formal owner decision.

### Operator reply
Reply with one:
- `I-09: A — start_after_sequence: <non-negative integer>; source/run provenance: <non-secret evidence reference>; reviewer: <role/date>`
- `I-09: B` — defer; cursor remains unset/BLOCKED (recommended when provenance is not at hand)
- `I-09: C` — stop/defer R2

This is an input-provenance decision only. It does not authorize SQLite access, local commands, poller execution, provider/OAuth/HTTP calls, service lifecycle, or cursor/config writes. Do not guess a cursor based on historical rows.


## Interview I-09 — recorded safe recommendation outcome (2026-10-27 KST)

The operator requested following the recommendations. No source-owner-provided cursor value, source/run provenance, or reviewer approval was supplied. Therefore the safe outcome is **I-09: B — defer; cursor remains unset/BLOCKED**. This is a workflow decision to avoid guessing, not a claim that an actual cursor has been supplied or approved.

No `start_after_sequence` is selected here. The historical audit's sequence values are not sufficient provenance for future incremental ingestion. Do not configure or execute the poller until the source owner provides the exact non-negative cursor with evidence and R2/R4 gates pass.

Scope: documentation only. It authorizes no local command, SQLite access, DB read/write, poller execution, provider/OAuth/HTTP call, service lifecycle, config mutation, capture activation, GitHub Actions, PR changes, `main` changes or Issue closure.

## Interview I-10 — input timestamp semantics and max-age approval (OPEN; R2 input gate)

The existing audit observed missing `source_time` on four generated events and historical `received_at` ages exceeding the unchanged 300-second threshold. No `max_age_sec` or timestamp-precedence rule may be invented from those stale rows.

### Recommended choice A — ask the input/data owner to provide exact source-time semantics and a bounded max age
Required non-secret evidence:
1. Meaning, timezone and producer of `source_time`; meaning, timezone and capture point for `received_at`.
2. Precedence/validation rules when either timestamp is missing, malformed or contradictory.
3. A concrete positive `max_age_sec`, with rationale and reviewer/source evidence, constrained so the effective freshness limit never exceeds the immutable 300-second ceiling.
4. Evidence that collection cadence, endpoint count, request latency and normalization latency can satisfy the required freshness in the approved KRX session window.
5. The owner/reviewer and decision date.

If any field is missing, keep R2 blocked; do not treat `received_at` alone as proof that the underlying market event is fresh.

### Alternative B — defer and keep freshness input blocked
Leave timestamp semantics and `max_age_sec` unset until the source/data owner supplies evidence (recommended when evidence is not available).

### Alternative C — stop/defer R2
No further input review until the environment/data owner supplies a complete evidence packet.

### Operator reply
- `I-10: A` — supply non-secret timestamp semantics, positive `max_age_sec`, provenance/reviewer and feasibility evidence;
- `I-10: B` — defer; keep timestamp semantics and `max_age_sec` BLOCKED;
- `I-10: C` — stop/defer R2.

I-10 is an input-policy decision only; it does not authorize SQLite access, local commands, provider/OAuth/HTTP calls, service lifecycle, capture activation, configuration writes, or changes to the 300-second maximum.


## Interview I-10 — recorded safe recommendation outcome (2026-10-27 KST)

The operator asked to follow the recommendation. No source-owner evidence was supplied for timestamp semantics, timestamp precedence, a positive `max_age_sec`, or end-to-end latency feasibility. Therefore the safe outcome is **I-10: B — defer; timestamp semantics and `max_age_sec` remain BLOCKED**. No value is inferred from the historical audit.

The maximum freshness ceiling remains 300 seconds and is not waived. The existing 600-second cadence remains incompatible; 240 seconds remains unapproved. Do not start a poller or use `received_at` alone to relabel old data as fresh. Proceed to the next input gate only as documentation/approval work.

Scope: policy and planning record only. It authorizes no local command, SQLite access, DB read/write, provider/OAuth/HTTP request, service lifecycle, collector/capture activation, config change, GitHub Actions, PR merge/retarget/state change, `main` edit or Issue closure.

## Interview I-11 — source/raw-input identity and read-only scope (OPEN; R2 input gate)

The prior audit used an exact historical raw DB path but it did not by itself approve continued access or prove that the file is the right source for a future run. The R2 gate must record source provenance and purpose before any subsequent local inspection.

### Recommended choice A — have the environment/data owner identify the approved source and read-only metadata scope
Provide: (1) environment classification (synthetic/validation/production), (2) exact source file/run provenance and owner, (3) the approved scope of a metadata-only inspection, (4) evidence that no copy/write/migration is involved, and (5) reviewer/date. Do not attach Production data or raw payloads to GitHub.

### Alternative B — defer source access
Keep source identity/path and metadata check BLOCKED until the owner supplies the above. This is the recommended choice when an approval packet is not available.

### Alternative C — stop R2
Suspend all further input investigation pending formal owner review.

### Operator reply
- `I-11: A — environment: <synthetic/validation/production>; source/run evidence: <non-secret reference>; owner/reviewer/date: <role/date>; read-only scope: <metadata-only scope>`
- `I-11: B` — defer source access; keep the source/path/scope BLOCKED;
- `I-11: C` — stop/defer R2.

I-11 does not authorize database access or local execution by itself. A separate execution authorization and R4 approval remain required. Never copy, dump, or write Production DB content based on this interview.


## Interview I-11 — recorded safe recommendation outcome (2026-10-27 KST)

No complete source/data-owner evidence packet was present in the reviewed handoff, interview, ledger, or current Issue #22 body. In particular, the reviewed material does not supply a complete owner-confirmed environment classification, exact source/run provenance, approved metadata-only read scope, no-copy/write/migration evidence, and reviewer/date as one approval packet. Therefore **I-11: B — defer source access** is recorded. Source identity/path and metadata inspection scope remain BLOCKED; no source path or scope is inferred from historical use.

This is a documentation-only disposition. It does not authorize local execution, database access, HTTP/provider/OAuth requests, service/process/port/PID/firewall operations, configuration changes, capture activation, or any operational test. Preserve capture disabled, READ_ONLY, execution_enabled=false, orders_authorized=false, official P1–P10 unchanged, and the maximum freshness ceiling of 300 seconds. The Consumer 404 root cause and end-to-end recovery remain NOT PROVEN. R2 remains BLOCKED; R4 is not ready; no local PowerShell batch is authorized.


## I-11 evidence intake follow-up — packet template available, owner evidence not received (2026-10-27 KST)

The source-owner evidence packet template is now available at `10_Ops/docs/ISSUE22_I11_SOURCE_OWNER_EVIDENCE_PACKET_TEMPLATE_2026-10-27_V1.md` (template creation commit `fe3fd62cbf82929fbf7f3679d833da89dc736e2f`; read-back blob `36cf74f93be44b9ce2833afb86d64bd6e698090d`). Rechecking the current handoff, ledger, template and Issue #22 did not reveal a completed owner packet. The template is only an intake aid; it is not evidence that the owner has replied and it does not grant permission.

**Disposition remains I-11: B — defer source access.** Source identity/path and metadata-only read scope remain BLOCKED until the original source/environment owner provides all required non-secret evidence and an independent reviewer/date is recorded. Do not infer environment, path, source/run provenance, cursor, timestamp semantics or scope from historical audits.

The next work unit is receipt and field-by-field review of the completed packet. If it remains absent or incomplete, maintain B/BLOCKED and do not advance to local or runtime operations. This record authorizes no local command, DB read, HTTP/API/OAuth call, service lifecycle action, config change or capture activation. Keep official P1–P10 unchanged, maximum freshness 300 seconds, capture disabled, READ_ONLY, execution_enabled=false, orders_authorized=false. R2/R3 remain BLOCKED; R4 NOT READY; local batch and HTTP observation NOT AUTHORIZED; Consumer 404 root cause and E1–E12 recovery NOT PROVEN.


## I-11 follow-up review — no owner packet received (2026-10-28 KST)

Re-read the handoff, this policy interview, the big-work-unit ledger, the I-11 source-owner packet template, Issue #22 and the latest available issue comments on `docs/issue22-stepwise-plan-20261026`. A bounded repository/issue search did not surface a completed source/data-owner evidence packet or an independent reviewer/date. This search result does not prove that no external evidence exists; it means there is currently no reviewable packet in the inspected GitHub records.

**Disposition remains I-11: B — defer source access.** The template is an intake aid only and is not an owner response, approval, or execution authorization. Keep source identity/path and metadata-only inspection scope BLOCKED. Do not infer environment classification, source/run provenance, cursor, timestamp semantics, or permissions from historical audit rows or paths.

### Required next action
The accountable source/environment owner must submit a completed non-secret packet using `10_Ops/docs/ISSUE22_I11_SOURCE_OWNER_EVIDENCE_PACKET_TEMPLATE_2026-10-27_V1.md`. Review each item: (1) environment classification and supporting evidence; (2) exact logical source/run provenance; (3) accountable owner and authority; (4) narrowly bounded metadata-only scope and exclusions; (5) read-only/no-copy/no-write/no-migration assurance; (6) approved evidence destination/retention or explicit BLOCKED; (7) owner decision; (8) independent reviewer role/date. Any missing, contradictory, ambiguous, or secret-bearing item leaves I-11 B/BLOCKED.

No operational authorization is implied. R1 remains PARTIAL/BLOCKED; R2/R3 BLOCKED; R4 NOT READY; R5 local batch NOT AUTHORIZED; R6 HTTP observation NOT AUTHORIZED; R7 E1–E12 recovery NOT PROVEN; R8 NOT READY. Preserve official P1–P10, 300-second maximum freshness, capture disabled, `READ_ONLY`, `execution_enabled=false`, and `orders_authorized=false`. The Consumer 404 cause and end-to-end recovery remain NOT PROVEN.

## I-11 — project authority's limited scope decision (2026-10-28 KST)

**Explicit decision received:** Option A is approved **only for considering a narrowly bounded metadata-only scope during the next gate review**.

This is a project-policy decision about the scope to be proposed for review. It is not an approval to access data or perform an inspection. In particular, it does not approve:
- any actual database/path access or database content read;
- any local command, script, test, clone/worktree operation, or PowerShell batch;
- any HTTP/API/OAuth/token request;
- any service/process/port/PID/firewall lifecycle action or service start/restart;
- any capture activation or configuration mutation;
- any copy, dump, export, migration, backfill, or write.

**Technical gate disposition is unchanged:** I-11 remains **B — DEFER SOURCE ACCESS** until the actual non-secret source/environment owner packet is received and independently reviewed. No environment, source/run identity, specific metadata fields, path, cursor, timestamp semantics, access controls, or retention details are implied by this limited decision. Those facts remain BLOCKED until evidenced.

Next action: use the already-published owner packet request/template to obtain the technical evidence; only then can reviewers define and consider a concrete allowlisted metadata scope under R1–R3/R4. All separate gates and execution authorizations remain required. Preserve P1–P10, maximum freshness 300 seconds, capture disabled, `READ_ONLY`, `execution_enabled=false`, and `orders_authorized=false`. No local/runtime action was authorized by this decision.

