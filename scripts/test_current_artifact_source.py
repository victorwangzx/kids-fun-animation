"""Regression: same-content old files and changed current bytes must not pass."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from current_artifact_source import require_current_source


class CurrentSourceTests(unittest.TestCase):
    def test_roles_paths_bytes_and_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            current = Path(folder)/'current.blend'
            historical = Path(folder)/'baseline.blend'
            current.write_bytes(b'actual current fixture')
            historical.write_bytes(current.read_bytes())
            digest = hashlib.sha256(current.read_bytes()).hexdigest()
            self.assertEqual(require_current_source(current, digest, current, digest)['sha256'], digest)
            for path, sha, error in [(historical, digest, 'PATH'),
                                     (current, '0'*64, 'SHA256'),
                                     (Path('current.blend'), digest, 'ABSOLUTE_PATHS')]:
                with self.assertRaisesRegex(ValueError, error):
                    require_current_source(current, digest, path, sha)
            current.write_bytes(b'changed after pointer was saved')
            with self.assertRaisesRegex(ValueError, 'CHANGED_CURRENT_SOURCE_BYTES'):
                require_current_source(current, digest, current, digest)


if __name__ == '__main__':
    unittest.main()
