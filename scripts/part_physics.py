"""Pre-model part behavior handoff; stdlib only, never infers a user's intent."""
import hashlib
import json
from pathlib import Path

TYPES = {'rigid_body', 'rigid_body_constraint', 'soft_body', 'cloth',
         'fluid', 'collision', 'force_field', 'dynamic_paint'}


class PendingInterpretation(ValueError):
    """A missing concept decision, not an execution failure."""


def need(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def validate(data, root, ready=False):
    """Validate actual source integrity and per-part planning, not physical realism."""
    root = Path(root)
    need(isinstance(data, dict) and data.get('schema') == 'kfa-part-physics-1',
         '部位物理分析schema无效')
    sources = data.get('source_references')
    need(isinstance(sources, list) and sources, '物理分析缺原作品来源')
    for ref in sources:
        need(isinstance(ref, dict) and text(ref.get('path')), '物理分析来源无效')
        p = Path(ref['path'])
        if not p.is_absolute():
            p = root / p
        need(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == ref.get('sha256'),
             '物理分析原作品已变更或缺失')
    rows = data.get('parts')
    need(isinstance(rows, list) and rows, '物理分析部位表为空')
    indexed = {}
    for row in rows:
        need(isinstance(row, dict), '物理分析部位无效')
        pid = row.get('part_ref')
        need(text(pid) and pid not in indexed, '物理分析部位ID缺失或重复')
        indexed[pid] = row
        for key in ['name', 'observed_form', 'behavior', 'evidence', 'reason',
                    'animation_implementation']:
            need(text(row.get(key)), '部位缺少分析字段：' + key)
        need(row.get('basis') in ['visible', 'user', 'inference'] and
             type(row.get('confirmed')) is bool, '部位表现缺真实来源/确认状态')
        need(row['basis'] != 'inference' or not row['confirmed'], '推测不能冒充已确认物理表现')
        if ready:
            if not row['confirmed'] or row['basis'] == 'inference':
                raise PendingInterpretation('部位表现尚未确认：' + pid)
        physics = row.get('physics')
        need(isinstance(physics, list), '每个部位须明确物理类型，可用空列表表示无需模拟')
        seen = set()
        for item in physics:
            need(isinstance(item, dict) and item.get('type') in TYPES and
                 item['type'] not in seen and text(item.get('purpose')), '物理类型未知、重复或缺用途')
            seen.add(item['type'])
        req = row.get('modeling_requirements')
        need(isinstance(req, list) and req and all(text(x) for x in req), '缺物理表现对应的建模要求')
        attachment = row.get('attachment')
        need(isinstance(attachment, dict) and 'parent_ref' in attachment and
             (attachment['parent_ref'] is None or text(attachment['parent_ref'])) and
             type(attachment.get('fixed_root')) is bool and
             text(attachment.get('root_region')) and text(attachment.get('free_region')),
             '缺固定区域/自由区域和连接关系')
        if 'cloth' in seen or 'soft_body' in seen:
            need(text(row.get('stiffness_intent')), '柔性部位缺弯曲/回弹意图')
    for pid, row in indexed.items():
        visited = {pid}
        parent = row['attachment']['parent_ref']
        while parent is not None:
            need(parent in indexed and parent not in visited, '物理连接部位未知或成环')
            visited.add(parent)
            parent = indexed[parent]['attachment']['parent_ref']
    return indexed


def load_checked(path, expected_sha256=None, ready=False):
    path = Path(path)
    need(path.is_file(), '建模前缺少部位物理分析')
    if expected_sha256 is not None:
        need(hashlib.sha256(path.read_bytes()).hexdigest() == expected_sha256,
             '部位物理分析已变更，须更新交接并重新核对')
    return validate(json.loads(path.read_text(encoding='utf-8')), path.parent, ready)


def bindings(data, analysis, analysis_sha256):
    need(isinstance(data, dict) and data.get('schema') == 'kfa-physics-bindings-1' and
         data.get('analysis_sha256') == analysis_sha256, '物理实现映射缺失或分析版本已过期')
    rows = data.get('bindings')
    need(isinstance(rows, list), '缺少物理实现映射')
    seen = set()
    for row in rows:
        need(isinstance(row, dict), '物理实现映射无效')
        pid = row.get('part_ref')
        need(pid in analysis and pid not in seen, '物理实现部位未知或重复')
        seen.add(pid)
        expected = {x['type'] for x in analysis[pid]['physics']}
        actual = row.get('types')
        need(isinstance(actual, list) and len(actual) == len(set(actual)) and
             set(actual) == expected, '物理实现遗漏或替换已批准类型：' + pid)
        for key in ['objects', 'controls', 'test_evidence']:
            value = row.get(key)
            need(isinstance(value, list) and all(text(x) for x in value), '物理映射字段无效：' + key)
        need(row['objects'] and row['test_evidence'] and text(row.get('method')),
             '物理映射缺实际对象、方法或测试证据')
    need(seen == set(analysis), '物理实现未覆盖全部分析部位')


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('analysis')
    ap.add_argument('--ready', action='store_true')
    args = ap.parse_args()
    rows = load_checked(args.analysis, ready=args.ready)
    print(json.dumps({'status': 'part_physics_inputs_verified', 'parts': sorted(rows),
                      'scope': 'Input handoff only; no modeled or simulated result approval.'}))
