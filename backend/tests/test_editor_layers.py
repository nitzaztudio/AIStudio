import tempfile
import unittest
import shutil
import subprocess
import uuid
from pathlib import Path
from pydantic import ValidationError
from app.services.editor_models import EditorDraft


class LayerContractTests(unittest.TestCase):
    def test_legacy_and_round_trip(self):
        self.assertEqual(EditorDraft().model_dump()['layers'], [])
        draft = EditorDraft(layers=[dict(kind='video', path='videos/a.mp4', start=1, end=3),
                                    dict(kind='text', text='สวัสดี\nทุกคน', start=0, end=2)])
        data = draft.model_dump()
        self.assertEqual(data['layers'][0]['volume'], 0)
        self.assertEqual(data['layers'][1]['text'], 'สวัสดี\nทุกคน')
        self.assertEqual(EditorDraft.model_validate(data).model_dump(), data)

    def test_invalid_bounds_and_injection(self):
        invalid = [dict(kind='video', path='../secret.mp4'), dict(kind='text', text='x', start=3, end=2),
                   dict(kind='text', text='x', color="red';movie=oops"),
                   dict(kind='video', path='videos/a.mp4', x=.9, width=.5),
                   dict(kind='text', text='x', font='../../file.ttf')]
        for layer in invalid:
            with self.subTest(layer=layer), self.assertRaises(ValidationError):
                EditorDraft(layers=[layer])
        with self.assertRaises(ValidationError):
            EditorDraft(layers=[dict(kind='video', path='videos/a.mp4') for _ in range(9)])

    def test_ass_text_is_plain_and_timed(self):
        from app.services.editor_layers import text_ass
        draft = EditorDraft(layers=[dict(kind='text', text=r'{\pos(0,0)}100%: [x], สวัสดี'+'\nบรรทัดสอง',
                                        start=.5, end=1.5, x=.25, y=.3, font_size=.1)])
        ass = text_ass(draft.layers[0], 320, 180, 'Leelawadee UI')
        self.assertIn('0:00:00.50,0:00:01.50', ass)
        self.assertIn(r'\pos(80,54)', ass)
        self.assertIn('สวัสดี', ass)
        self.assertNotIn(r'{\pos(0,0)}', ass)
        self.assertIn(r'\N', ass)

    def test_font_scale_matches_browser_em_metrics(self):
        import struct
        from app.services.editor_layers import font_scale
        # Minimal SFNT table containing em=1000, ascent=900 and descent=300.
        data=bytearray(220)
        struct.pack_into('>IHHHH',data,0,0x10000,2,0,0,0)
        struct.pack_into('>4sIII',data,12,b'head',0,44,54)
        struct.pack_into('>4sIII',data,28,b'OS/2',0,100,96)
        struct.pack_into('>H',data,44+18,1000)
        struct.pack_into('>HH',data,100+74,900,300)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.ttf';path.write_bytes(data)
            self.assertAlmostEqual(font_scale(path),1.2)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class LayerRenderTests(unittest.TestCase):
    def setUp(self):
        from app.services.editor_pipeline import EditorPipeline
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);(self.root/'videos').mkdir()
        self.pipeline=EditorPipeline(self.root)
        for name,color in [('base','red'),('overlay','blue')]:
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'color={color}:s=320x180:r=30:d=2',
                            '-f','lavfi','-i','sine=frequency=880:duration=2','-c:v','libx264','-pix_fmt','yuv420p',
                            '-t','2',str(self.root/f'videos/{name}.mp4')],capture_output=True,check=True)

    def render(self,layers):
        draft=EditorDraft(shots=[dict(path='videos/base.mp4',volume=0)],layers=layers,normalize_audio=False)
        result=self.pipeline.run(dict(id=uuid.uuid4().hex,kind='export',snapshot=draft.model_dump()),lambda _:None,lambda:False)
        return self.root/result['video_path']

    def pixel(self,path,t,x=30,y=30):
        return subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-frames:v','1',
                               '-vf',f'crop=2:2:{x}:{y}','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True).stdout[:3]

    def test_video_timing_position_opacity_and_stack(self):
        layer=dict(kind='video',path='videos/overlay.mp4',start=.5,end=1.5,x=0,y=0,width=.5,height=.5)
        final=self.render([layer])
        self.assertGreater(self.pixel(final,.2)[0],200)
        self.assertGreater(self.pixel(final,.8)[2],200)
        self.assertGreater(self.pixel(final,.8,240,150)[0],200)
        self.assertGreater(self.pixel(final,1.7)[0],200)
        translucent=self.render([{**layer,'opacity':.5}])
        p=self.pixel(translucent,.8);self.assertGreater(p[0],85);self.assertGreater(p[2],85)
        stacked=self.render([layer,{**layer,'path':'videos/base.mp4','start':0,'end':2}])
        self.assertGreater(self.pixel(stacked,.8)[0],200)

    def test_text_timing_thai_and_literal_syntax(self):
        if not self.pipeline.font()[0]:self.skipTest('Thai font unavailable')
        final=self.render([dict(kind='text',text='สวัสดี {\\pos(0,0)} 100%\nทดสอบ',start=.5,end=1.5,
                                font_size=.2,color='#ffffff',outline_width=0,x=0,y=0)])
        def frame(t):
            return subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',str(final),'-frames:v','1',
                                   '-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True).stdout
        before,during,after=map(frame,[.2,.8,1.7])
        self.assertLess(sum(1 for i in range(1,len(before),3) if before[i]>160),20)
        self.assertGreater(sum(1 for i in range(1,len(during),3) if during[i]>160),100)
        self.assertLess(sum(1 for i in range(1,len(after),3) if after[i]>160),20)

    def test_video_audio_muted_default_and_opt_in(self):
        import array
        layer=dict(kind='video',path='videos/overlay.mp4',start=.5,end=1.5)
        def energy(path,t):
            raw=subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-t','0.2','-vn',
                                '-f','s16le','-ac','1','-'],capture_output=True,check=True).stdout
            return max(map(abs,array.array('h',raw)),default=0)
        muted=self.render([layer]);self.assertLess(energy(muted,.8),10)
        sound=self.render([{**layer,'volume':1}]);self.assertGreater(energy(sound,.8),100)
        self.assertLess(energy(sound,.1),10)
        transparent=self.render([{**layer,'volume':1,'opacity':0}]);self.assertGreater(energy(transparent,.8),100)
