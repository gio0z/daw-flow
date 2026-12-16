"""Optional System One intake. Model output can suggest a route, never run it."""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

sys.dont_write_bytecode = True
try:
    from scripts import route
    from scripts.daw_common import parse_strict_json
except ImportError:
    import route
    from daw_common import parse_strict_json


# Keep the options compact. All procedural stages and gates belong to route.py.
INTENTS = {
    "ask": "Advice, comparison or explanation",
    "review": "Inspect changes for issues",
    "untangle": "Analyze structure or coupling",
    "setup": "Configure DAW",
    "bootstrap": "Specify a new project",
    "adopt": "Document an existing project",
    "bugfix": "Diagnose and fix a defect",
    "patch": "Tiny known fix",
    "feature": "Add or change behavior",
    "refactor": "Restructure without changing behavior",
    "maintain": "Upgrade dependencies or tooling",
    "spike": "Run a throwaway experiment",
    "ship": "Deliver verified changes",
    "other": "Unclear, mixed, status or none",
}
QUESTIONS = {
    "intent": {
        "type": "choice",
        "instructions": "Which single workflow is requested now? A question about a change is advice.",
        "criteria": INTENTS,
    },
    "clarity": {
        "type": "score",
        "instructions": "How clearly does the request specify the desired outcome?",
        "criteria": ["Missing outcome", "Some details missing", "Clear outcome and scope"],
    },
    "read_only": {
        "type": "noul",
        "instructions": "The user wants information or inspection only, without taking action or editing files.",
    },
}
MODELS = {"laya": "multilingual", "jev": "jev-latest"}
MAX_TEXT = 16 * 1024
MAX_RESPONSE = 64 * 1024
MODEL_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,127}")


class DecisionError(Exception):
    """A safe diagnostic code, without provider text, user input or credentials."""


def predict(provider: str, model: str, state: str, port: int, timeout: int) -> dict:
    """One request to a fixed destination. No redirects, proxies or fallback provider."""
    if provider == "jev":
        key = os.environ.get("TYPESAFE_API_KEY", "")
        if not key:
            raise DecisionError("jev_key_missing")
        conn = http.client.HTTPSConnection("api.typesafe.ai", timeout=timeout)
    elif provider == "laya":
        key = os.environ.get("LAYA_API_KEY", "")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    else:
        raise DecisionError("invalid_provider")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if key:
        if not re.fullmatch(r"[!-~]+", key):
            raise DecisionError("invalid_provider_key")
        headers["Authorization"] = "Bearer " + key
    body = json.dumps({"model": model, "state": state, "questions": QUESTIONS}).encode()
    try:
        conn.request("POST", "/v1/systemone", body, headers)
        with conn.getresponse() as response:
            if response.status != 200:
                raise DecisionError(f"provider_http_{response.status}")
            payload = response.read(MAX_RESPONSE + 1)
            if len(payload) > MAX_RESPONSE:
                raise DecisionError("response_too_large")
    except (OSError, http.client.HTTPException) as exc:
        raise DecisionError("provider_unavailable") from exc
    finally:
        conn.close()
    try:
        return parse_strict_json(payload.decode("utf-8"))
    except (ValueError, RecursionError) as exc:
        raise DecisionError("invalid_response") from exc


def number(value: Any, maximum: int = 1) -> float:
    if type(value) not in (float, int) or not 0 <= value <= maximum:
        raise DecisionError("invalid_response")
    return float(value)


def withheld(item: dict) -> bool:
    return (item.get("route", "auto") != "auto"
            or any(item.get(k) for k in ("abstain", "abstention", "unbound", "low_confidence")))


def interpret(data: dict) -> tuple[dict, list[str]]:
    """Only allow known labels and checked scalars into the advisory response."""
    if not isinstance(data, dict) or not isinstance(data.get("answers"), dict):
        raise DecisionError("invalid_response")
    answers = data["answers"]
    usage = data.get("usage", {})
    if set(answers) != set(QUESTIONS) or not isinstance(usage, dict):
        raise DecisionError("invalid_response")
    reasons = []
    if withheld(data):
        reasons.append("provider_abstained")
    if any(usage.get(k) for k in ("truncated", "state_tokens_dropped", "truncated_questions")):
        reasons.append("truncated")
    for name, spec in QUESTIONS.items():
        answer = answers[name]
        if not isinstance(answer, dict) or answer.get("type") != spec["type"]:
            raise DecisionError("invalid_response")
        if withheld(answer):
            reasons.append(f"{name}_abstained")
    choice = answers["intent"]
    label, probs = choice.get("choice"), choice.get("probabilities")
    if (not isinstance(label, str) or label not in INTENTS
            or not isinstance(probs, dict) or set(probs) != set(INTENTS)):
        raise DecisionError("invalid_response")
    probs = {key: number(probs[key]) for key in INTENTS}
    if abs(sum(probs.values()) - 1) > 0.01 or probs[label] != max(probs.values()):
        raise DecisionError("invalid_response")
    confidence = number(choice.get("confidence"))
    clarity = number(answers["clarity"].get("score"), 2)
    read_only = number(answers["read_only"].get("noul"))
    # Initial review thresholds, not accuracy estimates or grants of authority.
    if label == "other" or probs[label] < 0.70 or confidence < 0.50:
        reasons.append("uncertain_intent")
    if "prediction_set" in choice and choice["prediction_set"] != [label]:
        reasons.append("ambiguous_intent")
    if clarity < 1:
        reasons.append("unclear_outcome")
    if 0.25 < read_only < 0.75:
        reasons.append("uncertain_scope")
    return {"intent": label, "probabilities": probs, "confidence": confidence,
            "clarity": clarity, "read_only_probability": read_only}, reasons


def read_history(path: Path | None) -> list[dict]:
    """Load explicitly reviewed pairs locally, never provider predictions alone."""
    if path is None:
        return []
    try:
        if not path.is_file():
            raise ValueError
        with path.open("rb") as stream:
            raw = stream.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError
        rows = []
        for line in raw.decode("utf-8").splitlines():
            if not line.strip():
                continue
            row = parse_strict_json(line)
            if (not isinstance(row, dict) or set(row) != {"scope", "predicted", "confirmed"}
                    or not isinstance(row["scope"], str) or not re.fullmatch("[a-f0-9]{64}", row["scope"])
                    or row["predicted"] not in INTENTS or row["confirmed"] not in INTENTS):
                raise ValueError
            rows.append(row)
        return rows
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        raise DecisionError("invalid_history") from exc


def recommend(args: argparse.Namespace, state: str) -> dict:
    if not state.strip() or len(state.encode("utf-8")) > MAX_TEXT:
        raise DecisionError("invalid_input")
    if not args.project_root.is_dir():
        raise DecisionError("invalid_project_root")
    history = read_history(args.history)
    model = args.model or MODELS[args.provider]
    if not MODEL_NAME.fullmatch(model):
        raise DecisionError("invalid_model")
    data = predict(args.provider, model, state, args.laya_port, args.timeout)
    prediction, reasons = interpret(data)
    label = prediction["intent"]
    # Scope excludes the request. A provider, checkpoint or questionnaire
    # change starts a fresh review window.
    version = data.get("model", model)
    if not isinstance(version, str) or not MODEL_NAME.fullmatch(version):
        raise DecisionError("invalid_response")
    scope = hashlib.sha256(json.dumps([args.provider, model, version, QUESTIONS],
                                     sort_keys=True).encode()).hexdigest()
    recent = [r for r in history if r["scope"] == scope and r["predicted"] == label][-5:]
    corrections = sum(r["confirmed"] != label for r in recent)
    if corrections:
        reasons.append("recent_correction")

    preview = None
    if not reasons:
        request = dict(schema_version=1, intent=label, requirements=args.requirements,
                       risk=args.risk, workspace=args.workspace)
        resolved = route.resolve_route(request, project_root=args.project_root)
        if resolved["status"] != "ready":
            reasons.append("route_" + resolved["status"])
            # Some blocked routes describe prospective stages. Expose the
            # blockers without presenting that list as available work.
            preview = {**resolved, "stages": []}
        elif resolved["constraints"]["read_only"] != (prediction["read_only_probability"] >= 0.75):
            reasons.append("scope_conflict")
        elif (not resolved["constraints"]["read_only"] and args.requirements == "clear"
              and prediction["clarity"] < 1.5):
            reasons.append("clarity_conflict")
        else:
            preview = resolved
    return dict(status="review" if reasons else "suggested", model=version, prediction=prediction,
                review_reasons=reasons, route_preview=preview,
                history={"scope": scope, "reviewed": len(recent), "corrections": corrections})


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--provider", required=True, choices=MODELS,
                        help="laya uses loopback. jev sends the supplied text to TypeSafe.")
    parser.add_argument("--text", help="Request and relevant context. Defaults to UTF-8 stdin.")
    parser.add_argument("--model", help="Override the provider's model identifier.")
    parser.add_argument("--laya-port", type=int, default=8000)
    parser.add_argument("--timeout", type=int, default=30, help="Socket timeout in seconds (1-300).")
    parser.add_argument("--history", type=Path, help="Optional local JSONL of reviewed decisions.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    for fact in ("requirements", "risk", "workspace"):
        parser.add_argument("--" + fact, choices=sorted(route.VALID_ENUMS[fact]), default="unknown")
    args = parser.parse_args(argv)
    if not 1 <= args.laya_port <= 65535 or not 1 <= args.timeout <= 300:
        parser.error("Port must be 1-65535 and timeout 1-300 seconds.")
    base = dict(schema_version=1, check="decide", provider=args.provider,
                advisory=True, authorization_granted=False)
    try:
        state = args.text
        if state is None:
            if sys.stdin.isatty():
                raise DecisionError("invalid_input")
            state = sys.stdin.buffer.read(MAX_TEXT + 1).decode("utf-8")
        output = recommend(args, state)
        code = 0 if output["status"] == "suggested" else 1
    except DecisionError as exc:
        output = dict(status="unavailable", route_preview=None, error=str(exc))
        code = 2
    except (OSError, UnicodeError):
        output = dict(status="unavailable", route_preview=None, error="invalid_input")
        code = 2
    print(json.dumps({**base, **output}, indent=2))
    return code
