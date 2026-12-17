import json
from pathlib import Path
import shutil
import unittest
from tools import decision, minimal


class LiteralEdits(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).resolve().parents[1] /
                                'examples/minimal.json').read_text(encoding='utf8'))

    def check(self):
        return minimal.evaluate(self.data)[0]

    def test_two_individually_necessary_edits(self):
        result = self.check()
        self.assertEqual(result['blockers'], [])
        self.assertEqual(result['withdrawal_safe'], [False, False])
        self.data['edits'].pop()
        self.assertIn('candidate_mismatch', self.check()['blockers'])

    def test_hidden_edit_and_changed_protected_clause(self):
        self.data['candidate'] = self.data['candidate'].replace('fixed', 'variable')
        self.data['edits'].append({'old': 'fixed', 'new': 'variable'})
        b = self.check()['blockers']
        self.assertIn('protected_terms_changed', b)
        self.assertIn('out_of_scope', b)
        self.assertIn('unnecessary edit 2', b)

    def test_merged_rewrite_crosses_two_distinct_targets(self):
        self.data['edits'] = [dict(old=self.data['source'],
                                   new=self.data['candidate'].replace(' and ', ' or '))]
        self.data['candidate'] = self.data['edits'][0]['new']
        self.assertEqual(self.check()['blockers'], ['out_of_scope'])

    def test_insert_with_offset_and_deletion(self):
        self.data.update(source='只可复制所有档案。', candidate='只可复制原档案。',
                         required=['原档案'], forbidden=['所有'], preserve=['只可复制'],
                         edits=[dict(old='所有',new=''),dict(old='',start=6,new='原')],
                         alternatives=[])
        self.assertFalse(self.check()['blockers'])

    def test_original_is_acceptable(self):
        self.data.update(candidate=self.data['source'], edits=[], forbidden=[],
                         required=['Fees remain fixed.'], alternatives=[])
        self.assertFalse(self.check()['blockers'])
        self.data.update(candidate=self.data['source'].replace('forever','always'),
                         edits=[dict(old='forever',new='always')])
        self.assertIn('keep original', self.check()['blockers'])

    def test_cheaper_alternative(self):
        self.data.update(source='Please respond rapidly and visibly today.',
                         candidate='Please respond today.', forbidden=['rapidly and visibly '],
                         required=['today.'], preserve=['Please respond '],
                         edits=[dict(old='rapidly and visibly ', new='')],
                         alternatives=[[dict(old='rapidly and ', new='')]])
        self.assertEqual(self.check()['blockers'], ['cheaper alternative 0'])

    def test_bad_offset_and_overlapping_matches(self):
        for edit in [dict(old='forever',new='',start=True), dict(old='a',new='b'),
                     dict(old='proofs forever',new='proofs never'),
                     dict(old='proofs forever',new='')]:
            self.data['edits'].append(edit)
            with self.assertRaises(ValueError):
                self.check()
            self.data['edits'].pop()

    def test_certificate(self):
        lines = minimal.evaluate(self.data)[1]
        self.data['candidate'] += ' Extra.'
        lines += minimal.evaluate(self.data)[1]
        self.assertNotIn('Extra', ''.join(lines))
        if shutil.which('lean'):
            cert = decision.certify(lines)
            self.assertEqual(cert['status'], 'verified', cert)
