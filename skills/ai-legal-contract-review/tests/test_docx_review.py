"""Synthetic main parts only. No client files or Word installation required."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import docx_review
from docx_review import inspect_docx


def paragraph(content):
    return f"<w:p>{content}</w:p>"


def cell(content):
    return f"<w:tbl><w:tr><w:tc>{paragraph(content)}</w:tc></w:tr></w:tbl>"


def run(text):
    return f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'


def revision(number, text, kind="ins", author="Reviewer"):
    content = run(text) if kind == "ins" else f"<w:r><w:delText>{text}</w:delText></w:r>"
    return (f'<w:{kind} w:id="{number}" w:author="{author}" w:date="2025-01-01T00:00:00Z">'
            f"{content}</w:{kind}>")


class DocxReview(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.count = 0

    def doc(self, body, prefix="", extra=None):
        self.count += 1
        path = self.root / f"sample{self.count}.docx"
        xml = (prefix + '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
               f"<w:body>{body}</w:body></w:document>")
        with ZipFile(path, "w", ZIP_DEFLATED) as package:
            package.writestr("word/document.xml", xml)
            if extra:
                package.writestr(extra, xml)
        return path

    def test_table_old_redlines_and_new_codepoints(self):
        head = paragraph("") + paragraph(run("Term"))
        old = revision(17, "cancel", "del") + revision(18, "days")
        split = old.replace(run("days"), run("da") + run("ys"))
        a = self.doc(head + cell(run("30 ") + old))
        b = self.doc(head + cell(revision(19, "30", "del") + revision(20, "十𠀀日") + run(" ") + split))
        c = self.doc(head + cell(run("十𠀀日 days")))
        snapshot = [p.read_bytes() for p in (a, b, c)]
        self.assertEqual(inspect_docx(str(a), b, c), {
            "paragraphs": [{"id": "p3", "before": "30 days", "after": "十𠀀日 days",
                            "removed": 2, "inserted": 3}], "flags": []})
        self.assertEqual([p.read_bytes() for p in (a, b, c)], snapshot)

    def test_split_runs_controls_and_same_old_marks_only(self):
        a = self.doc(paragraph(run("A B") + revision(7, "C") + "<w:r><w:tab/><w:br/></w:r>"))
        b = self.doc(paragraph(run("A ") + "<w:hyperlink>" + run("B") + "</w:hyperlink>"
                               + revision(7, "C") + "<w:r><w:tab/><w:cr/></w:r>"))
        self.assertEqual(inspect_docx(a, b), {"paragraphs": [], "flags": []})

    def test_old_annotation_integrity_including_restored_position(self):
        mark = revision(7, "old", "del")
        source = self.doc(paragraph(run("A") + mark + run("B")))
        for change in ("", mark.replace("Reviewer", "Other"), mark.replace("2025", "2026"),
                       revision(8, "old", "del"), revision(7, "other", "del"), revision(7, "old")):
            with self.subTest(change=change):
                draft = self.doc(paragraph(run("A") + change + run("B")))
                self.assertEqual(inspect_docx(source, draft), {
                    "paragraphs": [], "flags": [{"code": "old_revision_changed", "id": "p1"}]})
        moved = self.doc(paragraph(mark + run("AB")))
        self.assertEqual(inspect_docx(source, moved)["flags"][0]["code"], "old_revision_changed")

    def test_silent_edit_with_or_without_tracking(self):
        source = self.doc(paragraph(run("Pay 30")) + paragraph(run("A")))
        draft = self.doc(paragraph(run("May ") + revision(1, "30", "del") + revision(2, "60"))
                         + paragraph(run("B")))
        result = inspect_docx(source, draft)
        self.assertEqual(result["flags"], [{"code": "silent_edit", "id": "p1"},
                                           {"code": "missing_tracking", "id": "p2"}])
        self.assertEqual(result["paragraphs"][1]["inserted"], 0)

    def test_retained_clean_marks_and_unrelated_clean_edit(self):
        a = self.doc(paragraph(run("Fee")) + paragraph(run("Term")))
        b = self.doc(paragraph(run("Fee") + revision(3, "s")) + paragraph(run("Term")))
        c = self.doc(paragraph(revision(4, "Fees")) + paragraph(run("Terms")))
        self.assertEqual(inspect_docx(a, b, c)["flags"], [
            {"code": "clean_has_revisions", "id": "p1"},
            {"code": "clean_text_mismatch", "id": "p2"}])

    def test_count_net_zero_replacement_and_pure_deletion(self):
        a = self.doc(paragraph(run("ABC")) + paragraph(run("D")))
        b = self.doc(paragraph(revision(0, "ABC", "del") + revision(1, "ABC"))
                     + paragraph(revision(2, "D", "del")))
        self.assertEqual(inspect_docx(a, b), {"flags": [], "paragraphs": [
            dict(id="p1", before="ABC", after="ABC", removed=3, inserted=3),
            dict(id="p2", before="D", after="", removed=1, inserted=0)]})

    def test_ambiguous_revision_metadata(self):
        source = self.doc(paragraph(run("A")))
        for change in (revision(3, "A", author=" "), revision("x", "A"), revision(3, ""),
                       revision(3, "A").replace('w:id="3"', ""), revision(3, "A") + revision("03", "B")):
            with self.subTest(change=change):
                draft = self.doc(paragraph(change))
                self.assertEqual(inspect_docx(source, draft)["flags"],
                                 [{"code": "ambiguous_revision", "id": "p1"}])

    def test_unsupported_content_cannot_silently_disappear(self):
        source = self.doc(paragraph(run("A")))
        for change in ("<w:pPr><w:rPr><w:del/></w:rPr></w:pPr>", "<w:moveFrom/>",
                       "<w:r><w:rPr><w:rPrChange/></w:rPr></w:r>", "<w:r><w:drawing/></w:r>",
                       "<w:r><w:fldChar/></w:r>", "<w:sdt/>", "<w:r><w:delText>X</w:delText></w:r>",
                       revision(1, "A").replace(run("A"), revision(2, "A"))):
            with self.subTest(change=change):
                draft = self.doc(paragraph(change + run("A")))
                self.assertEqual(inspect_docx(source, draft)["flags"][0]["code"], "unsupported_docx")

    def test_ambiguous_alignment(self):
        source = self.doc(paragraph(run("A")))
        for changed in (self.doc(cell(run("A"))), self.doc(paragraph(run("A")) + paragraph(""))):
            self.assertEqual(inspect_docx(source, changed)["flags"],
                             [{"code": "structure_mismatch", "id": "revised"}])
            self.assertEqual(inspect_docx(source, source, changed)["flags"],
                             [{"code": "structure_mismatch", "id": "clean"}])

    def test_bounded_zip_and_xml(self):
        source = self.doc(paragraph(run("A")))
        bad = self.root / "invalid.docx"
        bad.write_bytes(b"plain text")
        for draft in (bad, self.doc("<w:p>"), self.doc(paragraph(""), extra="word/DOCUMENT.xml")):
            self.assertEqual(inspect_docx(source, draft)["flags"], [{"code": "invalid_docx", "id": "revised"}])
        dtd = self.doc(paragraph(run("A")), prefix="<!DOCTYPE document>")
        self.assertEqual(inspect_docx(source, dtd)["flags"][0]["code"], "unsupported_docx")
        deep = self.doc(paragraph("<w:hyperlink>" * 65 + run("A") + "</w:hyperlink>" * 65))
        self.assertEqual(inspect_docx(source, deep)["flags"][0]["code"], "docx_limit")
        with patch.object(docx_review, "_MAX_XML", 32):
            self.assertEqual(inspect_docx(source, source)["flags"], [{"code": "docx_limit", "id": "original"}])

    def test_unchanged_grid_history_requires_exact_identity(self):
        def grid(a="700", b="700", number="2"):
            old = (f'<w:tblGridChange w:id="{number}"><w:tblGrid>'
                   f'<w:gridCol w:w="{b}"/></w:tblGrid></w:tblGridChange>') if b else ""
            return f'<w:tblGrid><w:gridCol w:w="{a}"/>{old}</w:tblGrid>'
        def sample(g):
            return self.doc(cell(run("Entry")).replace("<w:tbl>","<w:tbl>"+g))
        old = sample(grid())
        accepted = sample(grid(b=None))
        self.assertEqual(inspect_docx(old,old,accepted)["flags"],[])
        for draft in (sample(grid(number="4")), accepted, sample(grid("701","701")),
                      sample(grid("700","701")),sample(grid()+grid())):
            self.assertTrue(inspect_docx(old,draft)["flags"])
        for clean in (old, sample(grid("701",None))):
            self.assertTrue(inspect_docx(old,old,clean)["flags"])
        bad = sample(grid().replace('w:w="700"/>','w:w="700"><w:ins/></w:gridCol>'))
        self.assertTrue(inspect_docx(bad,bad)["flags"])

    def test_standalone_page_break_retained_in_place_only(self):
        br = '<w:r><w:br w:type="page"/></w:r><w:r><w:rPr/></w:r>'
        other = paragraph(run("Page two"))
        original = self.doc(paragraph(br)+other)
        self.assertEqual(inspect_docx(original,original,original)["flags"],[])
        moved = self.doc(other+paragraph(br))
        missing = self.doc(paragraph("")+other)
        for bad in [moved, missing]:
            self.assertTrue(inspect_docx(original,bad)["flags"])
            self.assertTrue(inspect_docx(original,original,bad)["flags"])
        for text in (run("Start")+br, br+'<w:r><w:fldChar/></w:r>'):
            bad = self.doc(paragraph(text))
            self.assertEqual(inspect_docx(bad,bad)["flags"][0]["code"],"unsupported_docx")
