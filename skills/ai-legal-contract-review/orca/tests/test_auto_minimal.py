"""Fictional drafts. The advisory result must never replace the actual draft."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools import minimal, pipeline, word_patch


class AutomaticComparison(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.c = Path(tmp.name)
        for folder in ('inputs', 'draft', 'control'):
            (self.c / folder).mkdir()
        (self.c / 'control/scan.json').write_text('{"files":{}}')
        self.scope = dict(route='edit', word=False)
        self.original = self.c / 'inputs/original.txt'
        self.draft = self.c / 'draft/revised.txt'
        self.plan = pipeline.read(pipeline.ROOT / 'examples/minimal.json')

    def write(self):
        self.original.write_text(self.plan['source'], encoding='utf-8')
        self.draft.write_text(self.plan['candidate'], encoding='utf-8')

    def preview(self):
        return pipeline.audit_edits(self.c, self.scope, {'L1': self.plan})

    def formal(self, owner='review-session', plans=None, **extra):
        if plans is None:
            plans = {'L1': self.plan}
        host = dict(owner=owner, modules={'minimal': plans}, **extra)
        result, proofs = {'blockers': []}, []
        pipeline.attach(self.c, self.scope, pipeline.read(pipeline.ROOT / 'workflow.json'),
                        host, result, proofs)
        return result, proofs

    def test_joint_withdrawal_blocks_even_if_all_single_withdrawals_fail(self):
        self.plan.update(source='Print red blue', candidate='Send blue red',
                         required=['Send', 'red', 'blue'], forbidden=['Print red blue'],
                         edits=[dict(old='Print', new='Send'), dict(old='red', new='blue'),
                                dict(old='blue', new='red')], preserve=[], alternatives=[])
        self.write()
        saved = deepcopy(self.plan)
        original = minimal.evaluate(self.plan)[0]
        self.assertFalse(original['blockers'])
        self.assertEqual(original['withdrawal_safe'], [False] * 3)
        preview = self.preview()
        actual, proofs = self.formal()
        self.assertEqual(preview['paragraphs'], actual['modules']['minimal'])
        self.assertEqual(preview['blockers'], actual['blockers'])
        self.assertTrue(actual['blockers'])
        report = preview['paragraphs']['L1']
        self.assertEqual(report['candidate_sha256'], original['candidate_sha256'])
        self.assertEqual(report['status'], 'review')
        advice = report['shortlist']
        self.assertEqual((advice['reason'], advice['considered']), ('smaller_subset', 8))
        self.assertFalse(advice['legal_approval'] or preview['legal_approval'])
        proposed = advice['proposed_subset']
        self.assertEqual(proposed['removed_indices'], [1, 2])
        self.assertEqual(proposed['candidate'], 'Send red blue')
        self.assertEqual((report['changed_characters'], proposed['report']['changed_characters']), (23, 9))
        self.assertEqual(report['alternatives'][-1], (9, True))
        self.assertIn('(9,true)', proofs[0])
        self.assertIn('= false := by decide', proofs[0])
        self.assertNotIn('Send', ''.join(proofs))
        self.assertEqual(saved, self.plan)
        self.assertEqual(self.original.read_text(), saved['source'])
        self.assertEqual(self.draft.read_text(), saved['candidate'])

    def test_locked_term_restored_only_in_advice(self):
        self.plan['edits'].append(dict(old='fixed', new='variable'))
        self.plan['candidate'] = self.plan['candidate'].replace('fixed', 'variable')
        self.write()
        report = self.preview()['paragraphs']['L1']
        for reason in ('protected_terms_changed', 'unnecessary edit 2', 'out_of_scope'):
            self.assertIn(reason, report['blockers'])
        self.assertEqual(report['shortlist']['proposed_subset']['kept_indices'], [0, 1])
        self.assertIn('variable', self.draft.read_text())

    def test_both_edits_needed_or_no_admissible_subset(self):
        self.write()
        preview = self.preview()
        self.assertFalse(preview['blockers'] or preview['legal_approval'])
        info = preview['paragraphs']['L1']['shortlist']
        self.assertEqual(info['reason'], 'no_smaller_subset')
        self.assertIsNone(info['proposed_subset'])
        self.plan['required'].append('Unmet requirement.')
        info = self.preview()['paragraphs']['L1']['shortlist']
        self.assertEqual(info['reason'], 'no_valid_subset')
        self.assertIsNone(info['proposed_subset'])

    def test_missing_goal_or_mismatch_is_never_permission_to_edit(self):
        self.write()
        self.plan.update(required=[], forbidden=[], preserve=[])
        result = self.preview()
        self.assertIn(['minimal', 'L1', 'shortlist missing_target'], result['blockers'])
        self.plan['edits'].pop()
        report = self.preview()['paragraphs']['L1']
        self.assertIn('candidate_mismatch', report['blockers'])
        self.assertIsNone(report['shortlist']['proposed_subset'])

    def test_maximum_eight_then_stop_and_report_other_limits(self):
        for n in (8, 9):
            old, new = ['a'+str(i) for i in range(n)], ['b'+str(i) for i in range(n)]
            self.plan.update(source=' '.join(old), candidate=' '.join(new),
                             edits=[dict(old=a, new=b) for a, b in zip(old, new)],
                             required=new, forbidden=old, preserve=[], alternatives=[])
            self.write()
            info = self.preview()['paragraphs']['L1']['shortlist']
            self.assertEqual(info['considered'], 256 if n == 8 else 0)
            self.assertEqual(info['reason'], 'no_smaller_subset' if n == 8 else 'too_many_edits')
        self.plan = pipeline.read(pipeline.ROOT / 'examples/minimal.json')
        for extra, count, reason in (('', 13, 'too_many_alternatives'), ('x'*12001, 0, 'source_too_long')):
            self.plan['alternatives'] = [[] for _ in range(count)]
            for key in ('source', 'candidate'):
                self.plan[key] += extra
            self.write()
            preview = self.preview()
            self.assertIn(['minimal', 'L1', 'shortlist '+reason], preview['blockers'])
            self.assertEqual(preview['paragraphs']['L1']['shortlist']['considered'], 0)

    def test_real_files_and_identity_cannot_be_substituted(self):
        self.write()
        with self.assertRaisesRegex(ValueError, 'independent edit reviewer'):
            self.formal(owner='other')
        self.draft.write_text('Different draft')
        with self.assertRaisesRegex(ValueError, 'different actual text'):
            self.preview()
        self.draft.write_text(self.plan['candidate']+'\nPay extra.')
        with self.assertRaisesRegex(ValueError, 'paragraph structure changed'):
            self.preview()
        self.draft.unlink()
        self.draft.symlink_to(self.original)
        with self.assertRaisesRegex(ValueError, 'copy files locally'):
            self.preview()

    def test_no_change_needs_reason(self):
        self.write()
        self.draft.write_bytes(self.original.read_bytes())
        pre = pipeline.audit_edits(self.c, self.scope, {})
        self.assertIn('explain decision to keep original', pre['blockers'])
        formal, _ = self.formal(plans={}, no_change_reason='Original terms meet the agreed conditions.')
        self.assertFalse(formal['blockers'])

    def test_every_paragraph_including_newline_and_word_projection(self):
        self.original.write_text(self.plan['source']+'\n'+self.plan['source'])
        self.draft.write_text(self.plan['candidate']+'\n'+self.plan['candidate'])
        with self.assertRaisesRegex(ValueError, 'every changed paragraph'):
            self.preview()
        first = dict(self.plan, source=self.plan['source']+'\n', candidate=self.plan['candidate']+'\n')
        result = pipeline.audit_edits(self.c, self.scope, {'L1': first, 'L2': self.plan})
        self.assertEqual(list(result['paragraphs']), ['L1', 'L2'])
        for file, key in ((self.original, 'source'), (self.draft, 'candidate')):
            with ZipFile(file.with_suffix('.docx'), 'w') as z:
                z.writestr(word_patch.MAIN,
                           f'<w:document xmlns:w="{word_patch.W}"><w:body><w:p/><w:p><w:r>'
                           f'<w:t>{self.plan[key]}</w:t></w:r></w:p></w:body></w:document>')
        word = pipeline.audit_edits(self.c, dict(self.scope, word=True), {'p2': self.plan})
        self.assertEqual(word['paragraphs']['p2'], result['paragraphs']['L2'])

    def test_risky_original_not_offered_as_replacement(self):
        source = '本许可包括整个软件，并涵盖所有附加组件。仅限原有功能。'
        self.plan.update(source=source, candidate='仅限原有功能。', required=['仅限原有功能。'],
                         forbidden=[], edits=[dict(old=source.split('。')[0]+'。', new='')],
                         preserve=[], alternatives=[])
        self.write()
        result = self.preview()
        info = result['paragraphs']['L1']['shortlist']
        self.assertEqual(info['reason'], 'subset_permission_tension')
        self.assertTrue(result['blockers'])
        self.assertIsNone(info['proposed_subset'])
