"""Read-only join of active plans, parent progress and validated task contracts."""
from __future__ import annotations

import hashlib
import pathlib
import re
from collections import Counter
from typing import Any

try:
    from scripts.check_tasks import (MANIFEST_MARKER, check_source_drift, extract_manifest,
                                     extract_sources, topological_depth, validate_manifest)
    from scripts.daw_common import (artifact_dirs, has_errors, make_error, make_warning,
                                    parse_strict_json, resolve_bounded_path)
    from scripts.check_decision import compute_ready, fingerprint, priority, recent_attempts, recovery
except ImportError:
    from check_tasks import (MANIFEST_MARKER, check_source_drift, extract_manifest,
                             extract_sources, topological_depth, validate_manifest)
    from daw_common import (artifact_dirs, has_errors, make_error, make_warning,
                            parse_strict_json, resolve_bounded_path)
    from check_decision import compute_ready, fingerprint, priority, recent_attempts, recovery

MARKER = "<!-- daw-progress -->"
Findings = list[dict[str, str]]
Row = dict[str, Any]


def discover(root: pathlib.Path, kind: str, pattern: str, findings: Findings):
    """Match only bounded, regular files under either supported layout."""
    for folder in artifact_dirs(root, kind):
        base = folder.relative_to(root).as_posix()
        _, error = resolve_bounded_path(root, base)
        if error:
            findings.append(make_error("progress_unsafe", base, "Artifact directory escapes project."))
            continue
        for path in sorted(folder.glob(pattern)):
            rel = path.relative_to(root).as_posix()
            resolved, error = resolve_bounded_path(root, rel)
            if error or resolved is None or path.is_symlink():
                findings.append(make_error("progress_unsafe", rel, "Expected a bounded regular file."))
            elif resolved.is_file():
                yield path, rel


def _plans(root: pathlib.Path, findings: Findings) -> dict[str, Row]:
    plans: dict[str, Row] = {}
    seen: set[str] = set()
    for path, rel in discover(root, "plans", "*.md", findings):
        try:
            content = path.read_bytes()
            text = content.decode()
        except (OSError, UnicodeError):
            findings.append(make_error("manifest_unreadable", rel, "Cannot read plan."))
            continue
        if MANIFEST_MARKER not in text:
            if path.name.lower() != "readme.md":
                findings.append(make_warning("plan_untracked", rel, "Prose plan has no manifest. Reconcile its scope."))
            continue
        source_hash = None
        manifest, issues = extract_manifest(text)
        if manifest is not None:
            issues.extend(validate_manifest(manifest))
            sources = extract_sources(text)
            if sources and not has_errors(issues):
                issues.extend(check_source_drift(sources, manifest, root, path))
                if not has_errors(issues):
                    source_hash = fingerprint({p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                               for p in sorted((root / sources).glob("*.md"))})
        findings.extend({**f, "path": rel + ":" + f["path"]} for f in issues)
        if manifest is None or has_errors(issues):
            continue
        name = manifest.get("workflow_id", path.stem)
        if not isinstance(name, str) or not name.strip() or name in plans:
            findings.append(make_error("workflow_ambiguous", rel, "Supply a unique, nonempty workflow ID."))
            continue
        ids = {t["task_id"] for t in manifest["tasks"]}
        if seen & ids:
            findings.append(make_error("task_ambiguous", rel, "Active plans share task IDs: " + ", ".join(sorted(seen & ids))))
        seen.update(ids)
        plans[name] = dict(plan=rel, manifest=manifest, source_sha256=source_hash,
                           plan_sha256=hashlib.sha256(content).hexdigest())
    return plans


def _load_progress(root: pathlib.Path, plans: dict[str, Row], findings: Findings) -> None:
    for path, rel in discover(root, "workflows", "*.md", findings):
        try:
            text = path.read_text(encoding="utf-8")
            if MARKER not in text:
                if path.name.lower() != "readme.md" and path.stem not in plans:
                    findings.append(make_warning("workflow_untracked", rel, "Review legacy progress outside active plans."))
                continue
            block = re.match(r"\s*```json\s*\n(.*?)\n```", text.partition(MARKER)[2], re.DOTALL)
            if text.count(MARKER) != 1 or not block:
                raise ValueError
            data = parse_strict_json(block[1])
            if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
                raise ValueError
            if set(data) - {"schema_version", "workflow_id", "plan_sha256", "accepted", "active", "blocked"}:
                raise ValueError
            key = data.get("workflow_id")
            if not isinstance(key, str) or key not in plans or "record" in plans[key]:
                raise ValueError
            plan = plans[key]
            if data.get("plan_sha256") != plan["plan_sha256"]:
                findings.append(make_error("progress_stale", rel, "Review changed plan before restoring parent decisions."))
                continue
            active = data.get("active", [])
            accepted, blocked = data.get("accepted", {}), data.get("blocked", {})
            if not isinstance(active, list) or not all(isinstance(i, str) for i in active):
                raise ValueError
            if not all(isinstance(m, dict) and all(isinstance(v, str) and v.strip() for v in m.values())
                       for m in (accepted, blocked)):
                raise ValueError
            ids = [*active, *accepted, *blocked]
            if len(ids) != len(set(ids)) or set(ids) - {t["task_id"] for t in plan["manifest"]["tasks"]}:
                raise ValueError
            plan["record"] = data
        except (OSError, ValueError, RecursionError):
            findings.append(make_error("progress_invalid", rel, "Check schema, workflow ID and unique task dispositions."))


def _summary(rows: list[Row]) -> Row:
    counts = Counter(row["state"] for row in rows)
    total = len(rows)
    accepted = counts["accepted"]
    return dict(total=total, accepted=accepted, remaining=total-accepted, counts=dict(counts),
                percent=100 * accepted // total if total else None,
                state="unknown" if not total else "complete" if total == accepted else "open")


def _feature(root: pathlib.Path, name: str, plan: Row, contracts: dict[str, Row], findings: Findings) -> Row:
    manifest = plan["manifest"]
    record = plan.get("record", {})
    tasks = manifest["tasks"]
    depth = topological_depth(tasks)
    accepted: set[str] = set()
    rows: dict[str, Row] = {}
    for task in sorted(tasks, key=lambda t: (depth[t["task_id"]], t["task_id"])):
        tid = task["task_id"]
        contract = contracts.get(tid, {})
        attempts = recent_attempts(root, task)
        row = rows[tid] = dict(task_id=tid, depth=depth[tid], **recovery(attempts),
                               pending_dependencies=[d for d in task["depends_on"] if d not in accepted])
        if contract.get("state") == "complete_valid":
            data = contract["data"]
            targets = {f["path"] for f in data["result"]["files"]}
            criteria = {item[k] for item in data["acceptance_criteria"] for k in ("criterion", "id")}
            if set(task["target_files"]) - targets or set(task["acceptance_criteria"]) - criteria:
                findings.append(make_error("contract_scope_mismatch", tid, "Cover every planned target and criterion."))
                row["state"] = "invalid"
            elif not row["pending_dependencies"] and not row["failure_streak"]:
                row["acceptance_key"] = fingerprint({
                    "plan": plan["plan_sha256"], "task": tid, "contract": contract["sha256"],
                    "latest": attempts[:1], "source": plan["source_sha256"],
                    "parents": [rows[d]["acceptance_key"] for d in task["depends_on"]],
                })
        if tid in record.get("accepted", {}):
            if row.get("acceptance_key") == record["accepted"][tid]:
                accepted.add(tid)
                row["state"] = "accepted"
            else:
                findings.append(make_error("acceptance_stale", tid, "Missing or changed proof, plan or dependency. Re-review."))
                row["state"] = "invalid"
        elif tid in record.get("active", []) and (row["pending_dependencies"] or task["autonomy"] == "hitl"):
            findings.append(make_error("progress_ineligible", tid, "Active task needs dependency acceptance or a human."))
            row["state"] = "invalid"

    ready, human, waiting = compute_ready(manifest, accepted)
    for group, state in ((ready, "ready"), (human, "requires_human"), (waiting, "blocked")):
        for item in group:
            tid = item["task_id"]
            row = rows[tid]
            contract = contracts.get(tid, {}).get("state")
            if "state" in row:
                continue
            if contract == "complete_invalid":
                row["state"] = "invalid"
            elif tid in record.get("blocked", {}):
                row.update(state="blocked", reason=record["blocked"][tid])
            elif state == "blocked":
                row["state"] = state
            elif "acceptance_key" in row:
                row["state"] = "needs_review"
            elif state == "requires_human":
                row["state"] = state
            elif contract == "in_progress" or tid in record.get("active", []):
                row["state"] = "in_progress"
            elif contract == "complete_valid" or (row["attempts_seen"] and not row["failure_streak"]):
                row["state"] = "unverified"
            else:
                row["state"] = state
    ordered = [rows[t["task_id"]] for t in tasks]
    return dict(workflow_id=name, plan=plan["plan"], plan_sha256=plan["plan_sha256"],
                tasks=ordered, **_summary(ordered))


def reconcile(root: pathlib.Path, contracts: dict[str, Row], findings: Findings) -> Row:
    plans = _plans(root, findings)
    _load_progress(root, plans, findings)
    features = [_feature(root, name, plan, contracts, findings) for name, plan in sorted(plans.items())]
    rows = [task for f in features for task in f["tasks"]]
    unmatched = sorted(set(contracts) - {r["task_id"] for r in rows})
    if unmatched:
        findings.append(make_warning("unmapped_contract", "evidence", "Contracts outside tracked plans: " + ", ".join(unmatched)))
    project = _summary(rows)
    untracked = [item["path"] for item in findings if item["code"] in ("plan_untracked", "workflow_untracked")]
    if has_errors(findings) or unmatched or untracked:
        project["state"] = "unknown"
    return dict(project=project, features=features, unmapped_contracts=unmatched, untracked_plans=untracked)


def decide(progress: Row, preflight: str, workflow: str | None, findings: Findings) -> Row:
    """Ordered rules, never a dispatch or authorization."""
    def choose(action, reason, name=None, row=None):
        return dict(action=action, reason=reason, workflow_id=name, task_id=(row or {}).get("task_id"),
                    failure_streak=(row or {}).get("failure_streak", 0),
                    recovery_estimate=(row or {}).get("recovery_estimate"),
                    recovery_observations=(row or {}).get("recovery_observations", 0),
                    diagnose_after=(row or {}).get("diagnose_after"), authorization_granted=False)

    if preflight != "none":
        return choose(preflight, "Resolve the project preflight finding before dispatch.")
    if has_errors(findings):
        return choose("reconcile", "Repair the conflicting plan, evidence or progress record.")
    pool = [(feature["workflow_id"], t) for feature in progress["features"]
            if workflow is None or feature["workflow_id"] == workflow for t in feature["tasks"]]
    for states, action, reason in (
        (("needs_review",), "review", "Inspect the evidence and record parent acceptance."),
        (("unverified",), "verify", "Recheck the result and capture current contract evidence."),
        (("in_progress",), "resume", "Recover the current task and inspect existing changes first."),
        (("ready",), "resume", "All dependencies accepted. Continue within authorized scope."),
        (("requires_human",), "decide", "Resolve the pending human decision."),
        (("blocked",), "blocked", "Resolve the recorded dependency or blocker."),
    ):
        choices = [(n, t) for n, t in pool if t["state"] in states and not t["pending_dependencies"]]
        if choices:
            name, task = min(choices, key=lambda pair: priority(pair[1]))
            if task["strategy"] == "diagnose" and action in ("resume", "verify"):
                why = ("Recent checks rarely recovered after failure." if task["diagnose_after"] == 1
                       else "Repeated failures on this task.")
                return choose("debug", why + " Diagnose before another retry.", name, task)
            return choose(action, reason, name, task)
    if workflow is None and (progress["unmapped_contracts"] or progress["untracked_plans"]):
        return choose("reconcile", "Map or archive untracked plans and orphaned contracts before claiming completion.")
    return choose("none", "Check scope against the request. An empty queue alone never proves completion.")
