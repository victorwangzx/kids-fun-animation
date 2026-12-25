"""Inspect a real PNG and compare it with a media's first displayed frame."""
from pathlib import Path
import struct
import subprocess


def png_size(path):
    with Path(path).open('rb') as f:
        header = f.read(33)
    if len(header) < 33 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
        raise ValueError('海报必须是实际PNG文件')
    width, height = struct.unpack('>II', header[16:24])
    if width <= 0 or height <= 0:
        raise ValueError('海报尺寸无效')
    return width, height


def first_frame_similarity(poster, media, width, height, ffmpeg):
    def decode(path):
        try:
            result = subprocess.run([ffmpeg, '-v', 'error', '-i', str(path), '-map', '0:v:0',
                '-vf', f'scale={width}:{height}:flags=lanczos', '-frames:v', '1',
                '-pix_fmt', 'rgb24', '-f', 'rawvideo', 'pipe:1'],
                capture_output=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError('首帧解码失败：' + str(exc)) from exc
        if result.returncode or len(result.stdout) != width * height * 3:
            raise ValueError('首帧解码失败：' + result.stderr.decode(errors='replace')[-500:])
        return result.stdout
    actual, reference = decode(media), decode(poster)
    diffs = [abs(a-b) for a, b in zip(actual, reference)]
    mae = sum(diffs)/len(diffs)
    changed_fraction = sum(d > 24 for d in diffs)/len(diffs)
    # Conservative technical tolerance for a high-quality encoded still. Does not prove visual semantics.
    if mae > 3 or changed_fraction > .01:
        raise ValueError(f'视频第0帧与海报不匹配：MAE={mae:.4f}, changed_fraction={changed_fraction:.5f}')
    return {'frame_index': 0, 'width': width, 'height': height, 'mae': mae,
            'channel_fraction_above_24': changed_fraction, 'scope': 'technical similarity, not visual approval'}
