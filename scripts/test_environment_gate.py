"""Synthetic environment dependency gate checks, no actual environment built."""
import unittest
from unittest.mock import patch
import qa
import test_qa


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.f=test_qa.Gates('test_eight_single_unit');self.f.setUp();f=self.f
        self.prefix='animation-input:environment-';f.data['environment_mode']='blender-scene-v1'
        for name in ['reference','brief','scene']:f.put(self.prefix+name,'SYNTHETIC '+name)
        f.put('animation-input:texture:wood','SYNTHETIC TEXTURE')
        self.manifest={'schema':'kfa-environment-1',
            **{k+'_sha256':f.hashes()[self.prefix+k] for k in ['reference','brief','scene']},
            'objects':['Room','Desk','Chair'],'materials':['Wood'],'lights':['World','Key'],
            'dependencies':['animation-input:texture:wood']}
        f.put(self.prefix+'manifest',self.manifest)
        for check in ['environment_qa','preview_qa','final_visual_qa']:f.review(check)

    def tearDown(self):self.f.doCleanups()

    def gate(self):
        with patch.object(qa,'media_check',return_value={'synthetic':True}):return self.f.gate('final')

    def test_complete_environment_dependencies_pass(self):self.assertEqual(self.gate()[1],0)

    def test_reference_cannot_substitute_for_missing_scene(self):
        del self.f.data['artifacts'][self.prefix+'scene']
        self.assertEqual(self.gate()[0]['status'],'review_needed')

    def test_changed_scene_manifest_and_qa_stale(self):
        self.f.put(self.prefix+'scene','CHANGED SYNTHETIC SCENE')
        self.assertIn('环境manifest已过期',self.gate()[0]['issue'])
        self.manifest['scene_sha256']=self.f.hashes()[self.prefix+'scene']
        self.f.put(self.prefix+'manifest',self.manifest)
        self.assertIn('QA已过期：environment_qa',self.gate()[0]['issue'])

    def test_texture_change_invalidates_environment_qa(self):
        self.f.put('animation-input:texture:wood','CHANGED TEXTURE')
        self.assertIn('QA已过期：environment_qa/animation-input:texture:wood',self.gate()[0]['issue'])

    def test_missing_actual_review_not_replaced_by_manifest(self):
        self.f.data['checks']=[c for c in self.f.data['checks'] if c['id']!='environment_qa']
        self.assertEqual(self.gate()[0]['status'],'review_needed')

    def test_empty_lighting_or_materials_rejected(self):
        for key in ['lights','materials','objects']:
            prev=self.manifest[key];self.manifest[key]=[]
            self.f.put(self.prefix+'manifest',self.manifest)
            self.assertIn('环境清单缺',self.gate()[0]['issue'])
            self.manifest[key]=prev


if __name__=='__main__':unittest.main(verbosity=2)
