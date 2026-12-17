"""Offline fixtures only. No client documents or credentials are required."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

TOOL = Path(__file__).resolve().parents[1] / "tools" / "scan_text.py"
NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


class WholeTextTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="whole-text-")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def doc(self, body):
        file = self.root / "示例稿.docx"
        with ZipFile(file, "w") as out:
            out.writestr("word/document.xml",
                         f'<w:document xmlns:w="{NS}"><w:body>{body}</w:body></w:document>')
        return file

    def plain(self, text, name="sample.txt"):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def scan(self, *files, expected=0):
        r = subprocess.run([sys.executable, "-B", "-X", "utf8", TOOL, *files],
                           text=True, encoding="utf-8", capture_output=True, cwd=self.root,
                           timeout=15)
        self.assertEqual(r.returncode, expected, r.stderr + r.stdout)
        data = json.loads(r.stdout)
        self.assertFalse(data["semantic_verified"])
        self.assertEqual(len(data["files"]), len(files))
        return data["files"]

    def test_accepted_edits_table_and_unchanged_authorization(self):
        file = self.doc("""
        <w:p><w:pPr><w:tabs><w:tab/></w:tabs></w:pPr>
         <w:r><w:t>Purchaser may retain a copy.</w:t></w:r></w:p>
        <w:p/>
        <w:tbl><w:tr><w:tc><w:p>
         <w:del><w:r><w:delText>Bundled for free.</w:delText></w:r></w:del>
         <w:ins><w:r><w:t>Within nine days.</w:t></w:r></w:ins>
        </w:p></w:tc></w:tr></w:tbl>
        <w:p><w:moveFrom><w:r><w:t>Costs</w:t></w:r></w:moveFrom>
        <w:moveTo><w:r><w:t>Items inclu</w:t></w:r><w:r><w:t>de a gasket.</w:t></w:r></w:moveTo></w:p>""")
        original = file.read_bytes()
        r, = self.scan(file)
        self.assertEqual(r["paragraph_count"], 3)
        self.assertEqual([(v["id"], v["topics"]) for v in r["anchors"]],
                         [("p1", ["permission"]), ("p3", ["duration"]), ("p4", ["inclusion"])])
        self.assertEqual(r["sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(file.read_bytes(), original)
        self.assertFalse(r["semantic_verified"])

    def test_untouched_anchor_survives_text_repair(self):
        clause = "The archive grants rights to all prints including inserts free of charge unless specified."
        before = self.plain("The parcels left theFees are outstanding.\n"
                            "of shall be returned.\n" + clause)
        after = self.plain("The parcels left the depot. Fees are outstanding.\n"
                           "The labels shall be returned.\n" + clause, "after.txt")
        a, b = self.scan(before, after)
        self.assertCountEqual([x["code"] for x in a["alerts"]], ["joined_words", "broken_start"])
        self.assertEqual(b["alerts"], [])
        self.assertEqual(a["anchors"][-1], b["anchors"][-1])
        self.assertEqual(set(b["anchors"][-1]["topics"]),
                         {"permission", "scope", "inclusion", "charges", "exception"})

    def test_chinese_and_incomplete_sentences(self):
        r, = self.scan(self.plain(
            "。展品许可仅限馆内陈列，未经批准不得转授权。\n"
            "附录包括保险条款，费用另付，期限一年。\n"
            "撤展后，双方应当\n\n"
            "清点《记录表。。\n"
            "Supplier shall return the original cardboard boxes together with the packing list "
            "and the signed proof of recei"))
        self.assertCountEqual([a["code"] for a in r["alerts"]],
                              ["leading_punctuation", "dangling_end", "repeated_punctuation",
                               "uneven_delimiters", "possible_truncation"])
        self.assertEqual(r["alerts"][-1]["id"], "L6")
        self.assertIn("permission", r["anchors"][0]["topics"])
        self.assertIn("duration", r["anchors"][1]["topics"])

    def test_formatting_controls(self):
        r, = self.scan(self.plain("1.Hall rentals\n"
                                 "The U.K. team has a 6.25 credit balance.\n"
                                 "A case number...\n"
                                 "https://example.org/data.Fee?b=1\n"
                                 "abc.Market@example.org\n"
                                 "Note.The drawer is empty."))
        self.assertEqual([(a["id"], a["code"]) for a in r["alerts"]], [("L6", "missing_space")])

    def test_incomplete_projection_requires_human_check(self):
        doc = self.doc("""
        <w:p><w:r><w:t>Data fields:</w:t><w:fldChar/></w:r></w:p>
        <w:tbl><w:tr><w:trPr><w:del/></w:trPr><w:tc><w:p>
        <w:r><w:t>Licenses.</w:t></w:r></w:p></w:tc></w:tr></w:tbl>""")
        a, b, c = self.scan(doc, self.plain(" ", "blank.md"),
                            self.plain("%PDF", "render.pdf"), expected=1)
        for f in (a, b, c):
            self.assertEqual(f["status"], "manual")
            self.assertTrue(f["limitations"])
            self.assertFalse(f["anchors"])

    def test_invalid_file_never_masks_other_results(self):
        files = [self.plain("bad", "bad.docx"), self.root / "missing.pdf", self.plain("May enter.")]
        a, b, c = self.scan(*files, expected=2)
        self.assertEqual([a["status"], b["status"], c["status"]], ["invalid", "invalid", "scanned"])
        self.assertTrue(c["anchors"])


if __name__ == "__main__":
    unittest.main()
