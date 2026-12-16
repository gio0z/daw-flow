# Progress, decisions and session recovery

The parent connects an authorized request to one or more workflows. Never turn a project inventory into permission to work on unrelated plans. A status request is read-only and terminal. A plan, workflow and evidence folder each have one owner.

## Write once per observed transition

Use one plan per feature in `docs/daw/plans/<workflow-id>.md`, one progress record in `docs/daw/workflows/<workflow-id>.md` and a contract per task in `docs/daw/evidence/<task-id>/contract.json`. Legacy `docs/{plans,workflows,evidence}` works. Use unique active workflow and task IDs across these locations. The plan filename stem is the fallback workflow ID. Keep historical material in an archive subdirectory outside the active globs.

The parent maintains one block in the existing [progress record](workflow-artifacts.md#3-required-progress-record). Keep the human-readable rationale, decisions, scope, handoff and evidence there too. After saving a plan, run status to obtain its actual `plan_sha256`. Replace the illustrative values below with observed values.

<!-- daw-progress -->
```json
{
  "schema_version": 1,
  "workflow_id": "orders",
  "plan_sha256": "<digest reported for the plan>",
  "accepted": {"T1": "<acceptance_key reviewed by the parent>"},
  "active": ["T2"],
  "blocked": {"T5": "Waiting for sample data from the owner"}
}
```

Start with empty collections. Only list IDs in the plan. An ID may appear in at most one collection. Record active AFK tasks only after prerequisites have been accepted. Human-gated work waits for an actual decision. After that decision, the parent handles it explicitly and can accept its verified result. Never convert it to unattended work.

## Evidence and acceptance

1. Bind each manifest criterion to a contract criterion ID or its exact text and every target to a result file. Status checks the current contract, evidence and file hashes. A passed log alone remains unverified.
2. Inspect the current behavior against the request, each criterion, review findings and the current scope. Only after this inspection may the parent record an eligible task's `acceptance_key` under `accepted`. Remove it from `active` or `blocked` at that transition. The key binds the task ID, full plan hash, task source bytes, prerequisite keys, contract hash and latest matching verification attempt. It detects changes and cannot authenticate a reviewer.
3. Recompute after each acceptance. Children wait for all parents. A changed plan invalidates the block. Compare revisions, revalidate affected work and reissue reviewed decisions against the new digest. Never mechanically refresh keys to clear errors. A changed result or failed proof requires fresh verification. Preserve prior records in history.
4. A missing machine block means no restored acceptances. Migrate older narrative records by rechecking their evidence. Missing, duplicate, malformed, stale or conflicting inputs can never establish project completion. Compare the actual user request with the discovered workflows, including any work tracked outside the default paths.

## Read-only commands

```bash
daw validate status --project-root . --format json
daw run next --resume --project-root . --plan docs/daw/plans/orders.md --format json
daw validate status --project-root . --workflow orders --require-complete
daw validate status --project-root . --require-complete
```

Use `scripts/daw.py` via Python when the CLI is absent. A fresh session reads the progress record, checks revisions, reruns preflight and restores the next decision with `--resume`. Manual accepted IDs cannot override this mode. The ordinary `run next` still accepts explicit IDs for a caller-managed snapshot. For actual dispatch recheck scope, risk, prerequisites and the exact current parent acceptance. No command above executes the plan.

## Decision order and adaptation

1. Resolve configuration, version, ledger, plan and stale proof preflight issues first. Reconcile conflicting inputs before acting. Never treat `none` as proof that all requirements were met.
2. Review completed contracts, verify outstanding proof, resume interrupted work, then handle ready AFK tasks. Pick independent work before waiting for a human or another blocker. Use `--workflow` to focus on a specific request. No decision authorizes another route.
3. Within the same eligible class use ascending dependency depth, descending consecutive failure count, then task ID. This surfaces a recurring regression early. The runner applies this ordering to eligible tasks in next, dry runs and batches. Explicit pins, isolation, write conflicts and human decisions continue to constrain execution.
4. The local feedback signal comes from the eight newest numbered verification logs per task in the active evidence directory. Only matching task fingerprints and structured exit headers count. Legacy logs and unrelated output have no influence. A passing check resets the streak. Two consecutive failures switch the recommendation to diagnosis and add a recovery instruction to the next context pack. Inspect actual evidence, change the approach and verify again within the existing correction limits. A green log cannot accept a task.
5. Review whether the intervention resolved the failure. Preserve observations locally. Test proposed policy changes on held-out scenarios before review. The model changes priority and recovery advice only. It never trains weights, edits policies, grants permission, transmits observations or runs in the background.

### Local recovery estimate

For each failed check followed by an adjacent observed attempt, count whether the following attempt passed. With one prior count per outcome, the recovery estimate is `(recoveries + 1) / (observations + 2)`. Return null without observations. If at least three transitions were observed and the estimate is below 0.5, recommend diagnosis on the first new failure. Otherwise use two failures. For example, failure, failure, failure, pass, failure yields one recovery in three transitions, an estimate of 0.4 and an earlier diagnostic recommendation. A pass clears the immediate diagnosis. A changed task fingerprint starts with no matching history.

These initial thresholds are heuristics. The estimate describes recent local checks and does not establish which intervention caused a recovery. No estimate may relax the two-failure limit, prerequisites, expected outcomes or review criteria.

## Completion boundaries

The project denominator is the set of tasks in all discovered active plans. Percent is the integer floor of accepted divided by total times 100. Unknown or unmapped coverage must be disclosed even when the tracked fraction reaches 100%. A scope is eligible only with a nonempty inventory, all tasks accepted and preflight clear. Status normally exits zero for structurally valid unfinished work. Add `--require-complete` to exit 1 for an ineligible scope. `--workflow` checks that feature while retaining project diagnostics. A completed feature never closes other features. Tiny or read-only work without a plan uses its own scoped evidence.

Before stopping, compare all requested outcomes with actual results, identify remaining work and execute any independent authorized steps. Report unresolved blockers with owners. Release readiness and operator authorization remain separate.
