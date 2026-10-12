# Actions-Free Workflow Trigger and Backup Safety Audit — 2026-10-12

**Status:** Read-only workflow review plus documentation-only backup. No workflow was run. Trigger conclusions are limited to the workflow files listed below and their currently inspected contents.

## Scope

- Gateway:
  - `.github/workflows/consumer-bundle-interleaving.yml`
  - `.github/workflows/stale-bundle-subscriber-contract.yml`
- Futures:
  - `.github/workflows/python-ci.yml`
- Backup branch: `backup/ci-start-failure-investigation-2026-10-12`

## Trigger matrix

| Repository / workflow | Push trigger observed | Pull-request path/branch trigger observed | Operational implication while Actions are blocked |
|---|---|---|---|
| Gateway: Consumer Bundle Interleaving Regression | Exact branches `test/consumer-bundle-interleaving-2026-10-12` and `test/consumer-generation-asof-contract-2026-10-12` | Paths include `04_Core/**`, the interleaving test, `pyproject.toml`, workflow file, and one exact checkpoint filename | Backup branch name is not in the observed push allowlist. A PR change to a listed path can trigger a run. |
| Gateway: Consumer Integration Regression | Exact branches `test/stale-bundle-subscriber-contract-2026-10-12` and `test/consumer-generation-asof-contract-2026-10-12` | Paths include `04_Core/**`, both targeted integration tests, `pyproject.toml`, workflow file, and one exact checkpoint filename | Backup branch name is not in the observed push allowlist. A PR change to a listed path can trigger a run. |
| Futures: Python CI | `main`, `ci/**`, and `review/**` | PR base branches `main`, `ci/**`, and `review/**`; also `workflow_dispatch` | Any new commit to the current PR branch under `review/**` may start CI. Do not commit to that branch while usage is blocked. |

## Safe work policy

1. **Documentation-only work:** continue on the dedicated backup branch after confirming the branch's workflow push filters do not match its name.
2. **Gateway PR branch:** do not push code, test, or workflow edits merely to validate them. Even if a change is not expected to trigger a path-filtered pull-request workflow, do not assume all repository or organization-level workflows are absent without reviewing all active workflow files.
3. **Futures PR branch:** avoid every new commit to `review/**` while blocked; the inspected Python CI has a broad push trigger.
4. **Do not use workflow_dispatch, reruns, or retry APIs** until billing/quota is confirmed available and a controlled run is explicitly intended.
5. **Do not interpret empty/no-step job metadata as a test result.** Capture run ID, exact head SHA, actual step evidence, test summary and exit code once CI can run.
6. **Local tests are separate evidence:** record machine/environment, exact SHA, command, exit code and summary. Do not label local results as GitHub Actions results.

## Work completed without Actions

- Compared the three workflow trigger definitions.
- Identified the difference between Gateway's narrow push allowlist/path-filtered PR triggers and Futures' broad `review/**` push trigger.
- Saved this operational decision note to the Gateway backup branch.
- No code, test, workflow, PR head, or main-branch changes were made; no Actions were dispatched or rerun.

## Current safety invariants

- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Futures Shadow remains `DATA_BLOCKED`.
- PR #7 and PR #23 remain Draft/Open/Unmerged.
