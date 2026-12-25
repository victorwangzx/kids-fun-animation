"""Synthetic semantic protocol regressions; no real child assets or approvals."""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import qa
from functional_parts import registry, action_uses, bindings
from test_compile_execution import fixture
import test_qa


def sample(source_hash='a' * 64):
    return {'schema': 'kfa-parts-1', 'coordinates': 'character-local left/right, Z up', 'parts': [{
        'id': 'RB-P007', 'actor': 'hero', 'name': 'wrench hand', 'parent': None,
        'roles': ['tool', 'limb'], 'features': 'original asymmetric jaw', 'limits': 'no new fingers',
        'geometry': [{'source': 'source:model', 'source_sha256': source_hash, 'object': 'Original', 'kind': 'object'}],
        'capabilities': [{'id': 'turn', 'description': 'turn using original wrench jaw',
                          'basis': 'user', 'evidence': 'SYNTHETIC confirmation only', 'confirmed': True}]}]}


class PartsTests(unittest.TestCase):
    def test_rename_keeps_identity_and_action_reference(self):
        plan, spec = fixture()
        parts = sample()
        plan['actions'][0]['part_uses'] = [{'part_ref': 'RB-P007', 'capability_ref': 'turn'}]
        shots = qa.compile_plan(plan, spec, parts)
        parts['parts'][0]['name'] = 'renamed original tool'
        self.assertEqual(shots, qa.compile_plan(plan, spec, parts))
        self.assertEqual(shots[1]['part_uses'][0]['part_ref'], 'RB-P007')
        with self.assertRaises(ValueError):
            qa.compile_plan(plan, spec)

    def test_cli_consumes_parts_and_protects_registry(self):
        plan, spec = fixture()
        plan['actions'][0]['part_uses'] = [{'part_ref': 'RB-P007', 'capability_ref': 'turn'}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in [('plan', plan), ('spec', spec), ('parts', sample())]:
                (root / (name + '.json')).write_text(json.dumps(data))
            cmd = [sys.executable, str(Path(__file__).with_name('compile_execution.py')),
                   '--plan', str(root / 'plan.json'), '--spec', str(root / 'spec.json'),
                   '--parts', str(root / 'parts.json'), '--out']
            result = subprocess.run(cmd + [str(root / 'shots.json')], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('part_uses', json.loads((root / 'shots.json').read_text())[0])
            before = (root / 'parts.json').read_bytes()
            self.assertNotEqual(subprocess.run(cmd + [str(root / 'parts.json')], capture_output=True).returncode, 0)
            self.assertEqual(before, (root / 'parts.json').read_bytes())

    def test_unknown_or_unconfirmed_capability_rejected(self):
        for mutate in ['unknownpart', 'unknowncap', 'unconfirmed', 'otheractor', 'missing']:
            plan, spec = fixture(); parts = sample()
            plan['actions'][0]['part_uses'] = [{'part_ref': 'RB-P007', 'capability_ref': 'turn'}]
            if mutate == 'unknownpart': plan['actions'][0]['part_uses'][0]['part_ref'] = 'absent'
            if mutate == 'unknowncap': plan['actions'][0]['part_uses'][0]['capability_ref'] = 'morph'
            if mutate == 'unconfirmed': parts['parts'][0]['capabilities'][0]['confirmed'] = False
            if mutate == 'otheractor': parts['parts'][0]['actor'] = 'other'
            if mutate == 'missing': del plan['actions'][0]['part_uses']
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                qa.compile_plan(plan, spec, parts)

    def test_source_revision_invalidates_regions(self):
        parts = sample(); ref = parts['parts'][0]['geometry'][0]
        ref.update(kind='vertices', indices=[0, 3], topology_sha256='b' * 64)
        registry(parts, {'source:model': 'a' * 64})
        with self.assertRaises(ValueError): registry(parts, {'source:model': 'c' * 64})
        for indices in [[-1], [0, 0], [True], []]:
            ref['indices'] = indices
            with self.assertRaises(ValueError): registry(parts)

    def test_duplicate_cycle_and_inference_rejected(self):
        for mutate in ['duplicate', 'cycle', 'unknownparent', 'inference']:
            parts = sample(); p = parts['parts'][0]
            if mutate == 'duplicate': parts['parts'].append(copy.deepcopy(p))
            if mutate == 'cycle': p['parent'] = p['id']
            if mutate == 'unknownparent': p['parent'] = 'missing'
            if mutate == 'inference': p['capabilities'][0]['basis'] = 'inference'
            with self.subTest(mutate=mutate), self.assertRaises(ValueError): registry(parts)

    def test_light_material_needs_no_bone_and_decoration_can_be_static(self):
        parts = sample(); extra = copy.deepcopy(parts['parts'][0]); extra.update(id='RB-P008', name='decoration', capabilities=[])
        parts['parts'].append(extra)
        data = {'schema': 'kfa-part-bindings-1', 'parts_sha256': 'b' * 64, 'bindings': [
            {'part_ref': 'RB-P007', 'mode': 'material', 'controls': ['Original.material.Emission'], 'reason': 'existing lamp'},
            {'part_ref': 'RB-P008', 'mode': 'static', 'controls': [], 'reason': 'decoration follows body'}]}
        bindings(data, parts, 'b' * 64, {'RB-P007'})
        for change in ['stale', 'missing', 'static', 'empty']:
            bad = copy.deepcopy(data)
            if change == 'stale': bad['parts_sha256'] = 'a' * 64
            if change == 'missing': bad['bindings'].pop()
            if change == 'static': bad['bindings'][0]['mode'] = 'static'
            if change == 'empty': bad['bindings'][0]['controls'] = []
            with self.subTest(change=change), self.assertRaises(ValueError): bindings(bad, parts, 'b' * 64, {'RB-P007'})


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.f = test_qa.Gates('test_eight_single_unit'); self.f.setUp()
        f = self.f
        plan, spec = f.layered_fixture()
        self.parts = sample(f.hashes()['source:model'])
        f.put('parts', self.parts); f.data['parts_mode'] = 'semantic-v1'
        f.data['concept_approval']['inputs'] = f.hashes()
        plan['actions'][0]['part_uses'] = [{'part_ref': 'RB-P007', 'capability_ref': 'turn'}]
        f.put('execution_plan', plan); f.put('shots', qa.compile_plan(plan, spec, self.parts))
        self.map = {'schema': 'kfa-part-bindings-1', 'parts_sha256': f.hashes()['parts'], 'bindings': [
            {'part_ref': 'RB-P007', 'mode': 'rigid', 'controls': ['Armature.hand'], 'reason': 'original rigid tool'}]}
        f.put('part_bindings', self.map)
        for check in ['story_qa', 'rig_rest_qa', 'rig_motion_qa', 'preview_qa', 'final_visual_qa']: f.review(check)

    def tearDown(self): self.f.tearDown()

    def test_parts_compatible_through_final_gate(self):
        with patch.object(qa, 'media_check', return_value={'synthetic': True}):
            self.assertEqual(self.f.gate('final')[1], 0)

    def test_parts_revision_requires_user_confirmation(self):
        self.parts['parts'][0]['name'] = 'new wording'; self.f.put('parts', self.parts)
        self.assertEqual(self.f.gate('recognition')[0]['status'], 'waiting_user')

    def test_stale_source_rejected_even_with_current_approval(self):
        self.f.put('source:model', 'changed source')
        self.f.data['concept_approval']['inputs'] = self.f.hashes()
        self.assertEqual(self.f.gate('recognition')[0]['status'], 'rework')

    def test_mapping_revision_invalidates_rig_qa(self):
        self.map['bindings'][0]['controls'] = ['Armature.changed']; self.f.put('part_bindings', self.map)
        self.assertIn('QA已过期', self.f.gate('rig')[0]['issue'])

    def test_missing_mapping_blocks_rig(self):
        del self.f.data['artifacts']['part_bindings']
        self.assertEqual(self.f.gate('rig')[0]['status'], 'review_needed')


if __name__ == '__main__': unittest.main(verbosity=2)
