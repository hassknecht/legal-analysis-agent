import unittest
from tools import minimal,decision as d
from pathlib import Path

class Subsets(unittest.TestCase):
    def setUp(self):
        self.data=d.read(Path(__file__).resolve().parents[1]/'examples/minimal.json')
    def test_drop_excess_but_keep_both_independent_edits(self):
        x=self.data
        x['edits'].append(dict(old='Fees',new='Charges'))
        x['candidate']=x['candidate'].replace('Fees','Charges')
        r,proofs=minimal.shortlist(x)
        self.assertEqual(r['considered'],8)
        self.assertEqual(r['proposed_subset']['removed_indices'],[2])
        self.assertEqual(r['proposed_subset']['report']['withdrawal_safe'],[False,False])
        self.assertFalse(r['legal_approval'])
        self.assertTrue(proofs)
    def test_cannot_satisfy_target(self):
        self.data['required'].append('missing term')
        r,proofs=minimal.shortlist(self.data)
        self.assertIsNone(r['proposed_subset'])
        self.assertFalse(proofs)
    def test_missing_or_mismatching_target(self):
        with self.assertRaises(ValueError):
            minimal.shortlist(dict(self.data,candidate='not the draft'))
        with self.assertRaises(ValueError):
            minimal.shortlist(dict(self.data,required=[],forbidden=[]))
    def test_original_when_already_adequate(self):
        x=self.data
        x.update(required=['Fees remain fixed.'],forbidden=[])
        r,_=minimal.shortlist(x)
        self.assertEqual(r['proposed_subset']['kept_indices'],[])
        self.assertEqual(r['proposed_subset']['candidate'],x['source'])
