"""Fictional cases covering the actual CLI en route to, but never simulating, clearance."""
import json
import unittest
from pathlib import Path
import test_docket as harness
from tools import workflow as w

read,write=harness.read,harness.write

class Workflow(unittest.TestCase):
    def setUp(self):
        t=harness.Docket()
        t.setUp()
        self.addCleanup(t.doCleanups)
        self.t=t

    def test_reviewer_cannot_attest_either_including_alias(self):
        t=self.t
        t.prepare()
        for name in ('primary-session','reviewer-session',' REVIEWER-session ','ｐrimary-session'):
            write(t.evidence,dict(t.host,owner=name))
            self.assertIn('cannot attest',t.cli('pin',code=2))

    def test_external_source_is_bound_to_the_actual_records(self):
        t=self.t
        issuer=t.root.parent/'vault.json'
        t.prepare('contract','--register',str(issuer))
        t.cli('pin',code=2)
        expected=t.cli('attestation')
        write(issuer,dict(expected,owner='other'))
        t.cli('pin',code=2)
        write(issuer,expected)
        self.assertEqual(t.cli('pin')['trust'],'external_record_matched')
        self.assertEqual(t.cli('check',code=1)['level'],'deep')
        write(t.res,dict(t.opinion,conclusion='negative'))
        t.cli('check',code=2)

    def test_external_source_must_be_separate(self):
        self.t.cli('init','contract','--register',str(self.t.root/'untrusted.json'),code=2)

    def test_quick_has_no_clearance_or_second_reader(self):
        t=self.t
        t.start('quick')
        self.assertEqual(t.cli('freeze')['level'],'quick')
        out=t.cli('summary')
        self.assertEqual(out['status'],'EXTRACT_ONLY')
        self.assertFalse(out['legal_approval'])
        t.cli('spec','reviewer',code=2)

    def test_raise_level_without_new_agents(self):
        t=self.t
        t.start()
        (t.c/'brief.md').write_text('请核实核心订单的许可范围。')
        self.assertEqual(t.cli('freeze')['level'],'deep')
        t.cli('summary',code=2)

    def test_reject_downgrade(self):
        self.t.cli('init','claim','--level','standard',code=2)

    def test_standard_preview_does_not_certify(self):
        t=self.t
        t.prepare()
        info=t.cli('summary')
        self.assertEqual(info['status'],'ADVISORY_ONLY')
        self.assertEqual(info['findings'],2)
        self.assertFalse(info['legal_approval'] or info['evidence_checked'])
        t.cli('check',code=2)

    def test_assist_and_individual_confirmation(self):
        t=self.t
        t.prepare()
        original=read(t.c/'control/union.json')
        for k in t.opinion['issues']:
            t.opinion['issues'][k]=dict(state='unresolved',reason='待核',proof={})
        write(t.res,t.opinion);write(t.evidence,dict(t.host,records={}))
        info=t.cli('assist')
        self.assertEqual(info['entries'],len(original))
        path=t.c/'host/checklist.json'
        doc=read(path)
        chosen=next(iter(original))
        row=doc['issues'][chosen]
        row.update(reason='Only one account survives.',state='refuted')
        row['facts']['rebutted']=dict(verified=True,reason='Prior account disabled.',locator='Order paragraph 1')
        for fact in row['facts'].values():
            fact.update(verified=True,reason='Checked original exclusion.')
        write(path,doc)
        self.assertEqual(t.cli('apply')['records_added'],3)
        self.assertEqual(read(t.res)['issues'][chosen]['state'],'refuted')
        self.assertEqual(sum(x['state']=='unresolved' for x in read(t.res)['issues'].values()),1)
        t.cli('apply',code=2)
        self.assertEqual(read(t.c/'control/union.json'),original)
        t.cli('pin')
        t.cli('assist',code=2)
        self.assertEqual(t.cli('check',code=1)['status'],'REVIEW')

    def test_explicit_prohibition_triggers_a_check_not_a_conflict(self):
        t=self.t
        t.start()
        (t.c/'inputs/term.txt').write_text('Vendor shall not use the map library.')
        r=t.cli('freeze')
        self.assertEqual(r['checks'],['rights'])
        x=read(t.c/'control/scan.json')['files']['inputs/term.txt']
        self.assertTrue(x['prohibitions'])
        self.assertFalse(x['tensions'])

    def test_same_location_retains_all_obligations(self):
        x=w.queue({'x':{'source':'p3'},'y':{'source':'p3'}},{'a.docx':{}})
        self.assertEqual(x,[{'source':'a.docx p3','ids':['x','y']}])
        self.assertEqual(len(w.queue({'x':{'source':'p3'},'y':{'source':'p3'}},{'a':{},'b':{}})),2)

    def test_wording_alternatives_have_real_source_anchors(self):
        a={'paragraph':'p3','old':'pay immediately','new':'pay promptly'}
        b={'paragraph':'p3','old':'immediately','new':'promptly'}
        bad={'paragraph':'p4','old':'pay now','new':'pay promptly'}
        x=w.proposals({'primary':{'edits':[a]},'reviewer':{'edits':[b,bad]}},{'p3':'We pay immediately.'})
        self.assertEqual(len(x['proposals']),1)
        self.assertEqual(len(x['proposals'][0]['readers']),2)
        self.assertEqual(len(x['invalid']),1)

    def test_prefill_only_changed_paragraphs_and_no_inference(self):
        t=self.t;t.start('edit')
        (t.c/'inputs/original.txt').write_text('Scope.\n10 days')
        t.cli('freeze')
        for r,mode in [('primary','manual'),('reviewer','host')]:
            t.report(r);t.cli('seal',r,'--mode',mode)
        t.cli('join')
        (t.c/'draft/revised.txt').write_text('Scope.\n30 days')
        self.assertEqual(t.cli('prefill')['changed'],['L2'])
        row=read(t.c/'host/minimal-template.json')['L2']
        self.assertEqual((row['source'],row['candidate'],row['required']),('10 days','30 days',[]))
        t.cli('prefill',code=2)
