#!/usr/bin/env python3
"""Background Blender binding adapter; never overwrite a source or approve visual QA."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def vector3(v):
    check(isinstance(v, (list, tuple)) and len(v) == 3 and
          all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v),
          'Expected finite numeric vector of length 3')
    return v


def identity(collection):
    path = Path(__file__).with_name('blender_identity.py')
    spec = importlib.util.spec_from_file_location('kfa_identity', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.snapshot(collection)


def evaluated_vertices(meshes):
    import bpy
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    result = {}
    for obj in meshes:
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh()
        try:
            result[obj.name] = [evaluated.matrix_world @ v.co for v in mesh.vertices]
        finally:
            evaluated.to_mesh_clear()
    return result


def deviation(before, after):
    check(before.keys() == after.keys(), 'Evaluated object set changed')
    maximum = 0.0
    for key in before:
        check(len(before[key]) == len(after[key]), 'Evaluated vertex count changed: ' + key)
        for a, b in zip(before[key], after[key]):
            distance = (a - b).length
            check(math.isfinite(distance), 'Non-finite evaluated coordinates')
            maximum = max(maximum, distance)
    return maximum


def make_rig(plan, coll):
    import bpy
    from mathutils import Vector
    name = plan['armature']
    check(name not in bpy.data.objects, 'Armature name already exists; use reuse or a fresh source')
    definitions = plan.get('bones', [])
    check(isinstance(definitions, list) and definitions, 'Missing explicit bone landmarks')
    seen = set()
    for row in definitions:
        bone = row.get('name')
        check(isinstance(bone, str) and bone and bone not in seen, 'Invalid/duplicate bone name')
        head, tail = Vector(vector3(row['head'])), Vector(vector3(row['tail']))
        check((tail - head).length > 1e-8, 'Zero-length bone: ' + bone)
        check(not row.get('parent') or row['parent'] in seen, 'List parent bones before children')
        seen.add(bone)
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    coll.objects.link(rig)
    rig.hide_render = True
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for row in definitions:
            bone = arm.edit_bones.new(row['name'])
            bone.head, bone.tail = row['head'], row['tail']
            bone.use_deform = True
            if row.get('parent'):
                bone.parent = arm.edit_bones[row['parent']]
            if 'roll' in row:
                check(isinstance(row['roll'], (int, float)) and math.isfinite(row['roll']), 'Invalid roll')
                bone.roll = row['roll']
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    return rig


def add_modifier(obj, rig):
    mod = obj.modifiers.new('KFA Armature', 'ARMATURE')
    mod.object = rig
    mod.use_vertex_groups = True
    mod.use_bone_envelopes = False
    mod.use_deform_preserve_volume = True


def coverage(meshes, rig, limit):
    bones = {b.name for b in rig.data.bones if b.use_deform}
    result = {}
    for obj in meshes:
        indices = {g.index: g.name for g in obj.vertex_groups if g.name in bones}
        max_count = 0
        for v in obj.data.vertices:
            weights = [g.weight for g in v.groups if g.group in indices and g.weight > 1e-8]
            check(weights and all(math.isfinite(w) and 0 < w <= 1 for w in weights),
                  f'Unweighted/invalid vertex: {obj.name}/{v.index}')
            check(abs(sum(weights) - 1) < 1e-4, f'Unnormalized weights: {obj.name}/{v.index}')
            check(len(weights) <= limit, f'Influence limit exceeded: {obj.name}/{v.index}')
            max_count = max(max_count, len(weights))
        result[obj.name] = {'vertices': len(obj.data.vertices), 'max_influences': max_count,
                            'unweighted': 0}
    return result


def bind(plan):
    """Modify only loaded working scene. Return numerical evidence, not artistic pass."""
    import bpy
    check(plan.get('schema') == 'kfa-rig-plan-1', 'Unsupported plan schema')
    check(bpy.context.mode == 'OBJECT', 'Start in Object mode')
    mode = plan.get('mode')
    check(mode in {'reuse', 'rigid', 'auto_heat', 'explicit'}, 'Unsupported binding mode')
    coll = bpy.data.collections.get(plan.get('collection', ''))
    check(coll is not None, 'Missing character collection')
    names = plan.get('meshes', [])
    check(isinstance(names, list) and names and len(names) == len(set(names)), 'Missing/duplicate meshes')
    actual = {o.name for o in coll.all_objects if o.type == 'MESH'}
    check(set(names) == actual, 'Plan must cover every character mesh, with no extra or omitted mesh')
    meshes = [bpy.data.objects[n] for n in names]
    check(all(len(o.data.vertices) > 0 for o in meshes), 'Empty mesh')
    tolerance = plan.get('rest_tolerance', 1e-6)
    check(isinstance(tolerance, (int, float)) and not isinstance(tolerance, bool) and
          math.isfinite(tolerance) and 0 < tolerance <= 1e-5, 'Invalid or overly loose rest tolerance')
    limit = plan.get('max_influences', 4)
    check(isinstance(limit, int) and not isinstance(limit, bool) and 1 <= limit <= 32, 'Invalid influence limit')
    before = identity(coll.name)
    evaluated_before = evaluated_vertices(meshes)
    name = plan['armature']
    if mode == 'reuse':
        rig = bpy.data.objects.get(name)
        check(rig is not None and rig.type == 'ARMATURE', 'Existing armature not found')
        for obj in meshes:
            controlled = any(m.type == 'ARMATURE' and m.object == rig and m.show_viewport and m.show_render
                             for m in obj.modifiers)
            controlled = controlled or (obj.parent == rig and obj.parent_type == 'BONE')
            check(controlled, 'Mesh not controlled by existing rig: ' + obj.name)
        # Existing complex rigs may use envelopes or bone-parented parts. Do not rewrite their weights.
        stats = {'existing_controlled_meshes': names}
    else:
        for obj in meshes:
            check(not any(m.type == 'ARMATURE' for m in obj.modifiers), 'Already bound; do not stack bindings')
            check(obj.animation_data is None and obj.parent is None, 'Existing animation/parent requires reuse or explicit adapter')
            check(not obj.library and not obj.data.library, 'Library-linked mesh: make an authorized working copy first')
        bone_names = {r['name'] for r in plan.get('bones', [])}
        for obj in meshes:
            check(not any(g.name in bone_names for g in obj.vertex_groups), 'Existing bone-named weights would be overwritten')
        rig = make_rig(plan, coll)
        if mode == 'auto_heat':
            matrices = {o.name: o.matrix_world.copy() for o in meshes}
            bpy.ops.object.select_all(action='DESELECT')
            for obj in meshes:
                obj.select_set(True)
            rig.select_set(True)
            bpy.context.view_layer.objects.active = rig
            status = bpy.ops.object.parent_set(type='ARMATURE_AUTO', keep_transform=True)
            check('FINISHED' in status, 'Automatic weighting operator did not finish')
            for obj in meshes:
                obj.matrix_world = matrices[obj.name]
                # Bone heat can return non-unit totals. Normalize deform weights only;
                # never trim influences or fabricate missing weights.
                deform_names = {b.name for b in rig.data.bones if b.use_deform}
                group_names = {g.index: g.name for g in obj.vertex_groups if g.name in deform_names}
                for vertex in obj.data.vertices:
                    entries = [(g.group, g.weight) for g in vertex.groups if g.group in group_names]
                    check(entries and all(math.isfinite(w) and w >= 0 for _, w in entries),
                          f'Invalid automatic weights: {obj.name}/{vertex.index}')
                    total = sum(w for _, w in entries)
                    check(total > 1e-8, f'Unweighted vertex after bone heat: {obj.name}/{vertex.index}')
                    for group_index, weight in entries:
                        obj.vertex_groups[group_index].add([vertex.index], weight / total, 'REPLACE')
        else:
            if mode == 'rigid':
                mapping = plan.get('rigid_map', {})
                check(set(mapping) == set(names), 'rigid_map must cover all meshes')
                for obj in meshes:
                    bone = mapping[obj.name]
                    check(bone in rig.data.bones, 'Unknown rigid-map bone: ' + str(bone))
                    group = obj.vertex_groups.new(name=bone)
                    group.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
            else:
                weights = plan.get('weights', {})
                check(set(weights) == set(names), 'Explicit weights must cover all meshes')
                for obj in meshes:
                    rows = weights[obj.name]
                    check(set(rows) == {str(i) for i in range(len(obj.data.vertices))}, 'Explicit vertex coverage mismatch')
                    for index, row in rows.items():
                        check(isinstance(row, dict) and row and set(row) <= bone_names, 'Invalid weight bone names')
                        check(all(isinstance(w, (int, float)) and not isinstance(w, bool) and math.isfinite(w)
                                  and 0 <= w <= 1 for w in row.values()), 'Invalid explicit weight value')
                        check(abs(sum(row.values()) - 1) < 1e-6, 'Explicit weights must sum to 1')
                        for bone, weight in row.items():
                            if weight:
                                group = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
                                group.add([int(index)], weight, 'REPLACE')
            for obj in meshes:
                add_modifier(obj, rig)
        stats = coverage(meshes, rig, limit)
    bpy.context.view_layer.update()
    after = identity(coll.name)
    compare_path = Path(__file__).with_name('blender_identity.py')
    compare_spec = importlib.util.spec_from_file_location('kfa_identity_compare', compare_path)
    compare_module = importlib.util.module_from_spec(compare_spec)
    compare_spec.loader.exec_module(compare_module)
    compare_module.compare_snapshots(before, after, tolerance=tolerance)
    rest_delta = deviation(evaluated_before, evaluated_vertices(meshes))
    check(rest_delta <= tolerance, f'Evaluated neutral shape changed: {rest_delta}')
    original = {b.name: (b.matrix_basis.copy(), b.rotation_mode) for b in rig.pose.bones}
    responses = []
    tests = plan.get('tests', [])
    check(isinstance(tests, list), 'tests must be a list')
    ids = set()
    try:
        for test in tests:
            check(isinstance(test.get('id'), str) and test['id'] and test['id'] not in ids, 'Missing/duplicate test id')
            ids.add(test['id'])
            bone = rig.pose.bones.get(test.get('bone', ''))
            check(bone is not None, 'Test bone does not exist')
            for p in rig.pose.bones:
                p.matrix_basis = original[p.name][0]
            bone.rotation_mode = 'XYZ'
            bone.rotation_euler = [math.radians(x) for x in vector3(test['rotation_degrees'])]
            moved = evaluated_vertices(meshes)
            delta = deviation(evaluated_before, moved)
            check(delta > tolerance, 'Test produces no mesh motion: ' + test['id'])
            responses.append({'id': test['id'], 'max_vertex_displacement': delta,
                              'visual_qa': 'pending', 'continuous_motion_qa': 'pending'})
    finally:
        for p in rig.pose.bones:
            p.rotation_mode = original[p.name][1]
            p.matrix_basis = original[p.name][0]
        bpy.context.view_layer.update()
    check(deviation(evaluated_before, evaluated_vertices(meshes)) <= tolerance, 'Failed to restore neutral state')
    return {'schema': 'kfa-rig-build-1', 'mode': mode, 'blender_version': bpy.app.version_string,
            'collection': coll.name, 'armature': rig.name, 'meshes': names,
            'base_identity_equal': True, 'neutral_max_delta': rest_delta, 'rest_tolerance': tolerance,
            'coverage': stats, 'pose_responses': responses, 'visual_qa': 'pending',
            'continuous_motion_qa': 'pending', 'full_story_tests_required': True}


def main():
    import bpy
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--report', required=True)
    args = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    plan_path, output, report_path = (Path(x).resolve() for x in [args.plan, args.output, args.report])
    source = Path(bpy.data.filepath).resolve() if bpy.data.filepath else None
    check(source and source.is_file(), 'Load a saved working-copy .blend before binding')
    check(output.suffix == '.blend', 'Output must be .blend')
    check(len({source, plan_path, output, report_path}) == 4, 'Paths must be distinct')
    check(not output.exists() and not report_path.exists(), 'Refusing to overwrite existing output or report')
    source_hash, plan_hash = sha(source), sha(plan_path)
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    report = bind(plan)
    output.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    # New output only. Keep original source and author libraries untouched.
    bpy.ops.wm.save_as_mainfile(filepath=str(output), check_existing=False)
    report.update({'source_path': str(source), 'source_sha256': source_hash,
                   'plan_sha256': plan_hash, 'output_sha256': sha(output)})
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    check(sha(source) == source_hash, 'Original source file changed unexpectedly')
    print('KFA_RIG_BUILT ' + str(output))


if __name__ == '__main__':
    main()
