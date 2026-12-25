"""Require explicit, linked SoftBody collision collections before coupled simulation."""
def require_explicit_soft_collision_scopes(scene, forbidden_objects=()):
 linked={scene.collection,*scene.collection.children_recursive};forbidden=set(forbidden_objects);rows=[]
 for ob in scene.objects:
  for mod in ob.modifiers:
   if mod.type!='SOFT_BODY':continue
   group=mod.settings.collision_collection
   if group is None:raise RuntimeError(('SOFT_COLLISION_SCOPE_MISSING',ob.name,mod.name,'Global scene collisions can include geometry driven by this same SoftBody'))
   if group not in linked:raise RuntimeError(('SOFT_COLLISION_SCOPE_NOT_LINKED',ob.name,group.name))
   actual=list(group.all_objects);bad=[o.name for o in actual if o in forbidden]
   if bad:raise RuntimeError(('SOFT_COLLISION_SCOPE_FEEDBACK_TARGET',ob.name,group.name,bad))
   rows.append(dict(object=ob.name,modifier=mod.name,collision_collection=group.name,collection_linked_in_scene=True,actual_collection_objects=[o.name for o in actual]))
 return rows
