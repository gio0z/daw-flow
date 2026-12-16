"""Local inventory never launches a model, reads weights or sends credentials."""
import http.client
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from scripts import local_models


class LocalModels(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.cache = Path(cache.name)
        env = mock.patch.dict(os.environ, HF_HUB_CACHE=cache.name,
                              LAYA_API_KEY="private", TYPESAFE_API_KEY="hosted")
        env.start()
        self.addCleanup(env.stop)

    def snapshot(self, repo, folder="", revision="a" * 40):
        p = self.cache / ("models--convaiinnovations--" + repo) / "snapshots" / revision / folder
        p.mkdir(parents=True, exist_ok=True)
        return p

    def test_bundled_and_standalone_weights_without_opening_them(self):
        for repo, folder in (("laya", ""), ("laya", "multilingual"),
                             ("laya-multilingual", ""), ("laya-typed-decisions", "")):
            p = self.snapshot(repo, folder)
            (p / "rl_agent_config.json").write_bytes(b"private")
            (p / "model.safetensors").write_bytes(b"private")
        with mock.patch.object(Path, "open", side_effect=AssertionError("unexpected read")):
            self.assertEqual(local_models.cached_models(), ["english", "multilingual", "typed-decisions"])

    def test_ignore_partial_unrelated_and_missing_snapshots(self):
        (self.snapshot("laya") / "model.safetensors").touch()
        (self.snapshot("laya", revision="b" * 40) / "rl_agent_config.json").touch()
        for name in ("rl_agent_config.json", "model.safetensors"):
            (self.snapshot("other") / name).touch()
        self.assertEqual(local_models.cached_models(), [])

    def test_runtime_and_launcher_independent_from_available_models(self):
        with mock.patch.object(local_models, "loaded_models", return_value=[]) as probe, \
             mock.patch.object(local_models.metadata, "distribution") as dist, \
             mock.patch.object(local_models.shutil, "which") as which:
            self.assertTrue(local_models.scan(8010)["installed"])
            dist.assert_called_with("laya")
            dist.side_effect = local_models.metadata.PackageNotFoundError
            which.return_value = "/private/laya-serve"
            self.assertTrue(local_models.scan(8010)["installed"])
            which.assert_called_with("laya-serve")
            which.return_value = None
            self.assertEqual(local_models.scan(8010), dict(port=8010, installed=False, cached=[], loaded=[]))
            probe.assert_called_with(8010)

    def test_only_anonymous_loopback_health_and_no_response_details(self):
        with mock.patch.object(http.client, "HTTPConnection") as local_http, \
             mock.patch.object(http.client, "HTTPSConnection") as https:
            conn = local_http.return_value
            res = conn.getresponse.return_value.__enter__.return_value
            res.status = 200
            res.read.return_value = json.dumps(dict(status="ok", loaded=["custom", "english"],
                                                   revisions={"custom": None, "english": "private"},
                                                   device="cpu")).encode()
            self.assertEqual(local_models.loaded_models(8181), ["custom", "english"])
            local_http.assert_called_once_with("127.0.0.1", 8181, timeout=1)
            conn.request.assert_called_once_with("GET", "/health")
            conn.close.assert_called_once()
            https.assert_not_called()

    def test_unknown_protected_corrupt_and_unavailable_services_offer_nothing(self):
        with mock.patch.object(http.client, "HTTPConnection") as local_http:
            conn = local_http.return_value
            res = conn.getresponse.return_value.__enter__.return_value
            records = [None, {"status": "ok"}, {"loaded": ["english"]},
                       dict(status="ok", loaded=["english"], revisions={}),
                       dict(status="ok", loaded=[], revisions={}),
                       dict(status="ok", loaded=["--help"], revisions={"--help": None}),
                       dict(status="ok", loaded=["\x1b[2J"], revisions={"\x1b[2J": None}),
                       dict(status="ok", loaded=[{}], revisions={})]
            for status, raw in ([(200, json.dumps(record).encode()) for record in records] +
                                [(200, b'{"loaded":[],"loaded":[]}'), (200, b"\xff"),
                                 (200, b" " * 65537), (401, b""), (302, b"")]):
                with self.subTest(status=status, size=len(raw)):
                    res.status = status
                    res.read.return_value = raw
                    self.assertEqual(local_models.loaded_models(8111), [])
                    conn.request.assert_called_once()
                    conn.reset_mock()
            conn.request.side_effect = TimeoutError
            self.assertEqual(local_models.loaded_models(8111), [])
            conn.request.assert_called_once()
