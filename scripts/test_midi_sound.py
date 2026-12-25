"""Real MIDI/WAV generation checks; no listening approval or child assets."""
from array import array
import copy
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import wave
from midi_sound import render, validate


def fixture():
    return {'duration': 1, 'events': [{'time': .2, 'duration': .15, 'note': 79, 'gain': .15,
            'kind': 'bleep', 'pan': 0, 'action_ref': 'discovery', 'purpose': 'short discovery cue'}]}


def parse_midi(data):
    # Independent chunk/event reader, with no producer helpers.
    assert data[:4] == b'MThd'
    size, fmt, count, ppq = struct.unpack('>IHHH', data[4:14])
    assert size == 6 and fmt == 1 and ppq == 480
    cursor, tracks = 14, []
    for _ in range(count):
        assert data[cursor:cursor+4] == b'MTrk'
        size = int.from_bytes(data[cursor+4:cursor+8], 'big')
        body = data[cursor+8:cursor+8+size]; cursor += 8+size
        index, tick, active, notes, tempo = 0, 0, {}, [], None
        def var():
            nonlocal index
            value = 0
            while True:
                byte = body[index]; index += 1; value = value*128+(byte & 127)
                if byte < 128: return value
        while index < len(body):
            tick += var(); status = body[index]; index += 1
            if status == 255:
                kind = body[index]; index += 1
                length = var(); payload = body[index:index+length]; index += length
                if kind == 81: tempo = int.from_bytes(payload, 'big')
                if kind == 47: break
            elif status & 240 == 192:
                index += 1
            else:
                assert status & 240 in (128, 144)
                pitch, velocity = body[index:index+2]; index += 2
                if status & 240 == 144 and velocity:
                    assert pitch not in active
                    active[pitch] = tick
                else:
                    assert pitch in active
                    notes.append((pitch, active.pop(pitch), tick))
        assert not active and index == len(body)
        tracks.append({'end': tick, 'notes': notes, 'tempo': tempo})
    assert cursor == len(data)
    return tracks


class SoundTests(unittest.TestCase):
    def test_actual_outputs_match_timeline_and_have_silent_gaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); plan = root/'plan.json'; plan.write_text(json.dumps(fixture()))
            report = render(plan, root/'out')
            tracks = parse_midi((root/'out/sound.mid').read_bytes())
            self.assertEqual(tracks[0]['tempo'], 500000)
            self.assertTrue(all(t['end'] == 960 for t in tracks))
            self.assertEqual([n for t in tracks for n in t['notes']], [(79, 192, 336)])
            with wave.open(str(root/'out/sound.wav')) as w:
                self.assertEqual((w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes()),(48000,2,2,48000))
                samples = array('h'); samples.frombytes(w.readframes(w.getnframes()))
                if sys.byteorder != 'little': samples.byteswap()
            self.assertEqual(max(abs(x) for x in samples[:int(.19*48000)*2]), 0)
            self.assertGreater(max(abs(x) for x in samples[int(.21*48000)*2:int(.34*48000)*2]), 0)
            self.assertEqual(max(abs(x) for x in samples[int(.36*48000)*2:]), 0)
            self.assertIn('not performed', report['audio_QA'])

    def test_retrigger_is_balanced_and_tail_not_cut(self):
        p=fixture(); e=copy.deepcopy(p['events'][0]);e['time']=.35;p['events'].append(e)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); path=root/'p.json';path.write_text(json.dumps(p));render(path,root/'o')
            notes=[n for t in parse_midi((root/'o/sound.mid').read_bytes()) for n in t['notes']]
            self.assertEqual(notes,[(79,192,336),(79,336,480)])

    def test_invalid_events_rejected(self):
        for field, value in [('note',128),('kind','unknown'),('pan',2),('gain',0),('time',-.1),('duration',2),('gain',float('nan'))]:
            p=fixture();p['events'][0][field]=value
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):validate(p)
        p=fixture();p['events'].append(copy.deepcopy(p['events'][0]))
        with self.assertRaises(ValueError):validate(p)

    def test_peak_protection_and_no_overwrite(self):
        p=fixture();p['events'][0]['gain']=1
        for note in [70,72,74,76,78]:
            e=copy.deepcopy(p['events'][0]);e['note']=note;p['events'].append(e)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);path=root/'p.json';path.write_text(json.dumps(p));r=render(path,root/'o')
            with wave.open(str(root/'o/sound.wav')) as w:
                a=array('h');a.frombytes(w.readframes(w.getnframes()))
            self.assertLessEqual(max(abs(x) for x in a), round(.65*32767))
            self.assertLessEqual(r['peak_linear'], .6500001)
            before=(root/'o/sound.wav').read_bytes()
            with self.assertRaises(ValueError):render(path,root/'o')
            self.assertEqual(before,(root/'o/sound.wav').read_bytes())


if __name__=='__main__':unittest.main(verbosity=2)
