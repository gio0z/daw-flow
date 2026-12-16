"""Read-only Laya discovery. Never import model code or send a key or prompt."""
from __future__ import annotations

import http.client
from importlib import metadata
from itertools import islice
import os
from pathlib import Path
import re
import shutil

try:
    from scripts.daw_common import parse_strict_json
except ImportError:
    from daw_common import parse_strict_json


# Only inspect known Hugging Face snapshot locations. The main repo bundles
# several checkpoints, two of which also have standalone distributions.
SNAPSHOTS = {
    "laya": {"": "english", "multilingual": "multilingual", "typed-decisions": "typed-decisions"},
    "laya-multilingual": {"": "multilingual"},
    "laya-typed-decisions": {"": "typed-decisions"},
}
LOCAL_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}")
MAX_HEALTH = 64 * 1024


def cached_models() -> list[str]:
    """Report file presence only. A cache hit does not imply a working server."""
    env = os.environ
    cache = env.get("HF_HUB_CACHE") or env.get("HUGGINGFACE_HUB_CACHE")
    if not cache:
        home = env.get("HF_HOME") or Path(env.get("XDG_CACHE_HOME") or "~/.cache") / "huggingface"
        cache = Path(home) / "hub"
    try:
        hub = Path(cache).expanduser()
    except RuntimeError:
        return []
    found = set()
    for repo, folders in SNAPSHOTS.items():
        try:
            with os.scandir(hub / f"models--convaiinnovations--{repo}" / "snapshots") as versions:
                for entry in islice(versions, 128):
                    if not entry.is_dir(follow_symlinks=False):
                        continue
                    for folder, model in folders.items():
                        path = Path(entry.path) / folder
                        if (path / "rl_agent_config.json").is_file() and (path / "model.safetensors").is_file():
                            found.add(model)
        except OSError:
            continue
    return sorted(found)


def loaded_models(port: int) -> list[str]:
    """Only offer named resident checkpoints from a detailed Laya health reply."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        conn.request("GET", "/health")
        with conn.getresponse() as response:
            if response.status != 200:
                return []
            raw = response.read(MAX_HEALTH + 1)
            if len(raw) > MAX_HEALTH:
                return []
            data = parse_strict_json(raw.decode("utf-8"))
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        return []
    finally:
        conn.close()
    # A generic or authenticated service may return only {"status": "ok"}.
    # Avoid exposing arbitrary response text, paths, or control characters.
    if not isinstance(data, dict) or data.get("status") != "ok":
        return []
    names, revisions = data.get("loaded"), data.get("revisions")
    if (not isinstance(names, list) or not isinstance(revisions, dict) or len(names) > 32
            or any(not isinstance(n, str) or not LOCAL_NAME.fullmatch(n) for n in names)
            or len(names) != len(revisions) or set(names) != set(revisions)):
        return []
    return sorted(names)


def scan(port: int) -> dict:
    try:
        metadata.distribution("laya")
        installed = True
    except (metadata.PackageNotFoundError, OSError):
        installed = shutil.which("laya-serve") is not None
    return dict(port=port, installed=installed, cached=cached_models(), loaded=loaded_models(port))
