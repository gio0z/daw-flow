import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ProductTests(unittest.TestCase):
    def profile(self, product, *caps):
        args = [sys.executable, str(ROOT / "scripts/daw.py"), "profile", product]
        for cap in caps:
            args.extend(["--has", cap])
        return json.loads(subprocess.check_output(args))

    def test_profile_scope(self):
        self.assertEqual(len(self.profile("application")["candidates"]), 6)
        self.assertEqual(set(self.profile("landing-page")["candidates"]), {"blueprint", "ui-ux"})
        self.assertNotIn("ui-ux", self.profile("utility")["candidates"])
        self.assertIn("techstack", self.profile("website")["candidates"])
        self.assertIn("erd", self.profile("website", "persistence")["candidates"])
        self.assertIn("security", self.profile("landing-page", "form")["candidates"])

    def test_section_ownership_and_trigger_deduplication(self):
        flags = ["analytics", "copy", "public-search", "integration"]
        result = self.profile("website", *flags)
        self.assertEqual(result, self.profile("website", *reversed(flags), "copy"))
        self.assertEqual(len(result["sections"]), 4)
        for item in result["sections"]:
            self.assertIn(item["owner"], result["candidates"])
            self.assertIn("**Acceptance**", (ROOT / item["template"]).read_text(encoding="utf-8"))
