import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import legal
from tools.scan_text import scan


class Trigger(unittest.TestCase):
    def test_right_and_condition_survive_word_fixes(self):
        with TemporaryDirectory() as t, patch.object(legal,'ROOT',Path(t)):
            c=Path(t)/'case'
            for sub in ['control','reports','host']:
                (c/sub).mkdir(parents=True)
            for role in legal.ROLES:
                legal.save(c/'reports'/(role+'.json'),{'issues':{}})
            file=c/'terms.txt'
            file.write_text('If a package includes new modules, Customer is granted a license to those modules at no additional charge.\nThe price includes delivery.\n',encoding='utf8')
            result=scan(file)
            legal.save(c/'control/scan.json',dict(files={'terms':result}))
            s={'snapshot':'a'*64,'sealed':{r:{} for r in legal.ROLES}}
            legal.join(c,s,dict(prior={},required={},protected={},route='contract'))
            union=legal.read(c/'control/union.json')
            self.assertEqual(len(union),1,union)
            self.assertIn('L1',next(iter(union.values()))['source'])
            self.assertEqual(next(iter(legal.read(c/'resolution.json')['issues'].values()))['state'],'unresolved')


    def test_distinct_rights_without_pricing_or_edits(self):
        with TemporaryDirectory() as t, patch.object(legal,'ROOT',Path(t)):
            c=Path(t)/'case'
            for sub in ['control','reports','host']:
                (c/sub).mkdir(parents=True)
            for role in legal.ROLES:
                legal.save(c/'reports'/(role+'.json'),{'issues':{}})
            f=c/'gallery.txt'
            f.write_text('A gallery may sublicense to its affiliates, permit contractors to access the archive and publicly display the works.\nThe ticket costs ten dollars.')
            legal.save(c/'control/scan.json',dict(files={'gallery':scan(f)}))
            state={'snapshot':'a'*64,'sealed':{r:{} for r in legal.ROLES}}
            legal.join(c,state,dict(prior={},required={},protected={},route='contract'))
            matters=legal.read(c/'control/union.json')
            self.assertEqual(len({row['question'] for row in matters.values()}),3)
            self.assertTrue(all(r['source']=='gallery L1' for r in matters.values()))

    def test_chinese_negative_permission_needs_human_interpretation(self):
        with TemporaryDirectory() as t:
            f=Path(t)/'terms.txt'
            f.write_text('不得转许可，不能允许第三方访问，也不得公开展示作品。')
            r=scan(f)['anchors'][0]
            self.assertEqual(set(r['rights']),{'onward_license','third_party_use','public_content'})


    def test_wrapped_text_keeps_locators_and_hard_defects_separate(self):
        with TemporaryDirectory() as t, patch.object(legal,'ROOT',Path(t)):
            c=Path(t)/'case'
            for sub in ['control','reports','host']:
                (c/sub).mkdir(parents=True)
            for role in legal.ROLES:
                legal.save(c/'reports'/(role+'.json'),{'issues':{}})
            f=c/'terms.txt'
            f.write_text('The shipment is subject to\n'*6+'The vendor holds theFees collected.\n')
            data=scan(f)
            self.assertEqual(len(data['alerts']),7)
            legal.save(c/'control/scan.json',dict(files={'terms':data}))
            state={'snapshot':'c'*64,'sealed':{r:{} for r in legal.ROLES}}
            legal.join(c,state,dict(prior={},required={},protected={},route='contract'))
            rows=list(legal.read(c/'control/union.json').values())
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[0]['source'].count('dangling_end'),6)
            self.assertIn('L6',rows[0]['source'])
            self.assertEqual(rows[1]['question'],'joined_words')


class Mandate(unittest.TestCase):
    def test_report_and_rewrite_have_different_authority(self):
        row={'time':'weekly reconciliation'}
        for how,auth,blocked in [('flag',{},False),('keep',{},False),('change',{},True),
              ('change',{'time':{'verified':True,'subject':'weekly reconciliation',
                 'locator':'approved instruction 2','permission':'monthly'}},False),
              ('change',{'time':{'verified':True,'subject':'different deal',
                 'locator':'approved instruction 2','permission':'monthly'}},True)]:
            proofs=[]
            issues=[]
            legal.mandate(row,{'time':how},auth,proofs,issues)
            self.assertEqual(bool(issues),blocked)
            self.assertIn('WithinMandate',proofs[0])
        with self.assertRaises(ValueError):
            legal.mandate(row,{},{},[],[])
