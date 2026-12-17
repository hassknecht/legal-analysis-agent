"""Fictional archive-service agreement and per-issue evidence."""
from copy import deepcopy
import json
import unittest

from tools import assist, decision as d


def record(fact, reason, locator='索引订单第3段'):
    return {fact: dict(verified=True, locator=locator, reason=reason)}


class Checklist(unittest.TestCase):
    def setUp(self):
        issue = dict(source='索引订单第3段', question='甲可获得第二份索引吗？', effect='乙可能需要另行交付')
        self.rows = dict(a=issue, b=deepcopy(issue))
        self.res = dict(snapshot='fictional', conclusion='hold', handling={'fee': 'keep'},
                        issues={k: dict(state='unresolved', proof={}, reason='待核') for k in self.rows})
        self.host = dict(snapshot='fictional', owner='', records={}, change_authority={},
                         full_text_checked=False, modules={})
        self.bundle = self.rows, self.res, self.host
        self.groups, self.form = assist.prepare(*self.bundle)

    def fill(self, key='a', state='refuted'):
        self.host['owner'] = 'independent-session'
        entry = self.form['issues'][key]
        entry.update(state=state, reason='已核订单约定的交付数量')
        facts = entry['facts']
        facts['supported'].update(verified=True, reason='原件明确了交付对象')
        facts['reviewed'].update(verified=True, reason='独立核对了附表与数量')
        if state == 'refuted':
            facts.update(record('rebutted', '订单明确只交付一份'))
        return facts

    def test_display_groups_keep_ids_and_distinct_risks(self):
        self.assertEqual(len(self.groups), 1)
        self.assertEqual(self.groups[0]['ids'], ['a', 'b'])
        rows = self.rows
        for name, updates in dict(
            other_source=dict(source='另一订单第3段'),
            paragraph=dict(source='索引订单第4段'),
            price=dict(question='第二份如何计价？'),
            risk=dict(effect='丙须交付'),
            party=dict(actor='甲'), other_party=dict(actor='乙'),
            vague=dict(source='索引订单.docx'), vague_again=dict(source='索引订单.docx'),
            page=dict(source='索引订单.pdf 第2页'), page_again=dict(source='索引订单.pdf 第2页'),
            many=dict(source='index.docx p3, p8'), many_again=dict(source='index.docx p3, p8'),
            pdf=dict(source='index.pdf p1'), pdf_again=dict(source='index.pdf p1'),
        ).items():
            rows[name] = dict(rows['a'], **updates)
            self.res['issues'][name] = deepcopy(self.res['issues']['a'])
        groups, form = assist.prepare(*self.bundle)
        self.assertEqual(len(groups), len(rows)-1)
        self.assertCountEqual([k for g in groups for k in g['ids']], list(rows))
        self.assertEqual(set(form['issues']), set(rows))
        for g in groups:
            for item in g['items']:
                self.assertEqual(item['effect'], rows[item['id']]['effect'])

    def test_independent_versions_and_precise_locations(self):
        for loc in ('inputs/order.docx p3', 'note.txt L8', 'terms, paragraph 2', 'Order §4.2'):
            with self.subTest(loc=loc):
                keys = ('primary_123456abcd00_x', 'reviewer_123456abcd00_y', 'primary_abcd12345600_x')
                rows = {k: dict(self.rows['a'], source=loc) for k in keys}
                res = dict(self.res, issues={k: self.res['issues']['a'] for k in keys})
                groups, _ = assist.prepare(rows, res, self.host)
                self.assertEqual([g['ids'] for g in groups], [list(keys[:2]), [keys[2]]])

    def test_unchanged_round_trip_and_empty_docket(self):
        groups, form = json.loads(json.dumps([self.groups, self.form]))
        self.assertEqual(self.groups, groups)
        for entry in form['issues'].values():
            for item in entry['facts'].values():
                self.assertIs(item['verified'], False)
        self.assertEqual(assist.apply(*self.bundle, form), (self.res, self.host))
        res = dict(self.res, issues={})
        groups, form = assist.prepare({}, res, self.host)
        self.assertEqual(groups, [])
        self.assertEqual(assist.apply({}, res, self.host, form), (res, self.host))

    def test_individual_evidence_and_unresolved_survive(self):
        self.fill()
        before = deepcopy(self.bundle)
        result, updated = assist.apply(*self.bundle, self.form)
        self.assertEqual(self.bundle, before)
        report, _ = d.evaluate(list(self.rows), result['issues'], updated['records'])
        self.assertTrue(report['issues']['a']['established'])
        self.assertFalse(report['issues']['b']['established'])
        self.assertEqual(result['issues']['b'], self.res['issues']['b'])
        self.assertEqual(len(updated['records']), 3)
        self.assertEqual(updated['change_authority'], {})
        self.assertFalse(updated['full_text_checked'])
        self.assertEqual(result['conclusion'], 'hold')
        self.assertEqual(result['handling'], {'fee': 'keep'})
        for ref in updated['records']:
            self.assertEqual(ref, d.token(ref))
        with self.assertRaises(ValueError):
            assist.apply(self.rows, result, updated, self.form)

    def test_partial_facts_kept_open(self):
        self.host['owner'] = 'independent-session'
        entry = self.form['issues']['a']
        entry['facts']['supported'].update(verified=True, reason='交付主体已核')
        entry['reason'] = '缺少生效附表，暂不能决定是否另行交付'
        result, updated = assist.apply(*self.bundle, self.form)
        self.assertEqual(result['issues']['a']['state'], 'unresolved')
        self.assertEqual(len(updated['records']), 1)
        self.assertEqual(result['issues']['a']['reason'], entry['reason'])

    def test_added_facts_for_fixed_and_existing_requirements(self):
        for state in ('fixed', 'existing'):
            with self.subTest(state=state):
                self.host['owner'] = 'independent-session'
                refs = {}
                if state == 'existing':
                    for fact in ('authorized', 'exactApproval'):
                        self.host['records'][fact] = dict(issue='a', fact=fact, verified=True,
                                                         reason='有权人接受该风险', locator='虚构批复第2段')
                        refs[fact] = {'ref': fact}
                _, self.form = assist.prepare(*self.bundle)
                facts = self.fill(state=state)
                facts.update(refs)
                for fact in d.EXITS[state]:
                    if fact not in refs:
                        facts.update(record(fact, '已查交付安排 ' + fact))
                result, host = assist.apply(*self.bundle, self.form)
                report, _ = d.evaluate(list(self.rows), result['issues'], host['records'])
                self.assertTrue(report['issues']['a']['established'])
                if refs:
                    with self.assertRaises(ValueError):
                        assist.apply(self.rows, self.res, dict(self.host, owner='swapped'), self.form)

    def test_reject_bulk_false_or_missing_attestation(self):
        facts = self.fill()
        for patch in (dict(verified=False), dict(verified=1), dict(reason=''), dict(locator='待核')):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                form = deepcopy(self.form)
                form['issues']['a']['facts']['supported'].update(patch)
                assist.apply(*self.bundle, form)
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, dict(self.form, verified=True))
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, dict(self.form, change_authority={}))
        facts.pop('rebutted')
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, self.form)
        self.assertEqual(self.host['records'], {})

    def test_no_copy_no_new_or_dropped_issue(self):
        self.fill()
        a = self.form['issues']['a']
        for entries in (dict(a=a), dict(a=a, b=a), dict(self.form['issues'], c=a)):
            with self.assertRaises(ValueError):
                assist.apply(*self.bundle, dict(self.form, issues=entries))
        with self.assertRaises(ValueError):
            assist.prepare(self.rows, dict(self.res, issues={}), self.host)

    def test_cannot_make_approval_evidence(self):
        facts = self.fill(state='accepted')
        facts.update(record('authorized', '自行声明'))
        facts.update(record('exactApproval', '自行接受'))
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, self.form)
        for key, fact in [('role', 'authorized'), ('approval', 'exactApproval')]:
            self.host['records'][key] = dict(issue='a', fact=fact, locator='虚构批复第2段',
                                             reason='已核具体风险及权限', verified=True)
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, self.form)
        _, self.form = assist.prepare(*self.bundle)
        facts = self.fill(state='accepted')
        facts.update(authorized={'ref': 'role'}, exactApproval={'ref': 'approval'})
        result, host = assist.apply(*self.bundle, self.form)
        self.assertEqual(len(host['records']), 4)
        report, _ = d.evaluate(list(self.rows), result['issues'], host['records'])
        self.assertTrue(report['issues']['a']['established'])
        facts['exactApproval'] = {'ref': 'role'}
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, self.form)
        self.fill(key='b', state='accepted').update(authorized={'ref': 'role'}, exactApproval={'ref': 'approval'})
        facts['exactApproval'] = {'ref': 'approval'}
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, self.form)

    def test_cannot_replace_prior_records_or_resolutions(self):
        self.fill()
        result, host = assist.apply(*self.bundle, self.form)
        _, form = assist.prepare(self.rows, result, host)
        self.assertEqual(assist.apply(self.rows, result, host, form), (result, host))
        for patch in (dict(state='fixed'), dict(reason='另一结论'), dict(facts={}),
                      dict(facts=dict(form['issues']['a']['facts'],
                                      **record('reviewed', '替换旧核证')))):
            with self.assertRaises(ValueError):
                changed = deepcopy(form)
                changed['issues']['a'].update(patch)
                assist.apply(self.rows, result, host, changed)
        with self.assertRaises(ValueError):
            _, fresh = assist.prepare(self.rows, self.res, host)
            fresh['issues']['a'] = self.form['issues']['a']
            assist.apply(self.rows, self.res, host, fresh)

    def test_snapshot_owner_and_binding(self):
        self.fill()
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, dict(self.form, snapshot='other'))
        for updates in (dict(owner=''), dict(delivery={'checked': True}), dict(snapshot='other')):
            with self.assertRaises(ValueError):
                assist.apply(self.rows, self.res, dict(self.host, **updates), self.form)
        self.rows['a']['effect'] = '改变了权利主体'
        with self.assertRaises(ValueError):
            assist.apply(*self.bundle, self.form)


if __name__ == '__main__':
    unittest.main()
