"""Check travel-speed hierarchy from measured saved-scene positions, never clip playback multipliers."""
import argparse,json,math
from pathlib import Path

def check_motion_speed(measured,spec):
    fps=float(measured['fps']);pts={int(r['frame']):r['position'] for r in measured['frames']};result=[]
    if fps<=0:raise ValueError('INVALID_MEASURED_FPS')
    for phase in spec['phases']:
        a,b=int(phase['start']),int(phase['end'])
        if b<=a or any(f not in pts for f in range(a,b+1)):raise ValueError('MISSING_MEASURED_PHASE_FRAMES')
        dist=sum(math.hypot(pts[f][0]-pts[f-1][0],pts[f][1]-pts[f-1][1]) for f in range(a+1,b+1))
        speed=dist/((b-a)/fps)
        result.append({'id':phase['id'],'start':a,'end':b,'distance':dist,'duration':(b-a)/fps,'mean_speed':speed})
    if len(spec['min_adjacent_ratios'])!=len(result)-1:raise ValueError('INVALID_SPEED_RATIO_SPEC')
    ratios=[]
    for i,minimum in enumerate(spec['min_adjacent_ratios']):
        previous=result[i]['mean_speed'];current=result[i+1]['mean_speed']
        if previous<=0:raise ValueError('NO_TRAVEL_IN_MOVING_PHASE')
        ratio=current/previous;ratios.append(ratio)
        if ratio<float(minimum):raise ValueError(f"TRAVEL_SPEED_GAP_TOO_SMALL:{result[i]['id']}->{result[i+1]['id']}:{ratio:.6f}<{minimum}")
    return {'status':'pass','phases':result,'adjacent_ratios':ratios,'scope':'world XY travel; does not establish visible speed or no foot slip'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--measure',required=True);p.add_argument('--spec',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    m=json.loads(Path(a.measure).read_text());s=json.loads(Path(a.spec).read_text())
    try:r=check_motion_speed(m,s)
    except ValueError as e:r={'status':'fail','reason':str(e)}
    r['measurement_path']=str(Path(a.measure).resolve());r['spec_path']=str(Path(a.spec).resolve());r['scene_sha256']=m.get('scene',{}).get('sha256')
    Path(a.out).write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps(r,ensure_ascii=False));raise SystemExit(0 if r['status']=='pass' else 1)
