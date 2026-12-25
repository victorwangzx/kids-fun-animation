"""Saved locomotion evidence contract; does not infer visual naturalness."""
import math


def validate(report, scene_sha256, fps, windows):
    if report.get('scene_sha256') != scene_sha256:
        raise ValueError('locomotion evidence belongs to another saved scene')
    if report.get('status') != 'pass_numeric_saved_gait' or report.get('errors'):
        raise ValueError('saved locomotion check failed or incomplete')
    samples = report.get('samples', [])
    frames = [row.get('frame') for row in samples]
    expected = [f for window in windows for f in range(window['first'], window['last']+1)]
    if frames != expected or report.get('frames') != len(expected):
        raise ValueError('saved locomotion windows are not completely measured')
    visible = report.get('visible_steps')
    if not visible:
        raise ValueError('missing actual alternating lifts and travelled distance')
    for metrics in visible.values():
        numbers = list(metrics.get('peak_foot_clearance', {}).values())
        if len(numbers) != 2 or any(not isinstance(v, (int,float)) or not math.isfinite(v) or v<=0 for v in numbers):
            raise ValueError('both feet must actually lift during the measured walk')
        if not metrics.get('actual_path_length', 0)>0:
            raise ValueError('cycling limbs do not prove actual travel')
    return {'measured_frames': len(expected), 'fps': fps, 'visible_steps': visible,
            'scope': 'saved numerical trajectory only; original visual/weight QA remains required'}
