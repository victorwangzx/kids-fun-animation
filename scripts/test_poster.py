"""Synthetic poster protocol and real encoded-frame checks; no real art/QA approval."""
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib
import qa
import test_qa
from poster_frame import png_size, first_frame_similarity


def png(width, height, rgb):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = (b'\x00' + bytes(rgb)*width)*height
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width,height,8,2,0,0,0)) + chunk(b'IDAT',zlib.compress(rows)) + chunk(b'IEND',b'')


class PosterProtocolTests(unittest.TestCase):
    def setUp(self):
        self.f=test_qa.Gates('test_eight_single_unit');self.f.setUp();f=self.f
        f.data['poster_mode']='first-frame-v1'
        self.write_poster(png(64,64,(0,0,255)))
        f.put('poster-input:scene','SYNTHETIC SCENE')
        f.put('poster-input:render','SYNTHETIC SOURCE RENDER')
        f.put('poster-input:font:title','SYNTHETIC FONT FOR PROTOCOL TEST','qa/font.ttf')
        self.layout={'schema':'kfa-poster-3','width':64,'height':64,'title':'SYNTHETIC TITLE','tagline':'Small hands. Big ideas.',
                     'include_authorship':False,'font_artifacts':['poster-input:font:title'],
                     'design':{'composition':'single-concept','visual_hook':'synthetic hook','story_basis':'synthetic story',
                               'focal_subject':'synthetic hero','pose_and_relationship':'synthetic pose',
                               'lighting_and_color':'synthetic lighting','text_placement':'synthetic quiet zone'}}
        f.put('poster_layout',self.layout)
        for check in ['poster_qa','preview_qa','final_visual_qa']:f.review(check)
        self.design_review()

    def design_review(self):
        check=next(c for c in self.f.data['checks'] if c['id']=='poster_qa')
        check['design_checks']={k:{'status':'pass','method':'SYNTHETIC protocol fixture only',
            'finding':'no actual poster art reviewed','evidence':['qa-report:poster_qa']}
            for k in ['visual_hook','character_identity','hierarchy','thumbnail_readability','story_consistency']}

    def refresh_reviews(self):
        for key in ['poster_qa','preview_qa','final_visual_qa']:self.f.review(key)
        self.design_review()

    def independent_poster(self):
        self.f.data['poster_design_mode']='imagegen-poster-v1'
        del self.f.data['artifacts']['poster-input:scene']
        self.layout['image_mode']='whole-imagegen-v1';self.f.put('poster_layout',self.layout)
        self.f.put('poster-input:prompt','SYNTHETIC complete image-generation prompt')
        self.f.put('poster-input:generation-record',{'schema':'kfa-poster-generation-2','whole_image':True,'prompt':'SYNTHETIC complete image-generation prompt'})
        self.f.put('poster-input:generated','SYNTHETIC generated image')
        self.refresh_reviews()

    def test_independent_generated_poster_needs_no_blender_scene(self):
        self.independent_poster()
        self.assertEqual(self.gate()[1],0)

    def test_scene_only_cannot_pass_as_independent_generated_poster(self):
        self.f.data['poster_design_mode']='imagegen-poster-v1'
        self.refresh_reviews()
        self.assertIn('poster-input:generation-record',self.gate()[0]['issue'])

    def test_missing_generated_image_blocks_independent_poster(self):
        self.independent_poster()
        del self.f.data['artifacts']['poster-input:generated']
        self.assertIn('poster-input:generated',self.gate()[0]['issue'])

    def test_changed_generated_image_invalidates_independent_poster_review(self):
        self.independent_poster()
        self.f.put('poster-input:generated','CHANGED SYNTHETIC image')
        self.assertIn('QA已过期：poster_qa/poster-input:generated',self.gate()[0]['issue'])

    def test_new_design_requires_story_and_concrete_composition(self):
        self.layout['design']['story_basis']=''
        self.f.put('poster_layout',self.layout)
        self.assertIn('海报设计缺',self.gate()[0]['issue'])

    def test_custom_composition_is_supported_with_reason(self):
        self.layout['design']['composition']='custom';self.f.put('poster_layout',self.layout)
        self.assertIn('海报设计缺',self.gate()[0]['issue'])
        self.layout['design']['composition_reason']='Synthetic alternate composition purpose'
        self.f.put('poster_layout',self.layout);self.refresh_reviews()
        self.assertEqual(self.gate()[1],0)

    def test_design_description_cannot_replace_actual_review(self):
        check=next(c for c in self.f.data['checks'] if c['id']=='poster_qa');del check['design_checks']
        self.assertEqual(self.gate()[0]['status'],'review_needed')

    def test_failed_or_pending_thumbnail_review_blocks(self):
        check=next(c for c in self.f.data['checks'] if c['id']=='poster_qa')
        for status,expected in [('fail','rework'),('pending','review_needed')]:
            check['design_checks']['thumbnail_readability']['status']=status
            self.assertEqual(self.gate()[0]['status'],expected)

    def test_layout_cannot_be_its_own_art_review_evidence(self):
        check=next(c for c in self.f.data['checks'] if c['id']=='poster_qa')
        check['design_checks']['visual_hook']['evidence']=['poster_layout']
        self.assertIn('输入不能冒充',self.gate()[0]['issue'])

    def test_legacy_tagline_schema_does_not_force_retroactive_design(self):
        self.layout['schema']='kfa-poster-2';self.layout.pop('design')
        self.f.put('poster_layout',self.layout)
        for key in ['poster_qa','preview_qa','final_visual_qa']:self.f.review(key)
        self.assertEqual(self.gate()[1],0)

    def write_poster(self, data):
        path=self.f.root/'final/poster.png';path.write_bytes(data)
        self.f.data['artifacts']['poster']={'path':'final/poster.png','sha256':qa.digest(path)}

    def tearDown(self):self.f.doCleanups()

    def gate(self):
        with patch.object(qa,'media_check',return_value={'width':64,'height':64}), \
             patch.object(qa,'first_frame_similarity',return_value={'synthetic_frame_check':True}), \
             patch.object(qa,'tool',return_value='synthetic-only'), \
             patch.object(qa,'check_whole_poster',return_value={'SYNTHETIC_protocol_only':True}):
            return self.f.gate('final')

    def test_poster_and_video_automatically_allowed_as_two_deliverables(self):
        self.assertEqual(self.gate()[1],0)

    def test_new_poster_requires_nonempty_tagline(self):
        for value in [None, '', '   ', 123]:
            self.layout['tagline']=value;self.f.put('poster_layout',self.layout)
            self.assertIn('海报缺Tagline',self.gate()[0]['issue'])

    def test_old_approved_schema_without_tagline_remains_compatible(self):
        self.layout['schema']='kfa-poster-1';self.layout.pop('tagline')
        self.f.put('poster_layout',self.layout)
        for check in ['poster_qa','preview_qa','final_visual_qa']:self.f.review(check)
        self.assertEqual(self.gate()[1],0)

    def test_tagline_edit_invalidates_actual_poster_review(self):
        self.layout['tagline']='A new synthetic tagline';self.f.put('poster_layout',self.layout)
        self.assertIn('QA已过期：poster_qa/poster_layout',self.gate()[0]['issue'])

    def test_missing_poster_blocks_delivery(self):
        del self.f.data['artifacts']['poster']
        self.assertEqual(self.gate()[0]['status'],'review_needed')

    def test_invalid_png_or_real_dimensions_rejected(self):
        for data in [b'NOT PNG',png(32,32,(0,0,255))]:
            self.write_poster(data)
            self.assertEqual(self.gate()[0]['status'],'rework')

    def test_changed_poster_invalidates_qa(self):
        self.write_poster(png(64,64,(0,255,0)))
        self.assertIn('QA已过期：poster_qa/poster',self.gate()[0]['issue'])

    def test_visual_review_required(self):
        self.f.data['checks']=[c for c in self.f.data['checks'] if c['id']!='poster_qa']
        self.assertEqual(self.gate()[0]['status'],'review_needed')

    def test_authorship_requires_specific_record(self):
        self.layout['include_authorship']=True;self.f.put('poster_layout',self.layout)
        self.assertIn('poster-authorship-record',self.gate()[0]['issue'])

    def test_process_files_cannot_be_added_to_final(self):
        (self.f.root/'final/layout.json').write_text('{}')
        self.assertIn('final混入',self.gate()[0]['issue'])

    def test_encoded_frame_mismatch_blocks_even_with_good_records(self):
        with patch.object(qa,'media_check',return_value={'width':64,'height':64}), \
             patch.object(qa,'first_frame_similarity',side_effect=ValueError('第0帧不匹配')), \
             patch.object(qa,'tool',return_value='synthetic-only'):
            self.assertIn('第0帧不匹配',self.f.gate('preview')[0]['issue'])


@unittest.skipUnless(os.environ.get('KFA_FFMPEG'), 'need configured FFmpeg')
class ActualFrameTests(unittest.TestCase):
    def test_real_encoding_and_wrong_first_frame_despite_correct_second_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);poster=root/'poster.png';poster.write_bytes(png(64,64,(0,0,255)))
            self.assertEqual(png_size(poster),(64,64))
            def encode(width, name):
                video=root/name
                qa.command([qa.tool('ffmpeg'),'-v','error','-framerate','25','-i',str(root/'frame%03d.png'),
                    '-frames:v','2','-vf',f'scale={width}:{width}:flags=lanczos','-c:v','libx264',
                    '-crf','18','-pix_fmt','yuv420p','-y',str(video)])
                return video
            for i in range(2):(root/f'frame{i:03d}.png').write_bytes(poster.read_bytes())
            for width in [64,32]:
                video=encode(width,f'match-{width}.mp4')
                r=first_frame_similarity(poster,video,width,width,qa.tool('ffmpeg'))
                self.assertEqual(r['frame_index'],0);self.assertLessEqual(r['mae'],3)
            (root/'frame000.png').write_bytes(png(64,64,(255,0,0)))
            wrong=encode(64,'wrong-first.mp4')
            with self.assertRaisesRegex(ValueError,'第0帧'):
                first_frame_similarity(poster,wrong,64,64,qa.tool('ffmpeg'))


if __name__=='__main__':unittest.main(verbosity=2)
