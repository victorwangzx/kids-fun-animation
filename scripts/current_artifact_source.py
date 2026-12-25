"""Validate an explicitly resolved current input before loading or displaying it."""
import hashlib
import re
from pathlib import Path


def require_current_source(current_path, current_sha256, source_path, source_sha256):
    """No fallback to a historical baseline, filename search or highest version."""
    expected, actual = Path(current_path), Path(source_path)
    if not expected.is_absolute() or not actual.is_absolute():
        raise ValueError('CURRENT_SOURCE_REQUIRES_RESOLVED_ABSOLUTE_PATHS')
    wanted, given = str(current_sha256).lower(), str(source_sha256).lower()
    if not all(re.fullmatch(r'[0-9a-f]{64}', s) for s in (wanted, given)):
        raise ValueError('CURRENT_SOURCE_REQUIRES_SHA256')
    if expected.resolve() != actual.resolve():
        raise ValueError('REFUSE_NONCURRENT_SOURCE_PATH')
    if given != wanted:
        raise ValueError('REFUSE_NONCURRENT_SOURCE_SHA256')
    digest = hashlib.sha256()
    with expected.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    if digest.hexdigest() != wanted:
        raise ValueError('REFUSE_CHANGED_CURRENT_SOURCE_BYTES')
    return {'path': str(expected.resolve()), 'sha256': wanted,
            'status': 'actual_current_source_matches'}
