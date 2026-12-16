"""Fictional examples with reserved example domains."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from text_checks import review_text


class TextChecks(unittest.TestCase):
    def test_omitted_hyphen(self):
        original = "Contact north-desk@example.test. Copy north-\r\n desk@example.test"
        rows = review_text(original, "northdesk@example.test", ["contacts"])
        self.assertEqual(rows[0]["code"], "contact_mismatch")
        self.assertEqual(rows[0]["source_only"], ["north-desk@example.test"])
        self.assertEqual(review_text(original, "north-desk@example.test", ["contacts"]), [])

    def test_wrap_requires_confirmation(self):
        original = "Copy north-\n desk@example.test"
        rows = review_text(original, "north-desk@example.test", ["contacts"])
        self.assertEqual(rows[0]["code"], "contact_ambiguous")
        rows = review_text(original, "northdesk@example.test", ["contacts"])
        self.assertTrue(rows[0]["check_wrap"])
        self.assertEqual(rows[0]["source_only"], ["north-desk@example.test"])

    def test_no_address_in_original(self):
        self.assertEqual(review_text("See attachment.", "desk@example.test", ["contacts"]), [])

    def test_missing_address(self):
        original = "Desk+one@EXAMPLE.test, copy two@example.test."
        rows = review_text(original, "Desk+one@example.test.", ["contacts"])
        self.assertEqual(rows[0]["code"], "contact_missing")
        self.assertEqual(rows[0]["source_only"], ["two@example.test"])

    def test_explicit_separators(self):
        self.assertEqual(review_text("Email\na@\nexample.\ntest.", "a@example.test", ["contacts"]), [])

    def test_sentence_stop_is_not_part_of_domain(self):
        text = "Mail a@east.example.test.\nCopy b@example.test."
        self.assertEqual(review_text(text, "a@east.example.test, b@example.test", ["contacts"]), [])

    def test_added_only(self):
        for clause in ("Neither Party is not liable.", "Neither party shall not assist.",
                       "Neither A nor B will not pay.", "Neither of the parties is not bound."):
            with self.subTest(clause=clause):
                rows = review_text("", clause, ["negation"])
                self.assertEqual(rows[0]["code"], "double_negation")
                self.assertEqual(review_text(clause, clause.upper(), ["negation"]), [])
                self.assertEqual(len(review_text(clause, clause + " " + clause, ["negation"])), 1)

    def test_do_not_extend_across_subjects(self):
        for clause in ("Neither party is liable.", "Neither party shall pay. Buyer will not object.",
                       "Neither Party is not only a buyer but also a seller.",
                       "Neither party pays fees and the other party will not be charged."):
            self.assertEqual(review_text("", clause, ["negation"]), [])

    def test_opt_in(self):
        self.assertEqual(review_text("desk@example.test", "Neither party is not liable.", []), [])
        self.assertEqual(review_text("", "Neither party is not liable.", ["contacts"]), [])
        with self.assertRaises(ValueError):
            review_text("", "", ["unsupported"])
