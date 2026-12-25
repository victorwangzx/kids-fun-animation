"""Consume one whole generated poster image; never grant artistic approval."""
import hashlib
import json
from pathlib import Path
import subprocess


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fit_filter(width, height):
    return (f'scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,'
            f'crop={width}:{height},format=rgb24')


def image_bytes(path, ffmpeg, image_filter=None):
    args = [str(ffmpeg), '-v', 'error', '-threads', '1', '-i', str(path)]
    if image_filter:
        args += ['-vf', image_filter]
    args += ['-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    result = subprocess.run(args, capture_output=True, timeout=60)
    if result.returncode:
        raise ValueError('Cannot decode poster image: ' + result.stderr.decode(errors='replace')[-500:])
    return result.stdout


def normalize(generated, output, width, height, ffmpeg):
    args = [str(ffmpeg), '-v', 'error', '-threads', '1', '-i', str(generated),
            '-vf', fit_filter(width, height), '-frames:v', '1', '-pix_fmt', 'rgb24',
            '-y', str(output)]
    result = subprocess.run(args, capture_output=True, timeout=60)
    if result.returncode:
        raise ValueError('Cannot normalize generated poster: ' + result.stderr.decode(errors='replace')[-500:])


def check_whole_poster(record, generated, base, prompt, width, height, ffmpeg):
    if record.get('schema') != 'kfa-poster-generation-2' or record.get('whole_image') is not True:
        raise ValueError('Poster must record a whole ImageGen generation, prepared from the poster MD')
    if record.get('normalization') != 'ffmpeg-fit-lanczos-v1':
        raise ValueError('Unsupported whole-poster normalization')
    for field, path in [('generated_sha256', generated), ('render_sha256', base), ('prompt_sha256', prompt)]:
        if record.get(field) != digest(path):
            raise ValueError('Poster generation record expired: ' + field)
    text = Path(prompt).read_text(encoding='utf-8')
    if not text.strip() or record.get('prompt') != text:
        raise ValueError('Actual complete image-generation prompt is missing or changed')
    expected = image_bytes(generated, ffmpeg, fit_filter(width, height))
    actual = image_bytes(base, ffmpeg)
    if len(actual) != width * height * 3 or actual != expected:
        raise ValueError('Poster base differs from the whole generated image; model/character/prop compositing is forbidden')
    return {'normalization': record['normalization'], 'width': width, 'height': height,
            'whole_generated_image_consumed': True, 'normalized_pixels_equal': True,
            'scope': 'Source/pixel consumption only; story focus, identity and typography still require actual visual QA'}
