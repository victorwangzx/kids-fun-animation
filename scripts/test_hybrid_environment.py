import unittest
from hybrid_environment import validate_layout
class HybridTests(unittest.TestCase):
 def base(self):
  return {'schema':'kfa-hybrid-environment-1','layout_mode':'hybrid-matte-v1','roles':[{'id':'bench','object':'Bench','representation':'mesh3d','interactive':True},{'id':'wall','representation':'compositor_plate','interactive':False,'camera_ref':'c1','image_path':'wall.exr'}],'shots':[{'camera_ref':'c1'}],'linear_depth_compositing':True}
 def inventory(self):return {'objects':{'Bench':{'type':'MESH','vertices':8,'faces':6,'is_image_plate':False}},'background_visible_count':0,'matte_consumer_present':True,'depth_compositor_present':True}
 def test_mixed_scene(self):validate_layout(self.base(),self.inventory())
 def test_reject_interactive_matte(self):
  d=self.base();d['roles'][0].update(representation='image_plane',camera_ref='c1',image_path='bench.png')
  with self.assertRaisesRegex(ValueError,'Interactive'):validate_layout(d)
 def test_reject_disguised_prop(self):
  i=self.inventory();i['objects']['Bench']['is_image_plate']=True
  with self.assertRaisesRegex(ValueError,'actually an image'):validate_layout(self.base(),i)
 def test_reject_missing_angle(self):
  d=self.base();d['shots'].append({'camera_ref':'c2'})
  with self.assertRaisesRegex(ValueError,'cameras'):validate_layout(d)
 def test_reject_missing_depth_consumer(self):
  i=self.inventory();i['depth_compositor_present']=False
  with self.assertRaisesRegex(ValueError,'depth'):validate_layout(self.base(),i)
 def test_reject_omitted_animated_leaf(self):
  d=self.base();d['required_interactive_objects']=['AnimatedLeaf']
  with self.assertRaisesRegex(ValueError,'required animation'):validate_layout(d,self.inventory())
if __name__=='__main__':unittest.main()
