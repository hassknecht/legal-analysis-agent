"""Fictional examples for value boundaries and authorized local structure."""
import shutil
import unittest

from tools import decision, minimal


def row(source, candidate=None, **fields):
    data = dict(reviewer='independent-review', source=source,
                candidate=source if candidate is None else candidate,
                edits=[], required=[], forbidden=[], preserve=[])
    data.update(fields)
    return data


def structure(start, old, new):
    return dict(start=start, old=old, new=new, authority='fictional instruction A1')


def report(data):
    return minimal.evaluate(data)[0]


class Boundaries(unittest.TestCase):
    def test_310_is_not_ten_or_a_cheaper_alternative(self):
        source = '甲方应于30日内付款。'
        bad = [dict(old='', new='1', start=source.index('0'))]
        good = [dict(old='3', new='1')]
        for goal in [dict(required=['10日']), dict(equivalents=[['10日', '十日']])]:
            with self.subTest(goal=goal):
                data = row(source, '甲方应于310日内付款。', forbidden=['30日'],
                           edits=bad, preserve=['付款'], **goal)
                r = report(data)
                self.assertIn('targets_not_met', r['blockers'])
                self.assertIn('out_of_scope', r['blockers'])
                data.update(candidate='甲方应于10日内付款。', edits=good, alternatives=[bad])
                r = report(data)
                self.assertEqual(r['status'], 'localPass')
                self.assertEqual(r['alternatives'], [(0, False), (1, False)])
                self.assertEqual(r['withdrawal_safe'], [False])

    def test_whole_values_only(self):
        cases = [
            ('30日', '0日'), ('三十日', '十日'), ('１０％', '０％'),
            ('310%', '10%'), ('10‰', '10'), ('万分之十', '十'),
            ('10.5%', '10'), ('0.10%', '10%'), ('-10元', '10元'),
            ('1,010元', '010元'), ('1 010元', '010元'), ('1.000,10元', '10元'),
            ('人民币10万元', '10万元'), ('10万元', '10'), ('10万元', '10万'),
            ('10 万元', '10'), ('10元5角', '10元'), ('10元/人/月', '10元/人'),
            ('10元人民币', '10元'), ('10美元/日', '10美元'), ('10个自然日', '10个'),
            ('10分钟', '10分'), ('USD 10.00', '10.00'), ('US$10', '$10'),
            ('10 million', '10'), ('10 EUR', '10'), ('￥10.00', '￥10'),
            ('10 business days', '10'), ('10元/次', '10元'), ('1e-10元', '10元'),
        ]
        for value, partial in cases:
            with self.subTest(value=value, partial=partial):
                self.assertIn('targets_not_met', report(row(value, required=[partial]))['blockers'])
                self.assertEqual(report(row(value, required=[value]))['status'], 'localPass')

    def test_forbidden_must_cover_the_actual_value(self):
        data = row('310日', '3日', forbidden=['10日'], required=['3日'],
                   edits=[dict(old='10', new='')])
        self.assertIn('out_of_scope', report(data)['blockers'])
        data['forbidden'] = ['310日']
        self.assertEqual(report(data)['status'], 'localPass')

    def test_withdrawal_does_not_match_a_suffix(self):
        # Restoring only the first change leaves 310日. The source value
        # is authorized for deletion by the longer phrase 限310日交付.
        data = row('限310日交付。', '限10日签收。', required=['10日', '签收'],
                   forbidden=['限310日交付', '交付'],
                   edits=[dict(old='3', new=''), dict(old='交付', new='签收')])
        self.assertEqual(report(data)['withdrawal_safe'], [False, False])
        self.assertEqual(report(data)['status'], 'localPass')

    def test_an_existing_target_elsewhere_cannot_justify_partial_deletion(self):
        data = row('甲方30日付款，乙方10日发货。', '甲方10日付款，乙方10日发货。',
                   forbidden=['30日'], required=['10日'], edits=[dict(old='3', new='1')],
                   alternatives=[[dict(old='30日', new='3日')]])
        r = report(data)
        self.assertEqual(r['status'], 'localPass')
        self.assertEqual(r['alternatives'][1], (1, False))
        data = row('甲方无须付款，乙方须付款。', '甲方须付款，乙方须付款。',
                   forbidden=['无须付款'], required=['乙方须付款'], edits=[dict(old='无', new='')])
        self.assertIn('out_of_scope', report(data)['blockers'])
        data.update(required=['甲方须付款'])
        self.assertEqual(report(data)['status'], 'localPass')

    def test_negative_and_embedded_words(self):
        for phrase, term in [('甲方无须付款', '须付款'), ('甲方不得付款', '付款'),
                             ('甲方不应付款', '应付款'), ('甲方不得擅自付款', '付款'),
                             ('甲方不再需要付款', '付款'), ('未获批准', '获批准'),
                             ('not authorized', 'authorized'), ('unpaid', 'paid'),
                             ('shall not pay', 'pay'), ('may never pay', 'pay'),
                             ('no obligation to pay', 'pay'), ('cannot transfer', 'transfer')]:
            with self.subTest(phrase=phrase):
                self.assertIn('targets_not_met', report(row(phrase, required=[term]))['blockers'])
                self.assertEqual(report(row(phrase, required=[phrase]))['status'], 'localPass')

    def test_protected_boundaries_and_negation(self):
        for source, candidate, target, protected in [
                ('甲方须付款。', '甲方无须付款。', '无须付款', '须付款'),
                ('甲方限10日交付。', '甲方限310日交付。', '310日', '10日'),
                ('费用10元。', '费用10元/次。', '10元/次', '10元')]:
            with self.subTest(candidate=candidate):
                data = row(source, candidate, required=[target], preserve=[protected],
                           edits=[dict(old=source, new=candidate)])
                self.assertIn('protected_terms_changed', report(data)['blockers'])
                data['preserve'] = []
                self.assertEqual(report(data)['status'], 'localPass')


class Structure(unittest.TestCase):
    def test_local_connective_or_comma_joint_and_split(self):
        for link in ('并', '，', '以及'):
            old, new = '付款'+link+'开票。', '付款。'
            short = [dict(old='开票', new='')]
            for edits in [[dict(old=link+'开票', new='')], [dict(old=link, new='')] + short]:
                with self.subTest(link=link, edits=edits):
                    data = row('甲方应'+old, '甲方应'+new, forbidden=['开票'],
                               preserve=['付款'], edits=edits, alternatives=[short])
                    self.assertIn('out_of_scope', report(data)['blockers'])
                    data['structure'] = [structure(3, old, new)]
                    r = report(data)
                    self.assertEqual(r['status'], 'localPass')
                    self.assertEqual(r['alternatives'], [(0, False), (2, False)])
                    self.assertEqual(r['withdrawal_safe'], [False]*len(edits))
                    self.assertTrue(r['checks']['structure'])
                    self.assertTrue(r['semantic_review_required'])

    def test_local_insertion(self):
        data = row('乙方交付。', '乙方交付并安装。', required=['安装'],
                   edits=[dict(old='', new='并安装', start=4)])
        self.assertIn('out_of_scope', report(data)['blockers'])
        data['structure'] = [structure(2, '交付。', '交付并安装。')]
        self.assertEqual(report(data)['status'], 'localPass')

    def test_an_earlier_edit_can_move_the_structure(self):
        data = row('当天交付，乙方应付款。', '三个工作日内交付。乙方应付款。',
                   required=['三个工作日内'], forbidden=['当天'],
                   edits=[dict(old='，', new='。'), dict(old='当天', new='三个工作日内')],
                   structure=[structure(2, '交付，乙方', '交付。乙方')])
        self.assertEqual(report(data)['status'], 'localPass')
        self.assertEqual(report(data)['withdrawal_safe'], [False, False])

    def test_no_grant_for_another_occurrence(self):
        source = '甲方须付款，乙方须付款。'
        data = row(source, '甲方须付款，乙方无须付款。', required=['无须付款'],
                   edits=[dict(old='', new='无', start=8)],
                   structure=[structure(0, '甲方须付款', '甲方无须付款')])
        self.assertIn('structure_not_met', report(data)['blockers'])
        data.update(candidate='甲方无须付款，乙方须付款。', edits=[dict(old='', new='无', start=2)])
        self.assertEqual(report(data)['status'], 'localPass')

    def test_protection_and_scope_survive_authorization(self):
        source, candidate = '甲方交付，乙方付款。', '甲方交付。乙方付款。'
        data = row(source, candidate, edits=[dict(old='，', new='。')],
                   structure=[structure(2, '交付，乙方', '交付。乙方')])
        self.assertEqual(report(data)['status'], 'localPass')
        data.update(preserve=['交付，'])
        self.assertIn('protected_terms_changed', report(data)['blockers'])
        data.update(preserve=[], candidate='甲方交付。乙方付款！',
                    edits=[dict(old='，', new='。'), dict(old='。', new='！')])
        self.assertIn('out_of_scope', report(data)['blockers'])

    def test_structure_cannot_grant_substantive_words_or_change_a_value(self):
        for source, candidate in [('甲方付款。', '甲方不付款。'), ('甲方付款。', '乙方付款。'),
                                  ('费率1.10%。', '费率110%。'), ('费用1,000元。', '费用1000元。'),
                                  ('10元', '1、0元'), ('1、0元', '10元'), ('order', 'der')]:
            with self.subTest(candidate=candidate):
                data = row(source, candidate, structure=[structure(0, source, candidate)],
                           edits=[dict(old=source, new=candidate)])
                self.assertIn('out_of_scope', report(data)['blockers'])

    def test_reject_missing_or_invalid_authorization(self):
        data = row('甲方付款，乙方收款。', '甲方付款。乙方收款。', edits=[dict(old='，', new='。')])
        valid = structure(2, '付款，乙方', '付款。乙方')
        for spec in [None, {}, [dict(valid, authority='')], [dict(valid, start=True)],
                     [dict(valid, start=3)], [dict(valid, extra='ignored')], [valid, valid],
                     [structure(4, '，', '。')], [dict(valid, new=valid['old'])]]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                report(dict(data, structure=spec))

    def test_certificate_contains_flags_only(self):
        data = row('交付，付款。', '交付。付款。', edits=[dict(old='，', new='。')],
                   structure=[structure(0, '交付，付款', '交付。付款')])
        lines = minimal.evaluate(data)[1]
        data['structure'][0]['new'] = '交付；付款'
        lines += minimal.evaluate(data)[1]
        self.assertNotIn('付款', ''.join(lines))
        self.assertNotIn('fictional instruction', ''.join(lines))
        if shutil.which('lean'):
            self.assertEqual(decision.certify(lines)['status'], 'verified')
