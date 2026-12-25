"""Synthetic fixtures exercise actual FFmpeg whole-image consumption, not art QA."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from poster_whole import check_whole_poster, normalize, digest
from test_poster import png


@unittest.skipUnless(os.environ.get('KFA_FFMPEG'), 'requires already configured FFmpeg')
class WholePosterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.generated = root / 'SYNTHETIC-generated.png'
        self.base = root / 'base.png'
        self.prompt = root / 'prompt.md'
        self.prompt.write_text('SYNTHETIC complete poster prompt fixture, not a real generation', encoding='utf-8')
        self.generated.write_bytes(png(64, 64, (0, 0, 255)))
        self.ffmpeg = os.environ['KFA_FFMPEG']
        normalize(self.generated, self.base, 64, 64, self.ffmpeg)
        self.record = {'schema': 'kfa-poster-generation-2', 'whole_image': True,
                       'normalization': 'ffmpeg-fit-lanczos-v1',
                       'generated_sha256': digest(self.generated), 'render_sha256': digest(self.base),
                       'prompt_sha256': digest(self.prompt), 'prompt': self.prompt.read_text()}

    def check(self):
        return check_whole_poster(self.record, self.generated, self.base, self.prompt, 64, 64, self.ffmpeg)

    def test_single_whole_image_normalization_passes(self):
        self.assertTrue(self.check()['normalized_pixels_equal'])

    def test_added_visual_content_rejected_even_with_refreshed_declared_hash(self):
        self.base.write_bytes(png(64, 64, (0, 255, 0)))
        self.record['render_sha256'] = digest(self.base)
        with self.assertRaisesRegex(ValueError, 'compositing is forbidden'):
            self.check()

    def test_changed_actual_prompt_cannot_reuse_generation_record(self):
        self.prompt.write_text('CHANGED synthetic prompt', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'prompt_sha256'):
            self.check()

    def test_background_only_route_declaration_rejected(self):
        self.record['whole_image'] = False
        with self.assertRaisesRegex(ValueError, 'whole ImageGen'):
            self.check()


if __name__ == '__main__':
    unittest.main(verbosity=2)
