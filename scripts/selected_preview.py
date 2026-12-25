"""Selected dynamic clips plus every shot's first frame; no full-preview claim."""
import math,json
from poster_frame import png_size

MODE='selected-clips-first-frames-v1'

def validate_manifest(data, shots, spec, hashes, paths):
    if data.get('schema')!='kfa-selected-preview-1':raise ValueError('selected preview schema missing')
    if data.get('scene_sha256')!=hashes['rig']:raise ValueError('selected preview source is stale')
    if data.get('preview_sha256')!=hashes.get('preview'):raise ValueError('selected preview video hash mismatch')
    firsts=data.get('first_frames',[])
    if [f.get('shot_id') for f in firsts]!=[s['id'] for s in shots]:raise ValueError('every shot needs exactly one first frame in shot order')
    keys=['preview','preview_evidence']
    reused=data.get('reused_source_sha256')
    changed=set()
    if reused:
        proof_key=data.get('equivalence_artifact')
        if proof_key not in hashes:raise ValueError('camera-only reuse proof missing')
        proof=json.loads(paths[proof_key].read_text())
        if proof.get('status')!='pass_saved_camera_only_equivalence' or proof.get('parent_scene_sha256')!=reused or proof.get('scene_sha256')!=hashes['rig'] or not proof.get('all_action_keys_equal') or not proof.get('other_cameras_equal'):
            raise ValueError('camera-only reuse is not proven')
        changed=set(proof['changed_cameras']);keys.append(proof_key)
    for row,shot in zip(firsts,shots):
        if row.get('frame')!=1+math.ceil(shot['start']*spec['fps']-1e-9) or row.get('camera_ref')!=shot['camera_ref']:
            raise ValueError('first frame/camera does not match shot '+shot['id'])
        key=row.get('image_artifact')
        source=row.get('source_scene_sha256')
        reusable=(source==reused and row['camera_ref'] not in changed)
        if key not in hashes or row.get('image_sha256')!=hashes[key] or not (source==hashes['rig'] or reusable):
            raise ValueError('first frame evidence is stale: '+shot['id'])
        w,h=png_size(paths[key])
        if w*spec['height']!=h*spec['width']:raise ValueError('first frame aspect ratio mismatch')
        keys.append(key)
    clips=data.get('clips',[]);ids=set();end=0.
    if not clips:raise ValueError('selected dynamic clips are missing')
    for row in clips:
        if row.get('id') in ids or not row.get('reason'):raise ValueError('selected clip id/reason invalid')
        ids.add(row['id'])
        if not 0<=row['start']<row['end']<=spec['duration']:raise ValueError('selected source window invalid')
        if reused and any(s['camera_ref'] in changed and max(s['start'],row['start'])<min(s['end'],row['end']) for s in shots):
            raise ValueError('changed camera intersects reused dynamic clip')
        if abs(row['montage_start']-end)>1e-6 or abs((row['montage_end']-end)-(row['end']-row['start']))>1e-6:
            raise ValueError('selected clip montage/source mapping invalid')
        end=row['montage_end']
    if abs(data.get('duration',0)-end)>1e-6:raise ValueError('selected preview duration mismatch')
    links = {shot['id']: shot for shot in shots if 'eyeline' in shot}
    declared = data.get('eyeline_clips', {})
    if not isinstance(declared, dict) or set(declared) != set(links):
        raise ValueError('角色主观镜头须登记实际视线片段')
    clips_by_id = {clip['id']: clip for clip in clips}
    for shot_id, shot in links.items():
        clip = clips_by_id.get(declared[shot_id], {})
        if not clip or clip['start'] > shot['start'] - .25 or clip['end'] < shot['end'] + .25:
            raise ValueError(f'{shot_id} 的视线片段须跨过主观镜头前后两个切点')
    return keys

def validate_review(review, data, hashes):
    firsts=review.get('first_frame_results',[])
    expected=data['first_frames']
    if [f.get('shot_id') for f in firsts]!=[f['shot_id'] for f in expected]:raise ValueError('first-frame design review incomplete')
    for row,source in zip(firsts,expected):
        if row.get('image_sha256')!=source['image_sha256']:raise ValueError('reviewed first frame is stale')
        if row.get('status')!='pass' or not row.get('method') or not row.get('finding'):raise ValueError('first-frame design review failed/incomplete')
        if not row.get('evidence') or any(k not in hashes for k in row['evidence']):raise ValueError('first-frame review report missing')
    clips=review.get('clip_results',[])
    if [c.get('clip_id') for c in clips]!=[c['id'] for c in data['clips']]:raise ValueError('selected clip review incomplete')
    for row,source in zip(clips,data['clips']):
        key=row.get('image_artifact')
        if key not in hashes or row.get('image_sha256')!=hashes[key]:raise ValueError('actual selected video sample missing/stale')
        if not source['montage_start']<=row.get('time',-1)<source['montage_end']:raise ValueError('selected video sample outside clip')
        for name in ('action','lighting','continuity','timing'):
            item=row.get(name,{})
            if item.get('status')!='pass' or not item.get('method') or not item.get('finding'):raise ValueError('selected clip '+name+' review incomplete')
            if not item.get('evidence') or any(k not in hashes for k in item['evidence']):raise ValueError('selected clip review report missing')
    expected_links = data.get('eyeline_clips', {})
    reviewed_links = review.get('eyeline_results', [])
    if len(reviewed_links) != len(expected_links) or {row.get('shot_id') for row in reviewed_links} != set(expected_links):
        raise ValueError('角色主观视角与反应未经实际核对')
    for row in reviewed_links:
        if (row.get('clip_id') != expected_links[row['shot_id']] or row.get('status') != 'pass'
                or not row.get('finding') or not row.get('evidence')
                or any(key not in hashes for key in row['evidence'])):
            raise ValueError(f"{row['shot_id']} 的视线衔接缺少实际看片证据")
