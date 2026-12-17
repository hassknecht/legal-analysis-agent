"""Second-pass checks on synthetic Word paragraphs and fictional instructions."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from test_docx_review import paragraph, revision, run

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import redline_review
from scripts.redline_review import audit


PREFIX = "A may terminate for material breach after "
ORIGINAL = PREFIX + "30 days."
REVISED = PREFIX + "60 days."


def change(old, new):
    return revision(1, old, "del", "Drafter") + revision(2, new, "ins", "Drafter")


class RedlineReview(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.count = 0
        self.inline = run(PREFIX) + change("30", "60") + run(" days.")
        self.files = self.doc(run(ORIGINAL)), self.doc(self.inline), self.doc(run(REVISED))
        self.mandate = dict(original_sha256=sha256(self.files[0].read_bytes()).hexdigest(),
                            drafter="Drafter", scope={"p1": dict(
                                goal="Extend the cure period to 60 days.", preserve=["material"])})
        self.accept = dict(outcome="accept", patches=[dict(find="30", replace="60")],
                           why="The new period matches the instructions.",
                           if_restored="The period would remain 30 days.",
                           narrower="Only the number changes.")

    def doc(self, *parts):
        self.count += 1
        path = self.root / f"sample{self.count}.docx"
        body = "".join(map(paragraph, parts))
        with ZipFile(path, "w") as package:
            package.writestr("word/document.xml",
                             '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                             f"<w:body>{body}</w:body></w:document>")
        return path

    def assessment(self, files, decisions=None):
        first = audit(*files, self.mandate)
        return dict(reviewer="Reviewer", bundle=first["bundle"],
                    decisions={"p1": self.accept} if decisions is None else decisions)

    def review(self, files, decisions=None):
        return audit(*files, self.mandate, self.assessment(files, decisions))

    def assertBlocked(self, report, code, pid="p1"):
        self.assertEqual(report["result"], "review")
        self.assertIn(dict(code=code, id=pid), report["flags"])

    def test_word_change_needs_both_instructions_and_independent_review(self):
        snapshot = [path.read_bytes() for path in self.files]
        alone = audit(*self.files)
        self.assertEqual(alone["result"], "review")
        self.assertIn(dict(code="mandate_missing"), alone["flags"])
        first = audit(*self.files, self.mandate)
        self.assertIn(dict(code="assessment_missing"), first["flags"])
        self.assertBlocked(first, "review_missing")
        report = self.review(self.files)
        self.assertEqual(report["mode"], "inline")
        self.assertEqual(report["result"], "checks_met")
        self.assertEqual(report["flags"], [])
        row, = report["paragraphs"]
        self.assertEqual(row["changes"], [dict(old="30", new="60")])
        self.assertEqual(row["watch"]["money_or_time"], dict(removed=["30"], added=["60"]))
        self.assertEqual([path.read_bytes() for path in self.files], snapshot)

    def test_same_clean_text_with_phrase_and_whole_paragraph_markup(self):
        old, new = "written notice", "oral consent"
        source = self.doc(run(PREFIX + old + "."))
        clean = self.doc(run(PREFIX + new + "."))
        phrase = self.doc(run(PREFIX) + change(old, new) + run("."))
        whole = self.doc(change(PREFIX + old + ".", PREFIX + new + "."))
        self.mandate["original_sha256"] = sha256(source.read_bytes()).hexdigest()
        self.mandate["scope"]["p1"]["goal"] = "Replace written notice with oral consent."
        self.accept.update(patches=[dict(find=old, replace=new)],
                           why="The parties require oral consent before termination.",
                           if_restored="Written notice alone would suffice.",
                           narrower="Both the form and the type of permission change.")
        narrow = self.review((source, phrase, clean))
        broad = self.review((source, whole, clean))
        self.assertEqual(narrow["result"], "checks_met")
        self.assertBlocked(broad, "excess_markup")
        for report in (narrow, broad):
            row, = report["paragraphs"]
            self.assertEqual(row["changes"], [dict(old=old, new=new)])
            self.assertEqual((row["local_removed"], row["local_inserted"]), (len(old), len(new)))
        self.assertEqual(broad["paragraphs"][0]["removed"], len(PREFIX + old + "."))

    def test_unrequested_paragraph_cannot_be_cleared_by_a_valid_first_edit(self):
        source = self.doc(run(ORIGINAL), run("Fees are fixed."))
        revised = self.doc(self.inline, run("Fees are ") + revision(3, "fixed", "del")
                           + revision(4, "variable") + run("."))
        clean = self.doc(run(REVISED), run("Fees are variable."))
        self.mandate["original_sha256"] = sha256(source.read_bytes()).hexdigest()
        self.assertBlocked(self.review((source, revised, clean)), "outside_scope", "p2")

    def test_one_word_can_expand_termination_rights_even_with_minimal_markup(self):
        revised = self.doc(run("A may terminate for ") + revision(3, "material ", "del")
                           + run("breach after 30 days."))
        clean = self.doc(run(ORIGINAL.replace("material ", "")))
        report = self.review((self.files[0], revised, clean))
        self.assertBlocked(report, "protected_text")
        self.assertBlocked(report, "unapproved_text")
        row, = report["paragraphs"]
        self.assertEqual(row["watch"]["condition"]["removed"], ["material"])
        self.assertEqual(row["removed"], row["local_removed"])

    def test_material_inside_immaterial_does_not_preserve_the_qualifier(self):
        revised = self.doc(run("A may terminate for ") + change("material", "immaterial")
                           + run(" breach after 30 days."))
        clean = self.doc(run(ORIGINAL.replace("material", "immaterial")))
        self.mandate["scope"]["p1"]["goal"] = "Clarify the breach threshold."
        # Even a mistaken approval of the exact replacement cannot waive the lock.
        self.accept.update(patches=[dict(find="material", replace="immaterial")],
                           why="The change allows termination for minor breaches.",
                           if_restored="Only a material breach would qualify.",
                           narrower="Only the adjective changes.")
        report = self.review((self.files[0], revised, clean))
        self.assertBlocked(report, "protected_text")
        self.assertNotIn(dict(code="unapproved_text", id="p1"), report["flags"])

    def test_net_zero_tracking_is_not_an_edit(self):
        source = self.files[0]
        draft = self.doc(run(PREFIX) + change("30", "30") + run(" days."))
        report = self.review((source, draft, source))
        self.assertBlocked(report, "no_effect")
        self.assertEqual(report["paragraphs"][0]["changes"], [])

    def test_unedited_requested_paragraph_cannot_pass(self):
        source = self.files[0]
        report = self.review((source, source, source), {})
        self.assertBlocked(report, "requested_edit_missing")

    def test_unknown_paragraph_and_unapproved_replacement(self):
        report = self.review(self.files, {"p9": self.accept})
        self.assertBlocked(report, "unmatched_assessment", "p9")
        self.assertBlocked(report, "review_missing")
        self.accept["patches"] = [dict(find="30", replace="45")]
        self.assertBlocked(self.review(self.files), "unapproved_text")

    def test_hold_restore_and_narrow_cannot_pass(self):
        for outcome in ("hold", "restore", "narrow"):
            with self.subTest(outcome=outcome):
                decision = dict(outcome=outcome, why="The duration is disputed.", patches=[])
                self.assertBlocked(self.review(self.files, {"p1": decision}), outcome)

    def test_accept_requires_both_necessity_explanations(self):
        for key in ("if_restored", "narrower"):
            for value in (None, "", "  ", False):
                entry = self.accept.copy()
                if value is None:
                    del entry[key]
                else:
                    entry[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.review(self.files, {"p1": entry})

    def test_unknown_outcome_and_self_review_are_invalid(self):
        with self.assertRaises(ValueError):
            self.review(self.files, {"p1": dict(self.accept, outcome="unknown")})
        assessment = self.assessment(self.files)
        assessment["reviewer"] = "DRAFTER"
        with self.assertRaisesRegex(ValueError, "Separate reviewer"):
            audit(*self.files, self.mandate, assessment)

    def test_original_draft_clean_copy_and_scope_are_bound_to_the_review(self):
        original, revised, clean = self.files
        assessment = self.assessment(self.files)
        with self.assertRaisesRegex(ValueError, "Wrong original"):
            audit(clean, revised, clean, self.mandate, assessment)
        for files in ((original, clean, clean), (original, revised, original), (original, revised, None)):
            with self.subTest(files=files), self.assertRaisesRegex(ValueError, "another version"):
                audit(*files, self.mandate, assessment)
        self.mandate["scope"]["p1"]["preserve"] = []
        with self.assertRaisesRegex(ValueError, "another version"):
            audit(*self.files, self.mandate, assessment)

    def test_file_replaced_after_inspection_blocks_reliance_on_result(self):
        assessment = self.assessment(self.files)
        inspect = redline_review.inspect_docx

        def inspect_then_replace(original, revised, clean):
            report = inspect(original, revised, clean)
            clean.write_bytes(original.read_bytes())
            return report

        with patch.object(redline_review, "inspect_docx", side_effect=inspect_then_replace):
            report = audit(*self.files, self.mandate, assessment)
        self.assertBlocked(report, "input_changed", "clean")

    def test_ambiguous_absent_or_overlapping_anchors(self):
        for patches in ([dict(find="a", replace="b")], [dict(find="90", replace="60")],
                        [dict(find="30 days", replace="60 days"), dict(find="30", replace="60")]):
            with self.subTest(patches=patches), self.assertRaisesRegex(ValueError, "Anchor|Overlapping"):
                self.review(self.files, {"p1": dict(self.accept, patches=patches)})

    def test_complex_revision_stays_advisory_even_when_visible_text_is_approved(self):
        moved = ('<w:moveFrom w:id="4">' + run("30") + '</w:moveFrom>'
                 '<w:moveTo w:id="5">' + run("60") + '</w:moveTo>')
        draft = self.doc(run(PREFIX) + moved + run(" days."))
        report = self.review((self.files[0], draft, self.files[2]))
        self.assertEqual(report["mode"], "advisory")
        self.assertBlocked(report, "unsupported_docx")
        self.assertTrue(report["projection"]["nonempty_text_equal"])
        row, = report["paragraphs"]
        self.assertEqual(row["changes"], [dict(old="30", new="60")])
        self.assertIsNone(row["removed"])
        self.assertIsNone(row["inserted"])

    def test_changed_paragraph_count_prevents_ordinal_inference(self):
        draft = self.doc(run("New paragraph."), self.inline)
        report = self.review((self.files[0], draft, self.files[2]))
        self.assertBlocked(report, "structure_mismatch", "revised")
        self.assertFalse(report["projection"]["comparable"])
        self.assertEqual(report["paragraphs"], [])
