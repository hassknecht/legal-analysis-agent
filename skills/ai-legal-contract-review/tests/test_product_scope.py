"""Product planning examples use fictional parties only."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.product_scope import plan_product


def channel():
    return dict(action="launch", model="B2B2C", territories=["EU"],
                roles=dict(provider="Studio", distributor="Partner", seller="Partner",
                           operator="Host", consumer="End users"),
                features=dict(personal_data=True, cross_border_access=False,
                              downstream_access=True, generated_content=True,
                              payments=False, sharing=None, minors=None))


class ProductScope(unittest.TestCase):
    def test_launch_separates_commercial_and_operating_roles(self):
        plan = plan_product(channel())
        self.assertEqual(plan["result"], "plan")
        self.assertCountEqual(plan["unknowns"], ["features.sharing", "features.minors"])
        edges = {r["topic"]: (r["role"], r["actor"], r["recipient"])
                 for r in plan["legal_questions"]}
        self.assertEqual(edges["supply"], ("provider", "Studio", "Partner"))
        self.assertEqual(edges["distribution"], ("distributor", "Partner", "End users"))
        self.assertEqual(edges["sales"], ("seller", "Partner", "End users"))
        self.assertEqual(edges["launch"], ("operator", "Host", "End users"))
        self.assertNotIn("payments", edges)
        self.assertNotIn("sharing", edges)
        for row in plan["legal_questions"] + plan["contract_questions"]:
            self.assertTrue(row["action"])
            self.assertTrue(row["question"].endswith("?"))
            self.assertFalse({"status", "clear", "draft", "replacement"} & row.keys())

    def test_business_model_does_not_request_release_or_assume_a_seller(self):
        record = channel()
        record["action"] = "business_model"
        del record["roles"]["seller"]
        plan = plan_product(record)
        rows = {r["topic"]: r for r in plan["legal_questions"]}
        self.assertIn("operation", rows)
        self.assertNotIn("launch", rows)
        self.assertIn("roles.seller", plan["unknowns"])
        self.assertIsNone(rows["sales"]["actor"])

    def test_business_platform_onward_users_are_not_assumed_consumers(self):
        record = dict(action="launch", model="B2B", territories=["CN"],
                      roles=dict(customer="Platform", user="Invited teams", operator="Host"),
                      features=dict(downstream_access=True, sharing=True))
        plan = plan_product(record)
        rows = {r["topic"]: r for r in plan["legal_questions"]}
        self.assertEqual(rows["downstream_access"]["actor"], "Platform")
        self.assertEqual(rows["downstream_access"]["recipient"], "Invited teams")
        self.assertEqual(rows["sharing"]["actor"], "Host")
        self.assertNotIn("consumer", json.dumps(plan))
        self.assertNotIn("distribution", rows)
        record["features"]["downstream_access"] = False
        self.assertNotIn("downstream_access", {r["topic"] for r in
                                               plan_product(record)["legal_questions"]})

    def test_direct_consumer_features_and_data_recipient(self):
        plan = plan_product(dict(action="launch", model="B2C", territories=["US"],
                                 roles=dict(operator="Host", data_recipient="Remote support",
                                            consumer="Subscribers", seller="Shop"),
                                 features=dict(minors=True, cross_border_access=True,
                                               payments=True, sharing=True)))
        rows = {r["topic"]: r for r in plan["legal_questions"]}
        self.assertNotIn("distribution", rows)
        self.assertEqual(rows["cross_border_access"]["recipient"], "Remote support")
        self.assertEqual(rows["payments"]["actor"], "Shop")
        self.assertEqual(rows["minors"]["recipient"], "Subscribers")
        self.assertEqual(rows["sharing"]["role"], "operator")
        self.assertIn("features.personal_data", plan["unknowns"])

    def test_territorial_limits_and_eu_output_types(self):
        record = channel()
        record["territories"] = ["EU", "US-CA", "US", "CN", "US-NY", "JP", "CA", "EU"]
        plan = plan_product(record)
        self.assertEqual(plan["territories"], ["EU", "US", "US-CA", "CN"])
        self.assertEqual(plan["unsupported_territories"], ["US-NY", "JP", "CA"])
        prompts = [r for r in plan["legal_questions"] if r["topic"] == "generated_content"]
        self.assertEqual([r["territory"] for r in prompts], plan["territories"])
        for phrase in ("geometry", "meshes", "pure rendering", "AI-generated media", "sharing"):
            self.assertIn(phrase, prompts[0]["question"])
        self.assertIn("federal", " ".join(plan["coverage_notes"]))
        self.assertIn("governs each contract", " ".join(plan["coverage_notes"]))
        self.assertEqual(sum(r["topic"] == "sales" for r in plan["contract_questions"]), 1)
        record["territories"] = ["US"]
        self.assertEqual(plan_product(record)["territories"], ["US"])
        record["territories"] = ["US-CA"]
        self.assertEqual(plan_product(record)["territories"], ["US", "US-CA"])

    def test_unsupported_market_still_allows_contract_questions(self):
        plan = plan_product(dict(channel(), territories=["JP"]))
        self.assertEqual(plan["unsupported_territories"], ["JP"])
        self.assertEqual(plan["legal_questions"], [])
        self.assertTrue(plan["contract_questions"])
        self.assertEqual(plan["contract_questions"][0]["territories"], ["JP"])

    def test_unknowns_differ_from_confirmed_absence(self):
        missing = plan_product({"action": "launch"})
        self.assertIn("model", missing["unknowns"])
        self.assertIn("territories", missing["unknowns"])
        self.assertEqual(missing["legal_questions"], [])
        for value in (None, False, True):
            with self.subTest(value=value):
                plan = plan_product(dict(channel(), features={"personal_data": value}))
                self.assertEqual("features.personal_data" in plan["unknowns"], value is None)
                self.assertIn("features.minors", plan["unknowns"])
                self.assertEqual(any(r["topic"] == "personal_data"
                                     for r in plan["legal_questions"]), value is True)

    def test_contract_focus_does_not_expand_to_other_live_features(self):
        record = dict(channel(), action="contract_edit", focus=["payments"])
        for value in (None, True, False):
            with self.subTest(value=value):
                record["features"]["payments"] = value
                plan = plan_product(record)
                self.assertEqual([r["topic"] for r in plan["contract_questions"]], ["payments"])
                self.assertEqual([r["topic"] for r in plan["legal_questions"]],
                                 ["payments"] if value else [])
                self.assertEqual(plan["unknowns"], ["features.payments"] if value is None else [])
                if value is False:
                    self.assertIn("disabled", plan["contract_questions"][0]["question"])
                if value is None:
                    self.assertIn("triggers", plan["contract_questions"][0]["question"])
        plan = plan_product(dict(record, focus=["sales"]))
        self.assertCountEqual([r["topic"] for r in plan["contract_questions"]],
                              ["sales", "operation"])

    def test_wording_needs_no_product_intake_or_regulatory_review(self):
        for record in ({}, channel(), dict(territories=["JP"])):
            plan = plan_product(dict(record, action="contract_edit", focus=["wording"]))
            self.assertEqual(plan["unknowns"], [])
            self.assertEqual(plan["legal_questions"], [])
            self.assertEqual(plan["coverage_notes"], [])
            self.assertEqual([r["topic"] for r in plan["contract_questions"]], ["wording"])

    def test_invalid_inputs_cannot_widen_or_suppress_scope(self):
        for change in (dict(action="approve"), dict(action="contract_edit"),
                       dict(action="contract_edit", focus=["wording", "sales"]),
                       dict(focus=["payments"]), dict(model="other"),
                       dict(territories="EU"), dict(roles={"operator": False}),
                       dict(features={"minors": 0}), dict(features={"payment": True}),
                       dict(clear=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                plan_product(dict(channel(), **change))

    def test_cli_returns_a_plan_and_rejects_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            for data, code in [(json.dumps(channel()), 0),
                               ('{"action":"launch","features":{"minors":true,"minors":false}}', 2)]:
                path.write_text(data, encoding="utf-8")
                proc = subprocess.run([sys.executable, ROOT / "scripts/product_scope.py",
                                       "--record", path], capture_output=True, text=True)
                self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
                report = json.loads(proc.stdout)
                if code == 0:
                    self.assertEqual(report, plan_product(channel()))
                else:
                    self.assertEqual(report["result"], "invalid")


if __name__ == "__main__":
    unittest.main()
