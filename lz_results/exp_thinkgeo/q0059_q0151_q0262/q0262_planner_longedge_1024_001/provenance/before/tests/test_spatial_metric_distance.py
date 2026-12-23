"""Metric distance answers: explicit query scale and actual pair evidence."""
import copy
import json
import unittest

from rs_agent.downstream import decode_response, prepare_query_graph
from test_spatial_multimeasurement import graph, obs, detection


class MetricDistanceTests(unittest.TestCase):
    def setUp(self):
        self.graph = graph([obs('hbb_detect', [detection('a','ship',[1,1,3,3]),
                                              detection('b','ship',[4,5,6,7]),
                                              detection('c','ship',[20,20,22,22])])])
        self.edge = next(e for e in self.graph['V'] if e['relation']=='dist_center_px'
                         and e['source']=='o001' and e['target']=='o002')
        self.assertEqual(self.edge['value'],5)
        self.query = 'Measure the distance, using a GSD of 0.6 meters per pixel.'

    def answer(self):
        return {'answer_type':'number','answer':3.0,'unit':'meter',
                'calculation':{'operation':'dist_center_px','operand_ids':['o001','o002']},
                'evidence':[{'kind':'edge',**self.edge}], 'reason':'5 pixels times GSD 0.6 = 3 meters.'}

    def decode(self, answer, query=None, data=None):
        raw={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(answer)}}]}
        return decode_response(raw,prepare_query_graph(self.query if query is None else query,self.graph if data is None else data))

    def test_metric_answer_keeps_existing_schema_and_declared_value(self):
        a=self.answer();original=copy.deepcopy(a);result=self.decode(a)
        self.assertEqual(result['status'],'answered')
        self.assertEqual(result['value'],3)
        self.assertEqual(result['unit'],'meter')
        self.assertEqual(result['answer_schema_version'],'spatial_answers_v2')
        self.assertEqual(result['distance_conversion_audit']['gsd_source'],'query')
        self.assertTrue(result['checks']['gsd_matches_query'])
        self.assertEqual(a,original)
        self.assertFalse(result['question_semantics_certified'])

    def test_explicit_scale_units_and_chinese_are_supported(self):
        for query in ['GSD=0.6m/px','GSD为0.6米/像素','scale .6 metres per pixel',
                      'GSD=6e-1 m/pixel; repeated 0.60 meters per pixel']:
            with self.subTest(query=query):self.assertEqual(self.decode(self.answer(),query)['status'],'answered')

    def test_declared_scale_is_independently_checked_against_question(self):
        a=self.answer();a['calculation']['gsd_m_per_pixel']=.6
        self.assertEqual(self.decode(a)['status'],'answered')
        a['calculation']['gsd_m_per_pixel']=.3
        result=self.decode(a)
        self.assertEqual(result['status'],'answer_conflict')
        self.assertEqual(result['raw_answer'],a)
        for bad in [True,0,-1,'0.6']:
            a['calculation']['gsd_m_per_pixel']=bad
            self.assertEqual(self.decode(a)['status'],'invalid_response')

    def test_missing_invalid_reciprocal_and_conflicting_scales_are_not_guessed(self):
        for query in ['Distance in meters?', 'GSD=0.6', 'GSD=2 pixels per meter',
                      'GSD=0m/px','GSD=-0.6 m/px','GSD=1e999 m/px',
                      'GSD=0.6m/px or 0.9m/px']:
            with self.subTest(query=query):self.assertEqual(self.decode(self.answer(),query)['status'],'needs_evidence')

    def test_wrong_result_is_rejected_without_replacing_it(self):
        a=self.answer();a['answer']=30
        result=self.decode(a)
        self.assertEqual(result['status'],'answer_conflict')
        self.assertEqual(result['raw_answer']['answer'],30)
        self.assertIsNone(result['value'])

    def test_actual_distance_edge_of_selected_pair_is_required(self):
        a=self.answer();a['evidence']=[]
        self.assertEqual(self.decode(a)['status'],'needs_evidence')
        a=self.answer();a['calculation']['operand_ids']=['o001','o003']
        self.assertEqual(self.decode(a)['status'],'needs_evidence')
        a=self.answer();a['evidence'][0]['value']=50
        self.assertEqual(self.decode(a)['status'],'answer_conflict')
        a=self.answer();a['evidence'][0]['unit']='meter'
        self.assertEqual(self.decode(a)['status'],'answer_conflict')
        data=copy.deepcopy(self.graph)
        data['V']=[e for e in data['V'] if e['relation']!='dist_center_px']
        self.assertEqual(self.decode(self.answer(),data=data)['status'],'needs_evidence')

    def test_mask_and_distance_operations_cannot_exchange_units_or_operands(self):
        for unit,operation in [('pixel^2','dist_center_px'),('fraction','dist_center_px'),
                               ('meter','coverage'),('meter','dist_box_px'),('meters','dist_center_px')]:
            a=self.answer();a['unit']=unit;a['calculation']['operation']=operation
            with self.subTest(unit=unit,operation=operation):self.assertEqual(self.decode(a)['status'],'invalid_response')
        for bad in [True,-1,'3',float('inf')]:
            a=self.answer();a['answer']=bad
            self.assertEqual(self.decode(a)['status'],'invalid_response')
        a=self.answer();a['calculation']['operand_ids']=['o001','o001']
        self.assertEqual(self.decode(a)['status'],'invalid_response')

    def test_rounding_and_null_answers(self):
        a=self.answer();a['answer']=3.25
        query='GSD=0.65m/px'
        self.assertEqual(self.decode(a,query)['status'],'answered')
        a['answer']=3
        self.assertEqual(self.decode(a,query)['status'],'answer_conflict')
        self.assertEqual(self.decode(a,query+'; round to the nearest integer')['status'],'answered')
        a['answer']=3.5
        self.assertEqual(self.decode(a,query+'; round to the nearest integer')['status'],'answer_conflict')
        a=self.answer();a.update(answer=None,calculation=None,evidence=[])
        self.assertEqual(self.decode(a,'No explicit GSD')['status'],'needs_evidence')


if __name__=='__main__':unittest.main()
