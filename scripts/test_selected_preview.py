import json,struct,tempfile,unittest
from pathlib import Path
from selected_preview import validate_manifest

class SelectedPreviewContract(unittest.TestCase):
 def test_short_clips_and_all_firsts_not_full_film(self):
  with tempfile.TemporaryDirectory() as temp:
   p=Path(temp)/'first.png';p.write_bytes(b'\x89PNG\r\n\x1a\n'+b'\x00\x00\x00\rIHDR'+struct.pack('>II',64,64)+bytes(9))
   shots=[{'id':'s1','start':0,'end':2.468,'camera_ref':'c1'},{'id':'s2','start':2.468,'end':10,'camera_ref':'c2'}]
   spec={'fps':24,'width':64,'height':64,'duration':10}
   hashes={'rig':'scene','preview':'video','preview_evidence':'manifest','f1':'one','f2':'two'};paths={'f1':p,'f2':p}
   firsts=[{'shot_id':'s1','frame':1,'camera_ref':'c1','image_artifact':'f1','image_sha256':'one','source_scene_sha256':'scene'},{'shot_id':'s2','frame':61,'camera_ref':'c2','image_artifact':'f2','image_sha256':'two','source_scene_sha256':'scene'}]
   data={'schema':'kfa-selected-preview-1','scene_sha256':'scene','preview_sha256':'video','duration':1,'clips':[{'id':'motion','start':3,'end':4,'montage_start':0,'montage_end':1,'reason':'changed action'}],'first_frames':firsts}
   self.assertIn('f2',validate_manifest(data,shots,spec,hashes,paths))
   data['first_frames']=firsts[:1]
   with self.assertRaises(ValueError):validate_manifest(data,shots,spec,hashes,paths)
   data['first_frames']=firsts;firsts[1]['frame']=60
   with self.assertRaises(ValueError):validate_manifest(data,shots,spec,hashes,paths)
   firsts[1]['frame']=61;data['clips'][0]['montage_end']=2
   with self.assertRaises(ValueError):validate_manifest(data,shots,spec,hashes,paths)

if __name__=='__main__':unittest.main()
