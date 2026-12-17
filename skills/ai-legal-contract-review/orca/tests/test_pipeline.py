from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from tools import pipeline as p

class Integration(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.case=Path(tmp.name)
        for d in ('inputs','draft','control'):
            (self.case/d).mkdir()
        self.cfg=p.read(p.ROOT/'workflow.json')
        self.scope={'route':'edit','word':False}
        self.scan={'files':{'contract':{'tensions':[{'id':'L1'}]}}}
        (self.case/'control/scan.json').write_text(json.dumps(self.scan))
        self.before=p.read(p.ROOT/'examples/rights.json')
        self.before['reviewer']='review-session'
        self.after=deepcopy(self.before)
        for r in self.after['rules']:
            if r['id'] in ('merge','bundle'):
                r['action']='access'
        self.minimum=p.read(p.ROOT/'examples/minimal.json')
        (self.case/'inputs/original.txt').write_text(self.minimum['source'])
        (self.case/'draft/revised.txt').write_text(self.minimum['candidate'])
        self.host={'owner':'review-session','modules':{'prior_rights':self.before,
            'rights':self.after,'minimal':{'L1':self.minimum}}}
    def result(self):
        r={'blockers':[]}
        statements=[]
        p.attach(self.case,self.scope,self.cfg,self.host,r,statements)
        self.assertTrue(statements)
        return r
    def test_before_witnesses_and_after(self):
        r=self.result()
        self.assertEqual(r['blockers'],[])
        self.assertEqual(len(r['modules']['prior_rights']['witnesses']),2)
        self.assertFalse(r['modules']['rights']['witnesses'])
        self.after['rules'][2]['action']='use'
        self.assertTrue(self.result()['blockers'])
    def test_cannot_discard_a_scenario(self):
        self.after['scenarios'].pop()
        with self.assertRaises(ValueError):self.result()
    def test_must_check_actual_text(self):
        (self.case/'draft/revised.txt').write_text('Another draft.')
        with self.assertRaises(ValueError):self.result()
    def test_no_unchecked_paragraph(self):
        self.host['modules']['minimal']={}
        with self.assertRaises(ValueError):self.result()
    def test_cannot_rely_on_use_for_sublicensing(self):
        self.after['required'][0]['action']='sublicense'
        report,lines=p.rights.evaluate(self.after)
        self.assertTrue(report['blockers'])
        self.assertTrue(any('.sublicense' in line for line in lines))
    def test_scope_and_trigger(self):
        self.assertEqual(p.required(self.cfg,self.scope,self.scan),['minimal','prior_rights','rights'])
        self.assertEqual(p.required(self.cfg,{'route':'contract'},{'files':{}}),[])
        self.assertEqual(p.required(self.cfg,{'route':'deal'},{'files':{}}),['obligations'])
        self.assertEqual(p.required(self.cfg,{'route':'product','checks':['rights']},self.scan),['rights'])
        self.assertEqual(p.required(self.cfg,{'route':'claim'},self.scan),['grounds'])
    def test_demo_on_real_compiler_when_present(self):
        lean=bool(shutil.which('lean'))
        result=p.demo(not lean)
        self.assertEqual(result['results']['conflicts_before_first_second_both'],[2,1,1,0])
        self.assertEqual(result['certificate']['status'],'verified' if lean else 'skipped',result)
        self.assertFalse(result['legal_approval'])
