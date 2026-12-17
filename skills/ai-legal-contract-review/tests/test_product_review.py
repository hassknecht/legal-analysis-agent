"""Fictional evidence for testing dependency checks, without assertions about law."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.product_review import check_product


def sample():
    product = dict(action="launch", model="B2C", territories=["US-CA"],
                   roles={"seller": "A", "operator": "B", "consumer": "C"},
                   features=dict(personal_data=False, cross_border_access=False,
                                 downstream_access=False, generated_content=False,
                                 payments=True, sharing=False, minors=False))
    r = dict(project="Example", version="1", product=product, facts=[], required_sources={"memo":"1"},
             sources={"memo":dict(version="1",status="current",basis="Reviewed fictional material")})
    plan = check_product(r)
    ctx = dict(project="Example", version="1", scope=plan["scope"])
    claims = {}
    for topic, (a, b, _) in plan["requirements"].items():
        claims[topic] = "satisfied"
        r["facts"].append(dict(ctx, issue=topic, actor=a, recipient=b, finding="met", verified=True,
                               source="memo", source_version="1", locator=topic, reason="Test only"))
    return r, dict(ctx, decision="focused", claims=claims, hold=False)


class Coverage(unittest.TestCase):
    def test_layers_and_contract_are_independent(self):
        r, p = sample()
        self.assertEqual(check_product(r,p)["result"], "checks_met")
        for key in ("law.US-CA.payments", "law.US.payments", "terms.payments"):
            reduced = dict(r, facts=[f for f in r["facts"] if f["issue"] != key])
            self.assertEqual(check_product(reduced, p)["first"], dict(code="unknown",issue=key))

    def test_unknowns_and_unsupported_markets(self):
        r, p = sample()
        r["product"]["features"]["minors"] = None
        r["product"]["territories"].append("ZZ")
        self.assertEqual({f["code"] for f in check_product(r,p)["flags"]},
                         {"unknown_scope","market_not_covered"})

    def test_change_in_configuration_invalidates_facts(self):
        r, p = sample()
        r["product"]["features"]["sharing"] = True
        self.assertNotEqual(p["scope"], check_product(r)["scope"])
        self.assertEqual(len(check_product(r)["ignored"]), len(r["facts"]))
        with self.assertRaises(ValueError):
            check_product(r,p)

    def test_no_blanket_exclusion(self):
        r, p = sample()
        for f in r["facts"]:
            f["finding"] = "excluded"
            p["claims"][f["issue"]] = "inapplicable"
        self.assertEqual(check_product(r,p)["first"]["code"], "no_affirmative_legal_basis")

    def test_narrow_edit_not_a_launch(self):
        r, p = sample()
        r["product"].update(action="contract_edit", focus=["wording"])
        with self.assertRaises(ValueError):
            check_product(r,p)
