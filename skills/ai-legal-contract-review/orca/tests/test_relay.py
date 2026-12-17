"""Synthetic cases only. Replace the native CLI at the Orca transport boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools import decision as d, relay


def example(name):
    return d.read(Path(__file__).resolve().parents[1] / 'examples' / ('relay_' + name + '.json'))


class CapacityTests(TestCase):
    def test_limit_and_reserve(self):
        result = relay.capacity(example('budget'))
        self.assertEqual(result['remaining'], 2)
        self.assertEqual(result['action'], 'continue')
        self.assertEqual(result['reasons'], ['session.seconds', 'session.tools', 'session.turns'])
        self.assertEqual(result['limits']['run.cost'], 12)

    def test_local_limits_handoff(self):
        for k in ['context', 'turns', 'tools', 'seconds']:
            fields = example('budget')
            row = fields['session'][k]
            row[1] = row[0] - row[2]
            result = relay.capacity(fields)
            self.assertEqual((result['action'], result['remaining']), ('handoff', 0))

    def test_empty_session_cannot_fit(self):
        fields = example('budget')
        fields['session']['turns'] = [3, 0, 2, 2]
        self.assertEqual(relay.capacity(fields)['action'], 'hold')

    def test_case_exhausted_or_generation_too_large(self):
        fields = example('budget')
        fields['run']['seconds'] = [80, 60, 1, 20]
        fields['session']['seconds'][1] = 150
        self.assertEqual(relay.capacity(fields)['action'], 'hold')
        fields = example('budget')
        fields['generation'] = [1000, 1001]
        self.assertEqual(relay.capacity(fields)['action'], 'hold')

    def test_unknown_is_not_unbounded(self):
        fields = example('budget')
        fields['session']['turns'][0] = None
        for data in [{}, fields, {'session': fields['session']}]:
            status = relay.capacity(data)
            self.assertIsNone(status['remaining'])
            self.assertEqual(status['action'], 'hold')

    def test_fractional_cost(self):
        fields = example('budget')
        fields['run']['cost'] = [0.3, 0.1, 0.1, 0.1]
        self.assertEqual(relay.capacity(fields)['remaining'], 1)

    def test_invalid_budget(self):
        for bad in (True, -1, 0, 1.5, '1', float('nan')):
            fields = example('budget')
            fields['session']['turns'][3] = bad
            with self.assertRaises(ValueError):
                relay.capacity(fields)


class QueueTests(TestCase):
    def test_staged_dependencies(self):
        tasks = example('queue')
        self.assertEqual(relay.queue(tasks)['ready'], ['P3'])
        tasks['P3']['state'] = 'complete'
        self.assertEqual(relay.queue(tasks)['ready'], ['G1'])
        tasks['G1']['state'] = 'running'
        self.assertEqual(relay.queue(tasks)['ready'], [])
        tasks['G1']['state'] = 'complete'
        self.assertEqual(relay.queue(tasks)['ready'], ['S1'])

    def test_lost_task_does_not_restart_or_unlock_any_dependent(self):
        tasks = example('queue')
        tasks['P2']['state'] = 'lost'
        plan = relay.queue(tasks)
        self.assertEqual(plan['ready'], [])
        self.assertTrue({'G1', 'P3', 'S1', 'G2'} <= set(plan['blocked']))

    def test_cycle_missing_premature_and_duplicate_work(self):
        for patch_row in [dict(depends=['G2']), dict(depends=['X']), dict(state='running')]:
            tasks = example('queue')
            tasks['G1'].update(patch_row)
            with self.assertRaises(ValueError):
                relay.queue(tasks)
        for row in [dict(handoff_of='P1'), dict(repair_of='P2'), dict(key='scopeA'),
                    dict(reader='session3'), dict(reader=' Ｓession3 '), dict(reader='reader')]:
            tasks = example('queue')
            tasks['P4'] = dict(role='primary', state='pending', **row)
            with self.assertRaises(ValueError):
                relay.queue(tasks)

    def test_role_is_stable(self):
        tasks = example('queue')
        tasks['P3']['role'] = 'reviewer'
        with self.assertRaises(ValueError):
            relay.queue(tasks)

    def test_no_reset_of_second_repair_by_handoff(self):
        tasks = {k: v for k, v in example('queue').items() if k.startswith('P')}
        tasks['P3'].update(state='partial', new_source='S1#4')
        tasks['P4'] = dict(role='primary', state='returned', handoff_of='P3')
        tasks['P5'] = dict(role='primary', state='pending', repair_of='P4')
        with self.assertRaises(ValueError):
            relay.queue(tasks)
        tasks['P5']['new_source'] = ' s1#4 '
        with self.assertRaises(ValueError):
            relay.queue(tasks)
        tasks['P5']['new_source'] = 'S2#3'
        self.assertEqual(relay.queue(tasks)['ready'], ['P5'])
        tasks['P5']['state'] = 'returned'
        tasks['P6'] = dict(role='primary', state='pending', repair_of='P5', new_source='S3#4')
        with self.assertRaises(ValueError):
            relay.queue(tasks)


class RelayTests(TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.case = Path(td.name) / 'C17'
        self.control = self.case / 'control'
        self.control.mkdir(parents=True)
        (self.case / 'reports').mkdir()
        self.out = self.case / 'reports' / 'G1.json'
        self.args = (self.case, 'G1', 'fixture', 'Private clause text.')
        self.row = {'id': 'T1', 'dispatchId': 'D1', 'status': 'completed'}
        self.calls = []
        self.fail = False
        cli = patch.object(relay.transport, '_call', side_effect=self.simulated)
        cli.start()
        self.addCleanup(cli.stop)

    def simulated(self, op, *args):
        self.calls.append((op, args))
        if op == 'worker-start' and self.fail:
            raise ValueError('uncertain')
        return {
            'run-create': {'run': {'id': 'R1'}},
            'task-create': {'task': {'id': 'T1'}},
            'worker-start': {'taskId': 'T1', 'dispatchId': 'D1', 'state': 'running'},
            'task-list': {'tasks': [self.row]},
        }[op]

    def test_local_text_and_live_confirmation(self):
        launched = relay.launch(*self.args, True)
        self.assertEqual(launched['output'], 'reports/G1.json')
        self.assertNotIn('Private clause text', str(self.calls))
        self.assertNotIn('Private clause text', (self.control / 'receipt.json').read_text())
        self.assertIn('matters/C17/control/relay_G1_', str(self.calls))
        self.assertIn('matters/C17/reports/G1.json', str(self.calls))
        self.assertEqual(relay.inspect(self.case)['remote'], {'T1': 'completed'})
        with self.assertRaises(ValueError):
            relay.confirm(*self.args)
        self.out.write_text('{}')
        self.assertEqual(relay.confirm(*self.args)['output_sha256'], d.sha(b'{}'))
        self.row['status'] = 'failed'
        with self.assertRaises(ValueError):
            relay.confirm(*self.args)

    def test_wrong_job_agent_dispatch_and_edited_packet(self):
        relay.launch(*self.args, True)
        self.out.write_text('{}')
        for args in [(*self.args[:2], 'other', self.args[3]), (*self.args[:3], 'new text')]:
            with self.assertRaises(ValueError):
                relay.confirm(*args)
        self.row['dispatchId'] = 'D2'
        with self.assertRaises(ValueError):
            relay.confirm(*self.args)
        self.row['dispatchId'] = 'D1'
        next(self.control.glob('relay_G1_*.md')).write_text('changed')
        with self.assertRaises(ValueError):
            relay.confirm(*self.args)

    def test_task_file_and_output_bound_to_receipt(self):
        source = self.control / 'task.md'
        source.write_text('Local only.')
        args = (*self.args[:3], {'task': 'control/task.md', 'output': 'reports/G1.json'})
        relay.launch(*args, True)
        self.out.write_text('{}')
        self.assertEqual(relay.confirm(*args)['job'], 'G1')
        (self.case / 'reports/G2.json').write_text('{}')
        with self.assertRaises(ValueError):
            relay.confirm(*args[:3], {**args[3], 'output': 'reports/G2.json'})
        source.write_text('Altered.')
        with self.assertRaises(ValueError):
            relay.confirm(*args)

    def test_no_duplicate_dispatch_or_destination(self):
        relay.launch(*self.args, True)
        with self.assertRaises(ValueError):
            relay.launch(*self.args, True)
        with self.assertRaises(ValueError):
            relay.launch(self.case, 'G2', 'fixture', {'text': 'other', 'output': 'reports/G1.json'}, True)
        self.assertEqual(len(self.calls), 3)

    def test_uncertain_worker_never_retried(self):
        self.fail = True
        with self.assertRaises(ValueError):
            relay.launch(*self.args, True)
        for job in ['G1', 'G2']:
            with self.assertRaises(ValueError):
                relay.launch(self.case, job, *self.args[2:], True)
        self.assertEqual(len(self.calls), 3)

    def test_approval_destination_and_symlinks(self):
        with self.assertRaises(ValueError):
            relay.launch(*self.args, False)
        (self.case / 'reports' / 'sub').symlink_to(self.control, target_is_directory=True)
        for name in ['../out.json', 'reports/../out.json', 'control/state.json', '/tmp/x.json',
                     'reports/sub/x.json', 'reports/x.txt', 'reports//x.json']:
            with self.assertRaises(ValueError):
                relay.launch(*self.args[:3], {'text': 'fake', 'output': name}, True)
        self.out.write_text('{}')
        with self.assertRaises(ValueError):
            relay.launch(*self.args, True)
        self.assertEqual(self.calls, [])
