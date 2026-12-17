"""Fictional documents only. Exercise revision history and projection invariants."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from xml.dom.minidom import parseString
from tools import word_patch as word


class Patch(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        folder=Path(self.temp.name)
        self.src,self.red,self.clean=(folder/n for n in ("original.docx","red.docx","clean.docx"))
        self.jobs=[dict(paragraph="p2",old="all exhibits",new="selected exhibits"),
                   dict(paragraph="p2",old="special rooms",new="special rooms on request")]
        self.make()

    def make(self,inner=None):
        if inner is None:
            inner='''<w:commentRangeStart w:id="5"/>
            <w:ins w:id="51" w:author="Other"><w:r><w:t>Each </w:t></w:r></w:ins>
            <w:r><w:rPr><w:b/></w:rPr><w:t>pass covers all exhibits and special rooms.</w:t></w:r>
            <w:del w:id="52" w:author="Other"><w:r><w:delText> 2020</w:delText></w:r></w:del>
            <w:commentRangeEnd w:id="5"/><w:r><w:commentReference w:id="5"/></w:r>'''
        main=f'''<w:document xmlns:w="{word.W}" xmlns:mc="urn:mc" xmlns:x="urn:ext" mc:Ignorable="x">
        <w:body><w:p/><w:tbl><w:tblGrid><w:tblGridChange w:id="22"><w:tblGrid/></w:tblGridChange>
        </w:tblGrid><w:tr><w:tc><w:p>{inner}</w:p></w:tc></w:tr></w:tbl>
        <w:p><w:r><w:t>Unrelated page</w:t></w:r></w:p></w:body></w:document>'''
        with ZipFile(self.src,"w") as z:
            z.writestr(word.MAIN,main)
            z.writestr("word/settings.xml",f'<w:settings xmlns:w="{word.W}"><w:trackRevisions/></w:settings>')
            z.writestr("word/comments.xml",f'<w:comments xmlns:w="{word.W}"><w:comment w:id="5"/></w:comments>')
            z.writestr("word/media/example.png",b"untouched")

    def run_patch(self,**opts):
        return word.patch(self.src,self.jobs,self.red,self.clean,"Review",**opts)

    def test_table_edits_and_history(self):
        data=self.src.read_bytes()
        r=self.run_patch(original_sha256=sha256(data).hexdigest())
        self.assertEqual(data,self.src.read_bytes())
        self.assertEqual((r["phrases"],r["paragraphs"]),(2,["p2"]))
        self.assertTrue(r["rollback_verified"])
        self.assertFalse(r["legal_approval"])
        self.assertTrue(all(int(k)>52 for k in r["revision_ids"]))
        for path in (self.red,self.clean):
            with ZipFile(path) as z, ZipFile(self.src) as original:
                self.assertEqual(set(z.namelist()),set(original.namelist()))
                self.assertEqual(z.read("word/comments.xml"),original.read("word/comments.xml"))
                self.assertEqual(z.read("word/media/example.png"),b"untouched")
                xml=z.read(word.MAIN)
                self.assertIn(b'xmlns:x="urn:ext"',xml)
                self.assertIn(b'<w:commentRangeEnd',xml)
                self.assertIn(b'<w:commentReference',xml)
                self.assertIn(b'<w:b/>',xml)
                pp=word.paragraphs(parseString(xml))
                self.assertEqual(word.view(pp["p2"]),"Each pass covers selected exhibits and special rooms on request.")
                self.assertEqual(word.view(pp["p3"]),"Unrelated page")
                if path==self.red:
                    self.assertEqual(word.view(pp["p2"],r["revision_ids"]),"Each pass covers all exhibits and special rooms.")
                    self.assertEqual(xml.count(b'w:author="Other"'),2)
                    self.assertIn(b'w:author="Review"',xml)
                    self.assertIn(b'<w:tblGridChange',xml)
                    self.assertEqual(z.read("word/settings.xml"),original.read("word/settings.xml"))
                else:
                    self.assertNotIn(b'<w:ins',xml)
                    self.assertNotIn(b'<w:del',xml)
                    self.assertNotIn(b'<w:tblGridChange',xml)
                    self.assertNotIn(b'trackRevisions',z.read("word/settings.xml"))

    def test_multi_run_and_utf8(self):
        self.make('<w:r><w:t>包含全部</w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>展厅。</w:t></w:r>')
        self.jobs=[dict(paragraph="p2",old="全部展厅",new="预约展厅")]
        self.run_patch()
        with ZipFile(self.red) as z:
            doc=parseString(z.read(word.MAIN))
            self.assertEqual(word.view(word.paragraphs(doc)["p2"]),"包含预约展厅。")
            self.assertEqual(word.text(doc.getElementsByTagName("w:delText")[0]),"全部")

    def test_missing_overlap_ambiguous_old_revision(self):
        for other in ("Each pass","pass covers all","missing"):
            self.jobs[1]["old"]=other
            with self.assertRaises(ValueError):
                self.run_patch()
        self.make('<w:r><w:t>all exhibits all exhibits</w:t></w:r>')
        self.jobs=self.jobs[:1]
        with self.assertRaises(ValueError):
            self.run_patch()
        self.assertFalse(self.red.exists())
        self.assertFalse(self.clean.exists())

    def test_anchor_and_revision_boundaries(self):
        self.jobs=self.jobs[:1]
        for marker in ('<w:bookmarkStart w:id="10"/>',
                       '<w:del w:id="9"><w:r><w:delText>new</w:delText></w:r></w:del>'):
            self.make('<w:r><w:t>all </w:t></w:r>'+marker+'<w:r><w:t>exhibits</w:t></w:r>')
            with self.assertRaises(ValueError):
                self.run_patch()

    def test_no_overwrite_bad_digest_and_reject_unsafe_xml(self):
        with self.assertRaises(ValueError):
            self.run_patch(original_sha256="wrong")
        self.red.write_bytes(b"kept")
        with self.assertRaises(ValueError):
            self.run_patch()
        self.assertEqual(self.red.read_bytes(),b"kept")
        self.assertFalse(self.clean.exists())
        with self.assertRaises(ValueError):
            word.parse(b'<!DOCTYPE fake><fake/>')

    def test_structural_change_and_field(self):
        self.jobs=self.jobs[:1]
        for prefix in ('<w:pPr><w:rPr><w:del w:id="7"/></w:rPr></w:pPr>',
                       '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'):
            self.make(prefix+'<w:r><w:t>all exhibits</w:t></w:r>')
            with self.assertRaises(ValueError):
                self.run_patch()


if __name__=="__main__":
    unittest.main()
