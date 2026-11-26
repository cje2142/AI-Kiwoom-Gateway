# Issue #22 — bounded REST↔HTS value reconciliation (2026-11-04)

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Scope: one approved, read-only, four-request Production capture and same-date operator HTS comparison
- Status: VALUE RECONCILIATION PASS / SOURCE-TIME NOT PROVEN / BWU-20 NOT READY

## 1. Governance

Work followed `PROJECT_INSTRUCTIONS.md`, `PROJECT_OPERATING_GUIDE.md`, `GATEWAY_OPERATING_MODEL.md`, and `SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`.

- `read_only=true`; `execution_enabled=false`; `orders_authorized=false`.
- No GitHub Actions, `main` update, PR merge/retarget, deployment, Adapter/Consumer lifecycle action, shared DB/config mutation, or order/execution action.
- Raw response payloads, SQLite DB, credentials and complete local manifest remain local/private.
- The run declared `no_shared_runtime_or_database_access=true`.

## 2. Exact bounded capture

Local isolated run: `runtime_data/validation/issue22_rest_hts_4call_20261104T142029Z/`

Local evidence:
- `manifest.json`
- `raw.sqlite3`

Exactly four requests were issued; each returned provider `return_code=0` and was persisted:

| # | TR | Market | Request parameters |
|---:|---|---|---|
| 1 | `ka20001` | KOSPI | `mrkt_tp=0`, `inds_cd=001` |
| 2 | `ka20001` | KOSDAQ | `mrkt_tp=1`, `inds_cd=101` |
| 3 | `ka10051` | KOSPI | `mrkt_tp=0`, `amt_qty_tp=0`, `stex_tp=3`, `base_dt=20261104` |
| 4 | `ka10051` | KOSDAQ | `mrkt_tp=1`, `amt_qty_tp=0`, `stex_tp=3`, `base_dt=20261104` |

`ka10051` amount basis was selected to match HTS 0797 amount(억). The `stex_tp=3` selection is inferred from the HTS global "통합 시세" label; the 0797 screen did not show a dedicated exchange selector. It is not an independently verified screen filter.

## 3. `ka20001` comparison with HTS 0211

| Metric | KOSPI REST | KOSDAQ REST |
|---|---:|---:|
| Index | 5,683.80 | 714.95 |
| Change | +35.01 | +10.56 |
| Change rate | +0.62% | +1.50% |
| Listed issues | 911 | 1,746 |
| Rising | 568 | 1,170 |
| Unchanged | 41 | 62 |
| Falling | 303 | 514 |
| Limit-up | 1 | 4 |
| Limit-down | 0 | 0 |

Operator's paired HTS 0211 screenshots show matching index/change/rate and market breadth values for both markets. The comparison is limited to the displayed same-date observation.

## 4. `ka10051` aggregate row comparison with HTS 0797

All values below are in HTS amount(억) units. The REST normalizer's amount scaling is `100,000,000 KRW` per API unit.

### KOSPI — aggregate row `001_AL`

| Investor | REST |
|---|---:|
| Individual | +8,702 |
| Foreign | -26,036 |
| Institution | +13,152 |
| Securities | +8,446 |
| Insurance | +595 |
| Investment trust | +1,746 |
| Bank | +44 |
| Other finance | +156 |
| Pension | +831 |
| Other corporation | +4,217 |

All displayed investor columns match the operator's paired HTS 0797 KOSPI screenshot.

### KOSDAQ — aggregate row `101_AL`

| Investor | REST |
|---|---:|
| Individual | -1,076 |
| Foreign | +195 |
| Institution | +978 |
| Securities | +1,660 |
| Insurance | 0 |
| Investment trust | +139 |
| Bank | -23 |
| Other finance | -148 |
| Pension | -573 |
| Other corporation | -120 |

All displayed investor columns match the operator's paired HTS 0797 KOSDAQ screenshot.

REST returned 28 KOSPI rows and 32 KOSDAQ rows. The value-level match does not prove timestamp semantics, a general all-session contract, or a durable exchange-scope definition.

## 5. Timestamp and readiness disposition

- `ka20001` source-time semantics remain UNVERIFIED. `inds_cur_prc_tm[].tm_n` is documented as HHmmss, but its date/timezone association and relationship to top-level summary fields are not established.
- `ka10051` response schema exposes no observation timestamp; `base_dt` is a request date, not a source timestamp.
- Local `received_at` is not provider `source_time`; it must not be substituted.
- The paired HTS value match is a value-level cross-check only and does not establish source-time freshness.
- `ALL_MARKETS_FRESH_INPUT_GATE` remains NOT_PROVEN under the unchanged 300-second threshold.
- BWU-19 Consumer delivery remains PARTIAL/INCOMPLETE pending its separately authorized bounded Consumer runtime probe.
- BWU-20 remains NOT READY.

## 6. Final evidence status

| Work item | Status |
|---|---|
| Four bounded Production read-only REST requests | PASS |
| Persistence to isolated local DB | PASS |
| `ka20001` KOSPI/KOSDAQ values vs HTS 0211 | PASS for paired displayed values |
| `ka10051` KOSPI/KOSDAQ aggregate investor rows vs HTS 0797 | PASS for paired displayed values |
| `stex_tp=3` explicit 0797 selector proof | PARTIAL / INFERRED |
| `ka20001` source-time semantics | UNVERIFIED |
| `ka10051` source-time semantics | UNVERIFIED / NOT EXPOSED |
| 300-second all-market freshness gate | NOT_PROVEN |
| BWU-19 Consumer delivery | PARTIAL / INCOMPLETE |
| BWU-20 end-to-end readiness | NOT READY |

Recorded in Issue #22 comments `6633074528` (capture) and `6633093342` (value reconciliation).