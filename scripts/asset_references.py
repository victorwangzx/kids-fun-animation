"""Check concrete asset-reference inputs before modeling; not an artistic QA pass."""
import hashlib,json
from datetime import date
from urllib.parse import urlparse
from pathlib import Path

def validate_asset_license(row, manifest_path):
    source = row.get('asset_source', {})
    origins = [r.get('origin', '') for r in row.get('references', [])]
    detected = (source.get('provider') in ['poly_haven', 'polyhaven'] or
                any(urlparse(str(u)).hostname in ['polyhaven.com', 'www.polyhaven.com']
                    for u in origins + [source.get('asset_url', '')]))
    if not detected:
        return
    if (source.get('provider') != 'poly_haven' or source.get('license') != 'CC0' or
            source.get('free') is not True or source.get('commercial_use_allowed') is not True):
        raise ValueError('Poly Haven requires verified free commercially usable CC0 asset')
    asset = urlparse(source.get('asset_url', ''))
    license_url = urlparse(source.get('license_url', ''))
    asset_type = source.get('asset_type', 'asset')
    asset_path_ok = asset_type == 'asset' and asset.path.startswith('/a/') and len(asset.path) > 3
    if asset_type == 'scene':
        # Official collections expose a complete scene rather than an /a/ model.
        slug = asset.path.rstrip('/').split('/')
        download = urlparse(source.get('scene_download_url', ''))
        asset_path_ok = (len(slug) == 3 and slug[1] == 'collections' and
                         slug[2] not in ['', '.', '..'] and not asset.query and
                         download.scheme == 'https' and download.hostname == 'dl.polyhaven.org' and
                         download.path == '/file/ph-assets/Scenes/' + slug[2] + '.zip' and
                         not download.query and not download.fragment)
    if not (asset.scheme == 'https' and asset.hostname == 'polyhaven.com' and
            asset_path_ok and license_url.scheme == 'https' and
            license_url.hostname == 'polyhaven.com' and license_url.path.rstrip('/') == '/license'):
        raise ValueError('Poly Haven requires specific official asset/scene and license URLs')
    try:
        date.fromisoformat(source.get('checked_at', ''))
    except (ValueError, TypeError):
        raise ValueError('Poly Haven requires actual license verification date')
    evidence = source.get('license_evidence')
    if not isinstance(evidence, list) or not evidence:
        raise ValueError('Poly Haven license evidence missing')
    for item in evidence:
        p = Path(item.get('path', ''))
        if not p.is_absolute():
            p = Path(manifest_path).parent / p
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != item.get('sha256'):
            raise ValueError('Poly Haven license evidence missing or changed')

def validate_references(manifest_path, required_assets=None, require_part_physics=False):
    path=Path(manifest_path);data=json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema')!='kfa-asset-references-1':raise ValueError('Unsupported asset reference manifest')
    rows=data.get('assets',[])
    if not rows:raise ValueError('Modeling needs concrete inspected asset references')
    physics = None
    if require_part_physics or data.get('part_physics_mode') is not None or data.get('part_physics') is not None:
        from part_physics import load_checked
        if data.get('part_physics_mode') != 'part-physics-v1':raise ValueError('Character modeling requires pre-model part physics analysis')
        link=data.get('part_physics',{})
        if not isinstance(link,dict) or not link.get('path') or not link.get('sha256'):raise ValueError('Missing part physics handoff path/hash')
        pp=Path(link['path'])
        if not pp.is_absolute():pp=path.parent/pp
        physics=load_checked(pp,link['sha256'],ready=True)
    seen=set()
    for row in rows:
        key=row.get('id')
        if not key or key in seen:raise ValueError('Missing/duplicate asset reference ID')
        seen.add(key)
        if physics is not None:
            ids=row.get('part_refs')
            if not isinstance(ids,list) or not ids or not all(isinstance(pid,str) and pid in physics for pid in ids):raise ValueError('Asset lacks valid analyzed part references: '+key)
        validate_asset_license(row, path)
        refs=row.get('references',[])
        if not refs or not row.get('observed_shape') or not row.get('modeling_plan'):
            raise ValueError('Missing observed shape or reference-based modeling plan: '+key)
        for ref in refs:
            source=Path(ref.get('path',''))
            if not source.is_absolute():source=path.parent/source
            if not source.is_file():raise ValueError('Concrete reference file missing: '+key)
            if hashlib.sha256(source.read_bytes()).hexdigest()!=ref.get('sha256'):raise ValueError('Reference changed: '+key)
            if ref.get('inspected') is not True or not ref.get('origin'):raise ValueError('Reference must be actually inspected and traceable: '+key)
    if required_assets and not set(required_assets)<=seen:raise ValueError('Required asset lacks researched reference')
    result={'assets':sorted(seen),'status':'reference_inputs_verified','scope':'Source integrity and declared inspection only; actual reference interpretation and final geometry still require QA.'}
    if physics is not None:result['part_physics']={'sha256':link['sha256'],'parts':sorted(physics)}
    return result

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('manifest');args=parser.parse_args()
    print(json.dumps(validate_references(args.manifest),ensure_ascii=False,indent=2))
