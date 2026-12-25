#!/usr/bin/env python3
"""Synthetic task-data tests. No real role assets or QA approval are generated."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compile_execution import compile_plan


def fixture():
    plan = {'schema': 'kfa-execution-plan-1', 'globals': {
        'scene_ref': 'room', 'actors': ['hero'], 'lighting': 'environment + original lamp; no auxiliary light',
        'cameras': {'wide': {'scale': '全景'}, 'near': {'scale': '近景'}}},
        'actions': [{'id': 'reach', 'start': 0, 'end': 6, 'actor': 'hero', 'action': 'reach target',
                     'start_state': 'standing', 'end_state': 'reached', 'visible_result': 'target reached',
                     'rig_test': 'reach-test'}],
        'cuts': [{'id': 's1', 'start': 0, 'end': 3, 'camera_ref': 'wide'},
                 {'id': 's2', 'start': 3, 'end': 6, 'camera_ref': 'near'}]}
    return plan, {'width': 1080, 'height': 1440, 'duration': 6, 'fps': 24, 'audio': 'silent'}


class CompileTests(unittest.TestCase):
    def test_same_action_continues_across_camera_cut(self):
        plan, spec = fixture()
        original = copy.deepcopy(plan)
        shots = compile_plan(plan, spec)
        self.assertEqual(plan, original)
        self.assertEqual(len(plan['actions']), 1)
        self.assertEqual([s['action_refs'] for s in shots], [['reach'], ['reach']])
        self.assertEqual(shots[1]['action_windows'], [{'action_ref': 'reach', 'source_start': 0,
                         'source_end': 6, 'start': 3, 'end': 6}])
        self.assertIn('不重播', shots[0]['transition'])
        self.assertEqual(shots[0]['lighting'], plan['globals']['lighting'])
        self.assertEqual(shots[1]['scale'], '近景')

    def test_completed_lighting_change_persists_into_later_camera_cut(self):
        plan, spec = fixture()
        action = plan['actions'][0]
        action.update(end=3, lighting='original lamp becomes bright')
        second = dict(action, id='hold', start=3, end=6, action='hold pose',
                      start_state='reached', end_state='held')
        del second['lighting']
        plan['actions'].append(second)
        plan['cuts'][1]['lighting'] = 'camera-side fill only'
        shots = compile_plan(plan, spec)
        self.assertIn('original lamp becomes bright', shots[1]['lighting'])
        self.assertIn('终态继续保持', shots[1]['lighting'])
        self.assertIn('camera-side fill only', shots[1]['lighting'])
        self.assertIn(plan['globals']['lighting'], shots[1]['lighting'])

    def test_bad_state_or_overlapping_main_track_is_rejected(self):
        for change in [{'start': 2, 'start_state': 'reached'}, {'start': 3, 'start_state': 'teleported'}]:
            plan, spec = fixture()
            plan['actions'][0]['end'] = 3
            plan['actions'].append(dict(plan['actions'][0], id='second', end=6, **change))
            with self.assertRaises(ValueError):
                compile_plan(plan, spec)

    def test_parallel_tracks_need_explicit_combined_rig_test(self):
        plan, spec = fixture()
        plan['actions'].append(dict(plan['actions'][0], id='arm', track='arm', rig_test='arm-test'))
        with self.assertRaisesRegex(ValueError, '组合rig_test'):
            compile_plan(plan, spec)
        for cut in plan['cuts']:
            cut.update(rig_test='combined-test', focus='arm')
        shots = compile_plan(plan, spec)
        self.assertEqual(shots[0]['action_refs'], ['reach', 'arm'])
        self.assertEqual(shots[0]['rig_test'], 'combined-test')

    def test_unknown_actor_camera_or_offscreen_focus_rejected(self):
        for field in ['actor', 'camera', 'focus']:
            plan, spec = fixture()
            if field == 'actor':
                plan['actions'][0]['actor'] = 'invented-character'
            elif field == 'camera':
                plan['cuts'][0]['camera_ref'] = 'unknown'
            else:
                plan['cuts'][0]['focus'] = 'unknown'
            with self.assertRaises(ValueError):
                compile_plan(plan, spec)

    def test_time_gaps_and_missing_actions_rejected(self):
        plan, spec = fixture()
        plan['cuts'][1]['start'] = 4
        with self.assertRaisesRegex(ValueError, '空档'):
            compile_plan(plan, spec)
        plan, spec = fixture()
        plan['actions'][0]['end'] = 3
        with self.assertRaisesRegex(ValueError, '没有动作'):
            compile_plan(plan, spec)

    def test_auto_eight_plus_seven_and_all_timing_variants(self):
        for units in [1, 2, 3]:
            for timing in [24, 28, 30]:
                plan, spec = fixture()
                del plan['cuts']
                del plan['globals']['cameras']
                plan['unit_timing'] = timing
                total = timing + (timing - 3) * (units - 1)
                spec.update(duration=total, story_template='eight-shot-room-v1', story_template_revision=3, story_units=units)
                plan['actions'][0]['end'] = total
                shots = compile_plan(plan, spec)
                self.assertEqual(len(shots), 8 + 7 * (units - 1))
                self.assertEqual(shots[-1]['end'], total)
                self.assertEqual(shots[0]['camera_ref'], shots[-1]['camera_ref'])
                if units > 1:
                    self.assertEqual(shots[7]['beat'], ['closure', 'establish'])
                # Use the real existing template consumer to verify generated slot geometry and timing.
                from qa import validate_story_template
                validate_story_template(spec, shots)

    def story_led_fixture(self):
        plan, spec = fixture()
        spec.update(duration=28, story_template='eight-shot-room-v1',
                    story_template_revision=3, story_template_layout='story-led-v1')
        plan['actions'][0]['end'] = 28
        plan['globals']['cameras'] = {c: {'scale': scale} for c, scale in
            [('detail', '特写'), ('room_master', '全景'), ('action_medium', '中景'), ('actor_near', '近景')]}
        cameras = ['detail', 'room_master', 'action_medium', 'actor_near',
                   'detail', 'action_medium', 'detail', 'room_master']
        beats = ['hook', 'setup', 'attempt', 'false_success', 'setback', 'solution', 'result', 'closure']
        cursor = 0
        plan['cuts'] = []
        for i, (camera, beat, duration) in enumerate(zip(cameras, beats, [2.5, 3.5, 3, 2.5, 3, 6, 3.5, 4])):
            plan['cuts'].append(dict(id=f's{i+1:02d}', start=cursor, end=cursor+duration,
                                     camera_ref=camera, beat=beat))
            cursor += duration
        return plan, spec

    def test_story_led_detail_opening_survives_real_compiler_and_gate(self):
        from qa import validate_story_template, GateError
        plan, spec = self.story_led_fixture()
        shots = compile_plan(plan, spec)
        validate_story_template(spec, shots)
        self.assertEqual([s['camera_ref'] for s in shots[:2]], ['detail', 'room_master'])
        self.assertEqual(shots[0]['beat'], 'hook')
        self.assertNotEqual(shots[0]['camera_ref'], shots[-1]['camera_ref'])
        # The demonstrated old consumer rejected this exact story ordering.
        legacy = dict(spec, story_template_layout='fixed-v1')
        with self.assertRaises(GateError):
            validate_story_template(legacy, shots)

    def test_story_led_cannot_silently_fall_back_to_fixed_camera_sequence(self):
        plan, spec = self.story_led_fixture()
        del plan['cuts']
        with self.assertRaisesRegex(ValueError, '显式设计cuts'):
            compile_plan(plan, spec)
        plan, spec = self.story_led_fixture()
        del plan['cuts'][0]['beat']
        with self.assertRaisesRegex(ValueError, '叙事作用'):
            compile_plan(plan, spec)

    def test_story_led_preserves_shared_shot_and_count_duration_constraints(self):
        from qa import validate_story_template, GateError
        plan, spec = fixture()
        del plan['cuts']
        spec.update(duration=53, story_template='eight-shot-room-v1', story_template_revision=3, story_units=2)
        plan['actions'][0]['end'] = 53
        legacy = compile_plan(plan, spec)
        spec['story_template_layout'] = 'story-led-v1'
        plan['cuts'] = [{k: copy.deepcopy(s[k]) for k in ['id','start','end','camera_ref','beat']} for s in legacy]
        plan['cuts'][0].update(camera_ref='detail', beat='hook')
        shots = compile_plan(plan, spec)
        validate_story_template(spec, shots)
        self.assertEqual(len(shots), 15)
        shots[7]['beat'] = 'closure'
        with self.assertRaisesRegex(GateError, '共用镜头'):
            validate_story_template(spec, shots)
        with self.assertRaises(GateError):
            validate_story_template(spec, shots[:-1])
        plan, spec = self.story_led_fixture()
        shots = compile_plan(plan, spec)
        shots[-1]['end'] = 31
        with self.assertRaises(GateError):
            validate_story_template(spec, shots)

    def test_cli_writes_real_json_and_refuses_overwriting_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan, spec = fixture()
            plan_file, spec_file, out = [root / name for name in ['plan.json', 'spec.json', 'shots.json']]
            plan_file.write_text(json.dumps(plan))
            spec_file.write_text(json.dumps(spec))
            script = str(Path(__file__).with_name('compile_execution.py'))
            command = [sys.executable, script, '--plan', str(plan_file), '--spec', str(spec_file), '--out']
            good = subprocess.run(command + [str(out)], capture_output=True, text=True)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(json.loads(out.read_text()), compile_plan(plan, spec))
            before = plan_file.read_bytes()
            bad = subprocess.run(command + [str(plan_file)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(plan_file.read_bytes(), before)


if __name__ == '__main__':
    unittest.main(verbosity=2)
