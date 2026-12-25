"""Validate semantic part references; never modify or infer model geometry."""
import re


def need(ok, message):
    if not ok:
        raise ValueError(message)


def text(v):
    return isinstance(v, str) and bool(v.strip())


def sha(v):
    return isinstance(v, str) and re.fullmatch(r'[0-9a-f]{64}', v) is not None


def registry(data, sources=None):
    need(isinstance(data, dict) and data.get('schema') == 'kfa-parts-1', '部件schema无效')
    need(text(data.get('coordinates')), '缺少角色坐标约定')
    rows = data.get('parts')
    need(isinstance(rows, list) and rows, '部件表为空')
    indexed = {}
    for p in rows:
        need(isinstance(p, dict), '部件须为对象')
        pid = p.get('id')
        need(text(pid) and pid not in indexed, '部件ID为空或重复')
        indexed[pid] = p
        need(all(text(p.get(k)) for k in ['actor', 'name', 'features', 'limits']), '缺部件身份/特征/限制')
        need(isinstance(p.get('roles'), list) and p['roles'] and all(text(r) for r in p['roles']), '缺部件机能分类')
        need('parent' in p and (p['parent'] is None or text(p['parent'])), 'parent无效')
        refs = p.get('geometry')
        need(isinstance(refs, list) and refs, '缺原几何引用')
        for ref in refs:
            need(isinstance(ref, dict), '几何引用无效')
            source = ref.get('source')
            need(text(source) and source.startswith('source:') and sha(ref.get('source_sha256')),
                 '缺原始来源哈希')
            if sources is not None:
                need(source in sources and sources[source] == ref['source_sha256'], '部件源引用已过期或不存在')
            need(text(ref.get('object')) and ref.get('kind') in ['object', 'vertices', 'faces'], '几何定位无效')
            if ref['kind'] != 'object':
                ids = ref.get('indices')
                need(isinstance(ids, list) and ids and all(type(i) is int and i >= 0 for i in ids)
                     and len(ids) == len(set(ids)) and sha(ref.get('topology_sha256')), '区域索引或拓扑签名无效')
        caps = p.get('capabilities')
        need(isinstance(caps, list), '缺能力列表（装饰可为空）')
        seen = set()
        for c in caps:
            need(isinstance(c, dict), '能力须为对象')
            cid = c.get('id')
            need(text(cid) and cid not in seen, '能力ID为空或重复')
            seen.add(cid)
            need(text(c.get('description')) and text(c.get('evidence')) and
                 c.get('basis') in ['visible', 'user', 'inference'] and type(c.get('confirmed')) is bool,
                 '能力缺描述/来源/确认状态')
            need(c['basis'] != 'inference' or not c['confirmed'], '推测不能冒充已确认能力')
    for pid, part in indexed.items():
        parent, visited = part['parent'], {pid}
        while parent is not None:
            need(parent in indexed and parent not in visited, '部件父级未知或成环')
            need(indexed[parent]['actor'] == part['actor'], '部件父级属于其他角色')
            visited.add(parent)
            parent = indexed[parent]['parent']
    return indexed


def action_uses(actions, parts):
    indexed = registry(parts)
    used = set()
    for a in actions:
        uses = a.get('part_uses')
        need(isinstance(uses, list) and uses, '动作缺part_uses')
        for use in uses:
            need(isinstance(use, dict), '动作部件引用无效')
            pid = use.get('part_ref')
            need(isinstance(pid, str) and pid in indexed, '动作引用未知部件')
            p = indexed[pid]
            need(p['actor'] == a.get('actor'), '动作部件不属于该角色')
            cap = next((c for c in p['capabilities'] if c['id'] == use.get('capability_ref')), None)
            need(cap is not None and cap['confirmed'] and cap['basis'] != 'inference', '动作引用未知或未确认机能')
            used.add(pid)
    return used


def bindings(data, parts, parts_hash, used):
    indexed = registry(parts)
    need(isinstance(data, dict) and data.get('schema') == 'kfa-part-bindings-1' and
         data.get('parts_sha256') == parts_hash, '控制映射缺失或注册表已过期')
    rows = data.get('bindings')
    need(isinstance(rows, list), '缺控制映射列表')
    seen = set()
    for b in rows:
        need(isinstance(b, dict), '控制映射须为对象')
        pid = b.get('part_ref')
        need(isinstance(pid, str) and pid in indexed and pid not in seen, '控制映射部件未知或重复')
        seen.add(pid)
        mode, controls = b.get('mode'), b.get('controls')
        need(mode in ['reuse', 'rigid', 'deform', 'material', 'light', 'static'] and text(b.get('reason')), '控制方式/理由无效')
        need(isinstance(controls, list) and all(text(c) for c in controls), '控制路径列表无效')
        need(mode == 'static' or bool(controls), '可动部件缺真实控制路径')
        need(pid not in used or mode != 'static', '动作使用的部件不能只有静态映射')
    need(seen == set(indexed), '部件缺控制处理方式')


def require_contact_part(action, actual_object_name, parts):
    """Bind a measured whole-object contact to the action's declared semantic part.

    The caller supplies an actually measured contact object. Partial-mesh region
    contacts need an explicit region consumer, rather than guessing here.
    """
    indexed = registry(parts)
    matches = [p['id'] for p in indexed.values() for g in p['geometry']
               if g.get('kind') == 'object' and g.get('object') == actual_object_name]
    need(len(matches) == 1, '接触对象缺唯一整对象部件映射：' + actual_object_name)
    used = {u['part_ref'] for u in action.get('part_uses', [])}
    need(matches[0] in used, '实际接触对象未由本动作声明的部件执行：' + actual_object_name)
    return {'action_ref': action['id'], 'object': actual_object_name, 'part_ref': matches[0]}
