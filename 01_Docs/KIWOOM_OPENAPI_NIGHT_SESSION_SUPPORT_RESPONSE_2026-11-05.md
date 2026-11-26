## Official Kiwoom OpenAPI+ night-session callback response — 2026-11-05

An operator-provided official Kiwoom support response was received on 2026-11-05. It states that OpenAPI+ supports domestic stock and KOSPI200 futures/options, but does not support other products such as night futures; it also does not guarantee data consistency.

This response resolves the earlier pending inquiry at the support-answer level. It is separate from the Kiwoom REST API source-time inquiry and does not define REST `ka20001` / `ka10051` source-time semantics.

## Impact on Issue #22 / Adapter callback investigation
- The previously observed absence of an A016C000 night-session callback is consistent with the official product-support boundary when the session is a night-futures product outside the supported scope.
- This does not prove all daytime callbacks or all supported product callbacks are healthy, and does not establish a defect in the Adapter implementation.
- Do not add FIDs, alter event classification, re-register subscriptions, relogin, or restart Adapter based on this finding.
- Continue to distinguish real-time registration return status from actual callback count and last-callback timestamp.

## Status
- Official OpenAPI+ night-session inquiry: ANSWER RECEIVED / PRODUCT LIMITATION CONFIRMED (for unsupported night futures).
- REST `ka20001` / `ka10051` source-time semantics: UNVERIFIED.
- `ALL_MARKETS_FRESH_INPUT_GATE`: NOT_PROVEN; 300-second ceiling unchanged.
- BWU-19: PARTIAL / INCOMPLETE.
- BWU-20: NOT READY.

## Safety
- No code or configuration change, no API/HTTP call, no process/session lifecycle action, no DB operation, no GitHub Actions, no main update or merge.
- The answer does not authorize runtime changes or production operations.