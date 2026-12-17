"""Run finite parity checks, including Lean kernel verification when installed."""
import itertools
import shutil
import unittest
from tools import decision as d


class Logic(unittest.TestCase):
    def test_rules(self):
        result=d.demo()
        self.assertEqual(result['certificate']['status'],'verified' if shutil.which('lean') else 'missing')
        self.assertEqual(result['assessments'],[False]*5+[True]*4)

    def test_three_values(self):
        lines=[]
        for choices in itertools.product(d.TRUTH,repeat=4):
            p=dict(basis_id='one',basis_source='fictional',application='test',
                   **dict(zip(('basis','arose','survives','enforceable'),choices)))
            v,expr=d.evaluate_paths([p])
            expected=min(choices,key=('no','unknown','yes').index)
            self.assertEqual(expected,v)
            lines.append('example : '+expr+' = .'+v+' := by decide')
        if shutil.which('lean'):
            cert=d.certify(lines)
            self.assertEqual(cert['status'],'verified',cert)

    def test_loss_and_cross_issue_evidence(self):
        refs={k:dict(verified=True,fact=k,issue='a',locator='3',reason='test') for k in d.FLAGS}
        row=dict(state='accepted',reason='test',proof={k:k for k in refs})
        missing,_=d.evaluate(['a','b'],{'a':row},refs)
        self.assertIn(['b','missing'],missing['blockers'])
        mixed,_=d.evaluate(['a','b'],{'a':row,'b':row},refs)
        self.assertTrue(mixed['issues']['a']['established'])
        self.assertFalse(mixed['issues']['b']['established'])

    def test_data_never_becomes_code(self):
        p=dict(basis_id='ground',basis_source='example',application='opaque',
               basis='yes',arose='yes',survives='yes',enforceable='yes')
        with self.assertRaises(ValueError):
            d.evaluate_paths([dict(p,basis='yes)\n#eval 42')])
        with self.assertRaises(ValueError):
            d.evaluate_paths([p,p])
        with self.assertRaises(ValueError):
            d.evaluate(['entry'],{'entry':dict(state='fixed\n',reason='fake')},{})
        v,lines=d.evaluate(['private legal term'],{}, {})
        self.assertNotIn('private legal term',''.join(lines))
        self.assertTrue(v['blockers'])
