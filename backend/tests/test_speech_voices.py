import io
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from app.services.speech_voice_service import VoiceStore
from app.services.speech_service import SpeechError, SpeechService, build_workflow

MODEL = 'dots.tts SOAR BF16 (auto-download)'
INFO = {'DotsTTSLoadModel': {'input': {'required': {'model': [[MODEL]]}}},
        'DotsTTSGenerate': {}, 'DotsTTSVoiceClone': {}, 'LoadAudio': {}, 'SaveAudioMP3': {}, 'SaveAudio': {}}


def clip(seconds=4):
    stream = io.BytesIO()
    with wave.open(stream, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(b'\x01\x00' * int(24000 * seconds))
    return stream.getvalue()


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = VoiceStore(self.root / 'voices')

    def create_voice(self, **kwargs):
        return self.store.create(name=kwargs.get('name', 'เสียงผู้หญิง'), gender=kwargs.get('gender', 'female'),
                                 reference_text=kwargs.get('reference_text', 'สวัสดีค่ะ ยินดีต้อนรับ'),
                                 filename=kwargs.get('filename', 'sample.wav'), data=kwargs.get('data', clip()))

    def test_profile_persists_with_normalized_preview(self):
        voice = self.create_voice()
        self.assertEqual(voice['gender'], 'female')
        self.assertAlmostEqual(voice['duration'], 4, places=1)
        restarted = VoiceStore(self.root / 'voices')
        self.assertEqual(restarted.list_voices()[0]['id'], voice['id'])
        with wave.open(str(restarted.get_audio(voice['id']))) as wav:
            self.assertEqual((wav.getframerate(), wav.getnchannels()), (24000, 1))

    def test_invalid_media_and_profile_fields_rejected(self):
        for kwargs in [{'data': b'bad-audio'}, {'filename': 'sample.exe'}, {'name': ' '},
                       {'gender': 'invalid'}, {'reference_text': ''}, {'data': clip(1)}, {'data': clip(16)},
                       {'data': b'0' * (20 * 1024 * 1024 + 1)}]:
            with self.subTest(kwargs=list(kwargs)):
                with self.assertRaises(SpeechError):
                    self.create_voice(**kwargs)
        self.assertEqual(self.store.list_voices(), [])

    def test_safe_preview_and_deletion(self):
        voice = self.create_voice()
        for bad in ['../config', 'C:\\secret', 'unknown']:
            with self.assertRaises(SpeechError):
                self.store.get_audio(bad)
        self.store.delete(voice['id'])
        self.assertEqual(self.store.list_voices(), [])
        with self.assertRaises(SpeechError):
            self.store.get_audio(voice['id'])

    def test_reference_is_uploaded_to_current_comfyui(self):
        voice = self.create_voice()
        with patch('app.services.speech_voice_service.comfy.upload_image_bytes', return_value={
            'name': 'remote.wav', 'subfolder': 'voices'
        }) as upload:
            prepared = self.store.prepare(voice['id'])
        self.assertEqual(prepared['audio'], 'voices/remote.wav')
        self.assertEqual(prepared['reference_text'], voice['reference_text'])
        self.assertTrue(upload.call_args.args[1].startswith(b'RIFF'))

    def test_clone_graph_and_default_graph(self):
        voice = {'audio': 'voices/example.wav', 'reference_text': 'สวัสดีค่ะ'}
        graph = build_workflow('ทดสอบ', MODEL, 42, 'mp3', 'abc', voice=voice)
        self.assertEqual(graph['2']['class_type'], 'DotsTTSVoiceClone')
        self.assertEqual(graph['2']['inputs']['reference_audio'], ['4', 0])
        self.assertEqual(graph['4']['inputs']['audio'], 'voices/example.wav')
        self.assertEqual(graph['2']['inputs']['reference_text'], 'สวัสดีค่ะ')
        self.assertEqual(build_workflow('ทดสอบ', MODEL, 42, 'mp3', 'abc')['2']['class_type'], 'DotsTTSGenerate')

    def test_selected_voice_metadata_is_saved_with_job(self):
        voice = self.create_voice()
        service = SpeechService(self.root, voice_store=self.store)
        with patch('app.services.speech_service.node_info', return_value=INFO), patch(
            'app.services.speech_voice_service.comfy.upload_image_bytes', return_value={'name':'sample.wav'}
        ), patch('app.services.speech_service.comfy.submit_prompt', return_value=('prompt','client',{})) as submit:
            job = service.create('ทดสอบเสียง', MODEL, 42, voice_id=voice['id'])
        self.assertEqual(job['voice_name'], voice['name'])
        self.assertEqual(job['voice_id'], voice['id'])
        self.assertEqual(submit.call_args.args[0]['2']['class_type'], 'DotsTTSVoiceClone')
        self.store.delete(voice['id'])
        self.assertEqual(service.list_jobs()[0]['voice_name'], voice['name'])

    def test_unknown_voice_or_missing_clone_node_blocks_submit(self):
        service = SpeechService(self.root, voice_store=self.store)
        voice = self.create_voice()
        with patch('app.services.speech_service.node_info', return_value=INFO), patch(
            'app.services.speech_service.comfy.submit_prompt'
        ) as submit:
            with self.assertRaises(SpeechError):
                service.create('ทดสอบ', MODEL, 42, voice_id='f' * 32)
            submit.assert_not_called()
        limited = {k:v for k,v in INFO.items() if k != 'DotsTTSVoiceClone'}
        with patch('app.services.speech_service.node_info', return_value=limited):
            self.assertTrue(service.status()['ready'])
            self.assertFalse(service.status()['voice_cloning_ready'])
            with self.assertRaises(SpeechError):
                service.create('ทดสอบ', MODEL, 42, voice_id=voice['id'])


if __name__ == '__main__':
    unittest.main()
