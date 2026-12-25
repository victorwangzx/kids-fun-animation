#!/usr/bin/env python3
"""Regression tests use synthetic fixtures, never real user approvals or film QA."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import qa


class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = {'schema_version': 1, 'artifacts': {}, 'checks': []}
        self.put('source:model', 'SYNTHETIC SOURCE')
        self.put('concept', 'SYNTHETIC CONCEPT')
        self.put('approval-record', 'TEST FIXTURE ONLY: not an actual user confirmation')
        self.data['concept_approval'] = {'by': 'user', 'confirmed': True, 'record': 'approval-record',
                                        'inputs': self.hashes()}
        self.put('story', 'SYNTHETIC STORY')
        self.put('spec', {'width': 64, 'height': 64, 'fps': 25, 'duration': 0.4, 'audio': 'silent'})
        self.put('shots', [{'id': 's1', 'start': 0, 'end': 0.4, 'action': 'rotate', 'rig_test': 'turn',
                           'scale': '中景', 'camera_ref': 'test-camera', 'lighting': 'test light',
                           'visible_result': 'test result', 'transition': 'cut to end'}])
        self.review('story_qa')
        snap = {'schema': 'kfa-blender-identity-1', 'collection': 'Character',
                'objects': {'Test': {'geometry': 'test-hash-original', 'evaluated_neutral':
                         {'vertices_world': [[0, 0, 0], [1, 0, 0], [0, 1, 0]], 'faces': [[0, 1, 2]]}}}}
        self.put('rest_before', snap)
        self.put('rest_after', snap)
        self.put('rig', 'SYNTHETIC RIG')
        self.put('rig-test:turn', 'SYNTHETIC TEST: not real motion evidence')
        self.put('rig_tests', [{'id': 'turn', 'artifact': 'rig-test:turn', 'start': 0, 'end': 0.4}])
        self.review('rig_rest_qa')
        self.review('rig_motion_qa')
        self.put('animation_scene', 'SYNTHETIC ANIMATED SCENE')
        self.put('preview', 'SYNTHETIC PREVIEW')
        self.review('preview_qa')
        (self.root / 'final').mkdir()
        self.put('video', 'SYNTHETIC VIDEO', 'final/film.mp4')
        self.review('final_visual_qa')
        self.save()

    def put(self, key, data, rel=None):
        rel = rel or key.replace(':', '_') + '.dat'
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data) if not isinstance(data, str) else data, encoding='utf-8')
        self.data['artifacts'][key] = {'path': rel, 'sha256': qa.digest(path)}

    def hashes(self):
        return {k: v['sha256'] for k, v in self.data['artifacts'].items() if not k.startswith('qa-report:')}

    def review(self, key):
        evidence = 'qa-report:' + key
        self.put(evidence, 'SYNTHETIC QA REPORT; unit-test fixture only')
        self.data['checks'] = [c for c in self.data['checks'] if c['id'] != key]
        self.data['checks'].append({'id': key, 'status': 'pass', 'reviewer': 'qa',
                                    'method': 'synthetic fixture test', 'inputs': self.hashes(),
                                    'evidence': [evidence]})
        if key in ['rig_motion_qa', 'preview_qa', 'final_visual_qa']:
            shots = json.loads((self.root / self.data['artifacts']['shots']['path']).read_text())
            tests = json.loads((self.root / self.data['artifacts']['rig_tests']['path']).read_text())
            samples = []
            for shot in shots:
                image = 'sample:' + key + ':' + shot['id']
                self.put(image, 'SYNTHETIC IMAGE: no real visual QA')
                media = {'final_visual_qa': 'video', 'preview_qa': 'preview'}.get(key)
                if media is None:
                    media = next(t['artifact'] for t in tests if t['id'] == shot['rig_test'])
                samples.append({'shot_id': shot['id'], 'time': (shot['start'] + shot['end']) / 2,
                                'image_artifact': image, 'image_sha256': self.hashes()[image],
                                'media_artifact': media, 'media_sha256': self.hashes()[media]})
            self.data['checks'][-1]['shot_samples'] = samples
            if key == 'preview_qa':
                self.data['checks'][-1]['shot_results'] = [
                    {'shot_id': shot['id'], **{scope: {
                        'status': 'pass', 'method': 'synthetic fixture only',
                        'finding': 'synthetic result; no real film reviewed', 'evidence': [evidence]}
                        for scope in ['action', 'lighting', 'continuity', 'timing']}}
                    for shot in shots]

    def save(self):
        (self.root / 'project.json').write_text(json.dumps(self.data), encoding='utf-8')

    def gate(self, stage):
        self.save()
        return qa.run(self.root, stage)

    def locomotion_fixture(self):
        self.put('spec', {'width':64,'height':64,'fps':25,'duration':.4,'audio':'silent',
                         'locomotion_validation_mode':'evaluated-stride-v1',
                         'locomotion_windows':[{'first':1,'last':10}]})
        report={'scene_sha256':self.hashes()['rig'],'status':'pass_numeric_saved_gait',
                'errors':[],'frames':10,'samples':[{'frame':i} for i in range(1,11)],
                'visible_steps':{'test':{'peak_foot_clearance':{'L':.02,'R':.02},
                                         'actual_path_length':.3}}}
        self.put('locomotion_evidence',report)
        self.review('story_qa');self.review('rig_rest_qa');self.review('rig_motion_qa')
        return report

    def test_saved_locomotion_contract_passes_without_changing_other_stages(self):
        self.locomotion_fixture()
        self.assertEqual(self.gate('rig')[1],0)

    def test_locomotion_old_ground_only_claim_rejected(self):
        report=self.locomotion_fixture();report.pop('visible_steps')
        self.put('locomotion_evidence',report)
        self.assertIn('步态证据',self.gate('rig')[0]['issue'])

    def test_locomotion_stale_scene_and_missing_frame_rejected(self):
        report=self.locomotion_fixture();report['scene_sha256']='0'*64
        self.put('locomotion_evidence',report)
        self.assertIn('步态证据',self.gate('rig')[0]['issue'])
        report['scene_sha256']=self.hashes()['rig'];report['samples'].pop()
        self.put('locomotion_evidence',report)
        self.assertIn('步态证据',self.gate('rig')[0]['issue'])

    def eight_story(self, units=1, timing='28'):
        profile = json.loads((Path(__file__).parent.parent / 'templates/eight-shot-room.json').read_text())
        durations = profile['timings'][timing]
        shots, cursor = [], 0
        for unit in range(units):
            for local, slot in enumerate(profile['shots']):
                if unit and local == 0:
                    shots[-1]['beat'] = ['closure', 'establish']
                    continue
                shot = dict(slot)
                shot.update({'id': f"s{len(shots) + 1:02d}", 'start': cursor,
                             'end': cursor + durations[local], 'action': 'SYNTHETIC STORY ACTION',
                             'rig_test': 'turn', 'scene_ref': 'synthetic-room',
                             'lighting': 'synthetic lighting', 'visible_result': 'synthetic result',
                             'transition': 'synthetic transition'})
                cursor = shot['end']
                shots.append(shot)
        self.put('shots', shots)
        self.put('spec', {'width': 1080, 'height': 1440, 'story_template_revision': 3, 'fps': 25, 'duration': cursor,
                         'audio': 'silent', 'story_template': profile['id'], 'story_units': units})
        self.review('story_qa')
        return shots

    def test_eight_single_unit(self):
        self.eight_story()
        self.assertEqual(self.gate('story')[1], 0)

    def test_eight_linked_units_count_and_time(self):
        for units, count, duration in [(2, 15, 53), (3, 22, 78)]:
            shots = self.eight_story(units)
            self.assertEqual(len(shots), count)
            self.assertEqual(shots[-1]['end'], duration)
            self.assertEqual(self.gate('story')[1], 0)

    def test_eight_duration_boundaries(self):
        for timing in ['24', '30']:
            self.eight_story(2, timing)
            self.assertEqual(self.gate('story')[1], 0)

    def test_eight_reject_duplicated_shared_shot(self):
        shots = self.eight_story(2)
        extra = dict(shots[7])
        extra['id'] = 'duplicate-boundary'
        shots.insert(8, extra)
        cursor = 0
        for shot in shots:
            duration = shot['end'] - shot['start']
            shot.update(start=cursor, end=cursor + duration)
            cursor += duration
        self.put('shots', shots)
        item = self.data['artifacts']['spec']
        spec = json.loads((self.root / item['path']).read_text())
        spec['duration'] = cursor
        self.put('spec', spec)
        self.assertIn('总镜头数', self.gate('story')[0]['issue'])

    def test_eight_reject_wrong_dimensions(self):
        self.eight_story()
        item = self.data['artifacts']['spec']
        spec = json.loads((self.root / item['path']).read_text())
        spec['width'] = spec['height'] = 720
        self.put('spec', spec)
        self.assertIn('1080', self.gate('story')[0]['issue'])

    def test_eight_current_rejects_1920_legacy_spec_preserved(self):
        self.eight_story()
        spec = json.loads((self.root / self.data['artifacts']['spec']['path']).read_text())
        spec['width'] = spec['height'] = 1920
        self.put('spec', spec)
        self.assertEqual(self.gate('story')[1], 1)
        del spec['story_template_revision']
        self.put('spec', spec)
        self.review('story_qa')
        self.assertEqual(self.gate('story')[1], 0)

    def test_eight_portrait_default_and_square_legacy(self):
        self.eight_story()
        spec = json.loads((self.root / self.data['artifacts']['spec']['path']).read_text())
        self.assertEqual((spec['width'], spec['height'], spec['story_template_revision']), (1080, 1440, 3))
        self.assertEqual(self.gate('story')[1], 0)
        spec['height'] = 1080
        self.put('spec', spec)
        self.assertEqual(self.gate('story')[1], 1)
        spec['story_template_revision'] = 2
        self.put('spec', spec); self.review('story_qa')
        self.assertEqual(self.gate('story')[1], 0)
        spec['story_template_revision'] = 999
        self.put('spec', spec)
        self.assertIn('未知八镜模板revision', self.gate('story')[0]['issue'])

    @unittest.skipUnless(os.environ.get('KFA_FFMPEG') and os.environ.get('KFA_FFPROBE'), 'need configured media tools')
    def test_actual_1080_1440_portrait_output_and_square_preview_rejected(self):
        path = self.root / 'portrait.mp4'
        spec = {'width': 1080, 'height': 1440, 'fps': 25, 'duration': .08, 'audio': 'silent'}
        qa.command([qa.tool('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i',
                    'color=c=blue:s=1080x1440:r=25:d=0.08', '-an', '-c:v', 'libx264',
                    '-pix_fmt', 'yuv420p', '-y', str(path)])
        self.assertTrue(qa.media_check(path, spec)['full_decode'])
        self.assertTrue(qa.media_check(path, spec, preview=True)['full_decode'])
        with self.assertRaises(qa.GateError):
            qa.media_check(path, {**spec, 'height': 1080}, preview=True)

    def test_eight_reject_wrong_final_scale(self):
        shots = self.eight_story()
        shots[-1]['scale'] = '近景'
        self.put('shots', shots)
        self.assertIn('景别', self.gate('story')[0]['issue'])

    def test_eight_reject_changed_end_camera(self):
        shots = self.eight_story()
        shots[-1]['camera_ref'] = 'another_camera'
        self.put('shots', shots)
        self.assertIn('机位', self.gate('story')[0]['issue'])

    def test_eight_reject_missing_shared_role(self):
        shots = self.eight_story(2)
        shots[7]['beat'] = 'closure'
        self.put('shots', shots)
        self.assertIn('共用全景', self.gate('story')[0]['issue'])

    def test_eight_reject_invalid_unit_duration_despite_correct_total(self):
        shots = self.eight_story(2)
        durations = [s['end'] - s['start'] for s in shots]
        durations[2] -= 3
        durations[5] -= 4
        durations[-1] += 7
        cursor = 0
        for shot, duration in zip(shots, durations):
            shot.update(start=cursor, end=cursor + duration)
            cursor += duration
        self.put('shots', shots)
        self.assertEqual(cursor, 53)
        self.assertIn('第1组时长', self.gate('story')[0]['issue'])

    def test_eight_reject_scene_change(self):
        shots = self.eight_story(2)
        shots[-2]['scene_ref'] = 'unplanned-room'
        self.put('shots', shots)
        self.assertIn('同一房间', self.gate('story')[0]['issue'])

    def layered_fixture(self):
        spec = {'width': 64, 'height': 64, 'fps': 25, 'duration': 0.4, 'audio': 'silent',
                'execution_mode': 'layered-v1'}
        plan = {'schema': 'kfa-execution-plan-1', 'globals': {
            'scene_ref': 'synthetic-room', 'actors': ['hero'], 'lighting': 'synthetic light',
            'cameras': {'test-camera': {'scale': '中景'}}},
            'actions': [{'id': 'turn', 'start': 0, 'end': 0.4, 'actor': 'hero', 'action': 'rotate',
                         'start_state': 'a', 'end_state': 'b', 'visible_result': 'turned', 'rig_test': 'turn'}],
            'cuts': [{'id': 's1', 'start': 0, 'end': 0.4, 'camera_ref': 'test-camera'}]}
        self.put('spec', spec)
        self.put('execution_plan', plan)
        self.put('shots', qa.compile_plan(plan, spec))
        for check in ['story_qa', 'rig_rest_qa', 'rig_motion_qa', 'preview_qa', 'final_visual_qa']:
            self.review(check)
        return plan, spec

    def test_layered_plan_compatible_with_existing_final_and_preview_gates(self):
        self.layered_fixture()
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertEqual(self.gate('final')[1], 0)
            self.data['artifacts'].pop('preview')
            result, code = self.gate('final')
            self.assertEqual(code, 2)
            self.assertIn('preview', result['issue'])

    def test_layered_mode_cannot_omit_source_plan(self):
        self.layered_fixture()
        self.data['artifacts'].pop('execution_plan')
        self.assertIn('execution_plan', self.gate('story')[0]['issue'])

    def test_layered_compiled_fields_cannot_silently_drop_lighting(self):
        self.layered_fixture()
        shots = json.loads((self.root / self.data['artifacts']['shots']['path']).read_text())
        shots[0]['lighting'] = 'different lighting'
        self.put('shots', shots)
        self.assertIn('与shots不一致', self.gate('story')[0]['issue'])

    def test_layered_source_change_invalidates_review_even_if_compilation_unchanged(self):
        plan, spec = self.layered_fixture()
        plan['notes'] = 'changed input requires review'
        self.put('execution_plan', plan)
        self.assertIn('QA已过期：story_qa/execution_plan', self.gate('story')[0]['issue'])

    def test_layered_recompile_does_not_reuse_old_rig_or_preview_reviews(self):
        plan, spec = self.layered_fixture()
        plan['globals']['lighting'] = 'revised synthetic light'
        self.put('execution_plan', plan)
        self.put('shots', qa.compile_plan(plan, spec))
        self.review('story_qa')
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('QA已过期：rig_rest_qa/', self.gate('preview')[0]['issue'])

    def test_layered_source_requires_explicit_execution_mode(self):
        plan, spec = self.layered_fixture()
        spec.pop('execution_mode')
        self.put('spec', spec)
        self.assertIn('执行模式', self.gate('story')[0]['issue'])

    def adapter_evidence(self):
        self.data['rig_adapter'] = 'blender-native-v1'
        self.put('rig_input', 'SYNTHETIC WORKING INPUT')
        self.put('rig_plan', {'schema': 'kfa-rig-plan-1', 'mode': 'rigid'})
        self.put('rig_build_report', {'schema': 'kfa-rig-build-1', 'mode': 'rigid',
                 'source_sha256': self.data['artifacts']['rig_input']['sha256'],
                 'plan_sha256': self.data['artifacts']['rig_plan']['sha256'],
                 'output_sha256': self.data['artifacts']['rig']['sha256'],
                 'base_identity_equal': True, 'neutral_max_delta': 0.0, 'rest_tolerance': 1e-6})
        self.review('rig_rest_qa')
        self.review('rig_motion_qa')

    def test_adapter_positive(self):
        self.adapter_evidence()
        self.assertEqual(self.gate('rig')[1], 0)

    def test_adapter_missing_report(self):
        self.data['rig_adapter'] = 'blender-native-v1'
        self.assertEqual(self.gate('rig')[0]['status'], 'review_needed')

    def test_adapter_stale_plan(self):
        self.adapter_evidence()
        self.put('rig_plan', {'schema': 'kfa-rig-plan-1', 'mode': 'rigid', 'new_landmark': True})
        self.assertIn('绑定报告已过期', self.gate('rig')[0]['issue'])

    def test_adapter_stale_rig(self):
        self.adapter_evidence()
        self.put('rig', 'CHANGED BOUND FILE')
        self.assertIn('绑定报告已过期', self.gate('rig')[0]['issue'])

    def test_adapter_missing_declaration(self):
        self.adapter_evidence()
        del self.data['rig_adapter']
        self.assertIn('适配器', self.gate('rig')[0]['issue'])

    def test_adapter_bad_neutral_delta(self):
        self.adapter_evidence()
        item = self.data['artifacts']['rig_build_report']
        report = json.loads((self.root / item['path']).read_text())
        report['neutral_max_delta'] = 0.1
        self.put('rig_build_report', report)
        self.assertIn('绑定静置数值验证失败', self.gate('rig')[0]['issue'])

    def test_synthetic_valid_rig(self):
        self.assertEqual(self.gate('rig')[1], 0)

    def test_no_user_confirmation(self):
        self.data['concept_approval']['confirmed'] = False
        self.assertEqual(self.gate('recognition')[0]['status'], 'waiting_user')

    def test_qa_cannot_confirm_for_user(self):
        self.data['concept_approval']['by'] = 'qa'
        self.assertEqual(self.gate('recognition')[0]['status'], 'waiting_user')

    def test_changed_source(self):
        self.put('source:model', 'DIFFERENT SOURCE')
        self.assertEqual(self.gate('recognition')[0]['status'], 'waiting_user')

    def test_changed_concept(self):
        self.put('concept', 'DIFFERENT CONCEPT')
        self.assertEqual(self.gate('recognition')[0]['status'], 'waiting_user')

    def test_changed_approval_record(self):
        self.put('approval-record', 'DIFFERENT CONFIRMATION')
        self.assertEqual(self.gate('recognition')[0]['status'], 'waiting_user')

    def test_concept_cannot_be_approval(self):
        self.data['concept_approval']['record'] = 'concept'
        self.assertEqual(self.gate('recognition')[0]['status'], 'waiting_user')

    def test_file_tampering(self):
        (self.root / self.data['artifacts']['source:model']['path']).write_text('TAMPERED')
        self.assertEqual(self.gate('rig')[0]['status'], 'rework')

    def test_stale_story_qa(self):
        self.put('story', 'REVISED STORY')
        self.assertIn('QA已过期', self.gate('story')[0]['issue'])

    def test_story_gap(self):
        self.put('shots', [{'id': 's1', 'start': 0.1, 'end': 0.4, 'action': 'turn', 'rig_test': 'turn'}])
        self.assertIn('空档', self.gate('story')[0]['issue'])

    def test_replaced_body(self):
        snap = json.loads((self.root / self.data['artifacts']['rest_after']['path']).read_text())
        snap['objects']['Test']['geometry'] = 'replacement-cylinder'
        self.put('rest_after', snap)
        self.assertIn('角色静置数据发生变化', self.gate('rig')[0]['issue'])

    def test_same_base_mesh_but_evaluated_shape_changed(self):
        path = self.root / self.data['artifacts']['rest_after']['path']
        snap = json.loads(path.read_text())
        snap['objects']['Test']['evaluated_neutral']['vertices_world'][1][0] = 1.2
        self.put('rest_after', snap)
        self.assertIn('Evaluated neutral shape changed', self.gate('rig')[0]['issue'])

    def test_missing_evaluated_shape_withdraws_legacy_pass(self):
        path = self.root / self.data['artifacts']['rest_after']['path']
        snap = json.loads(path.read_text())
        del snap['objects']['Test']['evaluated_neutral']
        self.put('rest_after', snap)
        self.assertEqual(self.gate('rig')[0]['status'], 'review_needed')

    def test_missing_motion_test(self):
        self.put('rig_tests', [])
        self.assertIn('关键动作缺少', self.gate('rig')[0]['issue'])

    def test_one_sample_per_shot_suffices_without_continuous_review(self):
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertEqual(self.gate('final')[1], 0)

    def test_visual_pass_without_shot_samples_is_rejected(self):
        self.data['checks'][-1].pop('shot_samples')
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('每镜一帧', self.gate('final')[0]['issue'])

    def test_missing_duplicate_outside_and_stale_shot_evidence(self):
        check = self.data['checks'][-1]
        sample = check['shot_samples'][0]
        for update, issue in [({'shot_id': 'missing'}, '覆盖'),
                              ({'time': 0.4}, '时间'),
                              ({'image_sha256': 'wrong'}, '过期'),
                              ({'media_artifact': 'rig-test:turn'}, '媒体')]:
            original = dict(sample)
            sample.update(update)
            with patch.object(qa, 'media_check', return_value={'fixture': True}):
                self.assertIn(issue, self.gate('final')[0]['issue'])
            sample.clear()
            sample.update(original)

    def test_missing_qualitative_qa(self):
        self.data['checks'] = [c for c in self.data['checks'] if c['id'] != 'rig_motion_qa']
        self.assertEqual(self.gate('rig')[0]['status'], 'review_needed')

    def test_missing_qa_report(self):
        self.data['artifacts'].pop('qa-report:rig_motion_qa')
        self.assertEqual(self.gate('rig')[0]['status'], 'review_needed')

    def test_pending_is_not_pass(self):
        next(c for c in self.data['checks'] if c['id'] == 'rig_motion_qa')['status'] = 'pending'
        self.assertEqual(self.gate('rig')[0]['status'], 'review_needed')

    def test_final_missing_visual_qa(self):
        self.data['checks'] = [c for c in self.data['checks'] if c['id'] != 'final_visual_qa']
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertEqual(self.gate('final')[0]['status'], 'review_needed')

    def test_final_dirty_directory(self):
        (self.root / 'final' / 'qa-report.txt').write_text('process file')
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('final混入', self.gate('final')[0]['issue'])

    def test_candidate_passes_in_stage_without_publishing(self):
        original = self.root / self.data['artifacts']['video']['path']
        stage = self.root / 'renders' / 'candidate.mp4'
        stage.parent.mkdir()
        original.rename(stage)
        self.data['artifacts']['video']['path'] = 'renders/candidate.mp4'
        self.save()
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            result, code = qa.run(self.root, 'final', candidate=True)
            normal, normal_code = qa.run(self.root, 'final')
        self.assertEqual(code, 0)
        self.assertTrue(result['candidate_only'])
        self.assertEqual(result['completed'][-1], 'final_candidate')
        self.assertEqual(list((self.root / 'final').iterdir()), [])
        self.assertTrue(stage.is_file())
        self.assertNotEqual(normal_code, 0)
        self.assertIn('final/', normal['issue'])

    def test_retained_published_movie_keeps_original_in_final(self):
        self.put('history:old', 'SYNTHETIC OLD MOVIE', 'final/old.mp4')
        self.data['publication_history'] = [{'published_files': {'video': self.data['artifacts']['history:old']}}]
        self.data['retained_deliveries'] = [{'artifact': 'history:old', 'status': 'withdrawn', 'reason': 'Synthetic known failed endpoint'}]
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertEqual(self.gate('final')[1], 0)
        self.assertEqual((self.root / 'final/old.mp4').read_text(), 'SYNTHETIC OLD MOVIE')

    def test_unpublished_process_file_cannot_claim_retained_delivery(self):
        self.put('history:fake', 'SYNTHETIC PROCESS', 'final/fake.mp4')
        self.data['retained_deliveries'] = [{'artifact': 'history:fake', 'status': 'withdrawn', 'reason': 'Synthetic attempted bypass'}]
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            result, code = self.gate('final')
        self.assertNotEqual(code, 0)
        self.assertIn('既有发布记录', result['issue'])

    def test_retained_history_must_match_published_hash(self):
        self.put('history:old', 'SYNTHETIC MODIFIED MOVIE', 'final/old.mp4')
        self.data['publication_history'] = [{'published_files': {'video': {'path': 'final/old.mp4', 'sha256': '0'*64}}}]
        self.data['retained_deliveries'] = [{'artifact': 'history:old', 'status': 'superseded', 'reason': 'Synthetic mismatch'}]
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            result, code = self.gate('final')
        self.assertNotEqual(code, 0)
        self.assertIn('既有发布记录', result['issue'])

    def test_candidate_cannot_bypass_known_visual_failure(self):
        next(c for c in self.data['checks'] if c['id'] == 'final_visual_qa')['status'] = 'fail'
        self.save()
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            result, code = qa.run(self.root, 'final', candidate=True)
        self.assertNotEqual(code, 0)
        self.assertIn('final_visual_qa', result['issue'])

    def test_candidate_flag_is_final_only(self):
        result, code = qa.run(self.root, 'preview', candidate=True)
        self.assertEqual(code, 1)
        self.assertIn('final', result['issue'])

    def test_audio_review_missing(self):
        spec = {'width': 64, 'height': 64, 'fps': 25, 'duration': 0.4, 'audio': 'audible'}
        self.put('spec', spec)
        for key in ['story_qa', 'rig_rest_qa', 'rig_motion_qa', 'preview_qa', 'final_visual_qa']:
            self.review(key)
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertEqual(self.gate('final')[0]['status'], 'review_needed')
            self.assertIn('final_audio_qa', self.gate('final')[0]['issue'])

    def local_audio_fixture(self, requested=False):
        self.put('spec', {'width': 64, 'height': 64, 'fps': 25, 'duration': .4,
                         'audio': 'audible', 'audio_review_mode': 'local-technical-v1',
                         'listening_requested': requested})
        for key in ['story_qa', 'rig_rest_qa', 'rig_motion_qa', 'preview_qa',
                    'final_visual_qa', 'final_audio_qa']:
            self.review(key)
        check = next(c for c in self.data['checks'] if c['id'] == 'final_audio_qa')
        check['technical_checks'] = {k: {'status': 'pass', 'method': 'synthetic test fixture',
                                              'finding': 'synthetic test result, not real QA'}
                                     for k in ['format_duration', 'full_decode', 'no_clipping', 'event_sync']}
        check['listening'] = {'status': 'not_performed', 'method': 'not a listening test'}
        return check

    def test_local_technical_audio_pass_does_not_require_listening(self):
        self.local_audio_fixture()
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            result, code = self.gate('final')
            self.assertEqual(code, 0)
            self.assertEqual(result['audio_review_scope']['listening'], 'not_performed')
            self.assertFalse(result['audio_review_scope']['listening_required'])

    def test_explicit_listening_request_requires_actual_listening(self):
        self.local_audio_fixture(requested=True)
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('用户明确要求的听审', self.gate('final')[0]['issue'])

    def test_local_audio_missing_technical_sync_still_rejected(self):
        c = self.local_audio_fixture()
        del c['technical_checks']['event_sync']
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('event_sync', self.gate('final')[0]['issue'])

    def test_known_listening_failure_cannot_be_ignored(self):
        c = self.local_audio_fixture()
        c['listening']['status'] = 'performed_fail'
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('已知听审失败', self.gate('final')[0]['issue'])

    @unittest.skipUnless(os.environ.get('KFA_FFMPEG') and os.environ.get('KFA_FFPROBE'), 'need configured media tools')
    def test_real_media_decode_and_mismatch(self):
        clip = self.root / 'real-fixture.mp4'
        qa.command([qa.tool('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i',
                    'color=c=blue:s=64x64:r=25:d=0.4', '-an', '-c:v', 'libx264', '-pix_fmt',
                    'yuv420p', '-y', str(clip)])
        spec = {'width': 64, 'height': 64, 'fps': 25, 'duration': 0.4, 'audio': 'silent'}
        self.assertTrue(qa.media_check(clip, spec)['full_decode'])
        # Real media through the full gate; qualitative records remain marked synthetic fixtures.
        target = self.root / 'final' / 'film.mp4'
        target.write_bytes(clip.read_bytes())
        self.data['artifacts']['video']['sha256'] = qa.digest(target)
        preview = self.root / self.data['artifacts']['preview']['path']
        preview.write_bytes(clip.read_bytes())
        self.data['artifacts']['preview']['sha256'] = qa.digest(preview)
        self.review('preview_qa')
        self.review('final_visual_qa')
        self.assertEqual(self.gate('final')[1], 0)
        self.put('rig', 'REVISED RIG')
        self.assertIn('QA已过期', self.gate('final')[0]['issue'])
        for changed in [{'width': 128}, {'fps': 30}, {'duration': 1}, {'audio': 'audible'}]:
            with self.assertRaises(qa.GateError):
                qa.media_check(clip, {**spec, **changed})
        clip.write_bytes(clip.read_bytes()[:120])
        with self.assertRaises(qa.GateError):
            qa.media_check(clip, spec)

    def test_text_shots_require_executable_camera_light_and_result(self):
        shots = json.loads((self.root / self.data['artifacts']['shots']['path']).read_text())
        for field in ['scale', 'camera_ref', 'lighting', 'visible_result', 'transition']:
            changed = [dict(shots[0])]
            changed[0].pop(field)
            self.put('shots', changed)
            self.assertIn('文字分镜缺', self.gate('story')[0]['issue'])

    def test_preview_gate_does_not_require_final_video(self):
        self.data['artifacts'].pop('video')
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            result, code = self.gate('preview')
        self.assertEqual(code, 0)
        self.assertEqual(result['completed'][-1], 'preview')

    def test_final_cannot_skip_preview(self):
        self.data['artifacts'].pop('preview')
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            result, code = self.gate('final')
        self.assertEqual(code, 2)
        self.assertIn('preview', result['issue'])

    def test_preview_missing_review_and_unseen_lighting_rejected(self):
        check = next(c for c in self.data['checks'] if c['id'] == 'preview_qa')
        check['shot_results'][0].pop('lighting')
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('lighting', self.gate('final')[0]['issue'])
        self.data['checks'].remove(check)
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('preview_qa', self.gate('preview')[0]['issue'])

    def test_known_preview_failure_blocks_final_despite_top_level_pass(self):
        check = next(c for c in self.data['checks'] if c['id'] == 'preview_qa')
        check['shot_results'][0]['lighting']['status'] = 'fail'
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertEqual(self.gate('final')[0]['status'], 'rework')

    def test_changed_scene_or_preview_invalidates_review(self):
        for artifact in ['animation_scene', 'preview']:
            original = (self.root / self.data['artifacts'][artifact]['path']).read_text()
            self.put(artifact, 'CHANGED ' + artifact)
            with patch.object(qa, 'media_check', return_value={'fixture': True}):
                self.assertIn('QA已过期：preview_qa/', self.gate('final')[0]['issue'])
            self.put(artifact, original)

    def test_preview_result_cannot_use_configuration_as_review_evidence(self):
        check = next(c for c in self.data['checks'] if c['id'] == 'preview_qa')
        check['shot_results'][0]['lighting']['evidence'] = ['animation_scene']
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('实际检查证据', self.gate('preview')[0]['issue'])

    def test_external_animation_input_is_bound_to_preview_review(self):
        self.put('animation-input:lights', 'SYNTHETIC LIGHT CONFIG')
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('preview_qa/animation-input:lights', self.gate('preview')[0]['issue'])
            self.review('preview_qa')
            self.assertEqual(self.gate('preview')[1], 0)
            self.put('animation-input:lights', 'CHANGED LIGHT CONFIG')
            self.assertIn('preview_qa/animation-input:lights', self.gate('final')[0]['issue'])

    def test_preview_requires_actual_scene_and_its_own_samples(self):
        self.data['artifacts'].pop('animation_scene')
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('animation_scene', self.gate('preview')[0]['issue'])
        self.put('animation_scene', 'SYNTHETIC ANIMATED SCENE')
        check = next(c for c in self.data['checks'] if c['id'] == 'preview_qa')
        check['shot_samples'][0]['media_artifact'] = 'video'
        with patch.object(qa, 'media_check', return_value={'fixture': True}):
            self.assertIn('媒体不对应', self.gate('preview')[0]['issue'])

    def test_preview_media_preserves_timing_audio_and_aspect(self):
        probe = {'streams': [{'codec_type': 'video', 'width': 32, 'height': 32,
                             'avg_frame_rate': '25/1'}], 'format': {'duration': '0.4'}}
        spec = {'width': 64, 'height': 64, 'fps': 25, 'duration': 0.4, 'audio': 'silent'}
        with patch.object(qa, 'tool', side_effect=lambda name: name), patch.object(
                qa, 'command', side_effect=lambda args, **kw: json.dumps(probe) if args[0] == 'ffprobe' else ''):
            self.assertTrue(qa.media_check('fixture', spec, preview=True)['full_decode'])
            for changed in [{'fps': 30}, {'duration': 1}, {'audio': 'audible'}, {'width': 128}]:
                with self.assertRaises(qa.GateError):
                    qa.media_check('fixture', {**spec, **changed}, preview=True)
            probe['streams'][0]['width'] = 128
            with self.assertRaises(qa.GateError):
                qa.media_check('fixture', spec, preview=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
