# Consumer Cross-Endpoint Consistency Sample — 2026-10-12 09:17 KST

## Source
User-provided read-only PowerShell output captured at 2026-10-12T09:17:51.8554695+09:00. GitHub did not query localhost. This is a sample of sequential endpoint reads, not an atomic transaction.

## Shared health and readiness
- Consumer health: READY; read_only=true; execution_enabled=false; raw_market_stream_exposed=false; feature usage RESEARCH.
- Bundle generation/snapshot_generation 25224; readiness READY; no reasons; required gates FUTURES_TRADE_PRINT and FUTURES_ORDERBOOK_SNAPSHOT both ACCEPT; continuity CONTIGUOUS.
- Bundle snapshot time 09:17:28.357063 KST.
- Bundle quality says trade and orderbook VERIFIED; event records ACCEPT/CONTIGUOUS.
- Context quality says trade/orderbook VERIFIED and continuity CONTIGUOUS.
- Quality endpoint returned both FUTURES_TRADE_PRINT and FUTURES_ORDERBOOK_SNAPSHOT as VERIFIED/ACCEPT/CONTIGUOUS.
- Participant flow: foreign_net_buy=null, institution_net_buy=null, verification_status=HOLD, source_id=null.

## Cross-endpoint observations
- Bundle snapshot: last 1036.30, bid 1036.25, ask 1036.40; cumulative volume 13525; turnover 3503855; open interest 138507.
- Bundle features: trade_imbalance 0.0626247689, level1_ofi -2.0, top_book_imbalance -0.3333333, microprice 1036.30.
- Quality endpoint's feature object: same trade_imbalance and volume totals, but level1_ofi -4.0, top_book_imbalance -0.5, microprice 1036.2375.
- Context snapshot time 09:17:28.653665 KST; last 1036.30, bid 1036.20, ask 1036.35; microstructure OFI -4.0, microprice 1036.2375.
- Features endpoint matched the Quality endpoint's feature values (OFI -4.0, top-book imbalance -0.5, microprice 1036.2375).
- Quality endpoint orderbook received_at was 09:17:28.653665 KST; bundle's embedded orderbook record showed received_at 09:17:28.357063 KST. The reads therefore reflect different observation/snapshot moments about 0.297 seconds apart.

## Assessment
- Positive: all queried surfaces reported READY/VERIFIED/ACCEPT/CONTIGUOUS for the required trade and orderbook data.
- The Quality, Context, and Features responses agree with each other on the later feature values; Bundle reflects an earlier snapshot with different top-of-book values and feature values.
- Because the endpoints were read sequentially during active streaming, this alone does not prove a defect. It does mean they should not be assumed to be one atomic, generation-aligned snapshot unless the API contract guarantees that.
- Next safe check: inspect source/API contract for generation and snapshot identity propagation. If atomic alignment is intended, add synthetic tests for concurrent updates and stale/mismatched generation rejection; do not add an arbitrary freshness threshold.
- Keep null participant flow as missing/HOLD. All microstructure features remain RESEARCH and are not order/trading authorization.

## Safety
read_only=true; execution_enabled=false; orders_authorized=false; production_eligible=false; signing_authorized=false; publishing_authorized=false; execution_authorized=false; trust_source_independently_verified=false. No restarts, re-login, registration changes, deployments, orders, or main-branch writes.
