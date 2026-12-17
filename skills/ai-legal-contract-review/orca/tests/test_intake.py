"""Synthetic intake, routing and inquiry tests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import decision as d, intake


class RegistryTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.case = Path(folder.name)
        self.brief = self.case/'brief.md'
        self.inputs = self.case/'inputs'
        self.inputs.mkdir()
        self.brief.write_text('审查交易文件。', encoding='utf-8')

    def read(self, text, **scope):
        self.brief.write_text(text, encoding='utf-8')
        return intake.build(self.case, scope)

    def test_labels_and_positions(self):
        rows = self.read('委托\nA. 甲\nB. 乙\nQ1 丙\n1.1 丁\n一、戊\n（二）己\n'
                         '- [ ] 庚\n- [x] 辛\n问三：壬\n第4项：癸')
        self.assertEqual(''.join(x['question'] for x in rows.values()), '甲乙丙丁戊己庚辛壬癸')
        self.assertEqual(rows['A']['source'], 'brief.md L2')
        self.assertEqual(rows['Q1_1']['marker'], '1.1')
        self.assertEqual([v['source'] for v in rows.values()], [f'brief.md L{i}' for i in range(2,12)])
        for key in rows:
            d.token(key)

    def test_multiple_markers_and_decimal(self):
        rows = self.read('核对：A. 费率为 1.5%？B. 是否扣缴？\nQ1 能否转售？Q2 已经授权？')
        self.assertEqual(list(rows), ['A','B','Q1','Q2'])
        self.assertEqual(rows['A']['question'], '费率为 1.5%？')

    def test_references_are_not_more_work(self):
        rows = self.read('A. 依第 1.1 条是否允许？ B. 费率为 1.5 %？\nQ1. Does Section 1.2 cover Exhibit B. as well?')
        self.assertEqual(list(rows), ['A', 'B', 'Q1'])
        self.assertIn('Exhibit B.', rows['Q1']['question'])

    def test_continuation_and_free_questions(self):
        rows = self.read('可否签订？\n## A.\n能否转让？\n**Q1.** 何时付款？\n收款主体是谁？')
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows['A']['source'], 'brief.md L2-L3')
        self.assertEqual(rows['Q1']['question'], '何时付款？')
        self.assertEqual(len(self.read('是否同意？\n何时履行？')), 2)
        self.assertEqual(len(self.read('审阅本协议。\n重点核对附件。')), 1)

    def test_no_overwriting_duplicates_length_or_other_sources(self):
        mark = 'L' * 52
        data = {'questions':[{'id':'Q1','question':'乙'}, {'id':mark,'question':'丙'},
                             {'id':mark,'question':'丁'}]}
        (self.inputs/'questions.json').write_text(json.dumps(data), encoding='utf-8-sig')
        (self.inputs/'questions.csv').write_text('编号,问题,来源\nQ1,"戊\n续",示例第3项\nQ1,己,示例第4项',
                                               encoding='utf-8-sig')
        rows = self.read('Q1 甲', required={'Q1':{}})
        self.assertEqual(len(rows), 6)
        self.assertNotIn('Q1', rows)
        self.assertEqual(rows['Q1_3']['source'], 'inputs/questions.json#/questions/0')
        self.assertEqual(rows['Q1_4']['source'], 'inputs/questions.csv L2-L3')
        self.assertEqual(rows['Q1_4']['declared_source'], '示例第3项')
        self.assertEqual(rows['Q1_5']['question'], '己')
        self.assertEqual(rows, intake.build(self.case, {'required':{'Q1':{}}}))
        for key in rows:
            d.token(key)

    def test_mapping_and_list(self):
        path = self.inputs/'questions.json'
        path.write_text('{"1/a~b":"What?"}')
        rows = intake.build(self.case, {})
        self.assertEqual(len(rows), 2)
        self.assertEqual(list(rows.values())[1]['source'], 'inputs/questions.json#/1~1a~0b')
        path.write_text(json.dumps([f'Check item {n}' for n in range(44)]))
        self.assertEqual(len(intake.build(self.case, {})), 45)

    def test_malformed_register_does_not_silently_drop_items(self):
        for filename, items in [('questions.json', ['{"Q":"a","Q":"b"}', '{}', '[{"id":1}]',
                                                    '[{"question":""}]', '{"Q":{"id":"A","question":"x"}}']),
                                ('questions.csv', ['id,question,问题\n1,2,3','question\n',
                                                   'id,question\nQ,Hello,there','question\n"bad'])]:
            for value in items:
                with self.subTest(value=value):
                    path = self.inputs/filename
                    path.write_text(value, encoding='utf-8')
                    with self.assertRaises(ValueError):
                        intake.build(self.case, {})
                    path.unlink()

    def test_dangling_symlink_rejected(self):
        (self.inputs/'questions.csv').symlink_to(self.case/'absent')
        with self.assertRaises(ValueError):
            intake.build(self.case, {})

    def test_routing_is_not_issue_generation(self):
        self.assertEqual(intake.specialties(self.case, {}), {})
        self.read('A. 检查 API 接口的授权、责任、DPA、训练及结算。')
        scope = {'route':'product','specialties':['procurement_security']}
        prompts = intake.specialties(self.case, scope)
        self.assertEqual(len(prompts), 8)
        self.assertEqual(prompts['launch']['triggers'], ['scope.route'])
        self.assertIn('转售', prompts['api']['rules'])
        self.assertEqual(len(intake.build(self.case, scope)), 1)
        self.assertEqual(json.loads(json.dumps(prompts)), prompts)
        with self.assertRaises(ValueError):
            intake.specialties(self.case, {'specialties':['invalid']})

    def test_questions_and_explicit_requirements_trigger_rules(self):
        (self.inputs/'questions.csv').write_bytes((d.ROOT/'examples/intake-register.csv').read_bytes())
        result = intake.specialties(self.case, {'required':{'R':{'question':'责任上限','effect':'核对'}}})
        self.assertEqual(set(result), {'api','license','training','settlement','liability'})
        self.assertEqual(result['liability']['triggers'], ['scope.required.R'])


class InquiryTest(unittest.TestCase):
    def setUp(self):
        self.example = d.read(d.ROOT/'examples/intake-questions.json')
        self.fact = self.example[2]
        self.change = self.example[-1]

    def test_known_absorbs_missing_and_legal_is_local(self):
        result = intake.questions(self.example)
        self.assertEqual([x['ids'] for x in result['ask']], [['B1','B2']])
        self.assertEqual(len(result['ask'][0]['checked']), 2)
        self.assertEqual([x['ids'] for x in result['known']], [['A1','A2'],['E']])
        self.assertEqual(result['legal'][0]['ids'], ['C'])
        self.assertEqual(result['hold'][0]['ids'], ['D'])
        self.assertEqual(len(result['duplicates']), 2)
        self.assertEqual(result['updates'][0]['ids'], ['E'])

    def test_distinguish_subject_and_negation(self):
        rows = [self.fact, dict(self.fact,id='B3',scope='另一个主体'),
                dict(self.fact,id='B4',question='备份是否不同步删除？')]
        self.assertEqual(len(intake.questions(rows)['ask']), 3)

    def test_hold_conflicting_or_unchecked_questions(self):
        for change in [dict(checked=[]),dict(checked='source'),dict(necessary=1),
                       dict(owner=''),dict(answer='已答复'),dict(status='known')]:
            result = intake.questions([dict(self.fact, **change)])
            self.assertFalse(result['ask'])
            self.assertTrue(result['hold'])
        for change in [dict(status='legal'), dict(owner='其他负责人')]:
            result = intake.questions([self.fact,dict(self.fact,id='new',**change)])
            self.assertFalse(result['ask'])
            self.assertTrue(result['hold'])
        result = intake.questions([self.change,dict(self.change, id='other', answer='9 days')])
        self.assertFalse(result['updates'])
        self.assertTrue(result['hold'])

    def test_no_silent_reuse_of_confirmation(self):
        for change in [dict(confirmed=1), dict(by=''), dict(source=''), dict(id='F'),
                       dict(scope='其他版本'), dict(role='legal'), dict(proposed='其他修改'), dict(original='其他原文')]:
            updated = dict(self.change['technical_confirmation'], **change)
            result = intake.questions([dict(self.change, technical_confirmation=updated)])
            self.assertFalse(result['updates'])
            self.assertTrue(result['hold'])
        for change in [dict(necessary=False), dict(reason=''), dict(technical_confirmation=True)]:
            result = intake.questions([dict(self.change, **change)])
            self.assertFalse(result['updates'])
            self.assertTrue(result['hold'])

    def test_duplicate_raw_ids_rejected(self):
        with self.assertRaises(ValueError):
            intake.questions([self.fact, self.fact])
