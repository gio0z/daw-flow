"""Cross-session completion, scope and scheduling regressions via fresh processes."""
import json
import subprocess
import sys

if __package__:
    from .test_run import _task, _manifest
    from .test_status import StatusTestBase, VALIDATOR_SCRIPT, _sha
else:
    from test_run import _task, _manifest
    from test_status import StatusTestBase, VALIDATOR_SCRIPT, _sha

RUNNER = VALIDATOR_SCRIPT.with_name("run.py")


class ProgressTests(StatusTestBase):
    def setUp(self):
        super().setUp()
        self.write_config()
        self.plan = self.new_plan("orders", ["T1", "T2", "T3", "T4"])

    def new_plan(self, name, ids):
        path = self.root / f"docs/daw/plans/{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        tasks = []
        for i, key in enumerate(ids):
            task = _task(key, target_files=[f"src/{key}.py"], autonomy="hitl" if i == 3 else "afk",
                         depends_on=[ids[i-1]] if i in (1, 2) else [])
            task["acceptance_criteria"] = ["AC-1"]
            tasks.append(task)
        path.write_text(_manifest(tasks, name), encoding="utf-8")
        return path

    def progress(self, accepted, **kwargs):
        file = self.root / "docs/daw/workflows/orders.md"
        file.parent.mkdir(parents=True, exist_ok=True)
        data = dict(schema_version=1, workflow_id="orders", plan_sha256=_sha(self.plan),
                    accepted=accepted, **kwargs)
        file.write_text("<!-- daw-progress -->\n```json\n" + json.dumps(data) + "\n```\n", encoding="utf-8")
        return file

    def status(self, *args, code=0):
        proc = subprocess.run([sys.executable, str(VALIDATOR_SCRIPT), "status", "--project-root",
                               str(self.root), "--format", "json", *args], capture_output=True, text=True)
        self.assertEqual(proc.returncode, code, proc.stderr or proc.stdout)
        return json.loads(proc.stdout)

    def test_resume_distinguishes_contract_parent_and_project(self):
        self.write_task("T1", complete=True)
        first = self.status()
        self.assertEqual(first["decision"]["action"], "review")
        feature = first["progress"]["features"][0]
        self.assertEqual(feature["tasks"][0]["state"], "needs_review")
        self.progress({"T1": feature["tasks"][0]["acceptance_key"]})
        data = self.status("--require-complete", code=1)
        self.assertEqual(data["recommended_route"], "resume")
        self.assertEqual(data["decision"]["task_id"], "T2")
        self.assertFalse(data["decision"]["authorization_granted"])
        self.assertEqual(data["progress"]["project"]["percent"], 25)
        self.assertEqual([t["state"] for t in data["progress"]["features"][0]["tasks"]],
                         ["accepted", "ready", "blocked", "requires_human"])
        cmd = [sys.executable, str(RUNNER), "next", "--resume", "--project-root", str(self.root),
               "--plan", str(self.plan), "--format", "json"]
        restored = json.loads(subprocess.check_output(cmd))
        self.assertEqual(restored["accepted"], ["T1"])
        self.assertEqual(restored["next_task_id"], "T2")
        self.assertNotEqual(subprocess.run(cmd + ["--accepted", "T2"], capture_output=True).returncode, 0)
        self.write_task("T2", complete=False)
        self.assertEqual(self.status()["progress"]["features"][0]["tasks"][1]["state"], "in_progress")
        (self.root / "src/T1.py").write_text("drift", encoding="utf-8")
        stale = self.status(code=1)
        self.assertEqual(stale["decision"]["action"], "verify")
        self.assertEqual(stale["progress"]["project"]["accepted"], 0)

    def test_resume_keeps_all_twenty_tasks_visible_across_sessions(self):
        tasks = []
        for n in range(1, 21):
            tid = f"T{n:02}"
            task = _task(tid, target_files=[f"src/{tid}.py"],
                         autonomy="hitl" if n == 20 else "afk",
                         depends_on=["T15"] if n in (18, 19) else [],
                         verification_command=f'"{sys.executable}" -c pass')
            task["acceptance_criteria"] = ["AC-1"]
            tasks.append(task)
        self.plan.write_text(_manifest(tasks, "orders"), encoding="utf-8")
        for task in tasks[:12]:
            self.write_task(task["task_id"], complete=True)
        rows = self.status()["progress"]["features"][0]["tasks"]
        self.progress({t["task_id"]: t["acceptance_key"] for t in rows[:12]})
        for task in tasks[12:14]:
            subprocess.check_output([sys.executable, str(RUNNER), "verify", "--project-root", str(self.root),
                                     "--plan", str(self.plan), "--task", task["task_id"], "--format", "json"])
        data = self.status("--require-complete", code=1)
        project = data["progress"]["project"]
        self.assertEqual(project["counts"], {"accepted": 12, "unverified": 2, "ready": 3,
                                             "blocked": 2, "requires_human": 1})
        self.assertEqual((project["percent"], project["remaining"]), (60, 8))
        self.assertFalse(data["completion"]["eligible"])
        self.assertEqual((data["decision"]["action"], data["decision"]["task_id"]), ("verify", "T13"))

    def test_completed_feature_does_not_close_other_feature(self):
        self.new_plan("orders", ["T1"])
        self.new_plan("users", ["B"])
        self.write_task("T1", complete=True)
        key = self.status()["progress"]["features"][0]["tasks"][0]["acceptance_key"]
        self.progress({"T1": key})
        data = self.status("--require-complete", "--workflow", "orders")
        self.assertEqual(data["progress"]["project"]["state"], "open")
        self.assertEqual(data["progress"]["features"][0]["state"], "complete")
        self.status("--require-complete", code=1)
        (self.root / "docs/daw/plans/users.md").unlink()
        self.assertEqual(self.status("--require-complete")["progress"]["project"]["percent"], 100)
        self.plan.write_text(self.plan.read_text() + "\nChange\n", encoding="utf-8")
        self.assertEqual(self.status(code=1)["decision"]["action"], "reconcile")

    def test_unknown_and_orphan_never_complete(self):
        self.plan.unlink()
        self.assertEqual(self.status("--require-complete", code=1)["progress"]["project"]["state"], "unknown")
        self.write_task("orphan", complete=False)
        self.assertEqual(self.status()["decision"]["action"], "reconcile")
        self.status("--require-complete", "--workflow", "absent", code=1)

    def test_duplicate_ids_do_not_share_evidence(self):
        self.new_plan("users", ["T1"])
        self.assertEqual(self.status(code=1)["decision"]["action"], "reconcile")

    def test_forged_or_partial_progress_cannot_skip(self):
        self.progress({"T1": "0" * 64})
        self.assertEqual(self.status(code=1)["progress"]["project"]["accepted"], 0)
        self.progress({}, active=["T1"], blocked={"T1": "conflict"})
        self.status(code=1)
        self.progress({}, active=["T2"])
        self.status(code=1)
        self.progress({}, active=["T4"])
        self.status(code=1)

    def test_blocked_work_does_not_hide_independent_work(self):
        self.progress({}, blocked={"T1": "Needs sample"})
        self.new_plan("users", ["B"])
        self.assertEqual(self.status()["decision"]["task_id"], "B")
        self.status("--require-complete", code=1)

    def test_contract_must_cover_target_and_acceptance(self):
        self.write_task("T1", complete=True)
        self.plan.write_text(self.plan.read_text().replace("AC-1", "AC-2"), encoding="utf-8")
        self.assertEqual(self.status(code=1)["decision"]["action"], "reconcile")

    def test_reject_drift_broken_manifest_and_unsafe_sources(self):
        body = self.plan.read_text()
        for text in ["<!-- daw-task-manifest -->", "<!-- daw-task-sources: ../escape -->\n"+body,
                     body.replace('"T1"', '"../escape"'), body.replace('"T1"', '[]', 1)]:
            with self.subTest(text=text[:40]):
                self.plan.write_text(text, encoding="utf-8")
                self.assertEqual(self.status(code=1)["decision"]["action"], "reconcile")

    def test_no_mutation_by_status(self):
        snapshot = lambda: {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        self.assertEqual(self.status(), self.status())
        self.assertEqual(before, snapshot())

    def test_adaptation_real_runner_failure_recovery_and_expiry(self):
        tasks = [_task("A"), _task("B", verification_command=f'"{sys.executable}" check.py'),
                 _task("C", autonomy="hitl"), _task("D", depends_on=["B"])]
        self.plan.write_text(_manifest(tasks, "orders"), encoding="utf-8")
        def run(verb, *args, code=0):
            res = subprocess.run([sys.executable, str(RUNNER), verb, "--project-root", str(self.root),
                                 "--plan", str(self.plan), "--format", "json", *args],
                                 capture_output=True, text=True)
            self.assertEqual(res.returncode, code, res.stderr or res.stdout)
            return json.loads(res.stdout)
        self.assertEqual(run("next")["next_task_id"], "A")
        script = self.root / "check.py"
        script.write_text("raise SystemExit(1)", encoding="utf-8")
        for i in range(2):
            run("verify", "--task", "B", code=1)
        self.assertEqual(run("next")["next_task_id"], "B")
        run("context", "--task", "B", "--out", "context.md")
        self.assertIn("consecutive failed checks", (self.root / "context.md").read_text(encoding="utf-8"))
        decision = self.status()["decision"]
        self.assertEqual((decision["action"], decision["task_id"]), ("debug", "B"))
        self.assertEqual(decision["failure_streak"], 2)
        script.write_text("pass", encoding="utf-8")
        run("verify", "--task", "B")
        self.assertEqual(run("next")["next_task_id"], "A")
        self.assertEqual(self.status()["progress"]["project"]["accepted"], 0)
        # A fresh session can now suggest diagnosis on a single failure.
        for exit_code in (1, 1, 1, 0, 1):
            script.write_text(f"raise SystemExit({exit_code})", encoding="utf-8")
            run("verify", "--task", "B", code=exit_code)
        learned = run("next", "--resume")["decision"]
        self.assertEqual((learned["failure_streak"], learned["diagnose_after"]), (1, 1))
        self.assertEqual(learned["action"], "debug")
        self.assertFalse(learned["authorization_granted"])
        self.plan.write_text(_manifest([_task("A"), _task("B")], "orders"), encoding="utf-8")
        self.assertEqual(run("next")["next_task_id"], "A")

    def test_recovery_estimate_only_tightens_diagnosis(self):
        from scripts.check_decision import recovery
        samples = [(5, 1), (4, 0), (3, 1), (2, 1), (1, 1)]
        learned = recovery(samples)
        self.assertEqual(learned["failure_streak"], 1)
        self.assertEqual(learned["recovery_observations"], 3)
        self.assertEqual(learned["recovery_estimate"], 0.4)
        self.assertEqual(learned["strategy"], "diagnose")
        self.assertEqual(recovery(samples[:3])["strategy"], "continue")
        self.assertEqual(recovery([(6, 0), *samples])["strategy"], "continue")
        self.assertEqual(recovery([(7, 1), (6, 1), (5, 0), (4, 1), (3, 0), (2, 1)])["strategy"], "diagnose")
        self.assertIsNone(recovery([])["recovery_estimate"])

    def test_incomplete_inventory_and_human_only_work(self):
        self.plan.write_text(_manifest([_task("H", autonomy="hitl")], "orders"), encoding="utf-8")
        self.assertEqual(self.status()["decision"]["action"], "decide")
        self.progress({}, blocked={"H": "Waiting on data"})
        self.assertEqual(self.status()["decision"]["action"], "blocked")
        (self.plan.parent / "legacy.md").write_text("# Old plan", encoding="utf-8")
        status = self.status("--require-complete", code=1)
        self.assertEqual(status["progress"]["project"]["state"], "unknown")
        self.assertIn("plan_untracked", [f["code"] for f in status["findings"]])

    def test_duplicate_workflow_and_orphan_proof(self):
        self.new_plan("second", ["Z"]).write_text(_manifest([_task("Z")], "orders"), encoding="utf-8")
        self.assertEqual(self.status(code=1)["decision"]["action"], "reconcile")
        (self.plan.parent / "second.md").unlink()
        self.write_task("Z", complete=True)
        self.assertEqual(self.status()["progress"]["unmapped_contracts"], ["Z"])

    def test_changed_parent_invalidates_accepted_descendant(self):
        self.new_plan("orders", ["T1", "T2"])
        keys = {}
        for tid in ["T1", "T2"]:
            self.write_task(tid, complete=True)
            rows = self.status()["progress"]["features"][0]["tasks"]
            keys[tid] = next(t["acceptance_key"] for t in rows if t["task_id"] == tid)
            self.progress(keys)
        self.status("--require-complete")
        contract = self.root / "docs/daw/evidence/T1/contract.json"
        contract.write_text(contract.read_text().replace("Change module.", "Recheck module."), encoding="utf-8")
        data = self.status(code=1)
        self.assertEqual(data["progress"]["project"]["accepted"], 0)
        keys["T1"] = data["progress"]["features"][0]["tasks"][0]["acceptance_key"]
        self.progress(keys)
        self.assertEqual(self.status(code=1)["progress"]["project"]["accepted"], 1)
