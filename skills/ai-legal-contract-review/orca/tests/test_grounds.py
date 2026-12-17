"""Fictional claim data, including an independent review of contrary evidence."""
import copy
from pathlib import Path
import shutil
import unittest

from tools import decision as d, grounds

SAMPLE = Path(__file__).resolve().parents[1]/'examples/grounds.json'


class Grounds(unittest.TestCase):
    def setUp(self):
        self.x = d.read(SAMPLE)
        self.candidate = self.x['candidates'][0]
        self.elements = self.candidate['elements']
        self.rule = self.x['evidence']['rules']['order']
        self.findings = self.x['evidence']['findings']

    def verdict(self):
        return grounds.evaluate(self.x)[0]

    def did_not_arise(self):
        self.elements[0]['application'] = self.findings[0]['polarity'] = 'no'
        self.findings[0]['reason'] = 'Receipt rejected.'

    def test_supported_and_sanitized(self):
        report, lines = grounds.evaluate(self.x)
        self.assertEqual((report['result'], report['blockers']), ('yes', []))
        self.assertEqual(report['paths'][0]['survives'], 'yes')
        self.assertEqual(d.evaluate_paths(report['paths'])[0], 'yes')
        self.assertTrue(all(line.isascii() or all(ord(c)<128 or c in '⟨⟩' for c in line)
                            for line in lines))
        self.assertNotIn(self.x['claimant'], str(lines))
        self.assertNotIn(self.findings[0]['source'], str(lines))

    def test_no_user_supplied_stage_results(self):
        self.candidate.update(basis='yes', arose='yes', survives='yes', enforceable='yes')
        with self.assertRaises(ValueError):
            self.verdict()

    def test_adverse_assessment_cannot_support_yes(self):
        _, old = grounds.evaluate(self.x)
        self.findings[0]['polarity'] = 'no'
        r, new = grounds.evaluate(self.x)
        self.assertEqual(r['result'], 'unknown')
        self.assertIn('evidence=no', str(r['blockers']))
        self.assertNotEqual(old, new)
        self.elements[0]['application'] = 'no'
        self.assertEqual(self.verdict()['result'], 'no')

    def test_cannot_change_text_or_stage_and_reuse_facts(self):
        for key,value in [('proposition','A different fact.'), ('phase','basis'), ('kind','defeater')]:
            old = self.elements[0][key]
            self.elements[0][key] = value
            with self.assertRaisesRegex(ValueError, 'predicate'):
                self.verdict()
            self.elements[0][key] = old

    def test_conflicting_and_unverified_evidence(self):
        self.findings.append(dict(self.findings[0],polarity='no',source='Separate exhibit'))
        self.elements[0]['application'] = 'conflict'
        report = self.verdict()
        self.assertEqual(report['issues']['order']['elements']['trigger']['observed'], 'conflict')
        self.assertEqual(report['result'], 'unknown')
        self.findings[0]['verified'] = False
        self.findings[-1]['verified'] = False
        self.elements[0]['application'] = 'unknown'
        self.assertEqual(self.verdict()['result'], 'unknown')

    def test_defeater_must_be_negated(self):
        self.elements[1]['application'] = self.findings[1]['polarity'] = 'yes'
        self.assertEqual(self.verdict()['paths'][0]['survives'], 'no')

    def test_wrong_recipient_or_version_evidence_rejected(self):
        for k in grounds.CONTEXT:
            ev = self.x['evidence']['subject']
            ev[k] = 'Elsewhere'
            with self.assertRaisesRegex(ValueError, 'context'):
                self.verdict()
            ev[k] = self.x[k]

    def test_scope_and_dates(self):
        for key in grounds.REL:
            self.rule[key] = 'Other'
            self.assertEqual(self.verdict()['paths'][0]['basis'], 'no')
            self.rule[key] = self.x[key]
        self.rule['until'] = self.x['date']
        self.assertEqual(self.verdict()['result'], 'yes')
        self.rule['until'] = '2026-05-07'
        self.assertEqual(self.verdict()['result'], 'no')
        self.rule['verified'] = False
        self.assertEqual(self.verdict()['result'], 'unknown')
        self.rule['from'] = '2027-05-07'
        with self.assertRaises(ValueError):
            self.verdict()

    def test_missing_and_orphan_elements(self):
        self.elements.pop()
        with self.assertRaisesRegex(ValueError, 'fact omitted'):
            self.verdict()
        self.rule['elements'].pop()
        with self.assertRaisesRegex(ValueError, 'unassigned evidence'):
            self.verdict()
        self.findings.pop()
        self.assertEqual(self.verdict()['result'], 'unknown')

    def test_negative_needs_reviewed_coverage(self):
        self.did_not_arise()
        self.assertEqual(self.verdict()['result'], 'no')
        self.x['coverage']['candidates'].append('other')
        r = self.verdict()
        self.assertEqual((r['examined_result'],r['result']), ('no','unknown'))
        self.assertTrue(r['blockers'])
        self.x['coverage'].update(candidates=['order'],verified=False)
        self.assertEqual(self.verdict()['result'], 'unknown')

    def test_disjoint_alternatives(self):
        alt = copy.deepcopy(self.candidate)
        alt.update(basis_id='other',basis_source='Alternative')
        self.x['candidates'].append(alt)
        self.x['evidence']['rules']['other'] = dict(self.rule,basis_source='Alternative')
        self.findings.extend([dict(x, basis_id='other') for x in self.findings])
        self.did_not_arise()
        r = self.verdict()
        self.assertEqual(r['result'], 'yes')
        self.assertFalse(r['coverage'])
        self.assertFalse(r['blockers'])

    def test_real_kernel_when_installed(self):
        lines = grounds.evaluate(self.x)[1]
        self.did_not_arise()
        lines += grounds.evaluate(self.x)[1]
        self.x['coverage']['verified'] = False
        lines += grounds.evaluate(self.x)[1]
        self.findings.append(dict(self.findings[0],polarity='yes',source='Other'))
        self.elements[0]['application'] = 'conflict'
        lines += grounds.evaluate(self.x)[1]
        if shutil.which('lean'):
            cert = d.certify(lines)
            self.assertEqual(cert['status'],'verified', cert)


if __name__ == '__main__':
    unittest.main()
