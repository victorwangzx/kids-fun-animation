#!/usr/bin/env python3
"""Blender-background synthetic tests; no real child asset or QA approval used."""
import argparse
import copy
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).parent))
import blender_rig as adapter
import blender_identity as identity_gate


def setup(part=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coll = bpy.data.collections.new('Character')
    bpy.context.scene.collection.children.link(coll)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, location=(0, 0, 0))
    mesh = bpy.context.object
    mesh.name = 'Body'
    mesh.scale = (0.4, 0.4, 2)
    for c in list(mesh.users_collection):
        c.objects.unlink(mesh)
    coll.objects.link(mesh)
    if part:
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(0.5, 0, 0.6))
        wing = bpy.context.object
        wing.name = 'Wing'
        for c in list(wing.users_collection):
            c.objects.unlink(wing)
        coll.objects.link(wing)
    bpy.context.view_layer.update()
    return mesh


def plan(mode):
    return {'schema': 'kfa-rig-plan-1', 'mode': mode, 'collection': 'Character',
            'armature': 'CharacterRig', 'meshes': ['Body'],
            'bones': [{'name': 'root', 'head': [0, 0, -2], 'tail': [0, 0, 0]},
                      {'name': 'upper', 'head': [0, 0, 0], 'tail': [0, 0, 2], 'parent': 'root'}],
            'max_influences': 4, 'rest_tolerance': 1e-6,
            'tests': [{'id': 'bend', 'bone': 'upper', 'rotation_degrees': [25, 0, 0]}]}


def reject(callback):
    try:
        callback()
    except ValueError as e:
        return str(e)
    raise AssertionError('Invalid plan was accepted')


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    setup(part=True)
    p = plan('rigid')
    p['meshes'] = ['Body', 'Wing']
    p['rigid_map'] = {'Body': 'root', 'Wing': 'upper'}
    report = adapter.bind(p)
    rest = adapter.evaluated_vertices([bpy.data.objects['Body'], bpy.data.objects['Wing']])
    rig = bpy.data.objects['CharacterRig']
    rig.pose.bones['upper'].rotation_mode = 'XYZ'
    rig.pose.bones['upper'].rotation_euler.x = 0.5
    posed = adapter.evaluated_vertices([bpy.data.objects['Body'], bpy.data.objects['Wing']])
    assert adapter.deviation({'Body': rest['Body']}, {'Body': posed['Body']}) < 1e-6
    assert adapter.deviation({'Wing': rest['Wing']}, {'Wing': posed['Wing']}) > 0.01
    rig.pose.bones['upper'].rotation_euler.x = 0
    bpy.context.view_layer.update()
    results['rigid_correct_part_only'] = report
    # The old base-mesh-only comparison accepted this visible modifier distortion.
    baseline = adapter.identity('Character')
    body = bpy.data.objects['Body']
    distortion = body.modifiers.new('SyntheticRegressionDistortion', 'DISPLACE')
    distortion.strength = 0.05
    distortion.mid_level = 0
    changed = adapter.identity('Character')
    for name in baseline['objects']:
        assert {k: v for k, v in baseline['objects'][name].items() if k != 'evaluated_neutral'} == {
            k: v for k, v in changed['objects'][name].items() if k != 'evaluated_neutral'}
    results['reject_evaluated_only_shape_change'] = reject(lambda: identity_gate.compare_snapshots(baseline, changed))
    body.modifiers.remove(distortion)
    bpy.context.view_layer.update()

    original = adapter.identity('Character')
    weights = [[(g.group, g.weight) for g in v.groups] for v in bpy.data.objects['Body'].data.vertices]
    reuse = plan('reuse')
    reuse['meshes'] = ['Body', 'Wing']
    report = adapter.bind(reuse)
    assert adapter.identity('Character') == original
    assert weights == [[(g.group, g.weight) for g in v.groups] for v in bpy.data.objects['Body'].data.vertices]
    results['reuse_preserves_identity_and_weights'] = report

    setup()
    p = plan('auto_heat')
    results['auto_heat'] = adapter.bind(p)

    mesh = setup()
    p = plan('explicit')
    weights = {}
    for v in mesh.data.vertices:
        # Fixture has known semantic axis. This is NOT a production segmentation rule.
        upper = max(0.0, min(1.0, v.co.z + 0.5))
        weights[str(v.index)] = {'root': 1 - upper, 'upper': upper}
    p['weights'] = {'Body': weights}
    results['explicit'] = adapter.bind(p)

    # Save/reopen actual output through the public CLI entry, in a fresh source scene.
    setup()
    cli_plan = plan('auto_heat')
    source = out / 'synthetic-source.blend'
    destination = out / 'synthetic-bound.blend'
    report_file = out / 'cli-build.json'
    plan_file = out / 'cli-plan.json'
    for path in [source, destination, report_file]:
        if path.exists():
            path.unlink()
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    source_hash = adapter.sha(source)
    plan_file.write_text(json.dumps(cli_plan))
    original_argv = sys.argv[:]
    sys.argv = ['blender', '--', '--plan', str(plan_file), '--output', str(destination), '--report', str(report_file)]
    try:
        adapter.main()
        assert adapter.sha(source) == source_hash
        results['reject_overwrite'] = reject(adapter.main)
    finally:
        sys.argv = original_argv
    built = json.loads(report_file.read_text())
    assert built['output_sha256'] == adapter.sha(destination)
    bpy.ops.wm.open_mainfile(filepath=str(destination))
    assert bpy.data.objects['Body'].modifiers[-1].object.name == 'CharacterRig'
    results['cli_output_reopens'] = True

    setup(part=True)
    results['reject_omitted_mesh'] = reject(lambda: adapter.bind(plan('auto_heat')))
    mesh = setup()
    p = plan('explicit')
    p['weights'] = {'Body': {'0': {'root': 1}}}
    results['reject_missing_vertex'] = reject(lambda: adapter.bind(p))
    mesh = setup()
    p = plan('explicit')
    p['weights'] = {'Body': {str(v.index): {'root': -1, 'upper': 2} for v in mesh.data.vertices}}
    results['reject_negative_weights'] = reject(lambda: adapter.bind(p))
    setup()
    p = plan('auto_heat')
    p['bones'][1]['tail'] = p['bones'][1]['head']
    results['reject_zero_length_bone'] = reject(lambda: adapter.bind(p))
    setup()
    p = plan('auto_heat')
    adapter.bind(p)
    results['reject_duplicate_binding'] = reject(lambda: adapter.bind(p))
    setup()
    p = plan('auto_heat')
    p['tests'][0]['rotation_degrees'] = [0, 0, 0]
    results['reject_no_motion'] = reject(lambda: adapter.bind(p))
    summary = {'synthetic_only': True, 'blender_version': bpy.app.version_string,
               'cases': len(results), 'all_assertions_passed': True, 'results': results}
    (out / 'results.json').write_text(json.dumps(summary, indent=2) + '\n')
    print('KFA_RIG_TESTS_PASS ' + str(len(results)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    main(Path(args.output_dir).resolve())
