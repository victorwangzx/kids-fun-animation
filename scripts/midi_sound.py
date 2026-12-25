#!/usr/bin/env python3
"""Original event-list MIDI + local additive WAV; stdlib, no soundfont required."""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import wave

SR = 48000
KINDS = {'mallet': (0, 12), 'bass': (1, 80), 'bleep': (2, 80), 'tick': (3, 115)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def validate(plan):
    duration = plan.get('duration')
    require(finite(duration) and duration > 0, 'duration must be positive')
    events = plan.get('events')
    require(isinstance(events, list) and events, 'events must be nonempty')
    cues = {}
    if plan.get('schema') is not None or 'cues' in plan:
        require(plan.get('schema') == 'kfa-midi-cues-1', 'unknown MIDI cue schema')
        rows = plan.get('cues')
        require(isinstance(rows, list) and rows, 'cues must be nonempty')
        for c in rows:
            require(isinstance(c, dict), 'cue must be an object')
            require(all(isinstance(c.get(k), str) and c[k].strip() for k in
                        ['id', 'action_ref', 'event', 'purpose', 'evidence_artifact']), 'cue missing event/source')
            require(c['id'] not in cues, 'duplicate cue id')
            require(finite(c.get('time')) and 0 <= c['time'] < duration, 'cue outside timeline')
            require(c.get('importance') in ['rhythm', 'accent'], 'cue importance must be rhythm/accent')
            cues[c['id']] = c
    used_cues = set()
    spans = {}
    for e in events:
        require(isinstance(e, dict), 'event must be an object')
        for k in ['time', 'duration', 'gain', 'pan']:
            require(finite(e.get(k)), 'invalid numeric field: ' + k)
        require(0 <= e['time'] < e['time'] + e['duration'] <= duration, 'event outside timeline')
        require(round(e['duration'] * 960) >= 1 and round((e['time'] + e['duration']) * 960) > round(e['time'] * 960), 'note below MIDI resolution')
        require(type(e.get('note')) is int and 0 <= e['note'] <= 127, 'invalid MIDI note')
        require(isinstance(e.get('kind'), str) and e['kind'] in KINDS, 'unknown timbre')
        require(0 < e['gain'] <= 1 and -1 <= e['pan'] <= 1, 'invalid gain or pan')
        if cues:
            ref = e.get('cue_ref')
            require(isinstance(ref, str) and ref in cues, 'note references unknown cue')
            offset = e.get('offset', 0)
            require(finite(offset) and offset >= 0, 'cue offset must be nonnegative')
            require(abs(e['time'] - (cues[ref]['time'] + offset)) <= 1/960, 'note time differs from cue anchor')
            if 'action_ref' in e:
                require(e['action_ref'] == cues[ref]['action_ref'], 'note action differs from cue action')
            used_cues.add(ref)
        else:
            require('cue_ref' not in e, 'note cue_ref requires cue schema')
        spans.setdefault((e['kind'], e['note']), []).append((e['time'], e['time'] + e['duration']))
    require(not cues or used_cues == set(cues), "cue has no rendered note")
    for ranges in spans.values():
        ranges.sort()
        require(all(round(a[1] * 960) <= round(b[0] * 960) for a, b in zip(ranges, ranges[1:])), 'same MIDI note overlaps')
    return duration, events


def vl(n):
    result = [n & 127]
    n >>= 7
    while n:
        result.insert(0, (n & 127) | 128)
        n >>= 7
    return bytes(result)


def track(items, end):
    # Same-tick note-off precedes note-on, including retriggered notes.
    items = sorted(items, key=lambda x: (x[0], (x[1][0] & 0xf0) == 0x90))
    data, previous = bytearray(), 0
    for tick, msg in items:
        data.extend(vl(tick - previous) + msg)
        previous = tick
    data.extend(vl(end - previous) + b'\xff\x2f\x00')
    return b'MTrk' + struct.pack('>I', len(data)) + data


def midi_bytes(duration, events):
    end = round(duration * 960)
    tracks = [track([(0, b'\xff\x51\x03\x07\xa1\x20')], end)]
    for kind, (channel, program) in KINDS.items():
        items = [(0, bytes([0xc0 + channel, program]))]
        for e in events:
            if e['kind'] == kind:
                velocity = max(1, min(127, round(e['gain'] * 127)))
                items += [(round(e['time'] * 960), bytes([0x90 + channel, e['note'], velocity])),
                          (round((e['time'] + e['duration']) * 960), bytes([0x80 + channel, e['note'], 0]))]
        tracks.append(track(items, end))
    return b'MThd' + struct.pack('>IHHH', 6, 1, len(tracks), 480) + b''.join(tracks)


def synthesize(duration, events):
    count = round(duration * SR)
    mix = array('d', [0]) * (count * 2)
    for e in events:
        start, stop = round(e['time'] * SR), min(count, round((e['time'] + e['duration']) * SR))
        f, d = 440 * 2 ** ((e['note'] - 69) / 12), e['duration']
        left, right = math.sqrt((1 - e['pan']) / 2), math.sqrt((1 + e['pan']) / 2)
        for i in range(start, stop):
            u = (i - start) / SR
            phase = 2 * math.pi * f * u
            if e['kind'] == 'mallet':
                z = math.sin(phase) * math.exp(-5*u/d) + .22*math.sin(2.01*phase)*math.exp(-12*u/d) + .06*math.sin(3.9*phase)*math.exp(-18*u/d)
            elif e['kind'] == 'bass':
                z = (math.sin(phase) + .15*math.sin(2*phase))*math.exp(-3*u/d)
            elif e['kind'] == 'tick':
                z = (math.sin(phase) + .28*math.sin(2.7*phase))*math.exp(-12*u/d)
            else:
                z = math.sin(2*math.pi*(f*u + f*.05*u*u/d))*math.exp(-4*u/d)
            z *= min(u/.008, 1) * max(0, min((d-u)/.06, 1)) * e['gain']
            mix[i*2] += z*left
            mix[i*2+1] += z*right
    peak = max(abs(x) for x in mix)
    attenuation = min(1, .65/max(peak, 1e-12))
    pcm = array('h', (round(x * attenuation * 32767) for x in mix))
    if sys.byteorder != 'little':
        pcm.byteswap()
    return pcm.tobytes(), peak * attenuation


def render(plan_path, out_dir):
    plan_path, out_dir = Path(plan_path), Path(out_dir)
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    duration, events = validate(plan)
    targets = [out_dir / n for n in ['sound.mid', 'sound.wav', 'sound-report.json']]
    require(not any(p.exists() for p in targets), 'output exists; choose a new output directory')
    out_dir.mkdir(parents=True, exist_ok=True)
    pcm, peak = synthesize(duration, events)
    targets[0].write_bytes(midi_bytes(duration, events))
    with wave.open(str(targets[1]), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)
    report = {'duration': duration, 'sample_rate': SR, 'channels': 2, 'events': len(events),
              'peak_linear': peak, 'peak_dbfs': 20*math.log10(peak) if peak > 0 else None,
              'hashes': {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in [plan_path] + targets[:2]},
              'relation': 'MIDI and WAV share event list; WAV uses local additive synthesis, not GM playback',
              'configured_cues': plan.get('cues', []),
              'cue_scope': 'configured anchors validated; actual motion/audio sync requires output evidence',
              'audio_QA': 'numeric generation only; listening not performed (supplementary unless explicitly requested)'}
    targets[2].write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True)
    parser.add_argument('--out-dir', required=True)
    args = parser.parse_args()
    print(json.dumps(render(args.plan, args.out_dir), ensure_ascii=False))
