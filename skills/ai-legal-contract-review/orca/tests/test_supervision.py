"""Run the supervision CLI on isolated, fictional matters. Never contact Orca."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


KIT = Path(__file__).resolve().parents[1]
SOURCE = "inputs/terms.txt"
QUOTE = "Transfer disables the old account"
CLAUSE = (QUOTE + ". One account stays active. One fee applies per active account. "
          "Notice by email.")
REF = dict(file=SOURCE, anchor="L1", quote=CLAUSE)
EDGES = [["B", "A"], ["C", "B"]]
ANSWERS = dict(A="Both accounts continue.", B="One active account.",
               C="One fee due.", D="Notice by email.")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def rating(state="pass", **changes):
    row = dict(state=state, reason="Checked the transfer provision.", refs=[REF],
               effect="Number of active accounts and fees.")
    if state == "return":
        row.update(defect="wrong_rule",keep="Keep the notice terms.", action="Correct the account count.",
                   criterion="Address deactivation on transfer.")
    row.update(changes)
    return row


def fix(text=QUOTE):
    return dict(text=text, refs=[REF], reason="The old account is disabled.")


class Supervision(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "supervision fixture"
        for name in ("tools", "prompts", "verification"):
            shutil.copytree(KIT / name, self.root / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("legal.py", "workflow.json", "examples/brief.md"):
            (self.root / name).parent.mkdir(exist_ok=True)
            shutil.copyfile(KIT / name, self.root / name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.c = self.root / "matters/sample"
        self.cli("init", "contract")
        (self.c / "brief.md").write_text(
            "A. What happens on transfer?\nB. How many accounts remain active?\n"
            "C. How many fees are due?\nD. How is notice given?\n", encoding="utf-8")
        (self.c / SOURCE).write_text(CLAUSE + "\n", encoding="utf-8")
        self.snapshot = self.cli("freeze")["snapshot"]
        self.plan = self.request(self.cli(), "G1", "plan")
        self.criteria = {k: dict(criterion="Check " + v["question"], sources=[SOURCE])
                         for k, v in self.plan["items"].items()}

    def cli(self, op="supervise", *args, code=0):
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", "legal.py", op,
                                 "sample", *args], cwd=self.root, capture_output=True,
                                env=dict(os.environ, PATH=str(self.bin)), encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, code, (op, result.stdout, result.stderr))
        if code == 2:
            self.assertIn("Stopped:", result.stderr)
            return result.stderr
        return json.loads(result.stdout)

    def request(self, status, job, phase, keys="ABCD"):
        self.assertFalse(status["ready"])
        self.assertFalse(status["legal_approval"])
        self.assertEqual((status["job"], status["state"]), (job, phase))
        req = read(self.c / status["request"])
        self.assertEqual((req["job"], req["phase"]), (job, phase))
        self.assertEqual(set(req["items"]), set(keys))
        return req

    def submit(self, req, rows=None, *, code=0, **fields):
        if rows is None:
            rows = {k: rating() for k in req["items"]}
        payload = dict(req["format"], reader="session-" + req["job"], items=rows)
        payload.update(fields)
        write(self.c / req["output"], payload)
        return self.cli(code=code)

    def evidence(self):
        self.assertNotIn("reports/primary.json", self.plan["sources"])
        self.assertEqual(self.submit(self.plan, self.criteria, edges=EDGES)["next"], "await_join")
        for role, mode in (("reviewer", "host"), ("primary", "manual")):
            row = dict(reader=role + "-session", role=role, snapshot=self.snapshot,
                       coverage=SOURCE, answer=QUOTE, issues={})
            write(self.c / f"reports/{role}.json", row)
            self.cli("seal", role, "--mode", mode)
        self.cli("join")
        return self.request(self.cli(), "G2", "evidence")

    def final(self):
        self.assertEqual(self.submit(self.evidence())["next"], "await_answers")
        template = read(self.c / "control/answers-template.json")
        self.assertEqual(set(template), set(ANSWERS))
        write(self.c / "out/answers.json", ANSWERS)
        return self.request(self.cli(), "G3", "final")

    def returned(self, keys="A"):
        req = self.final()
        rows = {k: rating("return" if k in keys else "pass") for k in req["items"]}
        status = self.submit(req, rows)
        self.assertEqual(len(status["reminders"]), 1)
        self.assertEqual(set(status["reminders"][0]["ids"]), set(keys))
        self.assertEqual(status["reminders"][0]["owner"], "repair")
        return self.request(status, "G4", "repair", keys)

    def test_plan_cannot_remove_replace_or_invent_a_source_for_a_question(self):
        incomplete = {k: self.criteria[k] for k in "ABC"}
        self.submit(self.plan, incomplete, remaining=["D"], boundary="First three.", code=2)
        extra = dict(criterion="Check a linked clause.", question="What else applies?",
                     source="terms.txt L1", effect="Account count", sources=[SOURCE])
        self.submit(self.plan, self.criteria, add={"A": extra}, code=2)
        for edges in ([["A", "B"], ["B", "A"]], [["A", "outside"]]):
            self.submit(self.plan, self.criteria, edges=edges, code=2)
        for source in ("", ".", "inputs/absent.txt", "inputs/../brief.md", "reports/primary.json"):
            bad = dict(self.criteria, A=dict(self.criteria["A"], sources=[source]))
            self.submit(self.plan, bad, code=2)
        result = self.submit(self.plan, self.criteria, add={"linked": extra}, edges=[["A", "linked"]])
        self.assertEqual(result["mandatory"], 5)
        self.assertEqual(result["next"], "await_join")

    def test_repair_then_independent_verification_of_transitive_dependents(self):
        repair = self.returned()
        self.assertEqual(repair["answers"], {"A": ANSWERS["A"]})
        self.submit(repair, {"A": fix(ANSWERS["A"])}, code=2)
        self.submit(repair, {"A": fix(), "D": fix()}, code=2)
        status = self.submit(repair, {"A": fix()})
        self.assertEqual(set(status["affected"]), set("ABC"))
        verify = self.request(status, "G5", "verify", "ABC")
        self.assertEqual(verify["answers"], dict(A=QUOTE, B=ANSWERS["B"], C=ANSWERS["C"]))
        self.assertFalse((self.c / "out/opinion.md").exists())
        self.submit(verify, reader=" SESSION-g4 ", code=2)
        self.submit(verify, {"A": rating()}, code=2)
        result = self.submit(verify)
        self.assertTrue(result["ready"])
        self.assertTrue(result["delivery_checked"])
        self.assertFalse(result["legal_approval"])
        self.assertEqual(result["jobs"], ["G1", "G2", "G3", "G4", "G5"])
        self.assertEqual(result["reminders"], [])
        path = self.c / result["opinion"]
        body = path.read_text(encoding="utf-8")
        self.assertNotIn(ANSWERS["A"], body)
        for answer in (QUOTE, ANSWERS["B"], ANSWERS["C"], ANSWERS["D"]):
            self.assertEqual(body.count(answer), 1)
        self.assertEqual(self.cli()["jobs"], result["jobs"])
        path.write_text("Different decision", encoding="utf-8")
        self.cli("status", code=2)

    def test_second_return_stops_instead_of_reopening_the_case(self):
        verify = self.request(self.submit(self.returned(), {"A": fix()}), "G5", "verify", "ABC")
        rows = dict(A=rating("return"), B=rating(), C=rating())
        for result in (self.submit(verify, rows), self.cli()):
            self.assertEqual(result["next"], "escalated")
            self.assertFalse(result["ready"])
            self.assertEqual(result["reminders"][0]["owner"], "human")
        self.assertFalse((self.c / "control/G6.json").exists())
        self.assertFalse((self.c / "out/opinion.md").exists())

    def test_partial_evidence_handoff_is_exact_and_preserves_completed_work(self):
        req = self.evidence()
        rows = {k: rating() for k in "ABC"}
        stop = "Checked transfer and fees. Check notice next."
        self.submit(req, rows, remaining=["D"], code=2)
        for remaining in ([], ["A"], ["D", "D"], "D"):
            with self.subTest(remaining=remaining):
                self.submit(req, rows, boundary=stop, remaining=remaining, code=2)
        status = self.submit(req, rows, boundary=stop, remaining=["D"])
        tail = self.request(status, "G3", "evidence", "D")
        self.assertEqual(tail["boundary"], stop)
        self.assertEqual(set(tail["completed"]), set(rows))
        self.assertEqual(tail["prior_results"], rows)
        self.submit(tail, {"A": rating()}, code=2)
        self.submit(tail, reader="session-G2", code=2)
        self.assertEqual(self.submit(tail)["next"], "await_answers")
        self.assertEqual(self.cli("status")["guard"]["evidence"], {**rows, "D": rating()})

    def test_partial_repair_passes_only_unfinished_tickets(self):
        req = self.returned("AB")
        status = self.submit(req, {"A": fix()}, remaining=["B"], boundary="Check the account count.")
        self.assertTrue((self.c / "control/tickets_G3.json").exists())
        self.assertFalse((self.c / "control/tickets_G4.json").exists())
        tail = self.request(status, "G5", "repair", "B")
        self.assertEqual(set(tail["tickets"]), {"B"})
        self.assertEqual(set(tail["answers"]), {"B"})
        self.assertEqual(tail["prior_results"], {"A": fix()})
        status = self.submit(tail, {"B": fix("A single account remains.")})
        verify = self.request(status, "G6", "verify", "ABC")
        self.assertEqual(verify["answers"]["A"], QUOTE)
        self.assertEqual(verify["answers"]["B"], "A single account remains.")

    def test_reused_identity_and_self_attestation_rejected(self):
        req = self.evidence()
        evidence = self.c / "host/evidence.json"
        write(evidence, dict(read(evidence), owner="attester"))
        for reader in ("unique-session-id", "ＰＲＩＭＡＲＹ-session", "reviewer-SESSION",
                       " Session-G1 ", "ATTESTER"):
            with self.subTest(reader=reader):
                self.submit(req, reader=reader, code=2)
        self.submit(req)
        write(evidence, dict(read(evidence), owner=" SESSION-g2 "))
        self.cli("pin", code=2)
        write(evidence, dict(read(evidence), owner="attester"))
        self.assertFalse(self.cli("pin")["legal_approval"])

    def test_wrong_versions_unverifiable_quotes_and_incomplete_tickets(self):
        req = self.evidence()
        for field in ("job", "snapshot", "target"):
            self.submit(req, code=2, **{field: "wrong"})
        for ref in (dict(REF, quote="not in the file"), dict(REF, quote="account"),
                    dict(REF, anchor="L9"), dict(REF, file="."), dict(REF, file="reports/primary.json")):
            with self.subTest(ref=ref):
                self.submit(req, {k: rating(refs=[ref]) for k in req["items"]}, code=2)
        self.submit(req, {k: rating(refs=[]) for k in req["items"]}, code=2)
        self.submit(req, {k: rating("return", defect="more_detail") for k in req["items"]}, code=2)
        self.submit(req, {k: rating("return", action="") for k in req["items"]}, code=2)
        self.assertEqual(self.submit(req)["next"], "await_answers")

    def test_bound_files_and_candidate_cannot_change(self):
        self.final()
        for name in ("control/G3.json", "reports/G2.json", "out/answers.json", "resolution.json"):
            with self.subTest(name=name):
                path = self.c / name
                old = path.read_bytes()
                path.write_bytes(old + b" ")
                self.cli(code=2)
                path.write_bytes(old)
        self.assertEqual(self.cli()["job"], "G3")

    def test_missing_and_conflict_do_not_trigger_unproductive_repair(self):
        req = self.final()
        status = self.submit(req, dict(A=rating("missing", refs=[]), B=rating("conflict"),
                                       C=rating(), D=rating()))
        self.assertTrue(status["writing_complete"])
        self.assertFalse(status["ready"])
        self.assertFalse(status["legal_approval"])
        self.assertEqual(status["pending"], {"A": "missing", "B": "conflict"})
        self.assertEqual(status["reminders"], [])
        self.assertFalse((self.c / "control/G4.json").exists())

    def test_rejected_draft_waits_for_real_change_then_stops_after_recheck(self):
        evidence = self.evidence()
        draft = self.c / "draft/proposal.txt"
        draft.write_text("Two accounts", encoding="utf-8")
        action = self.request(self.submit(evidence), "G3", "action")
        rows = {k: rating("return") for k in action["items"]}
        self.assertEqual(self.submit(action, rows)["next"], "revise_actions")
        self.assertEqual(self.cli()["next"], "revise_actions")
        draft.write_text("Three accounts", encoding="utf-8")
        recheck = self.request(self.cli(), "G4", "recheck")
        self.assertEqual(self.submit(recheck, rows)["next"], "escalated")
        self.assertFalse((self.c / "control/G5.json").exists())

    def test_repeated_dispatch_only_starts_one_worker(self):
        # The subprocess PATH contains only this local transport double.
        executable = self.bin / "orca"
        executable.write_text("""#!/bin/sh
echo "$2" >> calls
case "$2" in
  run-create) echo '{"ok":true,"result":{"run":{"id":"R1"}}}' ;;
  task-create) echo '{"ok":true,"result":{"task":{"id":"T1"}}}' ;;
  worker-start) echo '{"ok":true,"result":{"taskId":"T1","dispatchId":"D1","state":"running"}}' ;;
  task-list) echo '{"ok":true,"result":{"tasks":[{"id":"T1","dispatchId":"D1","status":"completed"}]}}' ;;
  *) exit 1 ;;
esac
""", encoding="utf-8")
        executable.chmod(0o700)
        launch = ("supervise", "--run", "--provider-approved")
        self.cli("supervise", "--run", code=2)
        budget = self.cli(*launch)
        self.assertEqual(budget["next"], "need_budget")
        self.assertFalse((self.root / "calls").exists())
        write(self.c / budget["budget_path"], read(KIT / "examples/relay_budget.json"))
        self.assertEqual(self.cli(*launch)["next"], "wait")
        self.assertEqual(self.cli(*launch)["next"], "wait")
        self.assertEqual(self.submit(self.plan, self.criteria, edges=EDGES)["next"], "await_join")
        history = self.cli("status")["guard"]["history"]
        self.assertEqual(history[0]["receipt"]["dispatch"], "D1")
        self.assertEqual((self.root / "calls").read_text().splitlines(),
                         ["run-create", "task-create", "worker-start", "task-list"])


if __name__ == "__main__":
    unittest.main()
