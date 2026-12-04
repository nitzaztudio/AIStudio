import shutil
import subprocess
import tempfile
import unittest
import uuid
import wave
from pathlib import Path
from unittest.mock import patch
from app.services.editor_models import EditorDraft, Shot, Music
from app.services.editor_filters import output_size, audio_filters
from app.services.editor_pipeline import EditorPipeline


class FinishingContractTests(unittest.TestCase):
    def test_mute_is_persisted_without_destroying_volume(self):
        shot=Shot(path='videos/a.mp4',volume=.7,muted=True)
        music=Music(path='videos/a.mp4',volume=.4,muted=True)
        self.assertTrue(shot.model_dump()['muted'])
        self.assertEqual(shot.volume,.7)
        self.assertIn('volume=0',audio_filters(shot,1))
        self.assertIn('volume=0',audio_filters(music,1))
        self.assertNotIn('volume=',audio_filters(shot,1,volume=False))

    def test_explicit_output_resolution(self):
        info={'width':320,'height':180}
        self.assertEqual(output_size(info,'9:16','1080p'),(1080,1920))
        self.assertEqual(output_size(info,'16:9','1080p'),(1920,1080))
        self.assertEqual(output_size(info,'1:1','720p'),(720,720))
        self.assertEqual(output_size({'width':281,'height':159},'16:9','1080p'),(1920,1080))
        self.assertEqual(output_size(info,'original','original'),(320,180))
        self.assertEqual(EditorDraft(output_resolution='1080p').output_resolution,'1080p')


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class FinishingRenderTests(unittest.TestCase):
    def test_actual_muted_720p_output_and_original_speech_transcription(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'videos').mkdir()
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=blue:s=160x90:r=24:d=0.25',
                '-f','lavfi','-i','sine=frequency=440:duration=0.25','-t','0.25','-c:v','libx264','-pix_fmt','yuv420p',
                '-c:a','aac',str(root/'videos/a.mp4')],check=True,capture_output=True)
            pipeline=EditorPipeline(root)
            draft=EditorDraft(shots=[{'path':'videos/a.mp4','muted':True,'volume':.7}],
                normalize_audio=False,output_resolution='720p',aspect_ratio='1:1',fps=24)
            result=pipeline.run({'id':uuid.uuid4().hex,'kind':'export','snapshot':draft.model_dump()},lambda _:None,lambda:False)
            info=pipeline.probe(root/result['video_path'])
            self.assertEqual((info['width'],info['height']),(720,720))
            check=root/'check.wav'
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(root/result['video_path']),'-vn','-c:a','pcm_s16le',str(check)],check=True,capture_output=True)
            with wave.open(str(check)) as audio:self.assertEqual(set(audio.readframes(audio.getnframes())),{0})
            captured=[]
            def transcribe(path,*args):
                with wave.open(str(path)) as audio:captured.append(len(set(audio.readframes(audio.getnframes())))>1)
                return []
            with patch.object(pipeline,'transcribe',side_effect=transcribe):
                pipeline.run({'id':uuid.uuid4().hex,'kind':'transcribe','snapshot':draft.model_dump()},lambda _:None,lambda:False)
            self.assertEqual(captured,[True])
