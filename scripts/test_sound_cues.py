"""Synthetic event anchors; real note/WAV generation, no claimed motion/voice QA."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import qa
import test_qa
from midi_sound import validate, render
from test_midi_sound import fixture, parse_midi


def cue_plan(duration=1):
    p=fixture();p['schema']='kfa-midi-cues-1';p['duration']=duration
    p['cues']=[{'id':'impact','time':.2,'action_ref':'discovery','event':'object contacts floor',
                'purpose':'emphasize contact','importance':'accent','evidence_artifact':'animation-input:motion-events'}]
    p['events'][0]['cue_ref']='impact'
    return p


class CueTests(unittest.TestCase):
    def test_real_midi_uses_anchor_and_explicit_note_offset(self):
        p=cue_plan();p['events'][0].update(time=.25,offset=.05)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'p.json';source.write_text(json.dumps(p));r=render(source,root/'o')
            notes=[n for t in parse_midi((root/'o/sound.mid').read_bytes()) for n in t['notes']]
            self.assertEqual(notes,[(79,240,384)])
            self.assertEqual(r['configured_cues'][0]['time'],.2)
            self.assertIn('actual motion/audio sync',r['cue_scope'])

    def test_invalid_anchor_references_or_offsets_rejected(self):
        for mutate in ['unknown','shifted','negative','differentaction','duplicate','missingevidence']:
            p=cue_plan()
            if mutate=='unknown':p['events'][0]['cue_ref']='not there'
            if mutate=='shifted':p['events'][0]['time']=.3
            if mutate=='negative':p['events'][0]['offset']=-.1
            if mutate=='differentaction':p['events'][0]['action_ref']='other'
            if mutate=='duplicate':p['cues'].append(copy.deepcopy(p['cues'][0]))
            if mutate=='missingevidence':del p['cues'][0]['evidence_artifact']
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):validate(p)

    def test_important_cue_cannot_exist_only_as_unrendered_configuration(self):
        p=cue_plan();extra=copy.deepcopy(p['cues'][0]);extra['id']='unused';p['cues'].append(extra)
        with self.assertRaisesRegex(ValueError,'no rendered note'):validate(p)

    def test_legacy_plan_compatible_but_dangling_cue_not_ignored(self):
        p=fixture();validate(p);p['events'][0]['cue_ref']='impact'
        with self.assertRaises(ValueError):validate(p)


class CueGateTests(unittest.TestCase):
    def setUp(self):
        self.f=test_qa.Gates('test_eight_single_unit');self.f.setUp();f=self.f
        audio=f.local_audio_fixture()
        spec=json.loads((f.root/f.data['artifacts']['spec']['path']).read_text());spec['sound_design_mode']='midi-cues-v1';f.put('spec',spec)
        self.plan=cue_plan(.4);f.put('animation-input:sound-plan',self.plan)
        for name in ['sound-midi','sound-report','audio-master','motion-events']:f.put('animation-input:'+name,'SYNTHETIC '+name)
        for key in ['story_qa','rig_rest_qa','rig_motion_qa','preview_qa','final_visual_qa','final_audio_qa']:f.review(key)
        self.audio=next(c for c in f.data['checks'] if c['id']=='final_audio_qa')
        self.audio['technical_checks']=audio['technical_checks'];self.audio['listening']=audio['listening']

    def tearDown(self):self.f.doCleanups()

    def gate(self,stage='final'):
        with patch.object(qa,'media_check',return_value={'synthetic':True}):return self.f.gate(stage)

    def enable_score(self):
        spec=json.loads((self.f.root/self.f.data['artifacts']['spec']['path']).read_text())
        spec['score_mode']='midi-score-v1';self.f.put('spec',spec)
        self.score=fixture();self.score['duration']=.4
        self.score['sections']=[{'id':'whole','start':0,'end':.4,'mood':'playful','purpose':'SYNTHETIC full-film score'}]
        self.f.put('animation-input:score-plan',self.score)
        for key in ['score-midi','score-wav','score-report']:
            self.f.put('animation-input:'+key,'SYNTHETIC '+key)
        for key in ['story_qa','rig_rest_qa','rig_motion_qa','preview_qa']:self.f.review(key)

    def test_score_and_cues_both_required_in_new_mode(self):
        self.enable_score()
        self.assertEqual(self.gate('preview')[1],0)
        del self.f.data['artifacts']['animation-input:score-wav']
        self.assertIn('score-wav',self.gate('preview')[0]['issue'])

    def test_full_length_cue_file_cannot_substitute_score(self):
        self.enable_score()
        self.f.put('animation-input:score-plan',self.plan)
        self.assertIn('不得冒充',self.gate('preview')[0]['issue'])

    def test_score_sections_must_reach_end_and_match_duration(self):
        self.enable_score()
        self.score['sections'][0]['end']=.3
        self.f.put('animation-input:score-plan',self.score)
        self.assertIn('未覆盖结尾',self.gate('preview')[0]['issue'])
        self.score['sections'][0]['end']=.4;self.score['duration']=.5
        self.f.put('animation-input:score-plan',self.score)
        self.assertIn('时长与spec不一致',self.gate('preview')[0]['issue'])

    def test_changed_score_invalidates_preview_review(self):
        self.enable_score()
        self.f.put('animation-input:score-wav','CHANGED SYNTHETIC score')
        self.assertIn('QA已过期：preview_qa',self.gate('preview')[0]['issue'])

    def test_cues_pass_with_local_technical_sync_without_listening(self):
        result,code=self.gate();self.assertEqual(code,0)
        self.assertEqual(result['audio_review_scope']['listening'],'not_performed')

    def test_cue_must_reference_a_real_action_when_plan_is_present(self):
        _,spec=self.f.layered_fixture()
        spec.update(audio='audible',audio_review_mode='local-technical-v1',sound_design_mode='midi-cues-v1')
        self.f.put('spec',spec)
        for key in ['story_qa','rig_rest_qa','rig_motion_qa','preview_qa']:self.f.review(key)
        self.assertIn('未知全局动作',self.gate('preview')[0]['issue'])
        self.plan['cues'][0]['action_ref']='turn';self.plan['events'][0]['action_ref']='turn'
        self.f.put('animation-input:sound-plan',self.plan);self.f.review('preview_qa')
        self.assertEqual(self.gate('preview')[1],0)

    def test_missing_motion_evidence_or_audio_master_blocks(self):
        for name in ['motion-events','audio-master']:
            key='animation-input:'+name;old=self.f.data['artifacts'].pop(key)
            self.assertEqual(self.gate('preview')[0]['status'],'review_needed')
            self.f.data['artifacts'][key]=old

    def test_bad_event_times_rejected_before_review(self):
        self.plan['events'][0]['time']=.21;self.f.put('animation-input:sound-plan',self.plan)
        self.assertIn('cue anchor',self.gate('preview')[0]['issue'])

    def test_changed_motion_measurement_invalidates_preview_qa(self):
        self.f.put('animation-input:motion-events','CHANGED SYNTHETIC MEASUREMENT')
        self.assertIn('QA已过期：preview_qa',self.gate('preview')[0]['issue'])

    def test_configured_cues_cannot_replace_actual_sync_qa(self):
        del self.audio['technical_checks']['event_sync']
        self.assertIn('event_sync',self.gate()[0]['issue'])


if __name__=='__main__':unittest.main(verbosity=2)
