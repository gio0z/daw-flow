# AGENTS.md — Deterministic Agentic Workflow Repository Contract

## CONTEXT-MAP

- **Repository Root:** The directory containing this file; all links below are repository-relative.
- **Core Router Specification:** [`SKILL.md`](SKILL.md) (Deterministic Agentic Workflow Suite Router specification)
- **Suite Module Skills (`skills/daw-*`):**
  - [`skills/daw-design/SKILL.md`](skills/daw-design/SKILL.md): System architecture, technical requirements & specification design.
  - [`skills/daw-plan/SKILL.md`](skills/daw-plan/SKILL.md): Structured task planning, phase breakdowns & risk assessment.
  - [`skills/daw-debug/SKILL.md`](skills/daw-debug/SKILL.md): Root cause analysis, reproduction & failure diagnostics.
  - [`skills/daw-build/SKILL.md`](skills/daw-build/SKILL.md): Implementation, code editing & minimal change construction.
  - [`skills/daw-review/SKILL.md`](skills/daw-review/SKILL.md): Two-stage code review, boundary compliance & security audit.
  - [`skills/daw-verify/SKILL.md`](skills/daw-verify/SKILL.md): Verification, testing, behavioral validation & evidence checks.
  - [`skills/daw-workspace/SKILL.md`](skills/daw-workspace/SKILL.md): Isolated workspace/worktree setup & lifecycle management.
  - [`skills/daw-ask/SKILL.md`](skills/daw-ask/SKILL.md): Read-only architectural guidance & consultation (original advisor; no persona impersonation).
  - [`skills/daw-setup/SKILL.md`](skills/daw-setup/SKILL.md): Interactive configuration setup, tool command discovery & project conventions.
  - [`skills/daw-wizard/SKILL.md`](skills/daw-wizard/SKILL.md): Interactive greenfield requirements interview & initial specification document authoring.
  - [`skills/daw-untangle/SKILL.md`](skills/daw-untangle/SKILL.md): Read-only system coupling analysis, hidden dependency mapping & bounded boundary unentanglement.
  - [`skills/daw-ship/SKILL.md`](skills/daw-ship/SKILL.md): Integration & delivery: commit hygiene, pull requests, CI triage, review feedback, merge & release readiness.
- **Route Engine & Policy:**
  - [`scripts/route.py`](scripts/route.py): Read-only, zero-dependency suite routing engine and `--check-suite` structural validator.
  - [`references/suite-manifest.json`](references/suite-manifest.json): Declarative routing policy table and module mapping schema.
- **Validator CLI & Engine:** [`scripts/validate.py`](scripts/validate.py) (CLI dispatch only: argparse, dispatch, exit codes)
  - Runtime: Python 3.10+ standard library only (`argparse`, `hashlib`, `json`, `os`, `pathlib`, `re`, `sys`, `urllib.parse`).
  - Dependencies: Zero third-party runtime dependencies; strictly read-only filesystem access; no network, no Git CLI execution, no subshell spawning.
  - Subcommands: `package` (package integrity & link resolution), `contract` (JSON task contract lifecycle validation, including the UI `surface_session` completion gate), `docs`, `ledger`, `config`, `status` (read-only aggregate preflight; see `references/validation.md` §10), `flow` (§11), `verify` (§13), and `tasks` (task-manifest structural validation, §14).
  - Flat module layout in `scripts/` (no subpackages):
    - `scripts/daw_common.py`: shared helpers (strict JSON, frontmatter, bounded paths, SHA-256, finding helpers, `output_result`).
    - `scripts/check_package.py`: package integrity and link resolution (`validate_package`).
    - `scripts/check_contract.py`: task-contract lifecycle validation.
    - `scripts/check_docs.py`: documentation workflow transition validation (`docs`).
    - `scripts/check_ledger.py`: spec-ledger validation (`ledger`).
    - `scripts/check_config.py`: DAW configuration block validation (`config`), including `daw_version`.
    - `scripts/check_status.py`: aggregate `status` preflight composition (owns no rules of its own).
    - `scripts/check_progress.py` joins plans, observed contracts and parent records. Follow [progress and recovery](references/progress.md).
    - `scripts/check_decision.py` shares dependency ordering and bounded recovery estimates with the runner.
    - `scripts/product_profile.py` selects [product-specific coverage](references/product-profiles.md) without writing documents.
    - `scripts/check_flow.py`: adopted best-practice flow mapping (`flow`).
    - `scripts/check_surface.py`: role-based UI surface-session validation (`verify`), also consumed by `contract` at `complete`.
    - `scripts/check_tasks.py`: task-manifest extraction and structural validation (`tasks`), shared with the execution runner.
- **Ledger Derivation Tool (the only writer):** [`scripts/derive_ledger.py`](scripts/derive_ledger.py) projects `<spec_dir>/ledger.json` from existing doc-transition records. It is deliberately **not** part of the read-only validator: it needs `--write` to emit the ledger, refuses to run when any error finding exists, and never invents a `sha256` — it copies only hashes declared by records whose document bytes still match. Markdown specifications stay the single hand-authored source; the ledger is a verified projection of the review records, never a re-pin of edited bytes.
- **Task Manifest Derivation Tool:** [`scripts/derive_tasks.py`](scripts/derive_tasks.py) projects a plan's hand-authored Markdown task files into the machine manifest embedded in that plan. It follows the ledger deriver's discipline: without `--write` it prints the manifest it would write and touches nothing, it refuses to run when the task files fail validation, and it never invents a task field. The Markdown task files stay the single hand-authored source; the embedded manifest is their verified projection, and `validate.py tasks` reports any drift between them.
- **Deterministic Execution Runner:** [`scripts/run.py`](scripts/run.py) (`next`/`context`/`verify`/`isolate`/`run`) consumes the task manifest carried by a saved plan and makes three decisions mechanically: which task may run next, what bounded context a worker receives, and whether the task's verification command actually passed. It is explicitly invoked per unit of work — never a daemon, scheduler, or background service — never pushes/tags/publishes/deploys, never writes to a protected branch, and never installs or discovers an agent command. Contract: [`references/execution-runner.md`](references/execution-runner.md).
- **Task Isolation Tool:** [`scripts/worktree.py`](scripts/worktree.py) gives every task its own git branch and worktree, based on a local integration branch, and merges a task branch only when that task's verification evidence is green at the merged commit. It is the deterministic path for plan-driven isolation; it never touches a protected branch, a remote, or the user's own working tree (an agent that writes outside its worktree is detected and not integrated). It is the suite's third writer alongside `derive_ledger.py` and `derive_tasks.py`: it writes only worktree metadata and a state file inside the project root, never a specification or a plan.
- **Parallel Batch Mechanism:** [`scripts/batch.py`](scripts/batch.py) determines prefix-aware disjoint write sets for parallel batches (consumed by `scripts/run.py`, never importing it) and runs the composite branch merge gate (`merge_composite_branch`).
- **Packaging, CLI & Offline Installer:**
  - [`scripts/install.py`](scripts/install.py): Offline, standard-library installer (`install`, `status`, `uninstall`, `doctor`) with receipt verification, `--link` dev mode, `--agent all`, pre-mutation tamper checks, and sibling alias symlinks.
  - [`scripts/daw.py`](scripts/daw.py): Unified stdlib CLI entrypoint (`daw`) dispatching to `decide`, `profile`, `route`, `validate`, `run`, `worktree`, `install`, `derive-ledger`, `derive-tasks`, and `feedback`.
  - [`scripts/decide.py`](scripts/decide.py): [Optional decision providers](references/decisions.md) for intake. Keep provider I/O out of the offline router, validators and execution runner.
  - [`scripts/feedback.py`](scripts/feedback.py): Opt-in, read-only sanitized usage feedback generator and optional `gh` issue submitter targeting `gio0z/daw-flow` (offline by default; evidence scanning retains structural finding codes only, and operator free text is redacted for absolute paths, git SHAs, task IDs, credential assignments, and opaque token runs).
  - [`scripts/package_layout.py`](scripts/package_layout.py): Packaging and distribution layout contract (`OPERATIONAL_SCRIPTS`, `REQUIRED_FILES`, `REQUIRED_DIRS`, `OPTIONAL_DIRS`, `operational_entries`).
  - [`.claude-plugin/plugin.json`](.claude-plugin/plugin.json) & [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json): Claude Code native plugin and marketplace manifests.
  - [`pyproject.toml`](pyproject.toml): Zero-dependency PEP 621 package metadata exposing the `daw` console script.
- **Behavioral Evaluations & Benchmarks (Developer Tooling):** [`tools/evaluation/evaluate.py`](tools/evaluation/evaluate.py), [`tools/evaluation/wizard_bench.py`](tools/evaluation/wizard_bench.py), and evaluation guides in [`docs/evaluation/`](docs/evaluation/) run explicitly configured agent commands in disposable fixtures and retain evidence. Plumbing tests do not establish model quality.
- **Test Suites & Fixtures:**
  - [`tests/test_validate.py`](tests/test_validate.py): Standard library `unittest` verifying package checks, contract schemas, boundary traversal prevention, duplicate-key rejection, and stage transitions.
  - [`tests/test_route.py`](tests/test_route.py): Standard library `unittest` verifying route calculations, schema constraints, path containment, high-risk flags, error envelopes, and `--check-suite`.
  - [`tests/test_surface.py`](tests/test_surface.py): Standard library `unittest` verifying surface-session shape rules and the contract completion gate that consumes them.
  - [`tests/test_daw_cli.py`](tests/test_daw_cli.py): Standard library `unittest` verifying `scripts/daw.py`, `.claude-plugin/plugin.json` validation, and `pyproject.toml` version sync.
  - [`tests/fixtures/wizard-bench`](tests/fixtures/wizard-bench): Evaluation benchmark scenario fixtures (bookmark manager, expense tracker, log analyzer).
  - Test Execution: `python3 -m unittest discover -s tests -p "test_*.py"` or isolated test runners (`pytest`).
- **Operational & Schema References:**
  - [`references/suite-manifest.json`](references/suite-manifest.json): Authoritative suite manifest, module locations, route definitions, and schema definitions.
  - [`references/validation.md`](references/validation.md): Authoritative validator CLI reference, exit codes, and JSON task-contract schema.
  - [`references/routing.md`](references/routing.md): 14-document specification matrix (baseline six + conditional ERD), trigger conditions, specialist routing, and handoff protocols.
  - [`references/operations.md`](references/operations.md): Operational execution invariants, fail-closed boundaries, baseline hashing, rollback evidence, and the harness-native persistent worker graph contract.
  - [`references/installation.md`](references/installation.md): Environment discovery paths, packaging layout, sibling symlink distribution, and skill registration.
  - [`references/task-contract.example.json`](references/task-contract.example.json): Canonical JSON task-contract example envelope.
  - [`references/change-coupling.md`](references/change-coupling.md): Change-coupling taxonomy, dependency tracing heuristics, and boundary unentanglement reference.
  - [`references/developer-lifecycle.md`](references/developer-lifecycle.md): Professional delivery lifecycle protocols (inner loop, time-boxing, spike, refactor, maintenance, bisection, commit hygiene, PR/CI, review feedback, release, retro).
- **Document Templates:** [`templates/brd.md`](templates/brd.md), [`templates/prd.md`](templates/prd.md), [`templates/frd.md`](templates/frd.md), [`templates/techstack.md`](templates/techstack.md), [`templates/design.md`](templates/design.md), [`templates/wireframe.md`](templates/wireframe.md), [`templates/ui-ux.md`](templates/ui-ux.md), [`templates/blueprint.md`](templates/blueprint.md), [`templates/security.md`](templates/security.md), [`templates/qa.md`](templates/qa.md), [`templates/deployment.md`](templates/deployment.md), [`templates/runbook.md`](templates/runbook.md), [`templates/roadmap.md`](templates/roadmap.md), [`templates/erd.md`](templates/erd.md) (conditional).
- **Standalone Repository Specifications:**
  - [`CHANGELOG.md`](CHANGELOG.md): Chronological suite change history and architecture decisions log.
  - [`docs/BRD.md`](docs/BRD.md): Business Requirements Document.
  - [`docs/PRD.md`](docs/PRD.md): Product Requirements Document.
  - [`docs/TRD.md`](docs/TRD.md): Technical Requirements Document (architecture & engine).
  - [`docs/UIRD.md`](docs/UIRD.md): User Interface Requirements Document (CLI terminal & JSON streams).
  - [`docs/DESIGN.md`](docs/DESIGN.md): CLI architecture, data flow, and diagnostic design.
  - [`docs/evaluation/guide.md`](docs/evaluation/guide.md): Evaluation harness usage, benchmark protocols, and research basis.
  - [`docs/evaluation/observations.md`](docs/evaluation/observations.md): Empirical baseline findings and benchmark observation records.
  - [`docs/daw/README.md`](docs/daw/README.md): Where the suite's routes put their output. The 14 canonical document kinds keep their spec home in `docs/specs/`; everything else a route generates — plans, progress records, decision records, evidence, and narrative documents — belongs under `docs/daw/`. A default, not an override: a project's established convention wins.

## Operational Directives for Agents

1. **Standard Library Exclusivity:** All modifications to `scripts/validate.py` and `scripts/route.py` must use Python standard library only. Never introduce third-party runtime package dependencies.
2. **Read-Only Inspection Engine:** The validator and route engine are strictly read-only. They inspect file trees, read file bytes for SHA-256 computation, and parse JSON/Markdown. They never write files, mutates filesystem nodes, or executes subprocesses. The single exception in the suite is `scripts/derive_ledger.py`, a separate generator that writes only `<spec_dir>/ledger.json` and only under an explicit `--write`; it is never invoked by `validate.py` or `route.py`.
   - The execution runner (`scripts/run.py`) is a second, separately invoked tool with a strictly bounded write surface: it writes only the evidence logs and context packs it is asked for, inside the project root. It is never invoked by `validate.py` or `route.py`, never runs unattended, and never grants authorization.
3. **Suite Routing & Dispatch:** Routing is governed declaratively by `references/suite-manifest.json` via `scripts/route.py REQUEST`. Router skills dispatch to specialized modules (`skills/daw-*`) rather than running flat monolithic procedures.
4. **Deep Module Boundaries:** Modules do not call root router or each other recursively; each finishes with a clean handoff back to the orchestrator.
5. **Distribution & Symlinks:** In installed environments, sibling directories symlink into the bundled `skills/daw-*` directories. Standalone compatibility claims are rejected; clients must keep the suite together.
6. **Approval Presence vs Runtime Authorization:** Validation verifies structural presence and field equality (`action`, `target`, `revision`, `scope`) of an opaque approval reference. It never authenticates cryptographic signatures or grants runtime execution tokens. High-risk operations flag constraints (`interactive_approval_required: true`, `authorization_granted: false`); routing never executes approvals.
7. **Evidence Presence vs Semantic Truth:** Validation confirms evidence reference files exist within `--project-root` and correlate with declared criteria. It never evaluates semantic truth or executes reference files.
8. **No Runtime Hook Modification:** Never alter global git hooks, configuration daemons, or environment security policies to bypass gates.

## BLOCKERS

- None currently known. The repository quality gate passed using an isolated pytest runner; rerun the gate before each push rather than treating this record as authorization or a reusable pass.

<!-- daw-config:start -->

## DAW Configuration

- schema: 1
- daw_version: 0.7.0
- spec_dir: docs
- test_command: python3 -m unittest discover -s tests -p "test_*.py"
- lint_command: none
- build_command: none
- workspace: in-place
- high_risk_paths: .github/workflows/, scripts/install.py
- issue_tracker: github
- default_branch: main
- commit_convention: conventional
- pr_template: none
- ci_checks: Checks
- release_process: changelog+tags
- branch_pattern: feature/*

<!-- daw-config:end -->
