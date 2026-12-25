"""Preserve native rig dependencies while detaching Actions and adding a root.

No geometry edits, transform application, driver recreation or source-file save.
"""
def driver_signature(ob):
    data=ob.animation_data
    if data is None:return []
    return [(c.data_path,c.array_index,c.driver.type,c.driver.expression,
             [(v.name,v.type,[(getattr(t.id,'name',None),t.data_path,t.bone_target,t.transform_type,t.transform_space) for t in v.targets]) for v in c.driver.variables])
            for c in data.drivers]

def require_driver_signatures(objects,expected):
    for ob in objects:
        if driver_signature(ob)!=expected[ob.name]:
            raise ValueError('Native drivers changed/lost: '+ob.name)

def detach_old_action(ob):
    expected=driver_signature(ob)
    if ob.animation_data:ob.animation_data.action=None
    if driver_signature(ob)!=expected:raise ValueError('Detaching Action changed native drivers: '+ob.name)
    return {'object':ob.name,'preserved_drivers':len(expected)}

def require_world_matrices(objects,expected,tolerance=1e-6):
    for ob in objects:
        delta=max(abs(ob.matrix_world[i][j]-expected[ob.name][i][j]) for i in range(4) for j in range(4))
        if delta>tolerance:raise ValueError('Parenting changed original world transform: '+ob.name)

def parent_roots_preserving_world(objects,parent,view_layer):
    objects=list(objects)
    # Newly appended IDs may retain uninitialised/stale matrix_world values.
    view_layer.update()
    expected={o.name:o.matrix_world.copy() for o in objects}
    drivers={o.name:driver_signature(o) for o in objects}
    roots=[o for o in objects if o.parent is None]
    for ob in roots:
        ob.parent=parent;ob.matrix_world=expected[ob.name]
    view_layer.update()
    require_world_matrices(objects,expected)
    require_driver_signatures(objects,drivers)
    return {'roots':[o.name for o in roots],'objects':len(objects),'native_drivers':sum(len(v) for v in drivers.values()),'world_transforms_preserved':True}

def bind_populated_action(ob, action):
    """Call after curve creation; assigning an empty Action may leave no slot."""
    ob.animation_data_create();ob.animation_data.action=action
    if hasattr(action,'slots'):
        if len(action.slots)!=1:raise ValueError('Choose an explicit populated action slot: '+ob.name)
        ob.animation_data.action_slot=action.slots[0]
    require_action_slots([ob])

def require_action_slots(objects):
    for ob in objects:
        ad=ob.animation_data
        if ad and ad.action and hasattr(ad.action,'slots'):
            if not ad.action_slot:raise ValueError('Populated Action is not bound to a slot: '+ob.name)

def require_custom_property_ranges(objects, first_frame, last_frame, tolerance=1e-6):
    """Reject animated scalar ID-property values clamped by actual hard limits.
    Does not infer or modify character capabilities. The caller must repair a
    bad range from the approved native-control specification, then recheck.
    """
    import json,math
    checked=0
    for ob in objects:
        ad=ob.animation_data
        if not ad or not ad.action:continue
        for fc in ad.action.fcurves:
            path=fc.data_path
            if not (path.startswith('["') and path.endswith('"]')):continue
            key=json.loads(path[1:-1])
            if key not in ob or not isinstance(ob[key],(float,int)):continue
            ui=ob.id_properties_ui(key).as_dict();lo=ui.get('min',-math.inf);hi=ui.get('max',math.inf)
            for frame in range(first_frame,last_frame+1):
                v=fc.evaluate(frame)
                if not math.isfinite(v) or v<lo-tolerance or v>hi+tolerance:
                    raise ValueError('Animated property exceeds stored hard range: '+ob.name+path+' at '+str(frame))
            checked+=1
    return {'checked_scalar_property_curves':checked,'frames':[first_frame,last_frame],
            'scope':'Actual keyed values vs stored hard limits; evaluated native control and output QA remain required'}

from contextlib import contextmanager

@contextmanager
def explicit_diagnostic_camera(scene):
    """Suspend timeline camera cuts only for independent diagnostic renders."""
    original_camera = scene.camera
    marker_cameras = [(m, m.camera) for m in scene.timeline_markers]
    try:
        for marker, _ in marker_cameras:
            marker.camera = None
        yield
    finally:
        for marker, camera in marker_cameras:
            marker.camera = camera
        scene.camera = original_camera
