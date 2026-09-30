# Market Event vs System Failure Classification v0.1

Date: 2026-09-30
Status: POLICY READY / LIVE MARKET-EVENT EVIDENCE PENDING

## Purpose

This policy prevents intentional market inactivity or market-control states from
being misclassified as Gateway/system failure.

Core rule:

**No realtime callback alone is not sufficient evidence of system failure.**

The Ops layer must separate:

- SYSTEM_FAILURE
- MARKET_CONTROL
- SESSION_INACTIVE
- NORMAL_MARKET_ACTIVITY
- UNKNOWN_REVIEW_REQUIRED

The Gateway data contract remains unchanged.

## System-failure evidence

SYSTEM_FAILURE requires direct system evidence such as:

- managed Adapter/Consumer process not RUNNING
- localhost health/status endpoint unreachable while process should be RUNNING
- OpenAPI connection loss after an established READY state
- safety invariant violation
- event buffer overflow/truncation that invalidates continuity evidenceA period with no trade/orderbook callback does not by itself satisfy this class.

## Market-control evidence

MARKET_CONTROL requires explicit evidence from a supported market/session source
or validated native field. Examples to classify separately when evidence exists:

- circuit breaker
- sidecar
- VI static/dynamic
- instrument or market trading halt
- auction / call-auction transition
- other exchange-defined market-control state

Until a supported source is bound and validated, these states remain
UNKNOWN_REVIEW_REQUIRED rather than inferred.

## Session-inactive evidence

SESSION_INACTIVE may be used only when session timing/status is explicitly known.

Examples:

- regular daytime session closed
- supported auction/session transition
- validated non-trading session

A wall-clock guess alone must not promote SESSION_INACTIVE to VERIFIED evidence.

## Realtime callback gate

The operational callback gate is:

`10_Ops/scripts/validate_live_callback.ps1`

PASS requires all of:

- Gateway READY
- ServerType=PRODUCTION
- RealtimeRegistered=true- read-only safety preserved
- AdapterSequence advances after the validation start cursor
- FUTURES_TRADE_RAW observed
- FUTURES_ORDERBOOK_RAW observed
- no event-buffer overflow
- no collection truncation

The script records counts and sequence boundaries only.
It does not persist raw market-event payloads.

## REVIEW_REQUIRED outcomes

The callback gate returns REVIEW_REQUIRED for:

- Gateway not READY
- no callback observed
- only one callback type observed
- event collection incomplete
- buffer overflow
- any other incomplete evidence

`NO_CALLBACK_OBSERVED` means exactly that.
It must not be translated to SYSTEM_FAILURE without separate failure evidence.

## Relationship to stale thresholds

Realtime age thresholds remain observation-only/provisional.

Do not enable automatic stale alert/recovery solely from elapsed callback age
until session-aware classification has validated evidence.

## Current boundary

Known Production daytime callback flow has already been validated historically.

After the 2026-09-30 real PC reboot:

- manual Production login restored READY
- realtime registration restored
- callback count remained zero during the post-login observation
- the observation occurred after the normal daytime market session

Therefore the reboot itself is PASS, while post-reboot live callback recovery
remains pending the next active-market observation.## Next validation

At the next active daytime session:

1. start Gateway manually
2. login OpenAPI+ Production manually
3. confirm READY / PRODUCTION / A016C000 / RealtimeRegistered
4. run `validate_live_callback.ps1`
5. require sequence advance + trade + orderbook
6. record PASS evidence if all conditions are met

Market-control-specific classification will be promoted only when an explicit
supported source is identified and validated.

No speculative inference is permitted.
