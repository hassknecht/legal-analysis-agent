"""Fictional Word structures. Never flatten prior revisions to permit a new edit."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from tools import word_patch as word


class StructuralChanges(unittest.TestCase):
    def test_existing_revisions_reported_together_and_kept_intact(self):
        xml = f'''<w:document xmlns:w="{word.W}"><w:body>
            <w:p><w:r><w:t>Print two posters.</w:t></w:r></w:p>
            <w:p><w:ins w:id="7" w:author="Prior author">
                <w:commentRangeStart w:id="14"/><w:r><w:t>Private text</w:t></w:r>
            </w:ins></w:p>
            <w:p><w:pPr><w:rPr><w:del w:id="8"/></w:rPr></w:pPr></w:p>
            <w:p><w:sdt><w:sdtContent><w:ins w:id="9"><w:r><w:t>Text</w:t></w:r>
            </w:ins></w:sdtContent></w:sdt></w:p>
            <w:tbl><w:tr><w:trPr><w:del w:id="10"/></w:trPr><w:tc><w:p/></w:tc></w:tr></w:tbl>
            </w:body></w:document>'''
        with TemporaryDirectory() as folder:
            src, red, clean = (Path(folder)/n for n in ('original.docx', 'red.docx', 'clean.docx'))
            with ZipFile(src, 'w') as archive:
                archive.writestr(word.MAIN, xml)
            saved = src.read_bytes()
            edits = [dict(paragraph='p1', old='two', new='three')]
            with self.assertRaisesRegex(ValueError, 'complex existing revision') as context:
                word.patch(src, edits, red, clean)
            message = str(context.exception)
            for kind in ('complex inline ins', 'paragraph mark del', 'content control ins', 'table row del'):
                self.assertIn(kind+'=1', message)
            self.assertNotIn('Private text', message)
            self.assertNotIn('Prior author', message)
            self.assertEqual(src.read_bytes(), saved)
            self.assertFalse(red.exists() or clean.exists())

    def test_single_structural_change_still_fails(self):
        for node in ('<w:trPr><w:ins w:id="1"/></w:trPr>',
                     '<w:pPr><w:rPr><w:ins w:id="2"/></w:rPr></w:pPr>',
                     '<w:moveTo/>', '<w:cellMerge/>', '<w:altChunk/>'):
            with self.subTest(node=node), self.assertRaises(ValueError):
                word.parse(f'<w:document xmlns:w="{word.W}"><w:body>{node}</w:body></w:document>'.encode())
