"""Synthetic identity metadata/confirmation regressions; no real child profiles."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import qa
import test_qa
from character_profile import validate_profile, validate_cast


def profile(source='a'*64, confirmation='b'*64):
    return {'schema':'kfa-character-profile-1','character_id':'robot-001','revision':1,'name':'SYNTHETIC robot',
            'source_sha256s':[source],'confirmation_sha256':confirmation,
            'facts':{'occupation_or_function':{'value':'repair helper','status':'confirmed','basis':'user','evidence':'SYNTHETIC user fixture only'},
                     'story_height_cm':{'value':120,'status':'confirmed','basis':'user','evidence':'SYNTHETIC height fixture only'}},
            'model_measurements':{},'changes':[]}


class ProfileTests(unittest.TestCase):
    def test_unknown_dimensions_are_preserved_not_guessed(self):
        p=profile();p['facts']['story_height_cm'].update(value=None,status='unknown',basis='unknown',evidence='not specified')
        self.assertIsNone(validate_profile(p,{'a'*64},'b'*64)['facts']['story_height_cm']['value'])
        p['facts']['story_height_cm']['value']=120
        with self.assertRaises(ValueError):validate_profile(p,{'a'*64},'b'*64)

    def test_inference_cannot_be_confirmed_or_bad_size_accepted(self):
        p=profile();p['facts']['occupation_or_function']['basis']='inference'
        with self.assertRaises(ValueError):validate_profile(p,{'a'*64},'b'*64)
        for height in [-1,0,True,'120',float('nan')]:
            p=profile();p['facts']['story_height_cm']['value']=height
            with self.assertRaises(ValueError):validate_profile(p,{'a'*64},'b'*64)

    def test_growth_keeps_character_id_and_needs_change_record(self):
        p=profile();original=p['character_id'];p['revision']=2;p['facts']['story_height_cm']['value']=140
        with self.assertRaises(ValueError):validate_profile(p,{'a'*64},'b'*64)
        p['changes']=[{'revision':2,'reason':'user specified growth','evidence':'SYNTHETIC change only','fields':['story_height_cm']}]
        self.assertEqual(validate_profile(p,{'a'*64},'b'*64)['character_id'],original)

    def test_cast_actor_references_cannot_be_duplicated(self):
        row={'actor_ref':'hero','profile_artifact':'character-profile:robot-001','confirmation_artifact':'character-profile-confirmation:robot-001'}
        cast={'schema':'kfa-character-profiles-1','characters':[row]}
        validate_cast(cast);cast['characters'].append(copy.deepcopy(row))
        with self.assertRaises(ValueError):validate_cast(cast)


class ProfileGateTests(unittest.TestCase):
    def setUp(self):
        self.f=test_qa.Gates('test_eight_single_unit');self.f.setUp();f=self.f
        self.legacy=copy.deepcopy(f.data['concept_approval'])
        self.key='character-profile:robot-001';self.record='character-profile-confirmation:robot-001'
        f.put(self.record,'SYNTHETIC original user profile confirmation; not real')
        self.p=profile(f.hashes()['source:model'],f.hashes()[self.record]);f.put(self.key,self.p)
        f.put('character_profiles',{'schema':'kfa-character-profiles-1','characters':[{
            'actor_ref':'hero','profile_artifact':self.key,'confirmation_artifact':self.record}]})
        f.data['character_profile_mode']='reusable-v1'
        f.data['concept_approval']['inputs']=f.hashes()
        for key in ['story_qa','rig_rest_qa','rig_motion_qa']:f.review(key)

    def tearDown(self):self.f.doCleanups()

    def test_confirmed_profile_passes_through_rig(self):self.assertEqual(self.f.gate('rig')[1],0)

    def test_next_project_reuses_exact_old_approval_without_new_user_record(self):
        f=self.f;original=copy.deepcopy(f.data['concept_approval'])
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'next';shutil.copytree(f.root,target);f.root=target
            f.put('story','SYNTHETIC new story using same identity');f.review('story_qa')
            self.assertEqual(f.gate('story')[1],0)
            self.assertEqual(f.data['concept_approval'],original)

    def test_growth_does_not_inherit_old_approval(self):
        self.p['revision']=2;self.p['facts']['story_height_cm']['value']=140
        self.p['changes']=[{'revision':2,'reason':'user requested taller','evidence':'SYNTHETIC update','fields':['story_height_cm']}]
        self.f.put(self.key,self.p)
        self.assertEqual(self.f.gate('recognition')[0]['status'],'waiting_user')

    def test_changed_model_or_confirmation_not_silently_reused(self):
        self.p['source_sha256s']=['c'*64];self.f.put(self.key,self.p)
        self.assertIn('原作来源',self.f.gate('recognition')[0]['issue'])
        self.p['source_sha256s']=[self.f.hashes()['source:model']];self.f.put(self.key,self.p)
        self.f.put(self.record,'CHANGED SYNTHETIC CONFIRMATION')
        self.assertIn('确认记录已变化',self.f.gate('recognition')[0]['issue'])

    def test_confirmed_update_still_invalidates_downstream_story_qa(self):
        self.p['facts']['occupation_or_function']['value']='updated synthetic function';self.f.put(self.key,self.p)
        self.f.data['concept_approval']['inputs']=self.f.hashes() # Synthetic new user approval, never production evidence.
        self.assertIn('QA已过期：story_qa',self.f.gate('story')[0]['issue'])

    def test_profile_must_bind_to_an_existing_animation_actor(self):
        self.f.layered_fixture()
        self.f.put('character_profiles',{'schema':'kfa-character-profiles-1','characters':[{
            'actor_ref':'not-in-animation','profile_artifact':self.key,'confirmation_artifact':self.record}]})
        self.f.data['concept_approval']['inputs']=self.f.hashes() # Synthetic approval fixture only.
        self.assertIn('未知动画角色',self.f.gate('story')[0]['issue'])

    def test_missing_record_blocks_and_legacy_projects_remain_compatible(self):
        record=self.f.data['artifacts'].pop(self.record)
        self.assertEqual(self.f.gate('recognition')[0]['status'],'review_needed')
        self.f.data['artifacts'][self.record]=record
        for key in ['character_profiles',self.key,self.record]:self.f.data['artifacts'].pop(key)
        self.f.data.pop('character_profile_mode');self.f.data['concept_approval']=self.legacy
        self.assertEqual(self.f.gate('recognition')[1],0)


if __name__=='__main__':unittest.main(verbosity=2)
