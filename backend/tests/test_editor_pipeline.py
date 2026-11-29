import math
import shutil
import subprocess
import tempfile
import unittest
import uuid
import wave
from pathlib import Path
from unittest.mock import patch

from app.services.editor_models import EditorDraft, Subtitle, timeline_key, srt_text
from app.services.editor_pipeline import EditorPipeline


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'videos').mkdir()
        self.pipeline = EditorPipeline(self.root)
        for name, size, color, audio in [('a', '160x90', 'red', True), ('b', '90x160', 'blue', False)]:
            cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c={color}:s={size}:r=24:d=1']
            if audio:
                cmd += ['-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=1']
            cmd += ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-t', '1', str(self.root / 'videos' / f'{name}.mp4')]
            subprocess.run(cmd, check=True, capture_output=True)

    def job(self, kind='export', **kwargs):
        draft = EditorDraft(shots=[{'path': 'videos/a.mp4'}, {'path': 'videos/b.mp4'}], normalize_audio=False, **kwargs)
        return dict(id=uuid.uuid4().hex, kind=kind, snapshot=draft.model_dump())

    def test_mixed_dimensions_missing_audio_and_end_card(self):
        image = self.root / 'card.png'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=green:s=120x120', '-frames:v', '1', str(image)], check=True, capture_output=True)
        card = self.pipeline.save_end_card('end.png', image.read_bytes())
        job = self.job(end_card={'image': card['image'], 'duration': 1})
        stages = []
        result = self.pipeline.run(job, stages.append, lambda: False)
        final = self.root / result['video_path']
        info = self.pipeline.probe(final)
        self.assertAlmostEqual(info['duration'], 3, delta=.15)
        self.assertEqual((info['width'], info['height']), (160, 90))
        self.assertTrue(info['audio'])
        self.assertTrue((self.root / result['thumbnail_path']).exists())
        # Read centre pixel at each shot/card to prove actual order and padding.
        for timestamp, channel in [(.4, 0), (1.4, 2), (2.4, 1)]:
            frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(timestamp), '-i', str(final), '-frames:v', '1', '-vf', 'crop=2:2:80:44', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
            self.assertGreater(frame[channel], frame[(channel + 1) % 3] + 30)
        self.assertFalse((self.root / 'editor/tmp' / job['id']).exists())

    def test_muted_output_and_transcription_uses_original_audio(self):
        job = self.job(master_volume=0)
        result = self.pipeline.run(job, lambda s: None, lambda: False)
        wav = self.root / 'check.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(self.root / result['video_path']), '-vn', '-c:a', 'pcm_s16le', str(wav)], check=True)
        with wave.open(str(wav)) as f:
            self.assertEqual(set(f.readframes(f.getnframes())), {0})
        transcription = self.job(kind='transcribe', master_volume=0)
        captured = []
        def transcribe(path, language, stage, cancelled):
            with wave.open(str(path)) as f:
                self.assertAlmostEqual(f.getnframes() / f.getframerate(), 2, delta=.1)
                self.assertGreater(len(set(f.readframes(f.getnframes()))), 1)
            captured.append(True)
            return [{'start': .1, 'end': .9, 'text': 'สวัสดี'}]
        with patch.object(self.pipeline, 'transcribe', side_effect=transcribe):
            result = self.pipeline.run(transcription, lambda s: None, lambda: False)
        self.assertTrue(captured)
        self.assertEqual(result['segments'][0]['start'], .1)
        self.assertAlmostEqual(result['duration'], 2, delta=.1)

    def test_color_grade_is_rendered_and_black_padding_is_unchanged(self):
        job=self.job(aspect_ratio='1:1')
        job['snapshot']['shots']=[{'path':'videos/a.mp4','color':{'saturation':0,'brightness':20}}]
        result=self.pipeline.run(job,lambda s:None,lambda:False)
        final=self.root/result['video_path']
        def pixel(x,y):
            return subprocess.run(['ffmpeg','-v','error','-ss','0.4','-i',str(final),'-frames:v','1',
                                   '-vf',f'crop=2:2:{x}:{y}','-f','rawvideo','-pix_fmt','rgb24','-'],
                                  capture_output=True,check=True).stdout[:3]
        centre=pixel(80,80)
        self.assertLess(max(centre)-min(centre),8)
        self.assertTrue(all(65<=channel<=95 for channel in centre),centre)
        self.assertLess(sum(pixel(0,0)),10)

    def test_temperature_warms_and_cools_actual_export(self):
        path=self.root/'videos/gray.mp4'
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=gray:s=160x90:r=30:d=1',
                        '-c:v','libx264','-pix_fmt','yuv420p',str(path)],capture_output=True,check=True)
        for temperature in (-100,100):
            job=self.job()
            job['snapshot']['shots']=[{'path':'videos/gray.mp4','color':{'temperature':temperature}}]
            result=self.pipeline.run(job,lambda s:None,lambda:False)
            pixel=subprocess.run(['ffmpeg','-v','error','-ss','0.4','-i',str(self.root/result['video_path']),
                                   '-frames:v','1','-vf','crop=2:2:80:44','-f','rawvideo','-pix_fmt','rgb24','-'],
                                  capture_output=True,check=True).stdout[:3]
            self.assertGreater((pixel[0]-pixel[2])*(1 if temperature>0 else -1),20)

    def test_cancellation_never_publishes_and_cleans_temp(self):
        job = self.job()
        calls = []
        def cancelled():
            calls.append(1)
            return len(calls) > 4
        with self.assertRaises(InterruptedError):
            self.pipeline.run(job, lambda s: None, cancelled)
        self.assertFalse((self.root / f'videos/editor_{job["id"]}.mp4').exists())
        self.assertFalse((self.root / 'editor/tmp' / job['id']).exists())

    def test_trim_speed_crop_fades_music_and_output_rate(self):
        job = self.job(aspect_ratio='1:1', fps=60, music=[{
            'path': 'videos/a.mp4', 'volume': .3, 'start': .1, 'loop': True, 'fade_out': .1,
        }])
        job['snapshot']['shots'] = [dict(path='videos/a.mp4', trim_start=.2, trim_end=.8, speed=2,
                                        volume=0, fade_in=.05, fade_out=.05,
                                        crop=dict(x=.25, y=0, width=.5, height=1))]
        result = self.pipeline.run(job, lambda s: None, lambda: False)
        info = self.pipeline.probe(self.root / result['video_path'])
        self.assertAlmostEqual(info['duration'], .3, delta=.08)
        self.assertEqual((info['width'], info['height']), (160, 160))
        wav = self.root / 'music.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(self.root / result['video_path']),
                        '-vn', '-c:a', 'pcm_s16le', str(wav)], check=True, capture_output=True)
        with wave.open(str(wav)) as f:
            self.assertGreater(len(set(f.readframes(f.getnframes()))), 1)
        raw = self.pipeline.command(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                     '-show_entries', 'stream=r_frame_rate', '-of', 'csv=p=0', str(self.root / result['video_path'])])
        self.assertEqual(raw.strip(), b'60/1')

    def test_audio_upload_is_normalized_and_invalid_trim_does_not_publish(self):
        saved = self.pipeline.save_audio('music.mp4', (self.root / 'videos/a.mp4').read_bytes())
        self.assertTrue(self.pipeline.audio_source(saved['path']).is_file())
        self.assertAlmostEqual(saved['duration'], 1, delta=.1)
        job = self.job(music=[{'path': saved['path'], 'loop': True}])
        result = self.pipeline.run(job, lambda s: None, lambda: False)
        self.assertTrue((self.root / result['video_path']).is_file())
        bad = self.job()
        bad['snapshot']['shots'][0]['trim_start'] = 5
        with self.assertRaises(ValueError):
            self.pipeline.run(bad, lambda s: None, lambda: False)
        self.assertFalse((self.root / f'videos/editor_{bad["id"]}.mp4').exists())

    def test_transcription_follows_trim_and_slow_motion(self):
        job = self.job(kind='transcribe')
        job['snapshot']['shots'] = [dict(path='videos/a.mp4', trim_start=.2, trim_end=.7, speed=.25)]
        def transcribe(path, *_):
            with wave.open(str(path)) as f:
                self.assertAlmostEqual(f.getnframes()/f.getframerate(), 2, delta=.08)
            return []
        with patch.object(self.pipeline, 'transcribe', side_effect=transcribe):
            result = self.pipeline.run(job, lambda s: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 2, delta=.05)

    def test_detach_audio_rejects_silent_clips_without_changing_original(self):
        original = (self.root / 'videos/a.mp4').read_bytes()
        result = self.pipeline.extract_audio('videos/a.mp4')
        self.assertTrue(self.pipeline.probe(self.pipeline.audio_source(result['path']))['audio'])
        self.assertEqual((self.root / 'videos/a.mp4').read_bytes(), original)
        with self.assertRaises(ValueError):
            self.pipeline.extract_audio('videos/b.mp4')

    def test_upload_rejects_invalid_and_subtitle_encoding(self):
        for filename, data in [('a.exe', b'not image'), ('a.png', b'not image')]:
            with self.assertRaises(ValueError):
                self.pipeline.save_end_card(filename, data)
        text = srt_text([{'start': .125, 'end': 1.5, 'text': 'สวัสดี\nทุกคน'}])
        self.assertIn('00:00:00,125 --> 00:00:01,500', text)
        self.assertIn('สวัสดี\nทุกคน', text)

    def test_burn_thai_subtitles_and_corrected_srt(self):
        if not self.pipeline.capabilities()['burn_ready']:
            self.skipTest('Thai font and libass required')
        original = self.job()
        baseline = self.pipeline.run(original, lambda s: None, lambda: False)
        draft = EditorDraft.model_validate(original['snapshot'])
        draft.subtitle_key = timeline_key(draft)
        draft.subtitle_duration = 2
        draft.subtitles = [Subtitle(start=.1, end=.9, text='สวัสดี แก้ไขซับแล้ว')]
        draft.burn_subtitles = True
        burned = self.pipeline.run(dict(id=uuid.uuid4().hex, kind='export', snapshot=draft.model_dump()), lambda s: None, lambda: False)
        self.assertIn('แก้ไขซับแล้ว', (self.root / burned['subtitle_path']).read_text(encoding='utf-8'))
        def frame(result):
            return subprocess.run(['ffmpeg', '-v', 'error', '-ss', '0.5', '-i', str(self.root / result['video_path']), '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], check=True, capture_output=True).stdout
        self.assertNotEqual(frame(baseline), frame(burned))


if __name__ == '__main__':
    unittest.main()
