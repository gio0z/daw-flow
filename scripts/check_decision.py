"""Read-only, deterministic task selection. Observations can rank eligible work only."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any

try:
    from scripts.check_tasks import topological_depth
    from scripts.daw_common import artifact_dir, resolve_bounded_path
except ImportError:
    from check_tasks import topological_depth
    from daw_common import artifact_dir, resolve_bounded_path


def fingerprint(task: dict[str, Any]) -> str:
    encoded = json.dumps(task, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def recent_attempts(root: pathlib.Path, task: dict[str, Any]) -> list[tuple[int, int]]:
    """Read up to eight matching log headers, newest first. Never interpret command output."""
    base = artifact_dir(root, "evidence").relative_to(root)
    folder, error = resolve_bounded_path(root, (base / task["task_id"]).as_posix())
    if error or folder is None or not folder.is_dir():
        return []
    logs = []
    for path in folder.glob("verify-*.log"):
        match = re.fullmatch(r"verify-([1-9][0-9]{0,11})\.log", path.name)
        if match and not path.is_symlink() and path.is_file():
            logs.append((int(match[1]), path))
    attempts = []
    signature = b"task_sha256: " + fingerprint(task).encode()
    for index, path in sorted(logs, reverse=True)[:8]:
        try:
            with path.open("rb") as stream:
                header = stream.read(8192).splitlines()[:3]
        except OSError:
            continue
        if len(header) != 3 or header[2] != signature or not header[0].startswith(b"$ "):
            continue
        if match := re.fullmatch(rb"exit_code: (-?\d{1,12})", header[1]):
            attempts.append((index, int(match[1])))
    return attempts


def recovery(attempts: list[tuple[int, int]]) -> dict[str, Any]:
    """Estimate P(next check passes | current check failed) from adjacent observations.

    Start with one pseudo-count on either outcome. Earlier diagnosis is the only
    policy adjustment available. The two-failure ceiling can never increase.
    """
    failures = 0
    for _, code in attempts:
        if code == 0:
            break
        failures += 1
    outcomes = [newer == 0 for (n, newer), (m, older) in zip(attempts, attempts[1:])
                if n == m + 1 and older != 0]
    estimate = (1 + sum(outcomes)) / (2 + len(outcomes))
    threshold = 1 if len(outcomes) >= 3 and estimate < 0.5 else 2
    return {
        "attempts_seen": len(attempts),
        "failure_streak": failures,
        "recovery_observations": len(outcomes),
        "recovery_estimate": round(estimate, 4) if outcomes else None,
        "diagnose_after": threshold,
        "strategy": "diagnose" if failures >= threshold else "continue",
    }


def priority(entry: dict[str, Any]) -> tuple[int, int, str]:
    return entry["depth"], -entry.get("failure_streak", 0), entry["task_id"]


def compute_ready(
    manifest: dict[str, Any], accepted: set[str], project_root: pathlib.Path | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (ready, requires_human, blocked) task views.

    ``accepted`` holds task ids the parent has already accepted at the current
    revision. A task is ready when every dependency is accepted and the task
    itself is ``afk`` — ``hitl`` tasks always wait for a human decision.
    Ordering is deterministic: dependency depth, recent failure streak descending, task id.
    """
    tasks = [t for t in manifest["tasks"] if isinstance(t, dict)]
    by_id = {t["task_id"]: t for t in tasks}
    accepted = {a for a in accepted if a in by_id}
    depth = topological_depth(tasks)
    ready: list[dict[str, Any]] = []
    requires_human: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    for task in tasks:
        task_id = task["task_id"]
        if task_id in accepted:
            continue
        pending = [d for d in task.get("depends_on", []) if d in by_id and d not in accepted]
        if task.get("autonomy") == "hitl":
            requires_human.append(
                {
                    "task_id": task_id,
                    "title": task.get("title"),
                    "reason": "hitl: requires a live human decision before dispatch",
                    "pending_dependencies": pending,
                }
            )
            continue
        if pending:
            blocked.append(
                {
                    "task_id": task_id,
                    "title": task.get("title"),
                    "reason": "waiting on dependency acceptance: " + ", ".join(sorted(pending)),
                    "pending_dependencies": sorted(pending),
                }
            )
            continue
        ready.append(
            {
                "task_id": task_id,
                "title": task.get("title"),
                "depth": depth.get(task_id, 0),
                "parallel_safe": bool(task.get("parallel_safe")),
                "verification_command": task.get("verification_command"),
            }
        )
    if project_root is not None:
        for entry in ready:
            attempts = recent_attempts(project_root, by_id[entry["task_id"]])
            entry.update(recovery(attempts))
    ready.sort(key=priority)
    requires_human.sort(key=lambda entry: entry["task_id"])
    blocked.sort(key=lambda entry: entry["task_id"])
    return ready, requires_human, blocked
