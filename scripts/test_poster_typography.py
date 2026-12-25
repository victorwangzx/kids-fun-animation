# coding: utf-8
"""Typography policy/metadata regressions; synthetic poster data is not visual QA."""
import os
from pathlib import Path
import struct
import unittest
import qa
import test_poster
from poster_typography import font_names


def metadata_font(family, cff=False):
    text=family.encode('utf-16-be')
    table=struct.pack('>HHH',0,1,18)+struct.pack('>HHHHHH',3,1,0x409,16,len(text),0)+text
    return (b'OTTO' if cff else b'\x00\x01\x00\x00')+struct.pack('>HHHH',1,16,0,0)+struct.pack('>4sIII',b'name',0,28,len(table))+table


class TypographyTests(unittest.TestCase):
    def setUp(self):
        self.p=test_poster.PosterProtocolTests('test_poster_and_video_automatically_allowed_as_two_deliverables');self.p.setUp()
        self.f=self.p.f;self.layout=self.p.layout;self.layout['schema']='kfa-poster-4'
        self.font('poster-input:font:title','qa/title.ttf','Alimama ShuHeiTi')
        self.font('poster-input:font:tagline','qa/tagline.otf','Alibaba PuHuiTi 3.0')
        self.layout['font_artifacts'].append('poster-input:font:tagline')
        self.layout['typography']={'style_id':'cinema-no-backing-v1','backing_enabled':False,
            'title':{'font_artifact':'poster-input:font:title','font_size_px':12,'color':'#F0C040','shadow_enabled':False,'synthetic_bold':False},
            'tagline':{'font_artifact':'poster-input:font:tagline','font_size_px':60*64/1080,'color':'#FFFFFF',
                       'uniform_size':True,'shadow_enabled':False,'synthetic_bold':False}}
        self.refresh()

    def tearDown(self):self.p.tearDown()

    def font(self,key,rel,family):
        path=self.f.root/rel;path.write_bytes(metadata_font(family,rel.endswith('.otf')))
        self.f.data['artifacts'][key]={'path':rel,'sha256':qa.digest(path)}

    def refresh(self):
        self.f.put('poster_layout',self.layout);self.p.refresh_reviews()
        check=next(c for c in self.f.data['checks'] if c['id']=='poster_qa')
        check['design_checks']['text_treatment']={'status':'pass','method':'SYNTHETIC protocol only',
            'finding':'not a real rendered typography review','evidence':['qa-report:poster_qa']}

    def test_new_policy_uses_actual_font_names(self):
        result,code=self.p.gate();self.assertEqual(code,0)
        self.assertEqual(result['poster_fonts']['title'],['Alimama ShuHeiTi'])

    def test_backing_is_rejected(self):
        self.layout['typography']['backing_enabled']=True;self.f.put('poster_layout',self.layout)
        self.assertIn('不允许文字底板',self.p.gate()[0]['issue'])

    def test_tagline_color_size_and_shadow_policy(self):
        text=self.layout['typography']['tagline']
        for key,value in [('color','#FF0000'),('shadow_enabled',True),('uniform_size',False),('font_size_px',5)]:
            previous=text[key];text[key]=value;self.f.put('poster_layout',self.layout)
            self.assertEqual(self.p.gate()[0]['status'],'rework');text[key]=previous

    def test_shadow_is_optional_for_title_and_black_white_taglines_allowed(self):
        self.layout['typography']['title']['shadow_enabled']=True
        for color in ['#000000','#111111','#FFFFFF']:
            self.layout['typography']['tagline']['color']=color;self.refresh()
            self.assertEqual(self.p.gate()[1],0)

    def test_file_label_cannot_fake_ali_font_identity(self):
        self.font('poster-input:font:title','qa/AlimamaShuHeiTi.ttf','Other Family')
        self.assertIn('实际字体不是指定阿里字体',self.p.gate()[0]['issue'])

    def test_missing_actual_typography_review_still_blocks(self):
        c=next(c for c in self.f.data['checks'] if c['id']=='poster_qa');del c['design_checks']['text_treatment']
        self.assertIn('text_treatment',self.p.gate()[0]['issue'])

    def test_malformed_font_is_rejected(self):
        for content in [b'FAKE FONT',metadata_font('Alimama ShuHeiTi')[:-3]]:
            path=self.f.root/'qa/broken.ttf';path.write_bytes(content)
            with self.assertRaises(ValueError):font_names(path)

    @unittest.skipUnless(os.environ.get('KFA_TITLE_FONT') and os.environ.get('KFA_TAGLINE_FONT'), 'optional installed-font check')
    def test_installed_user_ali_fonts_are_accepted(self):
        for role,env in [('title','KFA_TITLE_FONT'),('tagline','KFA_TAGLINE_FONT')]:
            key='poster-input:font:'+role;path=Path(os.environ[env]).resolve()
            self.f.data['artifacts'][key]={'path':str(path),'sha256':qa.digest(path)}
        self.refresh();self.assertEqual(self.p.gate()[1],0)


if __name__=='__main__':unittest.main(verbosity=2)
