"""Provider protocol, review boundaries and installed CLI behavior without cloud access."""
import contextlib
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

from scripts import decide, route

CLI = Path(__file__).resolve().parents[1] / "scripts" / "daw.py"


def result(intent="ask", read_only=0.99, clarity=2):
    return {
        "model": "laya-rl-agent",
        "answers": {
            "intent": {"type": "choice", "choice": intent, "confidence": .9,
                       "probabilities": {k: float(k == intent) for k in decide.INTENTS}},
            "clarity": {"type": "score", "score": clarity, "confidence": .8,
                        "probabilities": {"0": 0, "1": 0, "2": 1}},
            "read_only": {"type": "noul", "noul": read_only},
        },
        "usage": {"input_tokens": 45, "output_tokens": 0},
    }


class Decisions(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.history = self.root / "reviews.jsonl"

    def invoke(self, *args, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = decide.main(["--project-root", str(self.root), *args])
        self.assertEqual(rc, code, out.getvalue())
        data = json.loads(out.getvalue())
        self.assertFalse(data["authorization_granted"])
        self.assertTrue(data["advisory"])
        return data

    def simulated(self, response, *args, code=0):
        with mock.patch.object(decide, "predict", return_value=response):
            return self.invoke("--provider", "laya", "--text", "test", *args, code=code)

    def test_real_cli_local_http_stdin_loopback_and_read_only_route(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append((self.path, self.headers.get("Authorization"),
                             json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(result()).encode())

            def log_message(self, *args):
                pass

        prompt = "Kalau kita ganti py dengan uv gimana? 🤔"
        self.history.write_text("", encoding="utf-8")
        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                cmd = [sys.executable, str(CLI), "decide", "--provider", "laya", "--laya-port",
                       str(server.server_port), "--history", str(self.history)]
                env = dict(os.environ, TYPESAFE_API_KEY="not-local", LAYA_API_KEY="local-only")
                res = subprocess.run(cmd, input=prompt.encode(), capture_output=True,
                                     env=env, cwd=self.root, timeout=20)
            finally:
                server.shutdown()
                worker.join()
        self.assertEqual(res.returncode, 0, res.stderr or res.stdout)
        self.assertEqual(len(seen), 1)
        path, auth, body = seen[0]
        self.assertEqual((path, auth), ("/v1/systemone", "Bearer local-only"))
        self.assertEqual(body, {"state": prompt, "model": "multilingual", "questions": decide.QUESTIONS})
        self.assertEqual(set(body["questions"]["intent"]["criteria"]), route.VALID_ENUMS["intent"] | {"other"})
        data = json.loads(res.stdout)
        self.assertEqual(data["status"], "suggested")
        self.assertEqual(data["route_preview"]["stages"], ["daw-ask"])
        self.assertTrue(data["route_preview"]["constraints"]["read_only"])
        self.assertFalse(data["authorization_granted"])
        self.assertNotIn(prompt, str(data))
        self.assertEqual(list(self.root.iterdir()), [self.history])
        self.assertEqual(self.history.read_bytes(), b"")

    def test_jev_exact_destination_and_private_inputs(self):
        payload = result()
        payload["model"] = "jev-1.14.0"
        with mock.patch.dict(os.environ, TYPESAFE_API_KEY="hosted", LAYA_API_KEY="not-hosted"), \
             mock.patch.object(http.client, "HTTPSConnection") as https:
            client = https.return_value
            res = client.getresponse.return_value.__enter__.return_value
            res.status = 200
            res.read.return_value = json.dumps(payload).encode()
            data = self.invoke("--provider", "jev", "--text", "private prompt", "--timeout", "8")
            https.assert_called_once_with("api.typesafe.ai", timeout=8)
            method, path, body, headers = client.request.call_args.args
            self.assertEqual((method, path), ("POST", "/v1/systemone"))
            self.assertEqual(headers["Authorization"], "Bearer hosted")
            self.assertEqual(json.loads(body), dict(model="jev-latest", state="private prompt",
                                                   questions=decide.QUESTIONS))
            self.assertEqual(data["model"], "jev-1.14.0")
            self.assertNotIn("private prompt", str(data))
            self.assertNotIn("hosted", str(data))
            client.close.assert_called_once()

    def test_missing_key_never_sends(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(http.client, "HTTPSConnection") as client:
            data = self.invoke("--provider", "jev", "--text", "hello", code=2)
            self.assertEqual(data["error"], "jev_key_missing")
            client.assert_not_called()

    def test_no_redirect_retry_cloud_fallback_or_error_body_in_output(self):
        with mock.patch.object(http.client, "HTTPConnection") as local_http, \
             mock.patch.object(http.client, "HTTPSConnection") as https, \
             mock.patch.dict(os.environ, LAYA_API_KEY="local", TYPESAFE_API_KEY="hosted"):
            conn = local_http.return_value
            res = conn.getresponse.return_value.__enter__.return_value
            for status, raw in ((302, b"private"), (429, b"private"), (200, b'{"a":1,"a":1}'),
                                (200, b"\xff"), (200, b"X" * (decide.MAX_RESPONSE + 1)),
                                (200, b'{"answers":NaN}')):
                with self.subTest(status=status, size=len(raw)):
                    res.status = status
                    res.read.return_value = raw
                    out = self.invoke("--provider", "laya", "--text", "private", code=2)
                    self.assertIsNone(out["route_preview"])
                    self.assertNotIn("private", str(out))
                    conn.request.assert_called_once()
                    conn.reset_mock()
            conn.request.side_effect = TimeoutError("private")
            out = self.invoke("--provider", "laya", "--text", "private", code=2)
            self.assertEqual(out["error"], "provider_unavailable")
            self.assertNotIn("private", str(out))
            conn.request.assert_called_once()
            https.assert_not_called()

    def test_unknown_facts_and_artifact_gates_remain_blocking(self):
        response = result("feature", 0)
        data = self.simulated(response, code=1)
        self.assertEqual(data["route_preview"]["status"], "needs-input")
        data = self.simulated(response, "--risk", "low", "--workspace", "in-place",
                              "--requirements", "clear", code=1)
        self.assertEqual(data["route_preview"]["status"], "blocked")
        self.assertEqual(data["route_preview"]["stages"], [])
        self.assertIn("FLOW_GATE_MISSING_ARTIFACT", [b["code"] for b in data["route_preview"]["blockers"]])

    def test_ship_never_grants_permission(self):
        data = self.simulated(result("ship", 0), "--risk", "high")
        constraints = data["route_preview"]["constraints"]
        self.assertTrue(constraints["interactive_approval_required"])
        self.assertFalse(constraints["authorization_granted"])

    def test_review_signals_have_no_route(self):
        cases = [result("ask", 0), result("ship", 1), result("other"), result(read_only=.5),
                 result(clarity=.8), dict(result(), abstain=True)]
        for change in ({"abstain": True}, {"abstention": True}, {"route": "review"},
                       {"unbound": True}, {"low_confidence": True},
                       {"prediction_set": ["ask", "patch"]}, {"confidence": .1}):
            r = result()
            r["answers"]["intent"].update(change)
            cases.append(r)
        r = result()
        r["answers"]["intent"]["probabilities"].update(ask=.61, maintain=.39)
        cases.append(r)
        r = result()
        r["usage"]["truncated_questions"] = ["clarity"]
        cases.append(r)
        for i, case in enumerate(cases):
            with self.subTest(case=i):
                data = self.simulated(case, "--risk", "low", code=1)
                self.assertEqual(data["status"], "review")
                self.assertTrue(data["review_reasons"])
                self.assertIsNone(data["route_preview"])

    def test_unclear_score_cannot_silently_confirm_a_clear_change(self):
        out = self.simulated(result("patch", 0, 1.15), "--requirements", "clear",
                             "--risk", "low", "--workspace", "in-place", code=1)
        self.assertEqual(out["review_reasons"], ["clarity_conflict"])
        self.assertIsNone(out["route_preview"])

    def test_malformed_or_fabricated_answers_fail_closed(self):
        for field, value in (("confidence", True), ("choice", ["ask"]), ("choice", "delete"),
                             ("type", "score"), ("probabilities", {"ask": 1}),
                             ("confidence", float("nan")), ("confidence", -1)):
            r = result()
            r["answers"]["intent"][field] = value
            self.assertIsNone(self.simulated(r, code=2)["route_preview"])
        for value in (None, [], {}, {"answers": {}}, {"answers": 2}):
            self.assertEqual(self.simulated(value, code=2)["error"], "invalid_response")
        for field in ("clarity", "read_only"):
            r = result()
            r["answers"][field]["score" if field == "clarity" else "noul"] = 3
            self.assertIsNone(self.simulated(r, code=2)["route_preview"])

    def test_scope_and_correction_window_only_add_review(self):
        scope = self.simulated(result())["history"]["scope"]
        row = {"scope": scope, "predicted": "ask", "confirmed": "review"}
        self.history.write_text(json.dumps(row) + "\n", encoding="utf-8")
        opts = ("--history", str(self.history))
        data = self.simulated(result(), *opts, code=1)
        self.assertEqual(data["review_reasons"], ["recent_correction"])
        self.assertEqual(data["history"]["corrections"], 1)
        self.assertEqual(self.simulated(result(), *opts, "--model", "english")["history"]["reviewed"], 0)
        self.assertEqual(self.simulated(result("review"), *opts)["history"]["reviewed"], 0)
        with self.history.open("a", encoding="utf-8") as stream:
            for _ in range(5):
                stream.write(json.dumps(dict(row, confirmed="ask")) + "\n")
        data = self.simulated(result(), *opts)
        self.assertEqual(data["history"]["reviewed"], 5)
        self.assertEqual(data["history"]["corrections"], 0)
        self.assertIsNone(self.simulated(result("ask", 0), *opts, code=1)["route_preview"])

    def test_invalid_local_data_stops_before_inference(self):
        self.history.write_text('{"predicted":"ask","confirmed":"ask"}', encoding="utf-8")
        with mock.patch.object(decide, "predict") as call:
            for text in (" ", "a" * (decide.MAX_TEXT + 1)):
                self.invoke("--provider", "laya", "--text", text, code=2)
            self.invoke("--provider", "jev", "--text", "test", "--history", str(self.history), code=2)
            call.assert_not_called()

    def terminal(self, reply, *args, loaded=("multilingual",), installed=True):
        stream = io.StringIO(reply)
        stream.isatty = lambda: True
        err = io.StringIO()
        err.isatty = lambda: True
        inventory = dict(port=8100, installed=installed, cached=[], loaded=list(loaded))
        with mock.patch.object(sys, "stdin", stream), contextlib.redirect_stderr(err), \
             mock.patch.object(decide.local_models, "scan", return_value=inventory), \
             mock.patch.object(decide.local_models, "loaded_models", return_value=list(loaded)), \
             mock.patch.object(decide, "predict", return_value=result()) as call:
            data = self.invoke("--laya-port", "8100", *args)
        return data, err.getvalue(), call

    def test_one_local_model_requires_affirmative_reply(self):
        for reply in ("", "\n", "n\n", "tidak\n", "maybe\n", "yes please\n"):
            data, prompt, call = self.terminal(reply, "--text", "private")
            self.assertEqual(data["status"], "skipped")
            self.assertIsNone(data["provider"])
            self.assertIsNone(data["route_preview"])
            self.assertIn("multilingual", prompt)
            self.assertIn("127.0.0.1:8100", prompt)
            self.assertNotIn("private", prompt + str(data))
            call.assert_not_called()
        for reply in ("y", "Yes", "ya"):
            data, _, call = self.terminal(reply + "\n", "--text", "review")
            self.assertEqual(data["status"], "suggested")
            self.assertEqual(data["provider"], "laya")
            self.assertEqual(call.call_args.args[:4], ("laya", "multilingual", "review", 8100))

    def test_multiple_local_models_require_exact_selection_and_can_read_a_line(self):
        options = ("english", "multilingual")
        for reply in ("y\n", "0\n", "9\n", "-1\n", "\n"):
            data, prompt, call = self.terminal(reply, "--text", "hi", loaded=options)
            self.assertIn("english", prompt)
            self.assertIn("multilingual", prompt)
            self.assertEqual(data["status"], "skipped")
            call.assert_not_called()
        data, _, call = self.terminal("2\nA question\n", loaded=options)
        self.assertEqual(data["status"], "suggested")
        self.assertEqual(call.call_args.args[:3], ("laya", "multilingual", "A question"))

    def test_no_runtime_no_prompt_and_inactive_only_offers_help(self):
        data, prompt, call = self.terminal("y\n", loaded=(), installed=False)
        self.assertEqual(prompt, "")
        self.assertEqual(data["status"], "skipped")
        call.assert_not_called()
        data, prompt, call = self.terminal("ya\n", loaded=())
        self.assertIn("laya-serve", prompt)
        self.assertEqual(data["status"], "skipped")
        call.assert_not_called()

    def test_no_implicit_consent_or_scan_from_pipes(self):
        stream = io.StringIO("yes\nprivate")
        with mock.patch.object(sys, "stdin", stream), mock.patch.object(decide.local_models, "scan") as scan, \
             mock.patch.object(decide, "predict") as call:
            data = self.invoke("--text", "test")
            self.assertEqual(data["status"], "skipped")
            self.assertEqual(stream.tell(), 0)
            scan.assert_not_called()
            call.assert_not_called()

    def test_cancelled_prompts_never_send_data(self):
        with mock.patch.object(decide, "prompt", side_effect=KeyboardInterrupt):
            data, _, call = self.terminal("", "--text", "private")
            self.assertEqual(data["reason"], "cancelled")
            call.assert_not_called()
        data, _, call = self.terminal("ya\n\n")
        self.assertEqual(data["reason"], "cancelled")
        call.assert_not_called()

    def test_conflicting_modes_rejected_before_any_io(self):
        with mock.patch.object(decide.local_models, "scan") as scan, \
             mock.patch.object(decide.local_models, "loaded_models") as probe, \
             mock.patch.object(decide, "predict") as call:
            for args in (["--scan", "--provider", "jev"], ["--scan", "--text", "text"],
                         ["--scan", "--history", "history"], ["--local", "../name"],
                         ["--local", "english", "--model", "multilingual"],
                         ["--local", "english", "--provider", "jev"], ["--scan", "--laya-port", "0"]):
                with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()), \
                     self.assertRaises(SystemExit) as raised:
                    decide.main(args)
                self.assertEqual(raised.exception.code, 2)
            scan.assert_not_called()
            probe.assert_not_called()
            call.assert_not_called()

    def test_local_opt_in_checks_current_inventory_before_sending(self):
        with mock.patch.object(decide.local_models, "loaded_models", return_value=["english"]) as probe, \
             mock.patch.object(decide, "predict") as call:
            data = self.invoke("--local", "multilingual", "--text", "secret")
            self.assertEqual(data["status"], "skipped")
            probe.assert_called_once_with(8000)
            call.assert_not_called()

    def test_cli_scan_then_explicit_local_choice_with_real_http_and_no_keys(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def respond(self, payload):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                seen.append((self.path, self.headers.get("Authorization"), body))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(payload).encode())

            def do_GET(self):
                self.respond(dict(status="ok", loaded=["english", "multilingual"],
                                  revisions={"english": None, "multilingual": "private"}, device="cpu"))

            def do_POST(self):
                self.respond(result())

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                cmd = [sys.executable, str(CLI), "decide", "--laya-port", str(server.server_port)]
                env = dict(os.environ, TYPESAFE_API_KEY="hosted", LAYA_API_KEY="local-only",
                           HF_HUB_CACHE=str(self.root))
                scan = subprocess.run([*cmd, "--scan"], input=b"private", capture_output=True,
                                      env=env, cwd=self.root, timeout=20)
                self.assertEqual(scan.returncode, 0, scan.stderr)
                report = json.loads(scan.stdout)
                self.assertEqual(report["status"], "scanned")
                self.assertFalse(report["authorization_granted"])
                self.assertEqual(report["local"]["laya"]["loaded"], ["english", "multilingual"])
                self.assertNotIn(b"private", scan.stdout)
                self.assertEqual(seen, [("/health", None, b"")])
                answer = subprocess.run([*cmd, "--local", "english"], input=b"approved", capture_output=True,
                                        env=env, cwd=self.root, timeout=20)
                self.assertEqual(answer.returncode, 0, answer.stderr)
                self.assertEqual(json.loads(answer.stdout)["status"], "suggested")
            finally:
                server.shutdown()
                worker.join()
        self.assertEqual(len(seen), 3)
        self.assertEqual(seen[1], ("/health", None, b""))
        self.assertEqual(seen[2][:2], ("/v1/systemone", None))
        self.assertEqual(json.loads(seen[2][2]), dict(model="english", state="approved", questions=decide.QUESTIONS))
        self.assertEqual(list(self.root.iterdir()), [])
