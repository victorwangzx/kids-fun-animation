#!/usr/bin/env python3
"""Expand a shared world + global action timeline + camera cuts into v3 shots.

No Blender execution and no inferred QA approvals. Python standard library only.
"""
import argparse
import copy
import json
import math
from functional_parts import action_uses
from shot_rhythm import validate_shot_rhythm
from pathlib import Path


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def numeric(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def text_field(obj, key):
    v = obj.get(key)
    ensure(isinstance(v, str) and bool(v.strip()), '缺少非空字段：' + key)
    return v


def interval(obj, duration, label):
    a, b = obj.get('start'), obj.get('end')
    ensure(numeric(a) and numeric(b) and 0 <= a < b <= duration, '时间范围无效：' + label)


def template_slots(spec, count):
    if not spec.get('story_template'):
        return None, None
    profile = json.loads((Path(__file__).resolve().parent.parent /
                          'templates/eight-shot-room.json').read_text(encoding='utf-8'))
    ensure(spec['story_template'] == profile['id'], '未知故事模板')
    advance, size = profile['unit_advance'], len(profile['shots'])
    ensure(count >= size and (count - size) % advance == 0, '镜头数量不符合8＋7串联')
    layout = spec.get('story_template_layout', 'fixed-v1')
    ensure(layout in ['fixed-v1', 'story-led-v1'], '未知八镜布局')
    if layout == 'story-led-v1':
        return profile, None
    slots = [None] * count
    for unit in range(1 + (count - size) // advance):
        for local, row in enumerate(profile['shots']):
            index = unit * advance + local
            if slots[index] is None:
                slots[index] = copy.deepcopy(row)
            else:
                slots[index]['beat'] = ['closure', 'establish']
    return profile, slots


def make_cuts(plan, spec):
    cuts = plan.get('cuts')
    if cuts is not None:
        ensure(isinstance(cuts, list) and cuts and all(isinstance(c, dict) for c in cuts), 'cuts须为非空镜头列表')
        return copy.deepcopy(cuts)
    ensure(spec.get('story_template_layout') != 'story-led-v1',
           '故事驱动布局须显式设计cuts，不自动套用固定景别顺序')
    profile = json.loads((Path(__file__).resolve().parent.parent /
                          'templates/eight-shot-room.json').read_text(encoding='utf-8'))
    ensure(spec.get('story_template') == profile['id'], '无八镜模板时必须明确cuts')
    units = spec.get('story_units', 1)
    ensure(type(units) is int and units >= 1, 'story_units须为正整数')
    size, advance = len(profile['shots']), profile['unit_advance']
    profile, slots = template_slots(spec, size + advance * (units - 1))
    timing = str(plan.get('unit_timing', profile['spec']['duration']))
    ensure(timing in profile['timings'], 'unit_timing仅可选权威JSON中的时间配置')
    durations = profile['timings'][timing]
    ensure(len(durations) == size and durations[0] == durations[-1], '共享镜头的首尾时长配置不一致')
    cursor, cuts = 0, []
    for i, slot in enumerate(slots):
        local = i if i < size else 1 + (i - size) % advance
        length = durations[local]
        cut = {key: copy.deepcopy(slot[key]) for key in ['beat', 'camera_ref']}
        cut.update(id=f's{i + 1:02d}', start=cursor, end=cursor + length)
        cuts.append(cut)
        cursor += length
    ensure(abs(cursor - spec['duration']) < 1e-6, '自动镜头时长与spec不一致；请调整unit_timing或明确cuts')
    return cuts


def compile_plan(plan, spec, parts=None):
    ensure(isinstance(plan, dict) and plan.get('schema') == 'kfa-execution-plan-1', '执行计划schema无效')
    ensure(isinstance(spec, dict) and numeric(spec.get('duration')) and spec['duration'] > 0, 'spec缺少正总时长')
    global_ = plan.get('globals')
    ensure(isinstance(global_, dict), '缺少globals')
    scene, base_light = text_field(global_, 'scene_ref'), text_field(global_, 'lighting')
    actors = global_.get('actors')
    ensure(isinstance(actors, list) and actors and all(isinstance(a, str) and a.strip() for a in actors)
           and len(actors) == len(set(actors)), 'actors须为真实角色标识的非空列表')
    actions = plan.get('actions')
    ensure(isinstance(actions, list) and actions and all(isinstance(a, dict) for a in actions), '缺少动作时间线')
    for action in actions:
        interval(action, spec['duration'], str(action.get('id', '?')))
    actions = sorted(copy.deepcopy(actions), key=lambda a: a['start'])
    ids, tracks = set(), {}
    for action in actions:
        aid = text_field(action, 'id')
        ensure(aid not in ids, '重复动作id：' + aid)
        ids.add(aid)
        interval(action, spec['duration'], aid)
        for field in ['actor', 'action', 'start_state', 'end_state', 'visible_result', 'rig_test']:
            text_field(action, field)
        ensure(action['actor'] in actors, '动作引用未知角色：' + action['actor'])
        track = action.get('track', 'main')
        ensure(isinstance(track, str) and track.strip(), 'track无效')
        key = (action['actor'], track)
        if key in tracks:
            previous = tracks[key]
            ensure(action['start'] >= previous['end'], '同一动作轨重叠：' + aid)
            ensure(action['start_state'] == previous['end_state'], '动作状态不承接：' + aid)
        tracks[key] = action
        for field in ['target', 'contact', 'emotion', 'lighting']:
            if field in action:
                text_field(action, field)
    if parts is not None:
        action_uses(actions, parts)
    else:
        ensure(not any("part_uses" in a for a in actions), "部件动作必须提供注册表")
    cuts = make_cuts(plan, spec)
    profile, slots = template_slots(spec, len(cuts))
    cameras = copy.deepcopy(global_.get('cameras', {}))
    ensure(isinstance(cameras, dict), 'cameras预设必须为对象')
    if profile:
        for row in profile['shots']:
            cameras.setdefault(row['camera_ref'], {'scale': row['scale']})
    for name, camera in cameras.items():
        ensure(isinstance(name, str) and isinstance(camera, dict), '相机预设无效')
        text_field(camera, 'scale')
    output, cut_ids, cursor = [], set(), 0
    for i, cut in enumerate(cuts):
        ensure(set(cut) <= {'id', 'start', 'end', 'camera_ref', 'focus', 'lighting',
                           'visible_result', 'transition', 'rig_test', 'beat', 'closeup_role', 'eyeline'},
               'cuts包含未支持字段；动作写入actions，常量写入globals')
        if slots:
            for field in ['id', 'beat', 'camera_ref']:
                cut.setdefault(field, copy.deepcopy(slots[i][field]))
        if spec.get('story_template_layout') == 'story-led-v1':
            beat = cut.get('beat')
            ensure((isinstance(beat, str) and bool(beat.strip())) or
                   (isinstance(beat, list) and bool(beat) and all(isinstance(b, str) and b.strip() for b in beat)),
                   '故事驱动布局须显式写明每镜叙事作用beat')
        sid, camera_ref = text_field(cut, 'id'), text_field(cut, 'camera_ref')
        ensure(sid not in cut_ids, '重复镜头id：' + sid)
        cut_ids.add(sid)
        interval(cut, spec['duration'], sid)
        ensure(abs(cut['start'] - cursor) < 1e-6, '镜头时间存在空档或重叠：' + sid)
        cursor = cut['end']
        ensure(camera_ref in cameras, '未知相机预设：' + camera_ref)
        active = [a for a in actions if a['start'] < cut['end'] and a['end'] > cut['start']]
        ensure(active, '镜头没有动作或保持姿态记录：' + sid)
        focus = cut.get('focus', active[0]['id'])
        chosen = next((a for a in active if a['id'] == focus), None)
        ensure(chosen is not None, 'focus须引用该镜进行中的动作：' + sid)
        tests = sorted({a['rig_test'] for a in active})
        rig_test = cut.get('rig_test', tests[0] if len(tests) == 1 else None)
        ensure(isinstance(rig_test, str) and rig_test.strip(), '多动作镜头须明确组合rig_test：' + sid)
        windows = [{'action_ref': a['id'], 'source_start': a['start'], 'source_end': a['end'],
                    'start': max(cut['start'], a['start']), 'end': min(cut['end'], a['end'])} for a in active]
        lighting = base_light
        events = [a for a in actions if 'lighting' in a and a['start'] < cut['end']]
        for event in events:
            status = '终态继续保持' if event['end'] <= cut['start'] else '按全局动作时序执行'
            lighting += f"；{event['id']} [{event['start']},{event['end']}] {event['lighting']}（{status}）"
        main_action = chosen['action']
        for field in ['target', 'contact', 'emotion']:
            if field in chosen:
                main_action += f"；{field}={chosen[field]}"
        result = chosen['visible_result'] if chosen['end'] <= cut['end'] else (
            f"本镜呈现动作进行中：{chosen['action']}；完整目标在{chosen['end']}秒达成：{chosen['visible_result']}")
        ongoing = [a['id'] for a in actions if a['start'] < cut['end'] < a['end']]
        if i == len(cuts) - 1:
            transition = '保持动作终态收尾，不重置姿态、持物或灯光'
        elif ongoing:
            transition = '切镜后继续同一全局动作：' + '、'.join(ongoing) + '；不重播、不重置状态'
        else:
            ended = [a for a in actions if a['end'] <= cut['end']]
            transition = '继承已完成动作终态：' + '；'.join(f"{a['id']}={a['end_state']}" for a in ended)
        shot = {'id': sid, 'start': cut['start'], 'end': cut['end'], 'scene_ref': scene,
                'camera_ref': camera_ref, 'scale': cameras[camera_ref]['scale'],
                'action': main_action, 'rig_test': rig_test, 'lighting': lighting,
                'visible_result': result, 'transition': transition, 'focus_action': focus,
                'action_refs': [a['id'] for a in active], 'action_windows': windows}
        if parts is not None:
            shot['part_uses'] = [dict(use, action_ref=a['id']) for a in active for use in a['part_uses']]
        if 'lighting' in cut:
            shot['lighting'] += '；本镜差异：' + text_field(cut, 'lighting')
        for field in ['visible_result', 'transition', 'rig_test']:
            if field in cut:
                shot[field] = text_field(cut, field)
        if 'beat' in cut:
            shot['beat'] = copy.deepcopy(cut['beat'])
        if 'closeup_role' in cut:
            shot['closeup_role'] = text_field(cut, 'closeup_role')
        if 'eyeline' in cut:
            shot['eyeline'] = copy.deepcopy(cut['eyeline'])
        output.append(shot)
    ensure(abs(cursor - spec['duration']) < 1e-6, '镜头未覆盖spec总时长')
    validate_shot_rhythm(spec, output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True)
    parser.add_argument('--spec', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--parts', help='已确认的功能部件JSON注册表')
    args = parser.parse_args()
    paths = [Path(p).resolve() for p in [args.plan, args.spec, args.out]]
    ensure(len(set(paths)) == 3, '输出不能覆盖源计划或spec')
    plan, spec = (json.loads(p.read_text(encoding='utf-8')) for p in paths[:2])
    parts_path = Path(args.parts).resolve() if args.parts else None
    ensure(parts_path is None or parts_path != paths[2], "输出不能覆盖部件表")
    parts = json.loads(parts_path.read_text(encoding="utf-8")) if parts_path else None
    shots = compile_plan(plan, spec, parts)
    paths[2].parent.mkdir(parents=True, exist_ok=True)
    paths[2].write_text(json.dumps(shots, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'compiled', 'shots': len(shots), 'duration': spec['duration'],
                      'out': str(paths[2]), 'blender_executed': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
