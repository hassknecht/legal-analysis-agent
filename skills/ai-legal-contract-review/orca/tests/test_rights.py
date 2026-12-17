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


class Prohibitions(unittest.TestCase):
    def setUp(self):
        self.case = json.loads((Path(__file__).resolve().parents[1]/'examples/rights.json').read_text())
        self.case['scenarios'] = self.case['scenarios'][:1]
        self.ban = dict(id='ban', kind='forbid', action='use', features=['maps'],
                        scope=self.case['scope'], when={}, operative=True,
                        source='Fictional map restriction', verified=True)
        self.case['rules'] = [self.ban]
        self.case['required'] = [dict(scenario='merged', action='use',
                                      feature='maps', status='excluded')]

    def evaluate(self):
        report, lines = rights.evaluate(self.case)
        states = {(r['scenario'], r['action'], r['feature']): r['status']
                  for r in report['outcomes']}
        return report, states, lines

    def test_prohibition_and_limit_have_opposite_reach(self):
        report, states, lines = self.evaluate()
        self.assertEqual(report['status'], 'checked')
        self.assertEqual(states['merged', 'use', 'maps'], 'excluded')
        self.assertEqual(states['merged', 'use', 'search'], 'unknown')
        self.assertEqual(states['merged', 'access', 'maps'], 'unknown')
        self.assertEqual(states['merged', 'sublicense', 'maps'], 'unknown')
        self.assertIn('.forbid,.use,.named [2]', lines[0])
        self.assertNotIn(self.ban['source'], ''.join(lines))
        self.ban['kind'] = 'limit'
        report, states, _ = self.evaluate()
        self.assertEqual(states['merged', 'use', 'maps'], 'unknown')
        self.assertEqual(states['merged', 'use', 'search'], 'excluded')
        self.assertEqual(report['status'], 'review')

    def test_blanket_sublicense_ban_leaves_use_and_access_distinct(self):
        self.ban.update(action='sublicense', features='all')
        self.case['rules'].append(dict(self.ban, id='base', kind='grant', action='use',
                                       source='Fictional use grant'))
        self.case['required'][0]['action'] = 'sublicense'
        report, states, _ = self.evaluate()
        self.assertEqual(report['blockers'], [])
        for feature in ('maps', 'search'):
            self.assertEqual(states['merged', 'sublicense', feature], 'excluded')
            self.assertEqual(states['merged', 'use', feature], 'permitted')
            self.assertEqual(states['merged', 'access', feature], 'unknown')

    def test_conflict_retains_each_exclusion_and_requires_authority(self):
        self.case['rules'].extend([
            dict(self.ban, id='base', kind='grant', source='Fictional map licence'),
            dict(self.ban, id='scope', kind='limit', features='original', source='Scope clause')])
        report, states, lines = self.evaluate()
        self.assertEqual(states['merged', 'use', 'maps'], 'conflict')
        witness, = report['witnesses']
        self.assertEqual((witness['grants'], witness['limits']), (['base'], ['ban', 'scope']))
        self.assertEqual(witness['sources']['ban'], self.ban['source'])
        self.assertIn('⟨[2],[1,3],.conflict⟩', ''.join(lines))
        edge = dict(winner='ban', loser='base', scope=self.case['scope'], authorized=False,
                    verified=True, source='Fictional replacement')
        self.case['overrides'] = [edge]
        self.assertEqual(self.evaluate()[1]['merged', 'use', 'maps'], 'conflict')
        edge['authorized'] = True
        resolved, states, verified = self.evaluate()
        self.assertEqual(states['merged', 'use', 'maps'], 'excluded')
        self.assertEqual(resolved['blockers'], [])
        if shutil.which('lean'):
            cert = decision.certify(lines + verified)
            self.assertEqual(cert['status'], 'verified', cert)

    def test_exclusive_conditions_and_missing_facts(self):
        self.ban['when'] = {'combinedOnly': False}
        self.case['rules'].append(dict(self.ban, id='jointUse', kind='grant',
                                       when={'combinedOnly': True}, source='Combined offer'))
        self.case['scenarios'].append(dict(id='joint', when={'combinedOnly': True},
                                           source='Fictional joint offer', verified=True))
        self.case['required'].append(dict(scenario='joint', action='use',
                                          feature='maps', status='permitted'))
        report, states, _ = self.evaluate()
        self.assertFalse(report['witnesses'])
        self.assertFalse(report['blockers'])
        self.assertEqual(states['merged', 'use', 'maps'], 'excluded')
        self.assertEqual(states['joint', 'use', 'maps'], 'permitted')
        self.case['scenarios'][0]['when'].pop('combinedOnly')
        report, states, _ = self.evaluate()
        self.assertIn(['merged', 'conditions not established', ['combinedOnly']], report['blockers'])
        self.assertNotIn(('merged', 'use', 'maps'), states)

    def test_unverified_and_inoperative_prohibitions_do_not_exclude(self):
        for field in ('verified', 'operative'):
            with self.subTest(field=field):
                self.case['rules'] = [dict(self.ban, **{field: False})]
                report, states, _ = self.evaluate()
                self.assertEqual(states['merged', 'use', 'maps'], 'unknown')
                self.assertEqual(report['status'], 'review')

    def test_prohibition_cues_are_separate_from_tensions(self):
        for text in ('未经许可，不得使用某项服务。', '不得使用素材库。', '严禁访问地图模块。',
                     '不得将素材库转许可给第三方。', '不得转许可。', '禁止将本服务用于模型训练。',
                     'Licensee shall not use maps.', 'The user must not access the asset library.',
                     'The licensee may not sub-license.', 'No sublicensing.',
                     'Use of the software is prohibited.', 'The API may not be accessed.'):
            with self.subTest(text=text):
                cue, = rights.inspect_prohibition(text)
                self.assertEqual(set(cue), {'question', 'effect'})
                self.assertTrue(all(isinstance(v, str) and v for v in cue.values()))
                self.assertFalse(rights.inspect_text(text))

    def test_unrelated_prohibitions_do_not_trigger_licence_review(self):
        for text in ('不得拖延付款。', '不得转让本合同。', '禁止使用明火。', '不得使用现金支付服务费。',
                     '不得阻止客户使用该服务。', '允许使用素材库。', '乙方不得退货。另可使用服务。',
                     'Buyer shall not use cash.', 'No late payments.', 'Do not block access to the service.',
                     'Supplier must not suspend the services.', 'Licensee may use all features.'):
            with self.subTest(text=text):
                self.assertEqual(rights.inspect_prohibition(text), [])


if __name__=='__main__':
    unittest.main()
