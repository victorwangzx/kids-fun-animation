"""Validate original single-axis mechanical joints against actual saved local tracks.
Run in background Blender; does not mutate the scene or grant visual QA.
Supports legacy (pre-slotted) actions. Unsupported animation arrangements fail
explicitly so the caller must inspect/adapt them rather than infer a pass.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import bpy


def validate(rig, joints, start, end, tolerance=1e-6):
    if rig.type != 'ARMATURE':
        raise ValueError('Expected original armature')
    action = rig.animation_data.action if rig.animation_data else None
    if action is None or not hasattr(action, 'fcurves'):
        raise ValueError('No supported action tracks; inspect actual adapter before validation')
    if rig.animation_data.drivers or any(t.strips for t in rig.animation_data.nla_tracks):
        raise ValueError('Drivers/NLA need evaluated-control validation; track-only check is insufficient')
    curves = {(f.data_path, f.array_index): f for f in action.fcurves}
    checked = []
    for joint in joints:
        locks = joint.get('locks')
        if not isinstance(locks, list) or len(locks) != 3 or any(type(v) is not bool for v in locks):
            raise ValueError('Expected original XYZ boolean locks: ' + str(joint.get('name')))
        if locks.count(False) != 1:
            continue
        name = joint['name']
        if name not in rig.pose.bones:
            raise ValueError('Original joint is missing from armature: ' + name)
        pb = rig.pose.bones[name]
        if pb.rotation_mode != 'QUATERNION' or pb.constraints:
            raise ValueError('Requires direct local quaternion controls without additional constraints: ' + name)
        # These components are in the ORIGINAL BONE LOCAL FRAME, not world axes.
        # The source locks must use this same frame; caller verifies that mapping.
        path = pb.path_from_id('rotation_quaternion')
        worst = 0.0
        for frame in range(start, end + 1):
            for i, locked in enumerate(locks):
                if locked:
                    fc = curves.get((path, i + 1))
                    value = fc.evaluate(frame) if fc else pb.rotation_quaternion[i + 1]
                    worst = max(worst, abs(value))
        checked.append({'joint': name, 'native_locks': locks, 'max_locked_component': worst,
                        'pass': worst <= tolerance})
    if not checked:
        raise ValueError('No mapped single-axis joints; cannot claim native-axis validation')
    return {'checked': checked, 'frames': [start, end], 'tolerance': tolerance,
            'pass': all(v['pass'] for v in checked),
            'scope': 'Saved local quaternion tracks only; not evaluated constraints, visual motion, collisions, or original shape QA.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rig', required=True)
    parser.add_argument('--joints', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--start', required=True, type=int)
    parser.add_argument('--end', required=True, type=int)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if args.start > args.end:
        raise ValueError('Invalid frame range')
    source = Path(bpy.data.filepath)
    report = validate(bpy.data.objects[args.rig], json.loads(args.joints.read_text())['joints'], args.start, args.end)
    report.update({'scene_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                   'native_constraints_sha256': hashlib.sha256(args.joints.read_bytes()).hexdigest()})
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('NATIVE_AXES', report['pass'], flush=True)
    if not report['pass']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
