"""Synthetic dispatch/evidence tests; not real model optimization or visual QA."""
import copy
import json
import unittest
from unittest.mock import patch
import qa
import test_qa


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.f=test_qa.Gates('test_eight_single_unit');self.f.setUp();f=self.f
        f.adapter_evidence()
        snap=json.loads((f.root/f.data['artifacts']['rest_before']['path']).read_text())
        f.put('prep_original',snap);f.data['model_preparation']='blender-pre-rig-v1'
        h=f.hashes()
        self.report={'schema':'kfa-model-preparation-1','source_artifact':'source:model',
            'source_sha256':h['source:model'],'prepared_sha256':h['rig_input'],
            'original_snapshot_sha256':h['prep_original'],'prepared_snapshot_sha256':h['rest_before'],
            'geometry_changed':False,'asset_optimization':{'status':'completed','instruction_source':'synthetic-only',
            'finding':'synthetic diagnosis'},'retopology':{'status':'skipped','reason':'rigid fixture'},'part_map':{}}
        f.put('prep_report',self.report)
        for c in ['model_preparation_qa','rig_rest_qa','rig_motion_qa','preview_qa','final_visual_qa']:f.review(c)

    def tearDown(self):self.f.doCleanups()

    def test_unchanged_preparation_and_explicit_retopology_skip(self):
        self.assertEqual(self.f.gate('rig')[1],0)

    def test_pending_diagnosis_and_reasonless_skip_rejected(self):
        for entry in [{'status':'pending'},{'status':'skipped','reason':''}]:
            self.report['retopology']=entry;self.f.put('prep_report',self.report)
            self.assertEqual(self.f.gate('rig')[0]['status'],'review_needed')

    def test_stale_prepared_source_rejected(self):
        self.f.put('rig_input','changed working mesh')
        self.assertIn('模型准备报告已过期',self.f.gate('rig')[0]['issue'])

    def test_preparation_qa_is_required_and_not_replaced_by_completed(self):
        self.f.data['checks']=[c for c in self.f.data['checks'] if c['id']!='model_preparation_qa']
        self.assertEqual(self.f.gate('rig')[0]['status'],'review_needed')

    def test_original_change_not_silently_reported_unchanged(self):
        snap=json.loads((self.f.root/self.f.data['artifacts']['prep_original']['path']).read_text())
        snap['objects']['Test']['evaluated_neutral']['vertices_world'][1][0]=1.1
        self.f.put('prep_original',snap)
        self.report['original_snapshot_sha256']=self.f.hashes()['prep_original'];self.f.put('prep_report',self.report)
        self.assertIn('漏报变化',self.f.gate('rig')[0]['issue'])

    def test_topology_candidate_still_cannot_skip_qa_or_rig_fidelity(self):
        self.report['geometry_changed']=True;self.report['retopology']={
            'status':'completed','instruction_source':'synthetic-only','finding':'synthetic topology candidate'}
        self.f.put('prep_report',self.report)
        self.assertIn('QA已过期：model_preparation_qa',self.f.gate('rig')[0]['issue'])
        self.f.review('model_preparation_qa');self.f.review('rig_rest_qa');self.f.review('rig_motion_qa')
        snap=json.loads((self.f.root/self.f.data['artifacts']['rest_after']['path']).read_text())
        snap['objects']['Test']['evaluated_neutral']['vertices_world'][1][0]=1.2
        self.f.put('rest_after',snap)
        self.assertIn('静置数据发生变化',self.f.gate('rig')[0]['issue'])

    def test_preparation_report_is_downstream_dependency(self):
        with patch.object(qa,'media_check',return_value={'synthetic':True}):
            self.assertEqual(self.f.gate('final')[1],0)
            self.report['asset_optimization']['finding']='updated synthetic diagnosis';self.f.put('prep_report',self.report)
            self.f.review('model_preparation_qa')
            self.assertIn('QA已过期：rig_rest_qa',self.f.gate('final')[0]['issue'])


if __name__=='__main__':unittest.main(verbosity=2)
