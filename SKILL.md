---
name: deterministic-agentic-workflow
description: "Use to route multi-step engineering tasks, bootstrap greenfield specifications, adopt documentation for existing codebases, or govern execution across the bundled DAW suite: provides router dispatch across 12 specialized execution modules (daw-design, daw-plan, daw-debug, daw-build, daw-review, daw-verify, daw-workspace, daw-ask, daw-setup, daw-wizard, daw-untangle, daw-ship), document-driven planning across the 14-doc specification matrix, capability routing, preflight checks, fail-closed risk gating, and verifiable evidence gates."
compatibility: "Python 3.10+ stdlib validator & route engine; core workflow instructions remain fully usable without Python."
license: MIT
metadata:
  version: "0.7.0"
---

# Deterministic Agentic Workflow

Use evidence to plan, execute and verify work. The parent owns scope, progression and final acceptance. Resolve the physical suite root first. Keep the [installed bundle](references/installation.md) together. No daemon, background service or automatic approvals.

## 1. Suite Architecture & Bundled Module Delegation

1. Resolve the active module at `skills/daw-<name>/SKILL.md` using the [suite manifest](references/suite-manifest.json). The [module index](references/dispatch.md#1-suite-architecture--bundled-module-delegation) maps all 12 roles. Modules return to the parent without recursive dispatch.
2. Require the bundled modules. Missing required capability means blocked. Domain add-ons are optional.
3. Tiny means one file plus at most its test, no new user-visible behavior and no schema, migration, API, screen, config contract or dependency change. Everything else, including uncertain work, is multi-step.
4. For authorized multi-step work read [workflow artifacts](references/workflow-artifacts.md) before planning. Open durable progress at intake. Reuse or write a proportional specification before decomposition. Save a plan before any source edit unless explicitly waived. Bind criteria, revisions, dependencies, targets, ownership and checks. Render a mockup before UI work. Tiny, read-only and bare no-brief tasks preserve the zero-document path.
5. Honor established paths and preserve existing user work. Resolve module-relative links from the module.
6. Discover harness capabilities and follow [worker lifecycle](references/operations.md#persistent-worker-graphs-harness-native) where delegation is authorized and useful. Keep tiny work direct. Never simulate tools, workers or evidence.
7. Load only the current stage and relevant reference sections. Cold factual advice needs the active module and §§4/6 only. Defer schema details until a real handoff and interview rules until a real decision.

## 2. Invocations & Observable Action Protocol

Inspect the requested directory, instructions, real commands and existing work first. Respond in the user's language. For a bare invocation with DAW artifacts, report status first. Otherwise use adoption for existing code or bootstrap for an empty workspace with a brief. Without a brief ask about the goal and wait. Task-specific requests go to their classified route.

- For material decisions use [native clarification](references/grilling.md#native-interactive-clarification-transport-canonical-rule). Ask one by default, up to three independent decisions, respecting tighter tool limits. Give a grounded recommendation and trade-off. “Ikuti rekomendasi” selects only the stated choices. No answer leaves a decision open. Use plain text only when the native tool is unavailable. Only the explicit benchmark adapter may use files.
- Before writing, state the route, size and intent in the user's language. Follow the [observable action table](references/dispatch.md#observable-action-protocol) and report actual results. Do not stop at a plan when implementation is authorized.
- With DAW artifacts, run `python3 "$SUITE_ROOT/scripts/validate.py" status --project-root "$PROJECT_DIR" --format json`. For a status-only request report project, feature and task progress, findings, decision and next actions, then stop read-only. A bare preflight can never prove the backlog empty.

## 3. Finite Intent Precedence & Routing

Use [dispatch rules](references/dispatch.md#3-finite-intent-precedence--routing) for the matching intent. Read-only review, untangle and ask take precedence. Distinguish setup, bootstrap, adopt, bugfix, tiny patch, feature, refactor, maintain, spike and ship. Split mixed requests into authorized stages.

Run `python3 "$SUITE_ROOT/scripts/route.py" REQUEST.json --project-root "$PROJECT_DIR"` with known facts. Apply the [flow gate](references/best-practice-flow.md) before feature, bugfix, refactor or maintain. Resolve preflight errors and flow blockers before dependent mutation. If scripts cannot run, consult the manifest, disclose limitations and never claim unrun checks.

### Decision and recovery

At first interactive intake or setup, run `python3 "$SUITE_ROOT/scripts/daw.py" decide --scan` once per project session. Skip for status-only or offline work and when the user already chose or opted out. Follow [local discovery](references/decisions.md#interactive-discovery) to offer detected Laya models in the user's language with “continue without a model” as default. Skip silently if absent. Never infer consent from detection.

Use approved text only for ambiguous intake. Respect explicit instructions, review uncertainty locally and continue normal classification on skip or failure. Never switch to Jev automatically. No prediction authorizes execution.

- At each resume, recover the saved scope, compare revisions and read [progress and decisions](references/progress.md). For a named plan, use `run.py next --resume`. Act on the recommendation only within the user's authorized route. A status-only request stays read-only.
- If a task is blocked, record owner and next check. Continue independent eligible work within scope. Ask only when a material decision or missing authority actually blocks it. Repeated failures require diagnosis before retry. Respect retry limits and all approval gates.
- Use the [execution runner](references/execution-runner.md) for validated manifests and isolated execution. Worker success still needs review. Local learning never changes permissions or writes policy. [Usage feedback](references/dispatch.md#usage-feedback-daw-feedback) stays offline unless explicitly approved.

## 4. Preflight Checks, Coexistence & High-Risk Gating

Preserve dirty files. Never use destructive reset, checkout or clean to prepare work. Check credentials, backups and production targets only where applicable. Before any mutation, including direct module use, apply [operational rules](references/operations.md) and [governance details](references/dispatch.md#4-preflight-checks-coexistence--high-risk-gating).

- Stop mutation when risk, scope or target is unknown. Production, destructive migrations, security changes and remote mutations need exact point-of-risk confirmation. Bind approval to action, target, revision and scope. A ready route, saved record or recommendation never grants authority.
- Require a plan self-check, independent prebuild readiness for spec-dependent builds and route-required postbuild review. Feature and bugfix need postbuild review even after prebuild review. Never insert review into patch.
- Execute and inspect real checks. Code edits invalidate affected runtime proof and review. Formal spec edits re-enter the document transition process. Revalidate prerequisites and affected approvals on resume. Local overrides cannot weaken any gate.

## 5. Specification Planning Matrix (The Canonical 14 Documents)

Follow [product profiles](references/product-profiles.md) and [document quality](references/document-quality.md#13-scope--proportionality). Classify the requested surface, record actual triggers, reuse canonical sources, and propose only relevant documents. Confirm the set at the existing checkpoint. The application baseline has six kinds plus conditional ERD. Use the [catalog and provenance rules](references/dispatch.md#5-specification-planning-matrix-the-canonical-14-documents) for selection, equivalents and explicit full-suite requests. Never create empty files.

## 6. Canonical Module Handoff Contract

Before a real transition return the complete [handoff envelope](references/routing.md#5-canonical-module-handoff-contract) via the supported transport. Keep normal replies concise. Record objective, input_paths, output_paths, acceptance_criteria, evidence, status, handoff_to and details. A stage can pass, fail or be blocked. The parent checks evidence at current revisions, accepts or corrects each result and owns downstream work. Follow [handoff invariants](references/dispatch.md#envelope-invariants) and [correction rules](references/operations.md#correction-loop--route-re-entry). Escalate after three non-progressing rounds and stop after three escalation cycles or a tighter limit.

Before claiming completion:

1. Compare the entire authorized request and all acceptance criteria with current code, tests, blockers and [remaining work](references/workflow-artifacts.md#9-converge--append-only-gap-assessment-after-implementation). Add only genuine in-scope gaps. Continue authorized unresolved work.
2. For code changes require current post-change contract evidence, `validate.py contract --stage complete`, parent review and the [coupling checkpoint](references/change-coupling.md#prefinal-coupling-checkpoint). Save accepted results and rerun the [completion check](references/progress.md) for each tracked workflow. Check the whole tracked project before a project-wide claim.
3. Report the actual scope, exercised checks, outstanding work, risks and decisions needing the user. Distinguish task, feature, project and release. Never infer authorization to ship.
