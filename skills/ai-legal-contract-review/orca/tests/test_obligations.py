import json
from pathlib import Path
import shutil
import unittest
from tools import decision, obligations


class Duties(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).resolve().parents[1] /
                                'examples/obligations.json').read_text(encoding='utf8'))
        self.rows = self.data['evidence']

    def status(self):
        return obligations.evaluate(self.data)[0]

    def row(self, kind):
        return next(r for r in self.rows if r['kind'] == kind)

    def test_reversed_unverified_version_or_other_scope_is_not_evidence(self):
        row = self.row('supply')
        original = dict(row)
        for diff in (dict(actor=row['recipient'], recipient=row['actor']), dict(scope='other'),
                     dict(version='prior'), dict(project='another'), dict(verified=False)):
            row.update(original, **diff)
            result = self.status()
            self.assertEqual(result['states']['supply'], 'unknown')
            self.assertEqual(result['ignored_indices'], [self.rows.index(row)])
            self.assertTrue(result['blockers'])

    def test_actual_performance_and_public_law_independent(self):
        for k in ('authorization', 'performance', 'undertaking', 'regulatory',
                  'contract', 'downstream', 'supply'):
            self.row(k)['value'] = 'no'
            self.assertEqual(self.status()['blockers'], [k + ': no'])
            self.row(k)['value'] = 'yes'
        self.assertEqual(self.status()['status'], 'met')

    def test_conflict_is_not_majority_vote(self):
        row = self.row('authorization')
        self.rows.extend([row.copy(), dict(row, value='no')])
        self.assertEqual(self.status()['blockers'], ['authorization: conflict'])

    def test_unknown_does_not_exempt_undertaking(self):
        self.row('undertaking')['verified'] = False
        self.assertTrue(self.status()['blockers'])
        self.row('flow_down')['verified'] = False
        self.assertEqual(self.status()['blockers'], ['flow_down: unknown'])
        self.row('flow_down').update(value='no', verified=True)
        self.assertFalse(self.status()['blockers'])

    def test_payment_must_be_separately_identified(self):
        self.data['decision'] = 'settlement'
        self.assertEqual(self.status()['status'], 'notTriggered')
        payment = self.row('payment')
        payment['verified'] = False
        self.rows.append(dict(payment, actor='School', recipient='Gallery', value='yes', verified=True))
        self.assertEqual(self.status()['blockers'], ['payment: unknown'])
        payment.update(value='yes', verified=True)
        self.assertEqual(len(self.status()['blockers']), 2)
        for kind in ['payment_basis', 'payment_regulatory']:
            self.rows.append(dict(payment, kind=kind))
        self.assertEqual(self.status()['status'], 'met')
        self.rows.append(dict(payment, value='no'))
        self.assertEqual(self.status()['status'], 'pending')

    def test_no_automatic_activation_from_framework(self):
        self.rows[:] = [self.row('framework')]
        self.data['decision'] = 'framework'
        self.assertFalse(self.status()['blockers'])
        self.data['decision'] = 'activation'
        self.assertTrue(self.status()['blockers'])

    def test_malformed_evidence(self):
        self.row('contract')['verified'] = 'yes'
        with self.assertRaises(ValueError):
            self.status()

    def test_certificate(self):
        lines = []
        self.row('contract')['source'] = 'not included in proof'
        for stage in ['framework', 'activation', 'settlement']:
            self.data['decision'] = stage
            lines += obligations.evaluate(self.data)[1]
        self.assertNotIn('not included', ''.join(lines))
        if shutil.which('lean'):
            cert = decision.certify(lines)
            self.assertEqual(cert['status'], 'verified', cert)
