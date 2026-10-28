# AI-Kiwoom-Gateway Issue #22 — Project Direction Reset & Completion Plan (2026-10-28 KST)

**Status: GITHUB-ONLY PLAN SAVED — NO RUNTIME/LOCAL EXECUTION AUTHORIZED**

Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Issue #22: OPEN  
Owner authority model: individual-user project; the user retains consequential approvals and risk decisions; the assistant acts as project lead for design, research, GitHub documentation, static review, test planning, and stage tracking within actual tool permissions.

## 1. Strategic correction

The previous plan over-weighted an external "source/environment owner packet" as the only next step. For a private, individual-user project, that is an unnecessarily rigid operating model when the user may personally operate the machine and approve the work. Replace it with an evidence-first, owner-neutral path:

1. Finish repository-contained work without waiting for external operational identity: audit the candidate implementation, configuration contract, unit/synthetic tests, diagnostics allowlist, failure modes, acceptance tests, and one-shot local evidence bundle.
2. Ask the user only for decisions that genuinely require their authority: which machine/environment is in scope, whether it is their own local validation environment, the permitted operation, and whether any production/live data is involved.
3. Treat the user as the accountable environment operator **only if the user confirms that they actually control the target machine and are the operator of the process**. Approval alone does not establish that fact. If confirmed, a user-operated evidence packet can replace the external-owner dependency, but cannot replace evidence itself.
4. Replace the blanket requirement for a separate human reviewer with a layered review model: assistant performs a clearly labeled static/requirements review; deterministic tests and repository diffs provide reproducible checks; user accepts the result as the final project authority. Any requirement specifically demanding independent assurance stays unsatisfied until a genuinely separate reviewer is available. Never label the assistant's own work as an independent human review.
5. Split the path into GitHub-only work, a single grouped local read-only evidence run, optional HTTP observation, and later functional recovery proof. No runtime action occurs until its exact gate and separate approval are recorded.

This reset changes task sequencing and evidence ownership mechanics only. It does not lower the evidence standard, silently grant operations access, or claim the runtime is repaired.

## 2. Immutable constraints

- No GitHub Actions; do not use them for tests or automation.
- Do not modify `main`; no merge, PR retarget/state changes, or Issue #22 closure.
- Preserve canonical local path `D:\\chatgpr\\AI-Kiwoom-Gateway` and all existing changes, untracked entries, logs and historical run directories.
- Preserve official P1–P10; maximum freshness remains 300 seconds.
- Preserve `capture disabled`, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`.
- Do not enable a recurring collector, choose the unresolved 240-second cadence, or accept the incompatible historical 600-second cadence. Cadence stays undecided until timestamp semantics, session window, and request/OAuth budgets can be evaluated.
- No provider/OAuth calls, production DB content access, data copies/dumps/exports, writes/migrations/backfills, service start/restart, port/PID/firewall actions, or HTTP probe unless the corresponding later gate and separate exact approval are recorded.
- A missing listener means skip the HTTP probe; do not start or restart Consumer to make the probe possible.
- Never fabricate run IDs, loaded source SHAs, safe-control evidence, operator identity, or an independent review.
- A code candidate and an offline test result are not proof of current live runtime identity or recovery.

## 3. Revised stage plan

| Stage | Work package | Execution mode | Exit condition | Status |
|---|---|---|---|---|
| S0 | Direction reset and existing evidence consolidation | GitHub-only | This decision record saved/read back; baseline/immutable constraints restated | **COMPLETE** |
| S1 | Static implementation and evidence audit of PR #52–#56 and required source/config/test contracts | GitHub-only | Exact refs, changed-file scope, design hazards, coverage gaps, and claims-vs-evidence matrix recorded; no source changes or merges | **NEXT** |
| S2 | Design/test remediation proposal | GitHub-only | Minimal prioritized code/test/doc change proposal, grouped around 404 mechanism, capture-disabled behavior, freshness, timestamp quality, cursor/no-backfill, diagnostics sanitization, and failure/stop rules; each change mapped to test evidence | NOT STARTED |
| S3 | User-operated environment declaration and exact run authorization | Approval + non-secret evidence | User confirms actual target machine/environment/control responsibility; source/run identity plan and exact safe scope recorded. If user is not the operator, request the real operator's evidence. | WAITING FOR S1/S2 PROPOSAL |
| S4 | One grouped local validation batch | Single PowerShell batch, isolated clone/worktree only | Explicitly authorized offline validation passes exact refs, scope checks, test result/log retention, and before/after canonical-worktree integrity; no Actions. No live API, DB content, service lifecycle, or capture activation in this stage. | NOT AUTHORIZED |
| S5 | Optional bounded loopback observation | Separate exact approval; read-only GET only | Fresh preflight finds an existing listener; independent evidence binds loaded runtime/config identity; approved five requests run within the existing timeout/total budget and allowlisted output is retained. If any condition fails, skip. | NOT AUTHORIZED |
| S6 | Root-cause adjudication and recovery evidence | Based on collected runtime artifacts | Distinguish route absence, snapshot unavailable, source ingest/cursor/timestamp/freshness failures, and config disabled state using positive evidence; every claim linked to exact artifact/time; historical events_rejected=198 stays unexplained if original per-event evidence is absent | BLOCKED |
| S7 | E1–E12 completion review and handoff | Evidence-based | All defined evidence gates pass; source/config identity, completeness, <=300s freshness, stop controls, and repository integrity evidenced. User makes final completion decision. Issue remains open until then. | NOT READY |

## 4. Owner-neutral evidence model

Do not block repository-contained analysis on external forms. Use three evidence classes:

**Class A — repository-derived:** commit SHA, base ancestry, diff/file scope, code behavior, unit-test source, documented prior exact-pin results, historical comments. These can be checked through GitHub and must be labeled as candidate/static/offline/historical.

**Class B — user-operated local evidence:** an operator-captured non-secret preflight transcript, exact process/build identity if exposed, current configuration revision/hash and safe flags, test logs, and a source/run/build binding. Only record facts the operator actually observed. No secret values, private payloads or database rows. This is the route to use if the user is the actual operator and confirms that role.

**Class C — independent assurance:** an actually separate reviewer or other independent evidence source. If no separate person is available, record `INDEPENDENT_REVIEW=UNAVAILABLE` and use assistant static review + deterministic tests + user acceptance as an explicitly different assurance model. Do not state this is equivalent to a required independent sign-off where such sign-off is mandatory.

## 5. Four-item gate reinterpretation

| Item | What can be finished now on GitHub | What remains required to claim actual environment PASS |
|---|---|---|
| Source version/build identity | Pin and statically review candidate SHA/base and create a test/provenance contract | Evidence that the target process loaded the stated source/build/config |
| Run/job ID | Reconcile offline test artifacts and historic run/log references with exact refs | A run/process identity tied to the actual target source/build; offline pytest is not the live Consumer run |
| Read-only/no-copy controls | Review code/config defaults and define allowed proof requirements | Applicable technical enforcement or operator-reviewed system controls for the exact environment; policy intent alone is insufficient |
| Separate review | Assistant's static review and deterministic repository checks, clearly labeled | If an independent reviewer is required, an actual separate review; assistant cannot attest to its own independence |

## 6. Immediate next task — S1 static audit

Perform a bounded GitHub-only cross-review of PR #52, #53, #54, #55 and #56:
- Re-fetch current refs/metadata before any conclusions.
- Review actual diffs and exact changed filenames; do not infer code behavior from titles/PR descriptions alone.
- Identify route and ingestion contracts, optional capture gates/defaults, timestamp and max-age behavior, sequence cursor/non-backfill behavior, diagnostics allowlist and safe error behavior.
- Compare tests to expected failure modes and identify missing regression cases.
- Separate `proven by source`, `recorded offline test evidence`, `historical runtime observation`, and `not proven`.
- Produce one prioritized remediation plan and test matrix. Avoid rerunning already recorded exact-head tests unless refs change or a specific gap justifies it.
- Do not modify source PRs, merge anything, run Actions, or perform any local/runtime operation.

## 7. Next user decision, only after S1/S2

The only necessary user confirmation to adapt the owner model is:

**Does the user personally control and operate the Windows machine running the target Consumer and have authority to capture its read-only metadata?** If yes, use a user-operated evidence packet after the exact scope is proposed. If no, keep actual runtime evidence assigned to the true operator. This confirmation is about factual responsibility, not blanket execution authorization; each local/HTTP operation still requires a separate, exact gate.

## 8. Completion contract

A stage is complete only when its artifact is saved to the tracking branch, read-back verified, and its status/next step recorded. A source or runtime fix is complete only when test and runtime evidence demonstrate the defined acceptance criteria. Documentation progress must never be mistaken for system recovery.

**Current overall outcome:** Stage S0 complete; S1 is the next GitHub-only work package. Runtime recovery remains NOT PROVEN. Issue #22 stays OPEN.
