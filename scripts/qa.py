#!/usr/bin/env python3
"""Evidence gate, Python stdlib only. Does not author qualitative QA approvals."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess

from blender_identity import compare_snapshots
from compile_execution import compile_plan
from shot_rhythm import validate_shot_rhythm
from functional_parts import registry, action_uses, bindings
from part_physics import (validate as validate_part_physics, bindings as physics_bindings,
                          PendingInterpretation)
from character_profile import validate_profile, validate_cast
from poster_frame import png_size, first_frame_similarity
from poster_typography import check_typography
from poster_whole import check_whole_poster
from midi_sound import validate as validate_midi_plan
from locomotion_evidence import validate as validate_locomotion_evidence
from selected_preview import MODE as SELECTED_MODE, validate_manifest as validate_selected_manifest, validate_review as validate_selected_review

STAGES = ['recognition', 'story', 'rig', 'preview', 'final']


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


class GateError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


def require(condition, message, status='rework'):
    if not condition:
        raise GateError(status, message)


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def tool(name):
    found = os.environ.get('KFA_' + name.upper()) or shutil.which(name)
    require(found is not None, f'缺少工具{name}；不自动安装', 'execution_blocked')
    return found


def command(args, timeout=120):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GateError('execution_blocked', str(exc)) from exc
    require(p.returncode == 0, f'命令失败：{Path(args[0]).name}: {p.stderr[-1200:]}')
    return p.stdout


def media_check(video, spec, preview=False):
    probe = json.loads(command([tool('ffprobe'), '-v', 'error', '-show_streams',
                               '-show_format', '-of', 'json', str(video)]))
    streams = probe.get('streams', [])
    videos = [s for s in streams if s.get('codec_type') == 'video']
    require(len(videos) == 1, '应有且仅有一个视频流')
    v = videos[0]
    if preview:
        w, h = v.get('width'), v.get('height')
        require(all(type(x) is int and x > 0 and x % 2 == 0 for x in [w, h]), '预演宽高须为正偶整数')
        require(w <= spec['width'] and h <= spec['height'] and
                w * spec['height'] == h * spec['width'], '预演尺寸须不超过成片且保持相同比例')
    else:
        require(v.get('width') == spec['width'] and v.get('height') == spec['height'], '导出尺寸不匹配')
    a, b = v.get('avg_frame_rate', '0/1').split('/')
    rate = float(a) / float(b) if float(b) else 0
    require(abs(rate - spec['fps']) < 0.01, '导出帧率不匹配')
    duration = float(probe.get('format', {}).get('duration', 0))
    require(abs(duration - spec['duration']) <= max(1 / spec['fps'], 0.05), '导出时长不匹配')
    audio = any(s.get('codec_type') == 'audio' for s in streams)
    require(audio == (spec['audio'] == 'audible'), '实际音轨与声音规格不匹配')
    command([tool('ffmpeg'), '-v', 'error', '-xerror', '-i', str(video), '-map', '0:v:0',
             '-map', '0:a?', '-f', 'null', '-'], timeout=max(120, duration * 10))
    return {'width': v['width'], 'height': v['height'], 'fps': rate,
            'duration': duration, 'audio': audio, 'full_decode': True}


def validate_story_template(spec, shots):
    try:
        validate_shot_rhythm(spec, shots)
    except ValueError as exc:
        raise GateError('rework', str(exc)) from exc
    profile_id = spec.get('story_template')
    if profile_id is None:
        return  # Preserve approved projects which did not select this preset.
    profile = json.loads((Path(__file__).resolve().parent.parent /
                          'templates/eight-shot-room.json').read_text(encoding='utf-8'))
    require(profile_id == profile['id'], '未知故事模板')
    revision = spec.get('story_template_revision')
    legacy = profile['legacy_specs']
    require(revision is None or (type(revision) is int and
            (revision == profile['revision'] or str(revision) in legacy)), '未知八镜模板revision')
    if revision is None:
        sizes = legacy['unversioned']
    else:
        sizes = [profile['spec'] if revision == profile['revision'] else legacy[str(revision)]]
    require(any(all(spec[k] == size[k] for k in ['width', 'height']) for size in sizes),
            '八镜模板当前要求1080×1440竖屏；旧revision保留已批准方幅')
    size, advance = len(profile['shots']), profile['unit_advance']
    require(len(shots) >= size and (len(shots) - size) % advance == 0,
            '八镜串联总镜头数须为8＋7×(组数－1)')
    units = 1 + (len(shots) - size) // advance
    if 'story_units' in spec:
        require(type(spec['story_units']) is int and spec['story_units'] == units, '八镜组数与镜头数量不符')
    scene = shots[0].get('scene_ref')
    require(isinstance(scene, str) and bool(scene.strip()), '八镜模板缺少房间scene_ref')
    layout = spec.get('story_template_layout', 'fixed-v1')
    require(layout in ['fixed-v1', 'story-led-v1'], '未知八镜布局')
    low, high = profile['duration_range']
    if layout == 'story-led-v1':
        for shot in shots:
            require(shot.get('scene_ref') == scene, '八镜应在同一房间连续展开')
            beat = shot.get('beat')
            if isinstance(beat, str):
                beat = [beat]
            require(isinstance(beat, list) and beat and
                    all(isinstance(b, str) and b.strip() for b in beat) and
                    len(beat) == len(set(beat)), '故事驱动布局须显式写明每镜叙事作用beat')
        for unit in range(units):
            segment = shots[unit * advance:unit * advance + size]
            require(low <= segment[-1]['end'] - segment[0]['start'] <= high,
                    f'第{unit + 1}组时长须为24—30秒（含共用镜头）')
            if unit:
                require(set(['closure', 'establish']) <= set(shots[unit * advance]['beat']),
                        '共用镜头须同时承担closure与establish')
        return  # Narrative order is reviewed by QA, never inferred from camera scale.
    roles = [set() for _ in shots]
    for unit in range(units):
        offset = unit * advance
        segment = shots[offset:offset + size]
        duration = segment[-1]['end'] - segment[0]['start']
        require(low <= duration <= high, f'第{unit + 1}组时长须为24—30秒（含共用全景）')
        for local, (actual, expected) in enumerate(zip(segment, profile['shots'])):
            roles[offset + local].add(expected['beat'])
            require(actual.get('scale') == expected['scale'], '八镜景别与模板不符')
            require(actual.get('camera_ref') == expected['camera_ref'], '八镜机位与模板不符')
            require(actual.get('scene_ref') == scene, '八镜应在同一房间连续展开')
    for actual, expected_roles in zip(shots, roles):
        beat = actual.get('beat')
        if isinstance(beat, str):
            beat = [beat]
        require(isinstance(beat, list) and all(isinstance(b, str) for b in beat), '八镜beat字段无效')
        require(len(beat) == len(set(beat)) and set(beat) == expected_roles,
                '八镜剧情槽位不符；共用全景须同时承担closure与establish')


def validate_shot_samples(check, shots, hashes, tests=None, media_role='video'):
    """Verify one-frame-per-shot evidence, not the reviewer's visual judgment."""
    samples = check.get('shot_samples')
    require(isinstance(samples, list) and len(samples) == len(shots),
            '镜头视觉QA须每镜一帧：缺少或多出shot_samples', 'review_needed')
    by_id = {s.get('shot_id'): s for s in samples if isinstance(s, dict)}
    require(len(by_id) == len(samples) and set(by_id) == {s['id'] for s in shots},
            '镜头视觉QA抽帧覆盖缺失或重复', 'review_needed')
    test_media = {t['id']: t['artifact'] for t in (tests or [])}
    for shot in shots:
        sample = by_id[shot['id']]
        require(number(sample.get('time')) and shot['start'] <= sample['time'] < shot['end'],
                '镜头抽帧时间超出镜头范围：' + shot['id'])
        image, media = sample.get('image_artifact'), sample.get('media_artifact')
        expected = media_role if tests is None else test_media.get(shot['rig_test'])
        require(media == expected and media in hashes,
                '镜头抽帧媒体不对应实际镜头：' + shot['id'])
        require(image in hashes and image != media,
                '缺镜头抽帧图片资产：' + shot['id'], 'review_needed')
        require(sample.get('image_sha256') == hashes[image] and
                sample.get('media_sha256') == hashes[media],
                '镜头抽帧证据已过期：' + shot['id'])


def validate_preview_results(check, shots, hashes, deps):
    """Require explicit per-shot findings; does not infer artistic correctness."""
    items = check.get('shot_results')
    require(isinstance(items, list) and all(isinstance(x, dict) for x in items),
            '缺少预演逐镜结果shot_results', 'review_needed')
    by_id = {x.get('shot_id'): x for x in items}
    require(len(items) == len(by_id) == len(shots) and set(by_id) == {s['id'] for s in shots},
            '预演逐镜结果覆盖缺失或重复', 'review_needed')
    for shot in shots:
        item = by_id[shot['id']]
        for scope in ['action', 'lighting', 'continuity', 'timing']:
            finding = item.get(scope, {})
            require(isinstance(finding, dict), '预演检查字段无效：' + scope, 'review_needed')
            require(finding.get('status') == 'pass', '预演未通过：' + shot['id'] + '/' + scope,
                    'rework' if finding.get('status') == 'fail' else 'review_needed')
            require(all(isinstance(finding.get(k), str) and finding[k].strip()
                        for k in ['method', 'finding']),
                    '缺少预演实际方法或发现：' + scope, 'review_needed')
            evidence = finding.get('evidence')
            require(isinstance(evidence, list) and bool(evidence) and
                    all(isinstance(e, str) and e in hashes and e not in deps for e in evidence),
                    '缺少预演实际检查证据：' + scope, 'review_needed')


def evaluate(root, stage, candidate=False):
    root = Path(root).resolve()
    require(not candidate or stage == 'final', '候选验收仅适用于final阶段')
    stage = STAGES.index(stage)
    data = json.loads((root / 'project.json').read_text(encoding='utf-8'))
    require(data.get('schema_version') == 1, '不支持的schema_version')
    artifacts = data.get('artifacts', {})
    require(isinstance(artifacts, dict), 'artifacts必须是对象')
    paths, hashes = {}, {}
    for key, item in artifacts.items():
        path = Path(item['path'])
        path = path if path.is_absolute() else root / path
        require(path.is_file(), f'文件不存在：{key}', 'execution_blocked')
        actual = digest(path)
        require(actual == item.get('sha256'), f'文件哈希已变化：{key}')
        paths[key], hashes[key] = path.resolve(), actual

    def need(keys):
        for key in keys:
            require(key in paths, f'缺少资产：{key}', 'review_needed')

    def load(key):
        need([key])
        return json.loads(paths[key].read_text(encoding='utf-8'))

    def review(check_id, deps):
        found = [c for c in data.get('checks', []) if c.get('id') == check_id]
        require(len(found) == 1, f'缺少或重复QA：{check_id}', 'review_needed')
        c = found[0]
        require(c.get('status') == 'pass', f'QA未通过：{check_id}',
                'rework' if c.get('status') == 'fail' else 'review_needed')
        require(c.get('reviewer') == 'qa' and bool(c.get('method', '').strip()),
                f'缺少真实QA方法：{check_id}', 'review_needed')
        for dep in deps:
            require(c.get('inputs', {}).get(dep) == hashes[dep], f'QA已过期：{check_id}/{dep}')
        evidence = c.get('evidence', [])
        require(isinstance(evidence, list) and evidence, f'缺QA证据：{check_id}', 'review_needed')
        need(evidence)
        require(all(e not in deps for e in evidence), f'检查对象不能冒充QA报告：{check_id}')
        return c

    sources = sorted(k for k in paths if k.startswith('source:'))
    require(bool(sources), '缺少原作源文件', 'review_needed')
    deps = sources + ['concept']
    need(deps)
    physics_parts = None
    if data.get('part_physics_mode') is not None or 'part_physics' in paths:
        require(data.get('part_physics_mode') == 'part-physics-v1', '部位物理分析模式缺失或不支持')
        need(['part_physics'])
        try:
            physics_data = load('part_physics')
            physics_parts = validate_part_physics(physics_data, paths['part_physics'].parent, ready=True)
            require(all(ref['sha256'] in {hashes[k] for k in sources}
                        for ref in physics_data['source_references']),
                    '物理分析引用的原作品未登记为当前项目source资产')
        except PendingInterpretation as exc:
            raise GateError('waiting_user', str(exc)) from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise GateError('rework', '部位物理分析无效：' + str(exc)) from exc
        deps.append('part_physics')
    parts = None
    if data.get('parts_mode') is not None or 'parts' in paths:
        require(data.get('parts_mode') == 'semantic-v1', '部件模式缺失或不支持')
        need(['parts'])
        parts = load('parts')
        try:
            registry(parts, {k: hashes[k] for k in sources})
        except (ValueError, KeyError, TypeError) as exc:
            raise GateError('rework', '部件表无效：' + str(exc)) from exc
        deps.append('parts')
        if physics_parts is not None:
            require(set(physics_parts) == {p['id'] for p in parts['parts']},
                    '物理分析与实际部件注册表未保持同一组稳定ID')
    profile_deps = []
    profile_actors = set()
    if data.get('character_profile_mode') is not None or 'character_profiles' in paths or any(k.startswith('character-profile:') for k in paths):
        require(data.get('character_profile_mode') == 'reusable-v1', '角色档案模式缺失或不支持')
        need(['character_profiles'])
        try:
            profile_rows = validate_cast(load('character_profiles'))
        except (ValueError, TypeError, KeyError) as exc:
            raise GateError('rework', str(exc)) from exc
        profile_deps.append('character_profiles')
        for row in profile_rows:
            profile_actors.add(row['actor_ref'])
            key, confirmation = row['profile_artifact'], row['confirmation_artifact']
            need([key, confirmation])
            try:
                validate_profile(load(key), {hashes[k] for k in sources}, hashes[confirmation])
            except (ValueError, TypeError, KeyError) as exc:
                raise GateError('rework', str(exc)) from exc
            profile_deps += [key, confirmation]
        deps += sorted(set(profile_deps))
    approval = data.get('concept_approval', {})
    require(approval.get('by') == 'user' and approval.get('confirmed') is True,
            '等待用户确认当前角色概念', 'waiting_user')
    record = approval.get('record', 'approval-record')
    require(record not in deps, '概念或原作不能冒充用户确认记录', 'waiting_user')
    need([record])
    for key in deps + [record]:
        require(approval.get('inputs', {}).get(key) == hashes[key], '概念确认已过期：' + key, 'waiting_user')
    # Bind approval record to downstream reviews as well, not merely the concept text.
    deps += [record]
    result = {'completed': ['recognition']}
    if stage == 0:
        return result

    deps += ['story', 'shots', 'spec']
    need(deps)
    spec, shots = load('spec'), load('shots')
    require(all(number(spec.get(k)) and spec[k] > 0 for k in ['duration', 'width', 'height', 'fps']), '规格必须为正数')
    require(all(isinstance(spec[k], int) and not isinstance(spec[k], bool) and spec[k] % 2 == 0
                for k in ['width', 'height']), '宽高须为正偶整数')
    require(spec.get('audio') in ['silent', 'audible'], 'audio必须为silent或audible')
    if parts is not None:
        require(spec.get('execution_mode') == 'layered-v1', '部件模式须使用分层动作引用')
    if spec.get('execution_mode') is not None or 'execution_plan' in paths:
        require(spec.get('execution_mode') == 'layered-v1', '执行模式缺失或不支持')
        need(['execution_plan'])
        try:
            expected_shots = compile_plan(load('execution_plan'), spec, parts)
        except (ValueError, KeyError, TypeError) as exc:
            raise GateError('rework', '分层执行计划无效：' + str(exc)) from exc
        require(shots == expected_shots, '分层执行计划与shots不一致；须重新编译并复核')
        require(profile_actors <= set(load('execution_plan')['globals']['actors']), '角色档案引用未知动画角色')
        deps.append('execution_plan')
    require(isinstance(shots, list) and shots, '镜头列表为空')
    end, ids, tests = 0.0, set(), set()
    for s in shots:
        require(isinstance(s.get('id'), str) and s['id'] and s['id'] not in ids, '镜头id为空或重复')
        require(number(s.get('start')) and number(s.get('end')) and s['end'] > s['start'], '镜头时间非法')
        require(abs(s['start'] - end) < 1e-6, '镜头存在空档或重叠')
        require(bool(str(s.get('action', '')).strip()) and bool(str(s.get('rig_test', '')).strip()), '缺动作或rig_test')
        require(all(isinstance(s.get(k), str) and s[k].strip() for k in
                    ['scale', 'camera_ref', 'lighting', 'visible_result', 'transition']),
                '文字分镜缺景别、机位、灯光、可见结果或衔接：' + s['id'], 'review_needed')
        ids.add(s['id'])
        tests.add(s['rig_test'])
        end = s['end']
    require(abs(end - spec['duration']) < 1e-6, '镜头未覆盖总时长')
    validate_story_template(spec, shots)
    if 'cameras' in paths:
        deps.append('cameras')
    review('story_qa', deps)
    result['completed'].append('story')
    if stage == 1:
        return result

    if data.get('model_preparation') is not None or 'prep_report' in paths or 'prep_original' in paths:
        require(data.get('model_preparation') == 'blender-pre-rig-v1', '模型准备模式缺失或不支持')
        prep_keys = ['prep_report', 'prep_original', 'rig_input', 'rest_before']
        need(prep_keys)
        prep = load('prep_report')
        require(prep.get('schema') == 'kfa-model-preparation-1', '模型准备报告schema错误')
        source_key = prep.get('source_artifact')
        require(isinstance(source_key, str) and source_key in sources, '模型准备缺原作source引用')
        for field, key in [('source_sha256', source_key), ('prepared_sha256', 'rig_input'),
                           ('original_snapshot_sha256', 'prep_original'), ('prepared_snapshot_sha256', 'rest_before')]:
            require(prep.get(field) == hashes[key], '模型准备报告已过期：' + key)
        require(type(prep.get('geometry_changed')) is bool, '模型准备须明确是否改变几何')
        for skill in ['asset_optimization', 'retopology']:
            entry = prep.get(skill)
            require(isinstance(entry, dict), '缺外部Skill执行记录：' + skill, 'review_needed')
            completed = entry.get('status') == 'completed'
            skipped = skill == 'retopology' and entry.get('status') == 'skipped'
            require(completed or skipped, '模型准备环节未完成：' + skill, 'review_needed')
            fields = ['instruction_source', 'finding'] if completed else ['reason']
            require(all(isinstance(entry.get(k), str) and entry[k].strip() for k in fields),
                    '外部Skill记录缺实际来源/结果/跳过理由：' + skill, 'review_needed')
        if parts is not None:
            part_map = prep.get('part_map')
            require(isinstance(part_map, dict) and set(part_map) == {p['id'] for p in parts['parts']} and
                    all(isinstance(v, str) and v.strip() for v in part_map.values()), '准备后稳定部件映射不完整')
        original, prepared = load('prep_original'), load('rest_before')
        require(original.get('schema') == prepared.get('schema') == 'kfa-blender-identity-1' and
                bool(original.get('objects')) and bool(prepared.get('objects')), '模型准备缺真实身份快照')
        require(all(o.get('evaluated_neutral') for snap in [original, prepared]
                    for o in snap['objects'].values()), '模型准备缺求值表面', 'review_needed')
        if not prep['geometry_changed']:
            try:
                compare_snapshots(original, prepared, tolerance=1e-6)
            except ValueError as exc:
                raise GateError('rework', '模型准备漏报变化：' + str(exc)) from exc
        deps += prep_keys
        review('model_preparation_qa', deps)

    if parts is not None:
        need(['part_bindings'])
        try:
            used = action_uses(load('execution_plan')['actions'], parts)
            bindings(load('part_bindings'), parts, hashes['parts'], used)
        except (ValueError, KeyError, TypeError) as exc:
            raise GateError('rework', '部件控制映射无效：' + str(exc)) from exc
        deps.append('part_bindings')
    if physics_parts is not None:
        need(['physics_bindings'])
        try:
            physical_map = load('physics_bindings')
            physics_bindings(physical_map, physics_parts, hashes['part_physics'])
        except (ValueError, KeyError, TypeError) as exc:
            raise GateError('rework', '物理实现映射无效：' + str(exc)) from exc
        evidence = sorted({key for row in physical_map['bindings'] for key in row['test_evidence']})
        need(evidence)
        deps += ['physics_bindings'] + evidence
    deps += ['rest_before', 'rest_after', 'rig', 'rig_tests']
    need(deps)
    build_keys = ['rig_input', 'rig_plan', 'rig_build_report']
    if data.get('rig_adapter') is not None or any(k in paths for k in build_keys):
        require(data.get('rig_adapter') == 'blender-native-v1', '绑定适配器缺失或不支持')
        need(build_keys)
        report, plan = load('rig_build_report'), load('rig_plan')
        require(report.get('schema') == 'kfa-rig-build-1' and plan.get('schema') == 'kfa-rig-plan-1',
                '绑定计划/报告schema错误')
        require(report.get('mode') == plan.get('mode') and report.get('mode') in
                ['reuse', 'rigid', 'auto_heat', 'explicit'], '绑定方式与计划不一致')
        for field, artifact in [('source_sha256', 'rig_input'), ('plan_sha256', 'rig_plan'),
                                ('output_sha256', 'rig')]:
            require(report.get(field) == hashes[artifact], '绑定报告已过期：' + artifact)
        delta, tolerance = report.get('neutral_max_delta'), report.get('rest_tolerance')
        require(report.get('base_identity_equal') is True and number(delta) and number(tolerance)
                and 0 <= delta <= tolerance <= 1e-5, '绑定静置数值验证失败')
        deps += build_keys
    before, after = load('rest_before'), load('rest_after')
    require(before.get('schema') == after.get('schema') == 'kfa-blender-identity-1', '需要真实Blender快照适配器')
    require(bool(before.get('objects')), '快照角色网格为空')
    require(all(obj.get('evaluated_neutral') for snap in [before, after]
                for obj in snap.get('objects', {}).values()),
            '缺少绑定前后求值表面；旧基础网格签名不能证明外形保真', 'review_needed')
    rest_tolerance = report['rest_tolerance'] if data.get('rig_adapter') == 'blender-native-v1' else 1e-6
    try:
        result['identity'] = compare_snapshots(before, after, tolerance=rest_tolerance)
    except ValueError as exc:
        raise GateError('rework', '角色静置数据发生变化：' + str(exc)) from exc
    test_items = load('rig_tests')
    require(isinstance(test_items, list), 'rig_tests必须为列表')
    tested = set()
    for t in test_items:
        require(t.get('id') not in tested and isinstance(t.get('id'), str), '动作测试id重复或无效')
        require(number(t.get('start')) and number(t.get('end')) and 0 <= t['start'] < t['end'], '动作测试时间范围无效')
        artifact = t.get('artifact', '')
        require(artifact.startswith('rig-test:'), '测试片段必须登记为rig-test:*')
        need([artifact])
        deps.append(artifact)
        tested.add(t['id'])
    selected_mode = spec.get('preview_mode') == SELECTED_MODE
    selected_manifest = None
    if selected_mode:
        need(['preview','preview_evidence'])
        selected_manifest = load('preview_evidence')
        try:
            deps += validate_selected_manifest(selected_manifest,shots,spec,hashes,paths)
        except (ValueError,KeyError,TypeError) as exc:
            raise GateError('rework','选镜预演证据不合格：'+str(exc)) from exc
        require({c['id'] for c in selected_manifest['clips']} <= tested,'所选关键动作缺少实际测试片段')
        result['selected_preview_media'] = media_check(paths['preview'], {**spec,'duration':selected_manifest['duration']}, preview=True)
    else:
        require(tests <= tested, '故事关键动作缺少实际测试片段')
    if spec.get('locomotion_validation_mode') is not None:
        require(spec['locomotion_validation_mode'] == 'evaluated-stride-v1', '不支持的步态验证模式')
        need(['locomotion_evidence'])
        windows = spec.get('locomotion_windows')
        require(isinstance(windows,list) and windows and all(isinstance(w,dict)
                and isinstance(w.get('first'),int) and isinstance(w.get('last'),int)
                and 1<=w['first']<=w['last']<=round(spec['duration']*spec['fps']) for w in windows),
                '步态验证须明确真实全局帧窗')
        try:
            result['locomotion'] = validate_locomotion_evidence(load('locomotion_evidence'), hashes['rig'], spec['fps'], windows)
        except (ValueError,KeyError,TypeError) as exc:
            raise GateError('rework', '步态证据不合格：'+str(exc)) from exc
        deps.append('locomotion_evidence')
    review('rig_rest_qa', deps)
    motion_review = review('rig_motion_qa', deps)
    if selected_mode:
        try:validate_selected_review(motion_review,selected_manifest,hashes)
        except (ValueError,KeyError,TypeError) as exc:raise GateError('review_needed','选镜动作/首帧检查未完成：'+str(exc)) from exc
    else:validate_shot_samples(motion_review, shots, hashes, test_items)
    result['completed'].append('rig')
    if stage == 2:
        return result

    env_prefix = 'animation-input:environment-'
    if data.get('environment_mode') is not None or any(k.startswith(env_prefix) for k in paths):
        require(data.get('environment_mode') == 'blender-scene-v1', '环境模式缺失或不支持')
        env_keys = [env_prefix + role for role in ['reference', 'brief', 'scene', 'manifest']]
        need(env_keys)
        manifest = load(env_prefix + 'manifest')
        require(manifest.get('schema') == 'kfa-environment-1', '环境manifest schema错误')
        for field, role in [('reference_sha256', 'reference'), ('brief_sha256', 'brief'), ('scene_sha256', 'scene')]:
            require(manifest.get(field) == hashes[env_prefix + role], '环境manifest已过期：' + role)
        for field in ['objects', 'materials', 'lights']:
            entries = manifest.get(field)
            require(isinstance(entries, list) and entries and
                    all(isinstance(v, str) and v.strip() for v in entries), '环境清单缺实际对象/材质/灯光：' + field)
        external = manifest.get('dependencies')
        require(isinstance(external, list) and all(isinstance(k, str) and k.startswith('animation-input:')
                and k not in env_keys for k in external) and len(external) == len(set(external)), '环境外部依赖列表无效')
        need(external)
        env_deps = sources + ['concept', 'story', 'shots', 'spec'] + env_keys + external
        env_deps += [k for k in ['cameras', 'execution_plan', 'parts'] if k in paths]
        if manifest.get('layout_mode') == 'hybrid-matte-v1':
            from hybrid_environment import validate_layout
            hybrid_keys = ['animation-input:environment-layout', 'animation-input:environment-role-audit']
            need(hybrid_keys + ['animation_scene'])
            layout, role_audit = load(hybrid_keys[0]), load(hybrid_keys[1])
            try:
                validate_layout(layout, role_audit)
            except (ValueError, KeyError, TypeError) as exc:
                raise GateError('rework', '混合环境角色/消费检查失败：' + str(exc)) from exc
            require(role_audit.get('scene_sha256') == hashes['animation_scene'] and
                    role_audit.get('layout_sha256') == hashes[hybrid_keys[0]], '混合环境实际检查已过期')
            env_deps += hybrid_keys
        environment_review = review('environment_qa', env_deps + profile_deps)
        if data.get('environment_reference_mode') is not None:
            require(data['environment_reference_mode'] == 'restore-setting-v1', '未知环境还原模式')
            from environment_alignment import validate_alignment
            try:
                validate_alignment(environment_review.get('reference_alignment'), hashes,
                                   set(env_deps + profile_deps))
            except ValueError as exc:
                raise GateError('review_needed', '环境设定还原未完成：' + str(exc)) from exc

    need(['animation_scene', 'preview'])
    deps += ['animation_scene', 'preview'] + sorted(k for k in paths if k.startswith('animation-input:'))
    if spec.get('sound_design_mode') is not None:
        require(spec['sound_design_mode'] == 'midi-cues-v1' and spec['audio'] == 'audible', '声音事件模式缺失或与静音冲突')
        sound_keys = ['animation-input:' + role for role in ['sound-plan', 'sound-midi', 'sound-report', 'audio-master']]
        need(sound_keys)
        sound_plan = load('animation-input:sound-plan')
        require(sound_plan.get('schema') == 'kfa-midi-cues-1', '声音事件表schema错误')
        try:
            sound_duration, _ = validate_midi_plan(sound_plan)
        except (ValueError, KeyError, TypeError) as exc:
            raise GateError('rework', '声音事件表无效：' + str(exc)) from exc
        require(abs(sound_duration - spec['duration']) < 1e-6, '声音事件表时长与spec不一致')
        action_ids = {a['id'] for a in load('execution_plan')['actions']} if 'execution_plan' in paths else None
        for cue in sound_plan['cues']:
            if action_ids is not None:
                require(cue['action_ref'] in action_ids, '声音事件引用未知全局动作')
            key = cue['evidence_artifact']
            require(key == 'animation_scene' or key.startswith(('animation-input:', 'rig-test:')), '声音锚点须引用实际动作源/测量证据')
            need([key])
            if key not in deps:
                deps.append(key)
    if spec.get('score_mode') is not None:
        require(spec['score_mode'] == 'midi-score-v1' and spec['audio'] == 'audible' and
                spec.get('sound_design_mode') == 'midi-cues-v1', '配乐模式须与有声及动作音效模式一致')
        score_keys = ['animation-input:' + role for role in ['score-plan', 'score-midi', 'score-wav', 'score-report']]
        need(score_keys)
        score = load('animation-input:score-plan')
        try:
            score_duration, _ = validate_midi_plan(score)
        except (ValueError, KeyError, TypeError) as exc:
            raise GateError('rework', '配乐音符计划无效：' + str(exc)) from exc
        require(abs(score_duration - spec['duration']) < 1e-6, '配乐时长与spec不一致')
        require('cues' not in score and score.get('schema') is None, '背景配乐不得冒充动作cue事件表')
        sections = score.get('sections')
        require(isinstance(sections, list) and sections, '配乐缺全片情绪分段')
        end = 0.0
        ids = set()
        for section in sections:
            require(isinstance(section, dict) and all(isinstance(section.get(k), str) and section[k].strip()
                    for k in ['id', 'mood', 'purpose']), '配乐分段缺身份/情绪/用途')
            require(section['id'] not in ids, '配乐分段ID重复')
            ids.add(section['id'])
            start, stop = section.get('start'), section.get('end')
            require(type(start) in (int, float) and type(stop) in (int, float) and
                    abs(start - end) < 1e-6 and start < stop <= score_duration, '配乐分段未连续覆盖全片')
            end = stop
        require(abs(end - score_duration) < 1e-6, '配乐分段未覆盖结尾')
    poster_enabled = data.get('poster_mode') is not None or 'poster' in paths or 'poster_layout' in paths
    if poster_enabled:
        require(data.get('poster_mode') == 'first-frame-v1', '海报模式缺失或不支持')
        poster_keys = ['poster', 'poster_layout', 'poster-input:render']
        design_mode = data.get('poster_design_mode')
        if spec.get('poster_design_mode') == 'imagegen-poster-v1':
            require(design_mode == 'imagegen-poster-v1', 'Current poster mode cannot be removed to bypass whole generation')
        if design_mode is None:  # Previously approved scene-rendered posters.
            poster_keys.append('poster-input:scene')
        else:
            require(design_mode == 'imagegen-poster-v1', '海报制作模式不支持')
            poster_keys += ['poster-input:generation-record', 'poster-input:generated']
        need(poster_keys)
        layout = load('poster_layout')
        if design_mode == 'imagegen-poster-v1':
            require(layout.get('image_mode') == 'whole-imagegen-v1', 'New poster must follow the poster MD: whole ImageGen picture')
            forbidden = [k for k in paths if k == 'poster-input:scene' or k.startswith(('poster-input:character-layer', 'poster-input:object-layer', 'poster-input:composite-layer'))]
            require(not forbidden, 'Poster model/character/prop layer route is forbidden: ' + ','.join(forbidden))
            need(['poster-input:prompt'])
            try:
                result['poster_whole_image'] = check_whole_poster(
                    load('poster-input:generation-record'), paths['poster-input:generated'],
                    paths['poster-input:render'], paths['poster-input:prompt'],
                    spec['width'], spec['height'], tool('ffmpeg'))
            except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                raise GateError('rework', str(exc)) from exc
        require(layout.get('schema') in ['kfa-poster-1', 'kfa-poster-2', 'kfa-poster-3', 'kfa-poster-4'] and
                all(layout.get(k) == spec[k] for k in ['width', 'height']), '海报布局规格不匹配')
        require(isinstance(layout.get('title'), str) and layout['title'].strip(), '海报缺片名')
        if layout['schema'] in ['kfa-poster-2', 'kfa-poster-3', 'kfa-poster-4']:
            require(isinstance(layout.get('tagline'), str) and layout['tagline'].strip(), '海报缺Tagline')
        if layout['schema'] in ['kfa-poster-3', 'kfa-poster-4']:
            design = layout.get('design')
            require(isinstance(design, dict), '海报缺本片设计任务')
            require(design.get('composition') in ['single-concept', 'relationship', 'ensemble', 'mystery', 'custom'], '海报构图类型无效')
            fields = ['visual_hook', 'story_basis', 'focal_subject', 'pose_and_relationship', 'lighting_and_color', 'text_placement']
            if design['composition'] == 'custom':
                fields.append('composition_reason')
            require(all(isinstance(design.get(k), str) and design[k].strip() for k in fields), '海报设计缺故事/主体/光色/文字构图信息')
        require(type(layout.get('include_authorship')) is bool, '海报须明确是否署名')
        fonts = layout.get('font_artifacts')
        require(isinstance(fonts, list) and fonts and
                all(isinstance(k, str) and k.startswith('poster-input:font:') for k in fonts), '海报缺真实字体引用')
        need(fonts)
        require(all(paths[k].suffix.lower() in ['.ttf', '.otf'] for k in fonts), '海报须引用实际字体文件')
        if layout['schema'] == 'kfa-poster-4':
            try:
                result['poster_fonts'] = check_typography(layout, paths)
            except ValueError as exc:
                raise GateError('rework', str(exc)) from exc
        if layout['include_authorship']:
            need(['poster-authorship-record'])
            deps.append('poster-authorship-record')
        try:
            require(png_size(paths['poster']) == (spec['width'], spec['height']), '海报实际尺寸不匹配')
        except ValueError as exc:
            raise GateError('rework', str(exc)) from exc
        deps += ['poster', 'poster_layout'] + sorted(k for k in paths if k.startswith('poster-input:'))
        poster_review = review('poster_qa', [k for k in deps if k not in ['preview', 'animation_scene']])
        if layout['schema'] in ['kfa-poster-3', 'kfa-poster-4']:
            design_checks = poster_review.get('design_checks')
            require(isinstance(design_checks, dict), '海报缺实际艺术QA', 'review_needed')
            required_design_checks = ['visual_hook', 'character_identity', 'hierarchy', 'thumbnail_readability', 'story_consistency']
            if layout['schema'] == 'kfa-poster-4':
                required_design_checks.append('text_treatment')
            for key in required_design_checks:
                item = design_checks.get(key)
                require(isinstance(item, dict), '海报艺术QA缺项：' + key, 'review_needed')
                require(item.get('status') == 'pass', '海报艺术QA未通过：' + key,
                        'rework' if item.get('status') == 'fail' else 'review_needed')
                require(all(isinstance(item.get(k), str) and item[k].strip() for k in ['method', 'finding']),
                        '海报艺术QA缺实际方法/结果：' + key, 'review_needed')
                evidence = item.get('evidence')
                require(isinstance(evidence, list) and evidence and all(isinstance(k, str) for k in evidence),
                        '海报艺术QA缺报告证据：' + key, 'review_needed')
                need(evidence)
                require(all(k not in ['poster', 'poster_layout'] and not k.startswith('poster-input:') for k in evidence),
                        '海报输入不能冒充艺术QA报告：' + key)

    result['preview_media'] = media_check(paths['preview'], {**spec,'duration':selected_manifest['duration']} if selected_mode else spec, preview=True)
    if poster_enabled and not selected_mode:
        try:
            result['poster_preview_frame'] = first_frame_similarity(paths['poster'], paths['preview'],
                result['preview_media']['width'], result['preview_media']['height'], tool('ffmpeg'))
        except ValueError as exc:
            raise GateError('rework', str(exc)) from exc

    preview_review = review('preview_qa', deps)
    if selected_mode:
        try:validate_selected_review(preview_review,selected_manifest,hashes)
        except (ValueError,KeyError,TypeError) as exc:raise GateError('review_needed','选镜预演/首帧检查未完成：'+str(exc)) from exc
    else:
        validate_shot_samples(preview_review, shots, hashes, media_role='preview')
        validate_preview_results(preview_review, shots, hashes, deps)
    result['completed'].append('preview')
    if stage == 3:
        return result

    need(['video'])
    result['media'] = media_check(paths['video'], spec)
    if poster_enabled:
        try:
            result['poster_final_frame'] = first_frame_similarity(paths['poster'], paths['video'],
                spec['width'], spec['height'], tool('ffmpeg'))
        except ValueError as exc:
            raise GateError('rework', str(exc)) from exc

    deps += ['video']
    visual_review = review('final_visual_qa', deps)
    validate_shot_samples(visual_review, shots, hashes)
    if spec['audio'] == 'audible':
        audio_review = review('final_audio_qa', deps)
        mode = spec.get('audio_review_mode')
        require(mode in [None, 'local-technical-v1'], '未知音频检查模式')
        if mode == 'local-technical-v1':
            technical = audio_review.get('technical_checks', {})
            for key in ['format_duration', 'full_decode', 'no_clipping', 'event_sync']:
                item = technical.get(key, {})
                require(isinstance(item, dict) and item.get('status') == 'pass'
                        and all(isinstance(item.get(k), str) and item[k].strip()
                                for k in ['method', 'finding']),
                        '缺少或未通过本地音频检查：' + key, 'review_needed')
            listening = audio_review.get('listening', {})
            require(isinstance(listening, dict) and listening.get('status') in
                    ['not_performed', 'performed_pass', 'performed_fail'],
                    '须如实记录听审是否实际执行', 'review_needed')
            require(listening['status'] != 'performed_fail', '已知听审失败须返工')
            if spec.get('listening_requested') is True:
                require(listening['status'] == 'performed_pass',
                        '用户明确要求的听审尚未完成', 'review_needed')
            result['audio_review_scope'] = {'mode': mode,
                'local_technical_passed': True, 'listening': listening['status'],
                'listening_required': spec.get('listening_requested') is True}
    if candidate:
        result['completed'].append('final_candidate')
        result['candidate_only'] = True
        result['publication'] = 'not_published; checked original remains in stage directory'
        return result

    extras = data.get('delivery_extras', [])
    require(isinstance(extras, list), 'delivery_extras必须为列表')
    need(extras)
    allowed = {paths[k] for k in ['video'] + (['poster'] if poster_enabled else []) + extras}
    retained = data.get('retained_deliveries', [])
    require(isinstance(retained, list), 'retained_deliveries必须为列表')
    for old in retained:
        require(isinstance(old, dict) and old.get('status') in ['withdrawn', 'superseded']
                and bool(old.get('reason')), '历史交付缺撤回状态或原因')
        key = old.get('artifact')
        need([key])
        require(paths[key].suffix.lower() in ['.mp4', '.png'], '历史交付须为已发布影片或海报')
        published = [item for row in data.get('publication_history', [])
                     for item in row.get('published_files', {}).values()]
        require(any((Path(item.get('path', '')) if Path(item.get('path', '')).is_absolute()
                     else root / item.get('path', '')).resolve() == paths[key]
                    and item.get('sha256') == hashes[key] for item in published),
                '历史交付必须匹配既有发布记录及实际SHA，不能用过程文件绕过目录检查')
        allowed.add(paths[key])
    final = root / 'final'
    require(final.is_dir(), '缺少final交付目录')
    require(all(p.parent == final.resolve() for p in allowed), '成品必须直接位于final/')
    actual = {p.resolve() for p in final.iterdir()}
    require(actual == allowed and all(p.is_file() and not p.is_symlink() for p in final.iterdir()),
            'final混入未登记文件、目录或链接')
    result['completed'].append('final')
    return result


def run(root, stage, candidate=False):
    try:
        result = evaluate(root, stage, candidate=candidate)
        return {'status': 'pass', 'stage': stage, **result}, 0
    except GateError as exc:
        code = 2 if exc.status in ['waiting_user', 'review_needed'] else 1
        return {'status': exc.status, 'stage': stage, 'issue': exc.message}, code
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return {'status': 'execution_blocked', 'stage': stage, 'issue': str(exc)}, 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project')
    parser.add_argument('--stage', required=True, choices=STAGES)
    parser.add_argument('--report')
    parser.add_argument('--candidate', action='store_true', help='Check final-stage content in process directories without publishing or requiring final/ copies')
    args = parser.parse_args()
    result, code = run(args.project, args.stage, candidate=args.candidate)
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        report = Path(args.report)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(output + '\n', encoding='utf-8')
    print(output)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
