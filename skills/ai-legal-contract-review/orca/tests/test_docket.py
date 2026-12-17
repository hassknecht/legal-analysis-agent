"""Exercise the CLI with fictional dossiers. Only a real Lean installation may pass."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tools import decision, grounds

KIT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


class Docket(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name) / "test workspace"
        self.root.mkdir()
        for name in ("legal.py", "workflow.json", "examples/brief.md",
                     "tools/decision.py", "tools/scan_text.py", "tools/orca_transport.py"):
            (self.root / name).parent.mkdir(exist_ok=True)
            shutil.copyfile(KIT / name, self.root / name)
        shutil.copytree(KIT / "prompts", self.root / "prompts")
        shutil.copytree(KIT / "verification", self.root / "verification")
        for tool in (KIT / "tools").glob("*.py"):
            shutil.copyfile(tool,self.root / "tools" / tool.name)
        if (KIT / "lean-toolchain").exists():
            shutil.copyfile(KIT / "lean-toolchain", self.root / "lean-toolchain")
        self.case = "sample"

    @property
    def c(self):
        return self.root / "matters" / self.case

    def cli(self, op, *args, code=0, use_lean=False):
        # Keep the negative cases deterministic, even on a developer workstation.
        env = os.environ.copy()
        if not use_lean:
            env["PATH"] = str(self.root / "empty")
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", "legal.py", op,
                            self.case, *args], cwd=self.root, capture_output=True,
                           encoding="utf-8", env=env, timeout=100)
        self.assertEqual(p.returncode, code, (op, p.stdout, p.stderr))
        if code == 2 or op == "spec":
            return p.stdout + p.stderr
        return json.loads(p.stdout)

    def start(self, route="contract", *options):
        self.cli("init", route, *options)
        (self.c / "brief.md").write_text("Review the fictional transfer rule.")
        (self.c / "inputs/term.txt").write_text("The old account is disabled on transfer.")

    def report(self, role, *, reader=None, empty=False):
        row = dict(question="Does a transfer grant another account?",
                   source="term.txt, paragraph 1", effect="Possible additional account")
        data = dict(snapshot=read(self.c / "control/state.json")["snapshot"],
                    reader=reader or role + "-session", role=role, answer="Test finding",
                    coverage="term.txt, paragraph 1", issues={} if empty else {"move": row})
        write(self.c / ("reports/" + role + ".json"), data)

    def prepare(self, route="contract", *options, empty=False):
        self.start(route, *options)
        self.cli("freeze")
        for role, mode in (("reviewer", "host"), ("primary", "manual")):
            self.report(role, empty=empty)
            self.cli("seal", role, "--mode", mode)
        self.cli("join")
        self.res = self.c / "resolution.json"
        self.evidence = self.c / "host/evidence.json"
        self.opinion = read(self.res)
        self.host = read(self.evidence)
        self.host.update(owner="evidence-owner", full_text_checked=True,
                         scope_checked=True, decisions_checked=True)
        for row in self.opinion["stages"]:
            row["text"] = "Test assessment of " + row["stage"]
        self.opinion["conclusion"] = "positive"
        for n, (key, issue) in enumerate(self.opinion["issues"].items()):
            issue.update(state="refuted", reason="Prior account disabled.")
            for fact in ("supported", "reviewed", "rebutted"):
                ref = fact + str(n)
                issue["proof"][fact] = ref
                self.host["records"][ref] = dict(issue=key, fact=fact, verified=True,
                    locator="term.txt, paragraph 1", reason="Only one account remains active.")
        write(self.res, self.opinion)
        write(self.evidence, self.host)

    def test_settlement_only_after_join(self):
        self.start()
        self.cli("freeze")
        self.cli("spec","settle",code=2)
        for role,mode in (("primary","manual"),("reviewer","host")):
            self.report(role)
            self.cli("seal",role,"--mode",mode)
        self.cli("spec","settle",code=2)
        self.cli("join")
        self.assertIn("control/union.json", self.cli("spec","settle"))

    def test_packets_and_independent_sealing(self):
        self.start()
        info = self.cli("freeze")
        self.assertIn(info["snapshot"], self.cli("spec", "primary"))
        self.cli("dispatch", code=2)
        self.report("reviewer", reader="same")
        self.cli("seal", "reviewer", "--mode", "host")
        self.cli("join", code=2)
        self.report("primary", reader="same")
        self.cli("seal", "primary", "--mode", "manual", code=2)
        self.report("primary")
        self.cli("seal", "primary", "--mode", "native", code=2)
        self.cli("seal", "primary", "--mode", "manual")
        self.report("reviewer", reader="replacement")
        self.cli("join", code=2)

    def test_protected_opinion_and_record_are_bound(self):
        self.start()
        scope=self.c/"scope.json"
        write(scope,dict(read(scope),protected={"term":"Keep settlement unchanged"}))
        self.cli("freeze")
        for role,mode in (("reviewer","host"),("primary","manual")):
            self.report(role)
            self.cli("seal",role,"--mode",mode)
        self.cli("join")
        f=self.c/"host/evidence.json"
        t=self.c/"out/opinion.md"
        h=dict(read(f),owner="independent-reader")
        write(f,h)
        self.cli("pin",code=2)
        t.write_text("Flag both interpretations")
        h["delivery"]=dict(self.cli("digest"),checked=True)
        write(f,h)
        t.write_text("Pick a new term")
        self.cli("pin",code=2)
        t.write_text("Flag both interpretations")
        self.cli("pin")
        t.write_text("Different conclusion")
        self.cli("status",code=2)
        t.write_text("Flag both interpretations")
        q=self.c/"resolution.json"
        write(q,dict(read(q),handling={"term":"change"}))
        self.cli("check",code=2)

    def test_quick_only_extracts(self):
        self.start("quick")
        self.assertFalse(self.cli("freeze")["legal_approval"])
        self.cli("spec", "primary", code=2)
        self.cli("check", code=2)

    def test_input_change_requires_new_review(self):
        self.start()
        self.cli("freeze")
        (self.c / "inputs/term.txt").write_text("Additional accounts are allowed.")
        self.cli("status", code=2)

    def test_primary_cannot_attest_and_bad_source_cannot_pass(self):
        self.prepare()
        write(self.evidence, dict(self.host, owner="primary-session"))
        self.cli("pin", code=2)
        first = next(iter(self.host["records"].values()))
        first["verified"] = False
        write(self.evidence, self.host)
        self.cli("pin", code=2)
        first["verified"] = True
        write(self.evidence, self.host)
        self.cli("pin")
        first["locator"] = "changed"
        write(self.evidence, self.host)
        self.cli("check", code=2)

    def test_foreign_evidence_and_skipped_stage(self):
        self.prepare()
        self.cli("pin")
        issues = self.opinion["issues"]
        a, b = list(issues)[:2]
        issues[a]["proof"]["rebutted"] = issues[b]["proof"]["rebutted"]
        write(self.res, self.opinion)
        audit = self.cli("check", code=1)
        self.assertFalse(audit["issues"][a]["established"])
        self.assertIn("rebutted", audit["issues"][a]["missing"])
        self.opinion["stages"].reverse()
        write(self.res, self.opinion)
        self.cli("check", code=2)

    def test_previous_findings_survive_and_cannot_disappear(self):
        self.prepare()
        old = set(self.opinion["issues"])
        self.assertTrue(any(k.startswith("reviewer_") for k in old))
        self.case = "second"
        self.prepare("contract", "--previous", "sample", "--retry")
        self.assertTrue(old <= set(self.opinion["issues"]))
        self.cli("pin")
        key = sorted(old)[0]
        del self.opinion["issues"][key]
        write(self.res, self.opinion)
        result = self.cli("check", code=1)
        self.assertIn([key, "missing"], result["blockers"])
        self.case = "third"
        self.cli("init", "contract", "--previous", "second", "--retry", code=2)

    def test_changed_draft_invalidates_review(self):
        self.prepare("edit")
        self.cli("pin", code=2)
        candidate = self.c / "draft/candidate.txt"
        candidate.write_text("Keep unchanged.")
        self.host["minimality_checked"] = True
        write(self.evidence, self.host)
        self.cli("pin")
        candidate.write_text("New clause.")
        self.cli("check", code=2)

    def test_text_repairs_and_price_concessions_are_not_enough(self):
        self.prepare()
        keys = list(self.opinion["issues"])
        for n, (state, fact) in enumerate((("accepted", "businessOK"), ("fixed", "wordingFixed"))):
            k = keys[n]
            self.host["records"][fact] = dict(issue=k, fact=fact, verified=True,
                locator="term.txt paragraph 1", reason="Verified only this limited change")
            self.opinion["issues"][k]["state"] = state
            self.opinion["issues"][k]["proof"][fact] = fact
        write(self.evidence, self.host)
        write(self.res, self.opinion)
        self.cli("pin")
        audit = self.cli("check", code=1)
        self.assertIn("exactApproval", audit["issues"][keys[0]]["missing"])
        self.assertIn("afterEffect", audit["issues"][keys[1]]["missing"])

    def test_missing_compiler_is_not_success(self):
        self.prepare()
        self.cli("pin")
        result = self.cli("check", code=1)
        self.assertFalse(result["legal_approval"])
        self.assertEqual(result["certificate"]["status"], "missing")
        self.assertIn("no matching Lean certificate", result["blockers"])

    @staticmethod
    def ground(key, arose="yes", survives="yes", enforceable="yes"):
        return dict(basis_id=key, basis_source="Fictional clause 1",
                    application="Evidence reviewed", basis="yes", arose=arose,
                    survives=survives, enforceable=enforceable)

    def pin_claim(self, *, unexamined=(), verified=True, supervised=False):
        claim = self.opinion["claim"]
        data = read(KIT / "examples/grounds.json")
        subject = {k: claim[k] for k in ("claimant", "respondent", "law", "remedy")}
        subject.update(scope="First instalment", act="pay")
        data.update(subject, reviewer=self.host["owner"])
        evidence = data["evidence"]
        evidence["subject"].update(subject)
        candidate = data["candidates"].pop()
        rule = evidence["rules"].pop(candidate["basis_id"])
        findings = {f["id"]: f for f in evidence["findings"]}
        evidence["findings"] = []
        data["coverage"].update(reviewer=data["reviewer"], candidates=list(unexamined),
                                verified=verified, reason="Inventory of potential payment grounds.")
        propositions = {"arose": "The payment condition was met.",
                        "survives": "The payment obligation was released.",
                        "enforceable": "The payment date has passed."}
        for path in claim["paths"]:
            key = path["basis_id"]
            item = deepcopy(candidate)
            item.update(basis_id=key, basis_source=path["basis_source"])
            data["candidates"].append(item)
            data["coverage"]["candidates"].append(key)
            evidence["rules"][key] = dict(deepcopy(rule), **subject,
                                         basis_source=item["basis_source"])
            for element in item["elements"]:
                phase = element["phase"]
                polarity = path[phase]
                if element["kind"] == "defeater" and polarity != "unknown":
                    polarity = "no" if polarity == "yes" else "yes"
                element.update(application=polarity, proposition=propositions[phase])
                if polarity == "unknown":
                    continue
                finding = deepcopy(findings[element["id"]])
                finding.update(basis_id=key, polarity=polarity, proposition=element["proposition"],
                               source=f"Fictional payment file {key}, {phase}",
                               reason=f"Payment record confirms {element['id']}={polarity}.")
                evidence["findings"].append(finding)
        report, _ = grounds.evaluate(data)
        self.host.setdefault("modules", {})["grounds"] = data
        claim["paths"] = report["paths"]
        write(self.evidence, self.host)
        write(self.res, self.opinion)
        if supervised:
            self.checkpoint()
            self.host["delivery"] = dict(self.cli("digest"), checked=True)
            write(self.evidence, self.host)
        self.cli("pin")

    def test_legacy_claim_cannot_replace_missing_grounds(self):
        self.prepare("claim")
        claim = self.opinion["claim"]
        claim.update(claimant="Ada", respondent="Ben", law="Fictionland",
                     remedy="payment", proposed="yes", paths=[self.ground("one")])
        self.host.setdefault("modules", {}).pop("grounds", None)
        self.host["claim"] = {k: v for k, v in claim.items() if k != "proposed"}
        write(self.evidence, self.host)
        write(self.res, self.opinion)
        self.cli("pin", code=2)

    def test_compare_claim_preserves_other_findings_for_all_truth_values(self):
        for proposed in decision.TRUTH:
            for final in decision.TRUTH:
                with self.subTest(proposed=proposed, final=final):
                    blockers = ["prior finding"]
                    decision.compare_claim(proposed, final, blockers)
                    expected = ["prior finding"]
                    if proposed != final:
                        expected.append(["claim", "unknown or inconsistent", final])
                    self.assertEqual(blockers, expected)

    def checkpoint(self):
        # A typed, fictional supervisory fixture, never a live worker.
        result = self.cli("supervise")
        for stage in ("plan", "evidence", "final"):
            self.assertEqual(result["state"], stage)
            req = read(self.c/result["request"])
            items = {}
            for key in req["items"]:
                if stage=="plan":
                    items[key] = dict(criterion="Check the relevant account.",sources=["inputs/term.txt"])
                else:
                    items[key] = dict(state="pass",effect="Fictional account decision",
                                      reason="Rule checked against fixture",
                                      refs=[dict(file="inputs/term.txt",anchor="L1",quote="old account")])
            write(self.c/result["output"], dict(req["format"],reader="fixture-"+stage,items=items))
            if stage=="evidence":
                write(self.c/"out/answers.json",{k:"The prior account is disabled." for k in items})
            result = self.cli("supervise")
        self.assertTrue(result["delivery_checked"])
        self.assertFalse(result["legal_approval"])

    def test_complete_negative_requires_no_further_claim_review(self):
        self.prepare("claim")
        self.opinion["claim"].update(claimant="Ada", respondent="Ben", law="Fictionland",
            remedy="payment", proposed="no", paths=[self.ground("one", arose="no")])
        self.opinion["conclusion"] = "negative"
        self.pin_claim(supervised=True)
        r = self.cli("check", code=1)
        self.assertTrue(r["modules"]["grounds"]["coverage"])
        self.assertEqual(r["claim"], "no")
        self.assertEqual(r["blockers"], ["no matching Lean certificate"])

    def test_alternative_grounds_and_real_certificate_when_available(self):
        self.prepare("claim")
        self.opinion["claim"].update(claimant="Ada", respondent="Ben", law="Fictionland",
            remedy="payment", proposed="yes", paths=[self.ground("first", arose="no"),
                                                     self.ground("other")])
        self.pin_claim(supervised=True)
        lean = bool(shutil.which("lean"))
        r = self.cli("check", code=0 if lean else 1, use_lean=lean)
        self.assertEqual(r["claim"], "yes")
        self.assertEqual(r["modules"]["grounds"]["result"], "yes")
        self.assertFalse(r["modules"]["grounds"]["blockers"])
        self.assertNotIn(["claim", "unknown or inconsistent", "yes"], r["blockers"])
        self.assertFalse(r["legal_approval"])
        if lean:
            self.assertEqual(r["certificate"]["status"], "verified")
            self.assertEqual(r["status"], "CHECKED_POSITIVE")

    def test_incomplete_coverage_does_not_contradict_unknown_proposal(self):
        self.prepare("claim")
        self.opinion["claim"].update(claimant="Ada", respondent="Ben", law="Fictionland",
            remedy="payment", proposed="unknown", paths=[self.ground("one", arose="no")])
        self.opinion["conclusion"] = "hold"
        self.pin_claim(unexamined=["other"])
        r = self.cli("check", code=1)
        report = r["modules"]["grounds"]
        self.assertFalse(report["coverage"])
        self.assertEqual((report["examined_result"], report["result"], r["claim"]),
                         ("no", "unknown", "unknown"))
        self.assertEqual(r["status"], "REVIEW")
        self.assertIn(["grounds", "incomplete candidate coverage"], r["blockers"])
        self.assertFalse([b for b in r["blockers"] if isinstance(b, list) and b[0] == "claim"])
        self.assertNotIn("inconsistent remedy", r["blockers"])

    def test_negative_proposal_cannot_bypass_unverified_coverage(self):
        self.prepare("claim")
        self.opinion["claim"].update(claimant="Ada", respondent="Ben", law="Fictionland",
            remedy="payment", proposed="no", paths=[self.ground("one", arose="no")])
        self.opinion["conclusion"] = "negative"
        self.pin_claim(verified=False)
        # The short resolution format must still use the pinned evidence.
        self.opinion["claim"] = {"proposed": "no"}
        write(self.res, self.opinion)
        r = self.cli("check", code=1)
        self.assertEqual(r["modules"]["grounds"]["examined_result"], "no")
        self.assertEqual(r["claim"], "unknown")
        self.assertIn(["grounds", "incomplete candidate coverage"], r["blockers"])
        self.assertIn(["claim", "unknown or inconsistent", "unknown"], r["blockers"])
        self.assertIn("inconsistent remedy", r["blockers"])
        self.assertEqual(r["status"], "REVIEW")

    def test_supported_alternative_preserves_real_disagreement(self):
        self.prepare("claim")
        self.opinion["claim"].update(claimant="Ada", respondent="Ben", law="Fictionland",
            remedy="payment", proposed="no", paths=[self.ground("one", arose="no"),
                                                    self.ground("other")])
        self.pin_claim(unexamined=["third"])
        r = self.cli("check", code=1)
        self.assertFalse(r["modules"]["grounds"]["coverage"])
        self.assertFalse(r["modules"]["grounds"]["blockers"])
        self.assertEqual(r["claim"], "yes")
        self.assertEqual(r["blockers"].count(["claim", "unknown or inconsistent", "yes"]), 1)
        self.assertNotIn("inconsistent remedy", r["blockers"])
        self.assertEqual(r["status"], "REVIEW")

    def test_claim_requires_independent_assessment_and_rejects_altered_facts(self):
        self.prepare("claim")
        self.cli("pin", code=2)
        self.opinion["claim"].update(claimant="Ada", respondent="Ben", law="Fictionland",
            remedy="payment", proposed="unknown", paths=[self.ground("one", survives="unknown")])
        self.pin_claim()
        r = self.cli("check", code=1)
        self.assertEqual(r["claim"], "unknown")
        self.assertIn(["grounds", "indeterminate claim"], r["blockers"])
        self.assertNotIn(["claim", "unknown or inconsistent", "unknown"], r["blockers"])
        self.opinion["claim"]["paths"][0]["survives"] = "yes"
        self.opinion["claim"]["proposed"] = "yes"
        write(self.res, self.opinion)
        self.cli("check", code=2)

    def test_cannot_strip_previous_pointer_before_freeze(self):
        self.prepare()
        self.case = "next"
        self.start("contract", "--previous", "sample")
        scope = self.c / "scope.json"
        write(scope, dict(read(scope), prior={}, previous=None))
        self.cli("freeze", code=2)

    def test_unresolved_element_does_not_prove_absence(self):
        self.prepare("claim")
        self.opinion["claim"].update(claimant="Ada", respondent="Ben", law="Fictionland",
            remedy="payment", proposed="no", paths=[self.ground("one", survives="unknown")])
        self.opinion["conclusion"] = "negative"
        self.pin_claim()
        r = self.cli("check", code=1)
        self.assertEqual(r["claim"], "unknown")
        self.assertIn(["claim", "unknown or inconsistent", "unknown"], r["blockers"])


if __name__ == "__main__":
    unittest.main()
