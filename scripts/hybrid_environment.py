"""Validate hybrid environment roles. Numeric/source checks do not grant visual QA."""
import hashlib,json
from pathlib import Path

def validate_sequence_mapping(layout, *, frame_start, frame_offset, frame_duration, first_number, fps):
    """Check the native compositor's numbered-file consumption, not just file existence.

    Mapping is verified against actual Blender 4.5 compositor renders at a cut
    boundary and the last frame. Callers using another consumer must calibrate it.
    """
    sequence={r['frame']:r for r in layout['frame_sequence']}
    cuts=layout['shots'];total=round(cuts[-1]['end']*fps)
    for frame in range(1,total+1):
        index=frame-frame_start+frame_offset
        if not 0<=index<frame_duration:raise ValueError('Matte consumer is outside sequence duration at frame '+str(frame))
        requested=first_number+index+1
        row=sequence.get(requested)
        expected=next(c['camera_ref'] for c in reversed(cuts) if c['start']<=(frame-1)/fps)
        if row is None or not Path(row['path']).is_file():raise ValueError('Matte consumer requests missing file at frame '+str(frame))
        if row['camera_ref']!=expected:raise ValueError('Matte camera changes at wrong frame '+str(frame))
    return {'frames_checked':total,'first_number':first_number,'frame_start':frame_start,'frame_offset':frame_offset,'scope':'Native compositor sequence indexing; actual rendered boundary comparison is separate evidence'}

def validate_layout(layout, inventory=None):
    if layout.get('schema')!='kfa-hybrid-environment-1' or layout.get('layout_mode')!='hybrid-matte-v1':
        raise ValueError('Unsupported hybrid environment layout')
    roles=layout.get('roles',[])
    if not isinstance(roles,list) or not roles:raise ValueError('Hybrid environment lacks roles')
    ids=set();interactive=0;plates=0
    for row in roles:
        key=row.get('id');kind=row.get('representation')
        if not isinstance(key,str) or not key or key in ids:raise ValueError('Environment role ID missing/duplicated')
        ids.add(key)
        if kind not in ['mesh3d','image_plane','compositor_plate']:raise ValueError('Unknown environment representation: '+str(kind))
        if type(row.get('interactive')) is not bool:raise ValueError('Role must declare actual interaction')
        if row['interactive']:
            interactive+=1
            if kind!='mesh3d':raise ValueError('Interactive/contact/occlusion prop cannot be replaced by a matte: '+key)
        if kind!='mesh3d':
            plates+=1
            if not row.get('camera_ref') or not row.get('image_path'):raise ValueError('Matte lacks image/camera binding: '+key)
    if not interactive or not plates:raise ValueError('Hybrid environment needs both real contact geometry and matte roles')
    required=layout.get('required_interactive_objects',[])
    declared={r.get('object') for r in roles if r['interactive'] and r['representation']=='mesh3d'}
    if required and (not isinstance(required,list) or not set(required)<=declared):
        raise ValueError('A required animation/contact prop is absent from real geometry roles')
    cuts=layout.get('shots',[]);needed={s['camera_ref'] for s in cuts};available={r['camera_ref'] for r in roles if r['representation']!='mesh3d'}
    if not cuts or not needed<=available:raise ValueError('Matte does not cover the actual film cameras')
    if inventory is not None:
        actual=inventory.get('objects',{})
        for row in roles:
            if row['representation']=='mesh3d':
                item=actual.get(row.get('object'))
                if not item or item.get('type')!='MESH' or item.get('vertices',0)<3 or item.get('faces',0)<1:
                    raise ValueError('Real prop geometry is missing: '+row['id'])
                if row['interactive'] and item.get('is_image_plate'):
                    raise ValueError('Declared 3D prop is actually an image-only plate: '+row['id'])
        if inventory.get('background_visible_count')!=0:raise ValueError('Matte workflow is still rendering its replaced background geometry')
        if not inventory.get('matte_consumer_present'):raise ValueError('No actual matte image consumer in the scene')
        if layout.get('linear_depth_compositing') and not inventory.get('depth_compositor_present'):
            raise ValueError('Layered camera matte lacks its actual depth occlusion consumer')
    return {'interactive_roles':interactive,'matte_roles':plates,'film_cameras':len(needed),'scope':'roles/source/consumer checks only; perspective, edges, light, contact and actual image remain visual QA'}

def audit_blender(layout_path):
    import bpy
    layout_path=Path(layout_path);layout=json.loads(layout_path.read_text(encoding='utf-8'));validate_layout(layout)
    objects={}
    for row in layout['roles']:
        if row['representation']!='mesh3d':continue
        o=bpy.data.objects.get(row.get('object'))
        if o is None:continue
        isplate=o.get('environment_representation') in ['image_plane','compositor_plate']
        objects[o.name]={'type':o.type,'vertices':len(o.data.vertices) if o.type=='MESH' else 0,'faces':len(o.data.polygons) if o.type=='MESH' else 0,'is_image_plate':bool(isplate)}
    scene=bpy.context.scene;nodes=list(scene.node_tree.nodes) if scene.use_nodes else []
    actual_images=[n for n in nodes if n.bl_idname=='CompositorNodeImage' and n.image is not None]
    consumer=bool(actual_images) or any(o.get('environment_representation')=='image_plane' for o in scene.objects)
    first=layout.get('sequence_first_path')
    if first and not any(Path(bpy.path.abspath(n.image.filepath)).resolve()==Path(first).resolve() for n in actual_images):
        raise ValueError('The actual compositor is not consuming the declared camera sequence')
    sequence_audit=None
    if first:
        import re
        node=next(n for n in actual_images if Path(bpy.path.abspath(n.image.filepath)).resolve()==Path(first).resolve())
        number=int(re.search(r'(\d+)(?=\.[^.]+$)',Path(first).name).group(1))
        user=node.image_user if hasattr(node,'image_user') else node
        sequence_audit=validate_sequence_mapping(layout,frame_start=user.frame_start,frame_offset=user.frame_offset,frame_duration=user.frame_duration,first_number=number,fps=scene.render.fps/scene.render.fps_base)
    file_cache={}
    for frame in layout.get('frame_sequence',[]):
        path=Path(frame['path'])
        if not path.is_file():raise ValueError('Matte sequence frame missing: '+str(path))
        stat=path.stat();key=(stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns)
        if key not in file_cache:file_cache[key]=hashlib.sha256(path.read_bytes()).hexdigest()
        if file_cache[key]!=frame['sha256']:raise ValueError('Matte sequence frame changed: '+str(path))
    depth=any(n.bl_idname=='CompositorNodeMath' and n.operation=='LESS_THAN' and all(i.is_linked for i in n.inputs[:2]) for n in nodes)
    visible=sum(not bpy.data.objects[n].hide_render for n in layout.get('background_hidden_objects',[]) if n in bpy.data.objects)
    for p in layout.get('plates',[]):
        path=Path(p['path'])
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=p['sha256']:raise ValueError('Camera matte missing/changed: '+str(path))
    out={'schema':'kfa-hybrid-environment-audit-1','objects':objects,'background_visible_count':visible,'matte_consumer_present':consumer,'depth_compositor_present':depth,'scene_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'layout_sha256':hashlib.sha256(layout_path.read_bytes()).hexdigest()}
    out['validation']=validate_layout(layout,out)
    out['sequence_mapping']=sequence_audit
    return out
