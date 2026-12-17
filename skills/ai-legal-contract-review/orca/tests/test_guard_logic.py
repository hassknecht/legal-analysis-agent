"""Synthetic handoffs. No network, model calls or customer material."""
from itertools import combinations, product
import shutil
import unittest

from tools import decision, guard_logic, lean_build


def task(**changes):
    return dict(dict(done=True, known=True, verified=True, fresh=True), **changes)


def subsets(items):
    for n in range(len(items) + 1):
        yield from combinations(items, n)


class GuardTests(unittest.TestCase):
    def test_full_boolean_table(self):
        for done, known, verified, fresh, changed, positive in product((True, False), repeat=6):
            row = task(done=done, known=known, verified=verified, fresh=fresh)
            report, _ = guard_logic.assess(["A"], {"A":row}, ["A"] if changed else [],
                                            positive=positive)
            up_to_date = fresh or not changed
            self.assertEqual(report["writing_complete"], done)
            self.assertEqual(report["positive_ready"], done and up_to_date and known and verified)
            self.assertEqual(report["ready"], done and up_to_date and (not positive or known and verified))
            self.assertEqual(report["ready"], not report["blockers"])
            self.assertIs(report["legal_approval"], False)

    def test_unknown_and_missing_verification_are_separate(self):
        rows = {"A":task(known=False), "B":task(verified=False)}
        positive, _ = guard_logic.assess(["A","B"], rows)
        self.assertTrue(positive["writing_complete"])
        self.assertEqual(positive["blockers"], [["A","unknown"], ["B","unverified"]])
        self.assertFalse(positive["ready"])
        qualified, _ = guard_logic.assess(["A","B"], rows, positive=False)
        self.assertTrue(qualified["ready"])
        self.assertFalse(qualified["positive_ready"])

    def test_missing_and_unexpected_both_survive(self):
        report, _ = guard_logic.assess(["A","B"], {"B":task(), "C":task()}, positive=False)
        self.assertFalse(report["writing_complete"])
        self.assertFalse(report["ready"])
        self.assertEqual(report["blockers"], [["A","missing"], ["C","unexpected"]])

    def test_invalid_manifest(self):
        for expected in ([], ["A","A"], "A", [" "], [" A"], ["A\nB"], [False], [[]]):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                guard_logic.assess(expected, {})

    def test_invalid_tasks(self):
        missing = task()
        del missing["verified"]
        for rows in ([], {"A":[]}, {None:task()}, {"A":missing}, {"A":task(other=True)},
                     {"A":task(done=1)}, {"A":task(verified="false")},
                     {"A":task(known=None)}, {"A":task(fresh=0)}):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                guard_logic.assess(["A"], rows)
        with self.assertRaises(ValueError):
            guard_logic.assess(["A"], {"A":task()}, positive=0)
        with self.assertRaises(ValueError):
            decision.unique([("A",task()), ("A",task())])

    def test_malformed_changes_and_dependencies(self):
        for changed in ("A", ["A","A"], ["X"], [None]):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                guard_logic.assess(["A"], {}, changed)
        for edges in ("AB", ["AB"], [["A"]], [[1,"A"]], [["A","X"]], [["X","A"]],
                      [("A","B"),["A","B"]], [["A","B","A"]]):
            with self.subTest(edges=edges), self.assertRaises(ValueError):
                guard_logic.assess(["A","B"], {}, edges=edges)

    def test_cycle_blocks_even_if_not_changed(self):
        for graph in ([("A","A")], [("A","B"),("B","C"),("C","A")]):
            with self.assertRaisesRegex(ValueError, "cyclic"):
                guard_logic.assess(["A","B","C","D"], {}, changed=["D"], edges=graph)

    def test_downstream_only_and_deduplicated(self):
        keys = ["draft","price","notice","license","facts","appendix"]
        graph = [("draft","price"), ("price","license"), ("notice","license"),
                 ("draft","notice"), ("license","facts")]
        rows = {k:task(fresh=False) for k in keys}
        report, _ = guard_logic.assess(keys, rows, ["license","price"], graph)
        self.assertEqual(report["affected"], keys[:4])
        self.assertEqual(report["blockers"], [[k,"stale"] for k in keys[:4]])
        for key in report["affected"]:
            rows[key]["fresh"] = True
        report, _ = guard_logic.assess(keys, rows, ["license","price"], graph)
        self.assertTrue(report["ready"])

    def test_all_ranked_graphs_on_four_tasks(self):
        # 64 acyclic graphs × 16 initial change sets. Compare against repeated
        # relaxation, independent of the implementation's topological traversal.
        keys = ["D","C","B","A"]
        rows = {k:task() for k in keys}
        for links in subsets(list(combinations(keys, 2))):
            for changed in subsets(keys):
                seen = set(changed)
                for _ in keys:
                    seen |= {target for target, source in links if source in seen}
                report, _ = guard_logic.assess(keys, rows, changed, links)
                self.assertEqual(report["affected"], [k for k in keys if k in seen])
                self.assertTrue(report["ready"])

    def test_only_opaque_ids_and_canonical_order(self):
        keys = ["private label", "文据", "#eval 12345"]
        rows = {k:task() for k in keys}
        edges = [(keys[0],keys[1]), (keys[0],keys[2])]
        _, lines = guard_logic.assess(keys, rows, keys, edges)
        _, other = guard_logic.assess(keys, dict(reversed(list(rows.items()))), keys[::-1], edges[::-1])
        self.assertEqual(other, lines)
        for key in keys:
            self.assertNotIn(key, "".join(lines))
        self.assertTrue(all(line.endswith(" := by decide") for line in lines))
        self.assertIn("[(3, 1), (3, 2)]", "".join(lines))

    def test_assembly_and_verification_status(self):
        modules = ("TaskCompleteness","EvidenceDependency","RevisionImpact","DecisionReadiness")
        self.assertTrue(set(modules).issubset(lean_build.MODULES))
        self.assertEqual(lean_build.source().count("import Init"), 1)
        lines = []
        for row in (task(), task(known=False), task(fresh=False), task(done=False)):
            _, proofs = guard_logic.assess(["C","A","B"], {"A":task(),"B":task(),"C":row},
                                            ["A"], [("C","B"),("B","A")])
            lines.extend(proofs)
        for rows in ({}, {"B": task()}, {"A":task(verified=False)}):
            lines.extend(guard_logic.assess(["A"], rows, positive=False)[1])
        cert = decision.certify(lines)
        self.assertEqual(cert["status"], "verified" if shutil.which("lean") else "missing", cert)

    @unittest.skipUnless(shutil.which("lean"), "requires Lean 4.19.0")
    def test_lean_refuses_omitted_impact_and_forged_clearance(self):
        _, lines = guard_logic.assess(["B","A"], {"A":task(),"B":task(fresh=False)},
                                       ["A"], [("B","A")])
        impact = next(x for x in lines if "Guard.impact" in x)
        verdict = next(x for x in lines if "Guard.ready" in x)
        bad = [impact.replace("[1, 2] [(2, 1)]", "[1] [(2, 1)]"),
               verdict.replace(" = false", " = true")]
        for proof in bad:
            self.assertEqual(decision.certify([proof])["status"], "failed")


if __name__ == "__main__":
    unittest.main()
