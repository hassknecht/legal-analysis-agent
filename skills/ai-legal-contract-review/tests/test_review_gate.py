"""Exercise the review gate with independent, fictional records."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.review_gate import evaluate, preflight


# Expected relationships are defined independently of the executable profiles.
AUTH = {"authorization": ("customer", "provider")}
APPOINT = {**AUTH, "flow_down": ("provider", "customer"), "undertaking": ("supplier", "provider")}
CLAIM = {"law": "test law", "remedy": "refund", "basis_id": "ground-1"}
EXPECTED = {
    "framework": {"signature_scope": ("seller", "customer"),
                  "order_effect": ("seller", "customer")},
    "activation": {"supply": ("operator", "customer"), "sale": ("seller", "customer"),
                   "receipt": ("customer", "seller"), "settlement": ("seller", "operator"),
                   "customer_use": ("customer", "user"), "delegation_review": ("operator", "supplier")},
    "authorization": AUTH,
    "appointment": APPOINT,
    "operation": {**APPOINT, "performance": ("supplier", "provider"),
                  "proof": ("supplier", "provider")},
    "disclosure": {"confidentiality": ("provider", "supplier"),
                   "processing_authority": ("customer", "provider")},
    "claim": {k: ("claimant", "respondent") for k in ("basis", "arose", "survives", "enforceable")},
    "focused": {"notice": ("seller", "customer")},
}


def case(decision="authorization"):
    context = dict(project="sample", version="revision-2", scope="service-1")
    if decision == "claim":
        context.update(CLAIM)
    pairs = EXPECTED[decision]
    parties = {role: "party-" + role for pair in pairs.values() for role in pair}
    facts = [
        dict(context, issue=issue, actor=parties[left], recipient=parties[right],
             source="terms", source_version="v3", locator="section " + str(i),
             reason="Applies to this service.", verified=True, finding="met")
        for i, (issue, (left, right)) in enumerate(pairs.items(), 1)
    ]
    record = dict(context, decision=decision, parties=parties, facts=facts,
                  required_sources={"terms": "v3"},
                  sources={"terms": dict(version="v3", status="current", basis="Signed copy")})
    if decision == "focused":
        record["additional"] = [["notice", "seller", "customer", False]]
    proposal = dict(context, decision=decision, hold=False,
                    claims={issue: "satisfied" for issue in pairs})
    return record, proposal


class ReviewGate(unittest.TestCase):
    def review(self, record, proposal, *codes):
        result = evaluate(record, proposal)
        self.assertEqual(result["result"], "review")
        self.assertCountEqual([flag["code"] for flag in result["flags"]], codes)
        return result

    def test_preflight_reports_gaps_but_never_positive_clearance(self):
        record, _ = case("activation")
        self.assertEqual(preflight(record)["unresolved"], {})
        self.assertEqual(preflight(record)["result"], "plan")
        record["facts"][0]["verified"] = False
        record["facts"][3]["finding"] = "unmet"
        record["required_sources"]["attachment"] = "v1"
        report = preflight(record)
        self.assertEqual(report["unresolved"], {"supply": "unknown", "settlement": "gap"})
        self.assertEqual(report["missing_sources"], ["attachment"])
        self.assertEqual(report["ignored"], [0])
        self.assertEqual(report["result"], "plan")

    def test_each_decision_checks_only_its_directed_requirements(self):
        for decision, pairs in EXPECTED.items():
            with self.subTest(decision=decision):
                result = evaluate(*case(decision))
                self.assertEqual(result["result"], "checks_met")
                self.assertCountEqual([row["issue"] for row in result["checks"]], pairs)
                self.assertEqual(result["flags"], [])

    def test_proposal_cannot_supply_or_replace_trusted_inputs(self):
        record, proposal = case()
        for key in ("facts", "parties", "sources", "required_sources", "additional", "text"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluate(record, {**proposal, key: record.get(key, [])})
        for key in ("project", "scope", "version", "decision"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluate(record, {**proposal, key: "framework"})

    def test_wrong_direction_scope_or_source_cannot_support_authorization(self):
        for change in (dict(actor="party-provider", recipient="party-customer"),
                       dict(actor="party-other"), dict(recipient="party-other"),
                       dict(issue="undertaking"), dict(scope="service-2"), dict(version="revision-1"),
                       dict(project="other"), dict(verified=False), dict(source_version="v2"),
                       dict(source="other")):
            with self.subTest(change=change):
                record, proposal = case()
                record["sources"]["other"] = dict(record["sources"]["terms"])
                record["facts"][0].update(change)
                result = self.review(record, proposal, "unknown", "disagreement")
                self.assertEqual(result["ignored"], [0])
                self.assertEqual(result["checks"][0]["evidence"], [])

    def test_required_source_must_be_current_and_match_the_selected_version(self):
        for change in (dict(status="draft"), dict(status="superseded"),
                       dict(status="unverified"), dict(version="v2")):
            with self.subTest(change=change):
                record, proposal = case()
                record["sources"]["terms"].update(change)
                self.review(record, proposal, "missing_source", "unknown", "disagreement")
        record, proposal = case()
        record["required_sources"]["schedule"] = "v1"
        result = self.review(record, proposal, "missing_source")
        self.assertEqual(result["first"]["source"], "schedule")

    def test_unrelated_or_unverified_evidence_cannot_block_a_focused_review(self):
        record, proposal = case("focused")
        negative = dict(record["facts"][0], finding="unmet")
        record["facts"].extend([dict(negative, issue="supply"), dict(negative, verified=False),
                                dict(negative, scope="service-2")])
        result = evaluate(record, proposal)
        self.assertEqual(result["result"], "checks_met")
        self.assertCountEqual(result["ignored"], [1, 2, 3])
        self.assertEqual(result["checks"][0]["evidence"], [0])

    def test_permission_flow_down_acceptance_performance_and_proof_are_independent(self):
        for missing in EXPECTED["operation"]:
            with self.subTest(missing=missing):
                record, proposal = case("operation")
                record["facts"] = [f for f in record["facts"] if f["issue"] != missing]
                proposal["claims"][missing] = "unknown"
                result = self.review(record, proposal, "unknown")
                self.assertEqual(result["first"]["issue"], missing)

    def test_claim_requires_distinct_parties_and_the_same_law_remedy_and_basis(self):
        record, proposal = case("claim")
        record["parties"]["respondent"] = record["parties"]["claimant"]
        with self.assertRaises(ValueError):
            evaluate(record, proposal)
        for key in CLAIM:
            for target in ("record", "proposal", "fact"):
                with self.subTest(key=key, target=target), self.assertRaises(ValueError):
                    record, proposal = case("claim")
                    inputs = {"record": record, "proposal": proposal, "fact": record["facts"][0]}
                    del inputs[target][key]
                    evaluate(record, proposal)
            with self.subTest(key=key):
                record, proposal = case("claim")
                with self.assertRaises(ValueError):
                    evaluate(record, {**proposal, key: "other"})
                record["facts"][0][key] = "other"
                result = self.review(record, proposal, "unknown", "disagreement")
                self.assertEqual(result["ignored"], [0])

    def test_exclusion_needs_both_permission_and_evidence(self):
        record, proposal = case("appointment")
        facts = {f["issue"]: f for f in record["facts"]}
        for issue in ("flow_down", "undertaking"):
            proposal["claims"][issue] = "inapplicable"
            facts[issue].update(finding="excluded", reason="No written undertaking is required.")
        self.assertEqual(evaluate(record, proposal)["result"], "checks_met")
        facts["undertaking"]["verified"] = False
        self.review(record, proposal, "unknown", "disagreement")
        record, proposal = case()
        record["facts"][0]["finding"] = "excluded"
        proposal["claims"]["authorization"] = "inapplicable"
        self.review(record, proposal, "exclusion_not_allowed")

    def test_flow_down_obligation_requires_supplier_undertaking(self):
        for decision in ("appointment", "operation"):
            with self.subTest(decision=decision):
                record, proposal = case(decision)
                fact = next(f for f in record["facts"] if f["issue"] == "undertaking")
                fact.update(finding="excluded", reason="Supplier treats acceptance as optional.")
                proposal["claims"]["undertaking"] = "inapplicable"
                result = self.review(record, proposal, "exclusion_not_allowed")
                self.assertEqual(result["first"]["issue"], "undertaking")

    def test_agreed_gap_still_blocks(self):
        record, proposal = case()
        record["facts"][0]["finding"] = "unmet"
        proposal["claims"]["authorization"] = "gap"
        self.review(record, proposal, "gap")

    def test_conflicting_verified_findings_cannot_be_outvoted(self):
        for first, second in (("met", "unmet"), ("excluded", "met"), ("unmet", "excluded")):
            with self.subTest(first=first, second=second):
                record, proposal = case()
                fact = record["facts"][0]
                record["facts"] = [dict(fact, finding=value) for value in (first, second, first)]
                proposal["claims"]["authorization"] = "conflict"
                result = self.review(record, proposal, "conflict")
                self.assertCountEqual(result["checks"][0]["evidence"], [0, 1, 2])

    def test_omission_overreach_disagreement_and_hold_are_independent(self):
        record, proposal = case("authorization")
        self.review(record, dict(proposal, claims={}), "omitted")
        extra = dict(proposal["claims"], undertaking="satisfied")
        self.review(record, dict(proposal, claims=extra), "outside_scope")
        self.review(record, dict(proposal, claims={"authorization": "unknown"}), "disagreement")
        self.review(record, dict(proposal, hold=True), "review_requested")

    def test_host_can_extend_but_cannot_empty_or_redefine_the_plan(self):
        record, proposal = case()
        record["additional"] = [["notice", "provider", "customer", False]]
        self.review(record, proposal, "unknown", "omitted")
        record["additional"][0][0] = "authorization"
        with self.assertRaises(ValueError):
            evaluate(record, proposal)
        record, proposal = case("focused")
        record["additional"] = []
        with self.assertRaises(ValueError):
            evaluate(record, proposal)

    def test_malformed_keys_and_values_are_invalid(self):
        for target, change in (("record", dict(extra=True)), ("record", dict(required_sources={})),
                               ("record", dict(scope=" ")), ("record", dict(parties={})),
                               ("proposal", dict(hold=0)), ("proposal", dict(claims={"x": "met"})),
                               ("fact", dict(verified=1)), ("fact", dict(locator="")),
                               ("fact", dict(reason=" ")), ("fact", dict(finding="unknown"))):
            with self.subTest(target=target, change=change), self.assertRaises(ValueError):
                record, proposal = case()
                inputs = {"record": record, "proposal": proposal, "fact": record["facts"][0]}
                inputs[target].update(change)
                evaluate(record, proposal)

    def test_text_checks_require_a_host_selected_excerpt_and_a_draft(self):
        record, proposal = case("focused")
        draft = dict(proposal, draft="Send notice to inbox@example.test.")
        with self.assertRaises(ValueError):
            evaluate(record, draft)
        record["text"] = dict(source="terms", excerpt="Send notice to in-box@example.test.",
                              checks=["contacts"])
        with self.assertRaises(ValueError):
            evaluate(record, proposal)
        self.review(record, draft, "contact_mismatch")
        draft["draft"] = record["text"]["excerpt"]
        self.assertEqual(evaluate(record, draft)["result"], "checks_met")

    def test_cli_plan_digest_exit_codes_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            trusted = Path(directory) / "record.json"
            submitted = Path(directory) / "proposal.json"
            record, proposal = case()
            trusted.write_text(json.dumps(record), encoding="utf-8")
            digest = hashlib.sha256(trusted.read_bytes()).hexdigest()

            def run(expected_exit, expected_result, *args):
                proc = subprocess.run([sys.executable, ROOT / "scripts/review_gate.py",
                                       "--record", trusted, *args], capture_output=True, text=True)
                self.assertEqual(proc.returncode, expected_exit, proc.stdout + proc.stderr)
                output = json.loads(proc.stdout)
                self.assertEqual(output["result"], expected_result)
                return output

            plan = run(0, "plan", "--plan")
            self.assertEqual(plan["record_sha256"], digest)
            self.assertEqual(plan["requirements"]["authorization"],
                             ["party-customer", "party-provider", False])
            submitted.write_text(json.dumps(proposal), encoding="utf-8")
            run(0, "checks_met", "--proposal", submitted, "--sha256", digest)
            run(2, "invalid", "--proposal", submitted, "--sha256", "0" * 64)
            run(2, "invalid", "--plan", "--proposal", submitted)
            duplicate = json.dumps(proposal).replace('"claims": {', '"claims": {"authorization":"gap",')
            submitted.write_text(duplicate, encoding="utf-8")
            run(2, "invalid", "--proposal", submitted)
            submitted.write_text(json.dumps(dict(proposal, hold=True)), encoding="utf-8")
            run(1, "review", "--proposal", submitted)


if __name__ == "__main__":
    unittest.main()
