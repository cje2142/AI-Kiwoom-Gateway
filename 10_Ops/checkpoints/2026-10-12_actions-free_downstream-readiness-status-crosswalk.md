# Downstream Readiness Status Crosswalk
Date: 2026-10-12
Status: REVIEW-ONLY CROSS-PROJECT CONTRACT NOTE; NO STATUS OR RUNTIME CHANGE APPROVED.

## Reviewed source revisions
- Gateway PR #7 head: `19c6530177f1e51c1b392134c5a250a8115d7d14`
- Gateway bundle contract proposal blob: `40f4fd8cd8d0fbfb147786b771516f41f7d91276`
- Market Master PR #9 head: `392ce38b62a9e916582f48f1fc792fc2ce945ac1`
- Futures PR #23 head: `0232817c7be1857af885b82097de938ee6b7ed5f`

## Static crosswalk

| Dimension | What it means | Evidence required | Must not imply |
|---|---|---|---|
| Transport/data readiness | Gateway has enough data to report a transport or ingestion state | Gateway readiness result and explicit reasons | Atomic bundle, authenticated source, fresh decision-time view |
| Bundle consistency | Components form one coherent version, or are explicitly labeled best-effort | Bundle version or per-component versions, provenance and consistency policy | Source authenticity |
| Source provenance/freshness | Input source identity and timestamps satisfy an approved trust/freshness policy | Independent source evidence, approved timestamp semantics and freshness policy | Strategy eligibility or execution authority |
| Consumer input eligibility | A named downstream consumer accepts the data for a bounded purpose | Consumer-specific rules, including handling of DEGRADED/unknown provenance | Trading permission |
| Execution/trading authorization | Separate explicit authorization for a defined operation | Independently approved authorization path | Must never be inferred from any status above |

## Important observed difference (not automatically a defect)
The Gateway proposal's static review notes that:
- AI-Market-Master's reviewed adapter returns `ENGINE_INPUT_READY` for Gateway readiness other than `HOLD`, including `DEGRADED`, while also declaring no dashboard execution or strategy action.
- AI-Futures-Trading-Master's reviewed adapter returns `DATA_BLOCKED` for v0.1 bundles, including upstream `READY`, because independent realtime freshness evidence is unverified.

These can be different consumer policies, but the labels need clear scope. Neither label should be read as authenticated source freshness, coherent atomicity, or order authorization.

## Owner questions before implementation
1. Is Gateway `DEGRADED` allowed as a research/dashboard input for Market Master? If yes, should the output explicitly include `input_quality=DEGRADED` and `freshness_status=UNVERIFIED/UNKNOWN`?
2. Which exact provenance fields must be present before a consumer may claim a coherent as-of view?
3. Should every consumer result expose separate machine-readable fields for `gateway_readiness`, `bundle_consistency`, `source_freshness`, `consumer_eligibility`, and `execution_authorization`?
4. What is the fallback if a status or provenance field is absent or unknown? Default should be explicit unknown/blocked rather than inferred positive eligibility.
5. How will schema migration preserve existing v0.1 behavior without silently changing status meaning?

## Proposed synthetic acceptance cases
- DSR-01: Gateway READY + coherent version + source trust unverified -> transport READY, bundle consistency as observed, source freshness UNVERIFIED, consumer policy evaluated separately, execution false.
- DSR-02: Gateway DEGRADED + missing component provenance -> no claim of verified freshness or atomicity; Market Master behavior only per explicitly approved research policy.
- DSR-03: Gateway READY + mixed component versions -> consumer rejects or explicitly accepts best-effort; never silently labels it coherent.
- DSR-04: Fresh callback + matching identity + signed quality PASS, but no independent source trust -> Futures Shadow remains DATA_BLOCKED.
- DSR-05: Freshness appears current but quality FAIL -> quality FAIL remains blocking.
- DSR-06: Missing, future, naive, or stale timestamp / unapproved freshness policy -> explicit unknown/blocked state.
- DSR-07: HTTP response and WebSocket notification disagree on version/provenance -> detect mismatch and re-fetch or block.
- DSR-08: No consumer status combination may change `execution_enabled=false` or `orders_authorized=false` in this review-only scope.

## Current limits and safety
Static comparison only; no tests executed and no test pass is claimed. No PR-head or runtime code changed. No Actions run, live endpoint, order, signing, deployment, restart/relogin, host/scheduler/ACL change, main write, or merge.

Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`. Futures Shadow remains `DATA_BLOCKED`.
