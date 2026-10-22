# Post-market grouped read-only validation — 2026-10-23 KST

## Evidence recorded
- Issue #22 comment 6345077278 records operator-run Kiwoom REST `ka10001` success for Samsung Electronics `005930`: token HTTP 200, quote HTTP 200, `return_code=0`, raw `cur_prc=-214500`, `pred_pre=-9000`, `flu_rt=-4.03`, `trde_qty=11469322`, received 2026-10-23 00:46:58 KST.
- PR #34 comment 6345078434 records the same as REST-only evidence.
- Interpretation: raw signed current price is read as 214,500 KRW, but official closing-price equivalence remains unverified. No websocket 0D test or market snapshot 404 fix is proven.
- Keep issue open; PR #34 remains draft/open/unmerged.

## Grouped next local validation
1. Inspect shared Adapter and Consumer processes and their existing localhost health/status; never restart/relogin either shared process for this check.
2. Run one token request and one `ka10001` request for `005930`; validate HTTP and provider return code; redact secrets/tokens.
3. Compare current `ka10001.cur_prc` with official `ka10081` daily candle `cur_prc` for previous completed session (as-of local session date); report raw values and do not silently abs() fields without recording sign convention.
4. Probe read-only Consumer routes individually and record HTTP status only: `/health`, `/v1/capabilities`, `/v1/diagnostics/market-ingest`, `/v1/stocks/005930/snapshot`, `/v1/bundle/stock/005930`, `/v1/markets/KOSPI/snapshot`, `/v1/bundle/market/KOSPI`, `/v1/markets/KOSDAQ/snapshot`, `/v1/bundle/market/KOSDAQ`, `/v1/quality/stock/005930`, `/v1/features/stock/005930`.
5. Report KST and UTC timestamp for each call, response codes, data presence/freshness if the payload exposes an event timestamp. No retries; no configuration mutation, process control, data deletion, order, or execution.
6. Optional **separate explicitly acknowledged** market production capture uses `09_Validation/tools/capture_market_snapshot_production_readonly.py --ack-read-only-production`; it issues six real Production REST requests (ka90005/ka20001/ka10051 for KOSPI and KOSDAQ) and persists under `runtime_data/validation`. Do not run unless operator separately approves these six Production calls.
7. Separate approved real-time shadow test: only 005930 / 0D / max 60 seconds total / one registration / no reconnect retries / require registration ack and REMOVE ack. Do not combine it with the post-market REST diagnostic.
8. Summarize PASS/FAIL/BLOCKED with evidence. A 404 is a finding, not an invitation to restart Gateway.

## Safety invariants
- `execution_enabled=false`; `orders_authorized=false`; strictly read-only.
- Do not restart/relogin shared Gateway processes.
- No GitHub Actions, no merge, no main or config edits.
- Never print, store, or send App Key/App Secret/token to GitHub/chat.
