#!/usr/bin/env python3
"""Run inside background Blender; collect current character rest state, never reset it."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys


def sig(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode()).hexdigest()


def value(v):
    if isinstance(v, (str, int, bool)) or v is None:
        return v
    if isinstance(v, float):
        return round(v, 7)
    try:
        return [value(x) for x in v]
    except TypeError:
        return str(v)


def compare_snapshots(before, after, tolerance=1e-6):
    """Compare original data AND evaluated same-pose surfaces, never claim visual pass."""
    if not isinstance(tolerance, (int, float)) or not math.isfinite(tolerance) or not 0 < tolerance <= 1e-5:
        raise ValueError('Invalid identity tolerance')
    if before.get('schema') != 'kfa-blender-identity-1' or after.get('schema') != before['schema']:
        raise ValueError('Identity snapshot schema mismatch')
    if before.get('collection') != after.get('collection'):
        raise ValueError('Character collection changed')
    a, b = before.get('objects', {}), after.get('objects', {})
    if not a or a.keys() != b.keys():
        raise ValueError('Character object set changed')
    maximum = 0.0
    for name in a:
        base_a = {k: v for k, v in a[name].items() if k not in ('evaluated_neutral', 'matrix_world')}
        base_b = {k: v for k, v in b[name].items() if k not in ('evaluated_neutral', 'matrix_world')}
        if base_a != base_b:
            raise ValueError('Base geometry/material/transform changed: ' + name)
        ma, mb = a[name].get('matrix_world'), b[name].get('matrix_world')
        if ma is not None or mb is not None:
            if not (isinstance(ma, list) and isinstance(mb, list) and len(ma) == len(mb) == 4
                    and all(isinstance(row, list) and len(row) == 4 for row in ma + mb)):
                raise ValueError('Invalid identity world matrix: ' + name)
            if not all(isinstance(x, (int, float)) and math.isfinite(x) for matrix in (ma, mb) for row in matrix for x in row):
                raise ValueError('Invalid identity world matrix: ' + name)
            matrix_delta = max(abs(ma[i][j] - mb[i][j]) for i in range(4) for j in range(4))
            if not math.isfinite(matrix_delta) or matrix_delta > tolerance:
                raise ValueError('World transform changed beyond identity tolerance: ' + name)
        ea, eb = a[name].get('evaluated_neutral'), b[name].get('evaluated_neutral')
        if not ea or not eb:
            raise ValueError('Missing evaluated neutral surface: ' + name)
        va, vb = ea.get('vertices_world', []), eb.get('vertices_world', [])
        if not va or len(va) != len(vb) or ea.get('faces') != eb.get('faces'):
            raise ValueError('Evaluated neutral topology changed: ' + name)
        for pa, pb in zip(va, vb):
            if len(pa) != 3 or len(pb) != 3 or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in pa + pb):
                raise ValueError('Invalid evaluated coordinates: ' + name)
            delta = math.sqrt(sum((x - y) ** 2 for x, y in zip(pa, pb)))
            maximum = max(maximum, delta)
    if maximum > tolerance:
        raise ValueError(f'Evaluated neutral shape changed: max delta {maximum} > {tolerance}')
    return {'base_identity_equal': True, 'evaluated_surface_equal_within_tolerance': True,
            'maximum_delta_world_units': maximum, 'tolerance': tolerance, 'visual_qa': 'pending'}


def snapshot(collection_name):
    import bpy
    coll = bpy.data.collections.get(collection_name)
    if coll is None:
        raise ValueError('角色collection不存在：' + collection_name)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    objects = {}
    for obj in sorted(coll.all_objects, key=lambda x: x.name):
        if obj.type in {'ARMATURE', 'EMPTY'}:
            if obj.instance_type != 'NONE':
                raise ValueError('实例对象需要先构建专用身份适配器：' + obj.name)
            continue
        if obj.type != 'MESH':
            raise ValueError('不支持的角色对象类型（不可静默忽略）：' + obj.name + '/' + obj.type)
        mesh = obj.data
        materials = []
        for slot in obj.material_slots:
            m = slot.material
            if not m:
                materials.append(None)
                continue
            nodes, links = [], []
            if m.use_nodes and m.node_tree:
                for n in sorted(m.node_tree.nodes, key=lambda n: n.name):
                    row = {'name': n.name, 'type': n.bl_idname,
                           'inputs': [(s.name, value(s.default_value)) for s in n.inputs if hasattr(s, 'default_value')]}
                    if n.type == 'GROUP':
                        raise ValueError('嵌套材质组需要深度签名适配器：' + m.name)
                    if n.type == 'TEX_IMAGE':
                        image = n.image
                        if image:
                            filename = Path(bpy.path.abspath(image.filepath))
                            packed = getattr(image, 'packed_file', None)
                            if packed:
                                image_hash = hashlib.sha256(bytes(packed.data)).hexdigest()
                            elif filename.is_file():
                                image_hash = hashlib.sha256(filename.read_bytes()).hexdigest()
                            else:
                                # Generated images may have no file: hash the actual pixel values.
                                image_hash = sig(value(image.pixels[:]))
                            row['image'] = {'name': image.name, 'sha256': image_hash,
                                            'colorspace': image.colorspace_settings.name}
                    # Common shader enums affect appearance without changing sockets.
                    for attr in ['operation', 'blend_type', 'distribution', 'interpolation',
                                 'extension', 'projection', 'vector_type']:
                        if hasattr(n, attr):
                            row[attr] = value(getattr(n, attr))
                    nodes.append(row)
                links = sorted((l.from_node.name, l.from_socket.identifier,
                                l.to_node.name, l.to_socket.identifier) for l in m.node_tree.links)
            materials.append({'name': m.name, 'use_nodes': m.use_nodes,
                              'diffuse_color': value(m.diffuse_color), 'nodes': nodes, 'links': links})
        color_attrs = []
        for attr in mesh.color_attributes:
            color_attrs.append({'name': attr.name, 'domain': attr.domain, 'type': attr.data_type,
                                'data': [value(c.color) for c in attr.data]})
        evaluated = obj.evaluated_get(graph)
        evaluated_mesh = evaluated.to_mesh()
        try:
            surface = {
                'vertices_world': [value(evaluated.matrix_world @ v.co) for v in evaluated_mesh.vertices],
                'faces': [list(p.vertices) for p in evaluated_mesh.polygons],
            }
        finally:
            evaluated.to_mesh_clear()
        objects[obj.name] = {
            'geometry': sig({'vertices': [value(v.co) for v in mesh.vertices],
                             'edges': [list(e.vertices) for e in mesh.edges],
                             'faces': [(list(p.vertices), p.material_index, p.use_smooth) for p in mesh.polygons]}),
            'matrix_world': value(obj.matrix_world),
            'uv': sig([(uv.name, [value(x.uv) for x in uv.data]) for uv in mesh.uv_layers]),
            'colors': sig(color_attrs), 'materials': sig(materials),
            'hide_render': obj.hide_render,
            'evaluated_neutral': surface,
        }
    if not objects:
        raise ValueError('角色范围没有网格对象')
    return {'schema': 'kfa-blender-identity-1', 'collection': collection_name, 'objects': objects}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--collection', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot(args.collection), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('KFA_IDENTITY_SNAPSHOT ' + str(out))


if __name__ == '__main__':
    main()
