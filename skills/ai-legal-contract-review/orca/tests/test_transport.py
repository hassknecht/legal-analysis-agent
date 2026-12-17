"""Simulate the CLI at the process boundary. No agent or external service is used."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / "tools" / "orca_transport.py"
module = importlib.util.spec_from_file_location("orca_transport", path)
transport = importlib.util.module_from_spec(module)
module.loader.exec_module(transport)


class TransportTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.folder = Path(td.name)
        self.calls = []
        self.rows = []
        self.worker = {"taskId": "task_1", "dispatchId": "dispatch_1", "outcome": "succeeded"}
        self.start = {}
        self.failure = None
        mock = patch.object(transport.subprocess, "run", side_effect=self.fake_cli)
        mock.start()
        self.addCleanup(mock.stop)

    def fake_cli(self, cmd, **options):
        self.assertEqual(cmd[:2], ["orca", "orchestration"])
        self.assertEqual(cmd[3:5], ["--environment", "local"])
        self.assertEqual(cmd[-2:], ["--full", "--json"])
        self.assertFalse(set(cmd) & {"--model", "--yolo", "--effort", "--force"})
        self.assertFalse(options.get("shell"))
        op = cmd[2]
        self.calls.append(op)
        arg = lambda name: cmd[cmd.index(name) + 1]
        if op in ("run-create", "task-create", "worker-start"):
            self.assertTrue((self.folder / "receipt.json").is_file())
        if op == "run-create":
            body = {"run": {"id": "run_1"}}
        elif op == "worker-show":
            self.assertEqual(arg("--dispatch"), "dispatch_1")
            body = {"dispatch": self.worker}
        else:
            self.assertEqual(arg("--run"), "run_1")
            if op == "task-create":
                self.assertEqual(arg("--spec"), "sample input")
                n = len(self.rows) + 1
                row = {"id": f"task_{n}", "status": "completed", "run_id": "run_1",
                       "dispatch_id": f"dispatch_{n}"}
                self.rows.append(row)
                body = {"task": row}
            elif op == "worker-start":
                self.assertEqual(arg("--worktree"), "current")
                self.assertEqual(arg("--task"), self.rows[-1]["id"])
                if self.failure == "timeout":
                    raise subprocess.TimeoutExpired("fake", 0)
                if self.failure == "bad":
                    return subprocess.CompletedProcess(cmd, 1, "incomplete")
                body = {"taskId": arg("--task"), "state": "running",
                        "dispatchId": self.rows[-1]["dispatch_id"],
                        "launch": {"effective": {"agent": arg("--agent"), "model": "fixture"}}}
                body.update(self.start)
            else:
                self.assertEqual(op, "task-list")
                body = {"tasks": self.rows}
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"ok": True, "result": body}))

    def send(self, job="primary"):
        return transport.dispatch(self.folder, job, spec="sample input")

    def check(self):
        return transport.verify(self.folder, "primary")

    def test_single_run_preserves_effective_launch_and_checks_again(self):
        self.assertEqual(transport.inspect_run(self.folder)["remote"], {})
        first = self.send()
        self.assertEqual(first["effective"], {"agent": "gemini", "model": "fixture"})
        self.assertEqual(self.check()["status"], "completed")
        second = transport.dispatch(self.folder, "law-EU", "codex", "sample input")
        self.assertEqual(first["run"], second["run"])
        self.assertNotEqual(first["dispatch"], second["dispatch"])
        self.assertEqual(self.calls.count("run-create"), 1)
        self.assertEqual(transport.inspect_run(self.folder)["remote"]["task_2"], "completed")
        self.assertNotIn("sample input", (self.folder / "receipt.json").read_text())
        self.rows[0]["status"] = "failed"
        with self.assertRaises(ValueError):
            self.check()
        with self.assertRaises(ValueError):
            self.send()

    def test_refuse_missing_incomplete_or_conflicting_ids(self):
        self.send()
        orig = self.rows[0]
        for delta in ({"dispatch_id": "other"}, {"id": "other"}, {"taskId": "other"},
                      {"run_id": "other"}, {"status": "dispatched"}, {"status": "blocked"}):
            self.rows[0] = {**orig, **delta}
            with self.assertRaises(ValueError):
                self.check()
        self.rows = [orig, orig]
        with self.assertRaises(ValueError):
            self.check()
        self.assertNotIn("worker-show", self.calls)

    def test_missing_dispatch_requires_direct_success(self):
        self.send()
        self.rows[0]["dispatch_id"] = None
        self.assertEqual(self.check()["verified_by"], "task-list+worker-show")
        orig = self.worker
        for change in ({"taskId": None}, {"dispatchId": "different"}, {"outcome": None},
                       {"outcome": "failed"}, {"runId": "other"}):
            self.worker = {**orig, **change}
            with self.assertRaises(ValueError):
                self.check()

    def test_unknown_launch_never_retries(self):
        self.failure = "timeout"
        for job in ("primary", "primary", "law"):
            with self.assertRaises(ValueError):
                self.send(job)
        self.assertEqual(self.calls.count("worker-start"), 1)
        with self.assertRaises(ValueError):
            self.check()

    def test_malformed_receipt_cannot_be_retried(self):
        self.failure = "bad"
        for _ in range(2):
            with self.assertRaises(ValueError):
                self.send()
        self.assertEqual(self.calls.count("worker-start"), 1)

    def test_start_mismatch_never_accepted(self):
        self.start["taskId"] = "other"
        with self.assertRaises(ValueError):
            self.send()
        with self.assertRaises(ValueError):
            self.check()
        with self.assertRaises(ValueError):
            self.send()

    def test_validation_before_any_request(self):
        for args in (("primary", "--model", "a"), ("../task", "codex", "b"),
                     ("primary", "gemini", " ")):
            with self.assertRaises(ValueError):
                transport.dispatch(self.folder, *args)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
