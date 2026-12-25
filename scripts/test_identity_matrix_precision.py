import unittest,copy
from blender_identity import compare_snapshots
class MatrixPrecisionTests(unittest.TestCase):
 def fixture(self):return {'schema':'kfa-blender-identity-1','collection':'test','objects':{'mesh':{'geometry':'g','materials':'m','uv':'u','colors':'c','hide_render':False,'matrix_world':[[1.,0.,0.,0.],[0.,1.,0.,0.],[0.,0.,1.,0.],[0.,0.,0.,1.]],'evaluated_neutral':{'vertices_world':[[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]],'faces':[[0,1,2]]}}}}
 def test_roundoff(self):
  a=self.fixture();b=copy.deepcopy(a);b['objects']['mesh']['matrix_world'][0][3]=1e-7;compare_snapshots(a,b)
 def test_real_transform_rejected(self):
  a=self.fixture();b=copy.deepcopy(a);b['objects']['mesh']['matrix_world'][0][3]=1e-4
  with self.assertRaises(ValueError):compare_snapshots(a,b)
 def test_material_still_strict(self):
  a=self.fixture();b=copy.deepcopy(a);b['objects']['mesh']['materials']='different'
  with self.assertRaises(ValueError):compare_snapshots(a,b)
 def test_surface_still_strict(self):
  a=self.fixture();b=copy.deepcopy(a);b['objects']['mesh']['evaluated_neutral']['vertices_world'][0][0]=1e-4
  with self.assertRaises(ValueError):compare_snapshots(a,b)
 def test_nonfinite_matrix_rejected(self):
  a=self.fixture();b=copy.deepcopy(a);b['objects']['mesh']['matrix_world'][3][3]=float('nan')
  with self.assertRaises(ValueError):compare_snapshots(a,b)
if __name__=='__main__':unittest.main()
