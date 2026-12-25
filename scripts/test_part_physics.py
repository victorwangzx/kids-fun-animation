"""Behavioral protocol/consumer regressions with synthetic files, no user assets."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from part_physics import load_checked, validate, bindings
from asset_references import validate_references
import qa
import test_qa


def sample(source):
    return {'schema': 'kfa-part-physics-1', 'source_references': [
        {'path': str(source), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest()}],
        'parts': [{'part_ref': 'P1', 'name': 'elastic shell', 'observed_form': 'original shell',
                   'behavior': 'small elastic rebound', 'basis': 'user',
                   'evidence': 'SYNTHETIC explicit instruction', 'confirmed': True,
                   'physics': [{'type': 'soft_body', 'purpose': 'elasticity'},
                               {'type': 'collision', 'purpose': 'support attached cloth'}],
                   'reason': 'requested behavior', 'stiffness_intent': 'retain rounded shape',
                   'attachment': {'parent_ref': None, 'fixed_root': False,
                                  'root_region': 'none', 'free_region': 'surface'},
                   'modeling_requirements': ['deforming loops, preserve silhouette'],
                   'animation_implementation': 'rig target plus soft simulation'}]}


class PhysicsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / 'drawing'
        self.source.write_bytes(b'SYNTHETIC source')
        self.data = sample(self.source)

    def tearDown(self):
        self.tmp.cleanup()

    def test_combinations_and_bone_only_parts(self):
        self.assertEqual(set(validate(self.data, self.root, ready=True)), {'P1'})
        self.data['parts'][0]['physics'] = []
        self.data['parts'][0]['animation_implementation'] = 'rigid bone follow, no physics solver'
        validate(self.data, self.root, ready=True)

    def test_missing_analysis_rejected_by_modeling_consumer(self):
        manifest = self.root / 'references.json'
        row = {'id': 'character', 'observed_shape': 'original', 'modeling_plan': 'trace',
               'references': [{'path': str(self.source), 'sha256': hashlib.sha256(self.source.read_bytes()).hexdigest(),
                               'origin': 'SYNTHETIC', 'inspected': True}]}
        data = {'schema': 'kfa-asset-references-1', 'assets': [row]}
        def save():
            manifest.write_text(json.dumps(data))
        save()
        validate_references(manifest)  # unchanged old-project compatibility
        with self.assertRaises(ValueError):
            validate_references(manifest, require_part_physics=True)
        analysis = self.root / 'analysis.json'
        analysis.write_text(json.dumps(self.data))
        data.update(part_physics_mode='part-physics-v1', part_physics={
            'path': 'analysis.json', 'sha256': hashlib.sha256(analysis.read_bytes()).hexdigest()})
        row['part_refs'] = ['P1']; save()
        validate_references(manifest, require_part_physics=True)
        row['part_refs'] = ['missing']; save()
        with self.assertRaises(ValueError): validate_references(manifest, require_part_physics=True)
        row['part_refs'] = ['P1']; save(); analysis.write_text('{}')
        with self.assertRaises(ValueError): validate_references(manifest, require_part_physics=True)

    def test_unknown_inferred_or_unattached_analysis_rejected(self):
        for change in ['unknown', 'inference', 'unconfirmed', 'missing_attachment', 'cycle', 'missing_mesh_needs']:
            d = copy.deepcopy(self.data); p = d['parts'][0]
            if change == 'unknown': p['physics'][0]['type'] = 'magic'
            if change == 'inference': p['basis'] = 'inference'
            if change == 'unconfirmed': p['confirmed'] = False
            if change == 'missing_attachment': del p['attachment']
            if change == 'cycle': p['attachment']['parent_ref'] = 'P1'
            if change == 'missing_mesh_needs': p['modeling_requirements'] = []
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(d, self.root, ready=True)

    def test_source_revision_and_omitted_solver_rejected(self):
        indexed = validate(self.data, self.root, ready=True)
        mapping = {'schema': 'kfa-physics-bindings-1', 'analysis_sha256': 'a' * 64,
                   'bindings': [{'part_ref': 'P1', 'types': ['soft_body', 'collision'],
                                 'objects': ['ActualCage'], 'controls': ['Root'],
                                 'method': 'actual native solver and collider', 'test_evidence': ['rig-test:elastic']} ]}
        bindings(mapping, indexed, 'a' * 64)
        mapping['bindings'][0]['types'] = ['collision']
        with self.assertRaises(ValueError): bindings(mapping, indexed, 'a' * 64)
        self.source.write_bytes(b'changed source')
        with self.assertRaises(ValueError): validate(self.data, self.root, ready=True)

    def test_recognition_consumes_actual_analysis(self):
        fixture = test_qa.Gates('test_eight_single_unit'); fixture.setUp()
        try:
            source = fixture.root / fixture.data['artifacts']['source:model']['path']
            fixture.put('part_physics', sample(source))
            fixture.data['part_physics_mode'] = 'part-physics-v1'
            fixture.data['concept_approval']['inputs'] = fixture.hashes()
            self.assertEqual(fixture.gate('recognition')[1], 0)
            d = sample(source); d['parts'][0]['confirmed'] = False
            fixture.put('part_physics', d)
            self.assertEqual(fixture.gate('recognition')[0]['status'], 'waiting_user')
        finally:
            fixture.tearDown()
            fixture.doCleanups()

    def test_rig_cannot_drop_physics_handoff(self):
        fixture = test_qa.Gates('test_eight_single_unit'); fixture.setUp()
        try:
            source = fixture.root / fixture.data['artifacts']['source:model']['path']
            fixture.put('part_physics', sample(source))
            fixture.data['part_physics_mode'] = 'part-physics-v1'
            fixture.data['concept_approval']['inputs'] = fixture.hashes()
            fixture.review('story_qa')
            self.assertEqual(fixture.gate('rig')[0]['status'], 'review_needed')
            mapping = {'schema': 'kfa-physics-bindings-1',
                       'analysis_sha256': fixture.hashes()['part_physics'], 'bindings': [
                           {'part_ref': 'P1', 'types': ['soft_body', 'collision'],
                            'objects': ['ActualCage'], 'controls': ['Root'],
                            'method': 'SYNTHETIC native solver mapping',
                            'test_evidence': ['rig-test:turn']}]}
            fixture.put('physics_bindings', mapping)
            for check in ['story_qa', 'rig_rest_qa', 'rig_motion_qa']:
                fixture.review(check)
            self.assertEqual(fixture.gate('rig')[1], 0)
            mapping['bindings'][0]['types'] = ['collision']
            fixture.put('physics_bindings', mapping); fixture.review('story_qa')
            self.assertEqual(fixture.gate('rig')[0]['status'], 'rework')
        finally:
            fixture.tearDown()
            fixture.doCleanups()


if __name__ == '__main__':
    unittest.main(verbosity=2)
