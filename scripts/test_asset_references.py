import hashlib,json,tempfile,unittest
from pathlib import Path
from asset_references import validate_references, validate_asset_license

class ReferenceTests(unittest.TestCase):
 def test_reference_integrity_and_missing_inputs(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);ref=root/'photo';ref.write_bytes(b'real fixture bytes');manifest=root/'references.json'
   row={'id':'leaf','observed_shape':['fan with asymmetric lobes'],'modeling_plan':'trace source contour','references':[{'path':'photo','sha256':hashlib.sha256(ref.read_bytes()).hexdigest(),'inspected':True,'origin':'fixture'}]}
   def save(assets):manifest.write_text(json.dumps({'schema':'kfa-asset-references-1','assets':assets}))
   save([])
   with self.assertRaises(ValueError):validate_references(manifest,['leaf'])
   save([row]);self.assertEqual(validate_references(manifest,['leaf'])['assets'],['leaf'])
   ref.write_bytes(b'changed')
   with self.assertRaises(ValueError):validate_references(manifest,['leaf'])
   ref.write_bytes(b'real fixture bytes');row['references'][0]['inspected']=False;save([row])
   with self.assertRaises(ValueError):validate_references(manifest,['leaf'])

class LicenseTests(unittest.TestCase):
 def test_polyhaven_requires_free_commercial_license_and_matching_evidence(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);e=root/'license.md';e.write_text('SYNTHETIC license evidence for test only')
   source={'provider':'poly_haven','asset_url':'https://polyhaven.com/a/test_asset',
    'license_url':'https://polyhaven.com/license','license':'CC0','free':True,
    'commercial_use_allowed':True,'checked_at':'2026-11-23',
    'license_evidence':[{'path':'license.md','sha256':hashlib.sha256(e.read_bytes()).hexdigest()}]}
   row={'asset_source':source}
   validate_asset_license(row,root/'manifest.json')
   for key,value in [('free',False),('commercial_use_allowed',False),('license','CC-BY-NC'),('license_evidence',[])]:
    original=source[key];source[key]=value
    with self.subTest(key=key),self.assertRaises(ValueError):validate_asset_license(row,root/'manifest.json')
    source[key]=original
   e.write_text('changed evidence')
   with self.assertRaisesRegex(ValueError,'changed'):validate_asset_license(row,root/'manifest.json')
 def test_official_origin_cannot_bypass_license_by_omitting_source(self):
  with self.assertRaises(ValueError):
   validate_asset_license({'references':[{'origin':'https://polyhaven.com/a/test_asset'}]},Path('/tmp/manifest.json'))

if __name__=='__main__':unittest.main()
