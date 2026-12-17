"""Fictional catalogue. Tests do not exchange any legal text with a compiler."""
import json
from pathlib import Path
import shutil
import unittest
from tools import rights, decision


class Licence(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((Path(__file__).resolve().parents[1]/'examples/rights.json').read_text())
        self.rules={x['id']:x for x in self.data['rules']}

    def corrected(self):
        for k in ('merge','bundle'):
            self.rules[k]['action']='access'

    def edge(self,key):
        return dict(winner='restricted', loser=key, source='Signed amendment section 3',
                    scope=self.data['scope'], verified=True, authorized=True)

    def test_witnesses_and_correction(self):
        before,lines=rights.evaluate(self.data)
        self.assertEqual(before['status'],'review')
        self.assertEqual([(w['scenario'],w['feature'],w['grants'],w['limits']) for w in before['witnesses']],
                         [('merged','maps',['merge'],['restricted']),('joint','maps',['bundle'],['restricted'])])
        self.rules['merge']['action']='access'
        findings,partial=rights.evaluate(self.data)
        self.assertEqual([w['grants'] for w in findings['witnesses']],[['bundle']])
        self.corrected()
        after,more=rights.evaluate(self.data)
        self.assertEqual(after['status'],'checked')
        self.assertFalse(after['blockers'])
        self.assertTrue(any(o['action']=='access' and o['feature']=='maps' and o['status']=='permitted'
                            for o in after['outcomes']))
        self.data['overrides']=[]
        self.rules['merge']['action']='use'
        self.data['overrides'].append(self.edge('merge'))
        effective,priority=rights.evaluate(self.data)
        self.assertEqual(effective['status'],'checked')
        if shutil.which('lean'):
            cert=decision.certify(lines+partial+more+priority)
            self.assertEqual(cert['status'],'verified',cert)

    def test_inactive_replacement_cannot_silence(self):
        self.data['overrides']=[self.edge('merge')]
        self.rules['restricted']['when']={'combinedOnly':True}
        report,_=rights.evaluate(self.data)
        self.assertIn(['merged','use','maps','required effect not established','excluded'],report['blockers'])
        self.assertEqual(len(report['witnesses']),1)

    def test_unauthorized_override_does_not_remove_evidence(self):
        self.data['overrides']=[dict(self.edge('merge'),authorized=False)]
        report,_=rights.evaluate(self.data)
        self.assertEqual(len(report['witnesses']),2)
        self.assertIn(['restricted','merge','missing replacement authority'],report['blockers'])
        self.data['overrides']=[self.edge('merge'),dict(self.edge('restricted'),winner='merge')]
        with self.assertRaises(ValueError):
            rights.evaluate(self.data)

    def test_unread_or_out_of_scope(self):
        self.corrected()
        self.rules['base']['verified']=False
        result,_=rights.evaluate(self.data)
        self.assertIn(['rules/base','unverified'],result['blockers'])
        self.rules['base']['scope']='Draft B'
        with self.assertRaises(ValueError):
            rights.evaluate(self.data)

    def test_no_award_from_free_or_limit(self):
        self.corrected()
        self.rules['base']['operative']=False
        report,_=rights.evaluate(self.data)
        self.assertTrue(report['blockers'])
        for x in report['outcomes']:
            if x['action']=='use' and x['feature']=='search':
                self.assertEqual(x['status'],'unknown')

    def test_price_cannot_override_and_type_confusion_rejected(self):
        self.data['overrides']=[dict(self.edge('merge'),winner='noFee')]
        with self.assertRaises(ValueError):
            rights.evaluate(self.data)
        self.data['overrides']=[]
        self.rules['merge']['when']['repackaged']=1
        with self.assertRaises(ValueError):
            rights.evaluate(self.data)

    def test_unknown_condition_blocks_instead_of_false(self):
        self.corrected()
        self.data['scenarios'][0]['when'].pop('repackaged')
        result,_=rights.evaluate(self.data)
        self.assertIn(['merged','conditions not established',['repackaged']],result['blockers'])

    def test_no_source_text_in_certificate(self):
        self.rules['merge']['source']='Private rule\n#eval 1'
        report,lines=rights.evaluate(self.data)
        self.assertNotIn('#eval',''.join(lines))
        self.assertNotIn('Catalogue',''.join(lines))
        self.assertIn('#eval',report['witnesses'][0]['sources']['merge'])
        self.rules['merge']['features']='.all #eval 2'
        with self.assertRaises(ValueError):
            rights.evaluate(self.data)

    def test_bilingual_form_clues(self):
        report=rights.inspect_text('The licence includes (i) maps or (ii) if merged, the entire archive system. '
                                   'It also covers all related tools. Use is limited to prior functions.')
        self.assertEqual(len(report),1)
        self.assertIn('entire archive system',report[0]['effect'])
        self.assertIn('all related tools',report[0]['effect'])
        self.assertTrue(rights.inspect_text('本许可包括整个软件，并涵盖所有附加组件。仅限原有功能。'))
        self.assertFalse(rights.inspect_text('Included fees: the whole charge.'))
        self.assertFalse(rights.inspect_text('The grant includes access to all related tools solely to use prior functions.'))
        self.assertFalse(rights.inspect_text('The licence includes all tools.'))
        self.assertFalse(rights.inspect_text('Access is limited to original functions.'))


if __name__=='__main__':
    unittest.main()
