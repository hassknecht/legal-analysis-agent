"""Private, synthetic fixtures for company facts and optional successor suggestions."""
from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import legal
import test_docket as harness
from tools import decision as d, precedent as p

KIT = Path(__file__).resolve().parents[1]


def save(f, value):
    f.write_text(json.dumps(value), encoding='utf-8')


def day(offset):
    return (date.today() + timedelta(days=offset)).isoformat()


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.private = Path(tmp.name).resolve()
        self.root = self.private / 'kit'
        self.c = self.root/'matters'/'Current'
        (self.c/'inputs').mkdir(parents=True)
        (self.c/'inputs/term.txt').write_text('One account.')
        (self.c/'brief.md').write_text('Review transfer.')
        self.catalog = self.private/'precedent_catalog.json'
        self.source = self.private/'precedent_source.json'
        shutil.copyfile(KIT/'examples'/self.source.name, self.source)
        self.data = d.read(KIT/'examples'/self.catalog.name)
        self.fact, self.position = self.data['records']
        for r in self.data['records']:
            r.update(approved_on=day(-40), effective_from=day(-30), valid_until=day(60))
        self.ctx = d.read(KIT/'examples/precedent_scope.json')['precedent']
        self.ctx.update(library=str(self.catalog), as_of=day(-10), valid_until=day(20))
        self.scope = dict(case='Current', route='contract', protected={}, word=False, previous=None,
                          prior={}, precedent=self.ctx)
        save(self.catalog, self.data)
        save(self.c/'scope.json', self.scope)

    def freeze(self):
        save(self.catalog, self.data)
        return p.freeze(self.c, self.scope, self.root)


class Company(Fixture):
    def test_facts_and_positions_separate_and_optional(self):
        result = self.freeze()
        self.assertEqual(result['facts'][0]['value'], self.fact['value'])
        self.assertEqual(result['positions'][0]['references'][0]['source'], self.position['source'])
        self.assertEqual(result['carry']['status'], 'none')
        del self.ctx['library']
        self.assertEqual(self.freeze()['facts'], [])
        del self.scope['precedent']
        self.assertEqual(self.freeze(), {})

    def test_match_every_coordinate_and_exception_exactly(self):
        for axis in p.AXES:
            with self.subTest(axis=axis), patch.dict(self.ctx, {axis:'Different'}):
                result = self.freeze()
                self.assertFalse(result['facts'] or result['positions'])
        self.ctx['exceptions'] = ['Pilot','Nonstandard']
        self.assertFalse(self.freeze()['positions'])
        self.position['exceptions'] = ['Nonstandard','Pilot']
        self.assertEqual(len(self.freeze()['positions']), 1)
        self.ctx['exceptions'].append('Nonstandard')
        with self.assertRaises(ValueError):
            self.freeze()

    def test_unapproved_local_and_fuzzy_records_are_excluded(self):
        self.fact.update(approved=1)
        self.position.update(case=self.c.name)
        result = self.freeze()
        self.assertFalse(result['facts'] or result['positions'])
        self.ctx['product'] = '*'
        with self.assertRaises(ValueError):
            self.freeze()

    def test_dedup_preserves_authorities_and_conflict_withholds_value(self):
        extra = dict(self.fact, id='Other', approved_by='OtherOwner')
        self.data['records'].append(extra)
        facts = self.freeze()['facts']
        self.assertEqual(len(facts), 1)
        self.assertEqual(len(facts[0]['references']), 2)
        extra.update(value='No cap')
        result = self.freeze()
        self.assertFalse(result['facts'])
        self.assertEqual(result['conflicts'][0]['reason'], 'inconsistent')

    def test_expired_replacement_does_not_revive_the_old_record(self):
        replacement = dict(self.fact, id='Next', value='Two accounts', effective_from=day(-25),
                           supersedes=[self.fact['id']])
        self.data['records'].append(replacement)
        self.assertEqual(self.freeze()['facts'][0]['value'], 'Two accounts')
        replacement['valid_until'] = day(-1)
        result = self.freeze()
        self.assertFalse(result['facts'])
        self.assertEqual(result['conflicts'][0]['reason'], 'expired')
        replacement['supersedes'] = [self.position['id']]
        with self.assertRaises(ValueError):
            self.freeze()

    def test_new_replacement_after_review_date_withholds_previous_value(self):
        self.data['records'].append(dict(self.fact,id='Next',value='New',effective_from=day(-3),
                                         supersedes=[self.fact['id']]))
        result = self.freeze()
        self.assertFalse(result['facts'])
        self.assertEqual(result['conflicts'][0]['reason'],'changed_since_review_date')

    def test_wrong_period_never_uses_stale_facts(self):
        self.ctx['valid_until'] = day(-1)
        self.assertFalse(self.freeze()['facts'])
        self.ctx.update(as_of=day(1), valid_until=day(10))
        self.assertFalse(self.freeze()['positions'])

    def test_duplicate_id_and_source_tampering(self):
        self.position['id'] = self.fact['id']
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.freeze()
        self.position['id'] = 'Different'
        self.source.write_text('Changed')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            self.freeze()

    def test_no_symlinks_traversal_or_in_kit_data(self):
        for path in (self.c/'copy.json', self.private/'alias.json'):
            if path.parent == self.c:
                shutil.copyfile(self.catalog, path)
            else:
                path.symlink_to(self.catalog)
            self.ctx['library'] = str(path)
            with self.assertRaises(ValueError):
                self.freeze()
        self.ctx['library'] = str(self.catalog)
        self.fact['source']['file'] = '../' + self.source.name
        with self.assertRaises(ValueError):
            self.freeze()
        self.fact['source']['file'] = self.source.name
        target = self.source.rename(self.private/'real.json')
        self.source.symlink_to(target)
        with self.assertRaises(ValueError):
            self.freeze()

    def test_docket_binds_sources_and_renews_without_old_clearance(self):
        docket = harness.Docket()
        docket.setUp()
        self.addCleanup(docket.doCleanups)
        start = docket.start
        def configured(*args):
            start(*args)
            path = docket.c/'scope.json'
            save(path, dict(d.read(path), precedent=self.ctx))
        docket.start = configured
        docket.prepare()
        docket.cli('pin')
        self.assertEqual(docket.cli('check',code=1)['status'],'REVIEW')
        self.assertTrue(d.read(docket.c/'control/scan.json')['precedent']['facts'])
        self.fact['value'] = 'Different limit'
        save(self.catalog, self.data)
        docket.cli('status',code=2)
        docket.case = 'Next'
        docket.start('contract','--previous','sample')
        docket.cli('freeze')
        record = d.read(docket.c/'control/scan.json')['precedent']
        self.assertEqual(record['facts'][0]['value'],'Different limit')
        self.assertEqual(record['carry']['status'],'recheck')
        self.assertFalse(record['carry']['items'])

    def test_cli_feedback_never_writes_or_approves(self):
        (self.root/'tools').mkdir()
        for file in ('decision.py','workflow.py','precedent.py'):
            shutil.copyfile(KIT/'tools'/file, self.root/'tools'/file)
        def run(*args):
            return json.loads(subprocess.check_output(
                [sys.executable,'-B','-m','tools.precedent',*args],cwd=self.root))
        original = self.catalog.read_bytes()
        self.assertTrue(run('preview','Current')['positions'])
        row = run('feedback','Current','position','Policy','Revisit','p.2','New request')
        self.assertEqual(row['status'], 'proposal')
        self.assertIs(row['approved'], False)
        self.assertEqual(row['case'], 'Current')
        self.assertEqual(self.catalog.read_bytes(), original)
        self.assertNotIn('library', row['context'])


class Successor(Fixture):
    """Build an isolated fixture of the audit reader, never a production certificate."""
    def setUp(self):
        super().setUp()
        change = patch.object(legal, 'ROOT', self.root)
        change.start()
        self.addCleanup(change.stop)
        for file in ('workflow.json','legal.py'):
            shutil.copyfile(KIT/file,self.root/file)
        for folder in ('tools','verification','prompts'):
            (self.root/folder).mkdir()
        old = self.old = self.c.parent/'Old'
        shutil.copytree(self.c,old)
        for folder in ('control','host','reports','draft','out'):
            (old/folder).mkdir()
        before = dict(self.scope, case='Old')
        save(old/'scope.json', before)
        save(old/'control/scan.json',dict(level='standard',precedent=p.freeze(old,before,self.root)))
        union = {'Q':dict(source='term.txt',effect='Overlapping accounts',question='How many?')}
        save(old/'control/union.json',union)
        snap = legal.snapshot(old)
        state = dict(snapshot=snap,level='standard',sealed={},trust='distinct_declared_ids',
                     joined=legal.hashed([old/'control/union.json']))
        for role in ('primary','reviewer'):
            f = old/'reports'/(role+'.json')
            save(f,dict(reader=role,role=role,snapshot=snap))
            state['sealed'][role] = dict(reader=role,hash=legal.hashed([f]))
        proof = {k:k for k in ('supported','reviewed','rebutted')}
        host = dict(owner='Independent',snapshot=snap,full_text_checked=True,scope_checked=True,
                    decisions_checked=True,unreviewed_sources=[],
                    records={k:dict(fact=k,issue='Q',verified=True,reason='One account',
                                    locator='term.txt paragraph 1') for k in proof})
        issues = dict(Q=dict(state='refuted',reason='One account',proof=proof))
        save(old/'host/evidence.json',host)
        state['pinned'] = legal.hashed([old/'host/evidence.json'])
        save(old/'control/state.json',state)
        save(old/'resolution.json',dict(snapshot=snap,conclusion='positive',issues=issues))
        audit,_ = d.evaluate(['Q'], issues, host['records'])
        fixture_cert = dict(status='verified',assertions=3,sha256=d.sha(b'synthetic audit fixture'))
        audit.update(status='CHECKED_POSITIVE',certificate=fixture_cert,snapshot=snap,legal_approval=False,
                     trust=state['trust'],level='standard',register=state['pinned'],
                     resolution_sha256=legal.hashed([old/'resolution.json']))
        save(old/'control/audit.json',audit)
        self.scope.update(previous=dict(case='Old',snapshot=snap,issues=state['joined']),prior=union)

    def test_only_advice_not_proof_or_approval(self):
        hint = p.carry(self.c,self.scope,self.root)
        self.assertEqual(hint['status'],'suggested',hint['reason'])
        self.assertTrue(hint['confirmation_required'])
        self.assertEqual(hint['items']['Q'],dict(previous_state='refuted',previous_reason='One account',
                                                  sources=['term.txt paragraph 1']))
        self.assertFalse((self.c/'host/evidence.json').exists())
        self.assertEqual(hint,self.freeze()['carry'])

    def test_changed_mandate_original_scope_expiration_or_fact(self):
        for field, value in [('product','Other'),('as_of',day(-9)),('valid_until',day(40)),
                             ('valid_until',day(-2))]:
            with self.subTest(field=field), patch.dict(self.ctx, {field:value}):
                self.assertEqual(self.freeze()['carry']['status'],'recheck')
        with patch.dict(self.fact, value='Two accounts'):
            self.assertFalse(self.freeze()['carry']['items'])
        with patch.dict(self.scope, protected={'X':'Deadline'}):
            self.assertFalse(self.freeze()['carry']['items'])
        for path in [self.c/'brief.md',self.c/'inputs/term.txt']:
            original = path.read_bytes()
            path.write_text('Changed')
            self.assertFalse(self.freeze()['carry']['items'])
            path.write_bytes(original)

    def test_changed_dependencies_and_unverified_audit_never_carry(self):
        for path in ['reports/primary.json','reports/reviewer.json','resolution.json',
                     'host/evidence.json','control/union.json','control/state.json']:
            f = self.old/path
            original = f.read_bytes()
            f.write_bytes(original+b' ' if 'state.json' not in path else b'{}')
            self.assertEqual(self.freeze()['carry']['status'],'recheck',path)
            f.write_bytes(original)
        f = self.old/'control/audit.json'
        audit = d.read(f)
        for change in [dict(status='REVIEW'),dict(certificate={'status':'missing'}),
                       dict(blockers=['Not verified']),dict(issues={})]:
            save(f, dict(audit, **change))
            self.assertFalse(self.freeze()['carry']['items'])

    def test_no_predecessor_or_no_validity_never_suggests(self):
        scope = deepcopy(self.scope)
        scope['previous'] = None
        self.assertFalse(p.carry(self.c,scope,self.root)['items'])
        del self.scope['precedent']
        self.assertFalse(p.carry(self.c,self.scope,self.root)['items'])


if __name__ == '__main__':
    unittest.main()
