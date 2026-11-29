import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services.speech_service import SpeechService, SpeechError, build_workflow


MODEL = 'dots.tts SOAR BF16 (auto-download)'
INFO = {
    'DotsTTSLoadModel': {'input': {'required': {'model': [[MODEL]]}}},
    'DotsTTSGenerate': {}, 'SaveAudioMP3': {}, 'SaveAudio': {},
}


class SpeechTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        queue_patch = patch('app.services.speech_service.comfy._http_request', return_value={'queue_running': [], 'queue_pending': []})
        queue_patch.start()
        self.addCleanup(queue_patch.stop)
        self.service = SpeechService(Path(self.tmp.name))

    def create(self, text='สวัสดีครับ', **kwargs):
        with patch('app.services.speech_service.node_info', return_value=INFO), patch(
            'app.services.speech_service.comfy.submit_prompt', return_value=('prompt-1', 'client', {})
        ):
            return self.service.create(text=text, model=MODEL, seed=42, **kwargs)

    def test_thai_audio_workflow(self):
        workflow = build_workflow('สวัสดีครับ', MODEL, 42, 'mp3', 'abc')
        self.assertEqual(workflow['2']['inputs']['language'], 'TH')
        self.assertEqual(workflow['2']['inputs']['text'], 'สวัสดีครับ')
        self.assertEqual(workflow['3']['class_type'], 'SaveAudioMP3')
        self.assertFalse(workflow['1']['inputs']['compile'])
        self.assertEqual(workflow['1']['inputs']['attention'], 'sdpa')

    def test_validation(self):
        for text in ['', '   ', 'ก' * 1001]:
            with self.assertRaises(SpeechError):
                self.create(text)
        with self.assertRaises(SpeechError):
            self.create(format='exe')

    def test_missing_node_blocks_submission(self):
        with patch('app.services.speech_service.node_info', return_value={}):
            self.assertFalse(self.service.status()['ready'])
            with self.assertRaises(SpeechError):
                self.service.create('สวัสดี', MODEL, 42)

    def test_history_survives_restart_and_offline_connection(self):
        job = self.create()
        restarted = SpeechService(Path(self.tmp.name))
        with patch('app.services.speech_service.comfy.get_history', side_effect=RuntimeError('offline')):
            jobs = restarted.reconcile_jobs()
        self.assertEqual(jobs[0]['id'], job['id'])
        self.assertEqual(jobs[0]['status'], 'PENDING')
        self.assertIn('offline', jobs[0]['connection_error'])

    def test_completed_download_is_persisted(self):
        job = self.create()
        entry = {'status': {'completed': True, 'status_str': 'success'},
                 'outputs': {'3': {'audio': [{'filename': 'voice.mp3', 'type': 'output'}]}}}
        def download(info, destination):
            destination.write_bytes(b'ID3test-audio')
        with patch('app.services.speech_service.comfy.get_history', return_value={'prompt-1': entry}), patch(
            'app.services.speech_service.comfy.download_output_file', side_effect=download
        ):
            result = self.service.reconcile_jobs()[0]
        self.assertEqual(result['status'], 'DONE')
        self.assertEqual(self.service.get_audio(job['id']).read_bytes(), b'ID3test-audio')
        self.assertEqual(SpeechService(Path(self.tmp.name)).list_jobs()[0]['status'], 'DONE')

    def test_failure_and_missing_audio_are_not_success(self):
        for entry in [
            {'status': {'status_str': 'error', 'messages': [['execution_error', {'exception_message': 'CUDA out of memory'}]]}},
            {'status': {'completed': True, 'status_str': 'success'}, 'outputs': {}},
            {'status': {'completed': False, 'messages': [['execution_interrupted', {}]]}},
        ]:
            with self.subTest(entry=entry):
                self.create()
                with patch('app.services.speech_service.comfy.get_history', return_value={'prompt-1': entry}):
                    jobs = self.service.reconcile_jobs()
                self.assertEqual(jobs[0]['status'], 'FAILED')

    def test_path_traversal_and_unfinished_audio_rejected(self):
        job = self.create()
        for job_id in ['../config', 'C:\\secret', job['id']]:
            with self.assertRaises(SpeechError):
                self.service.get_audio(job_id)

    def test_history_reads_do_not_contact_comfyui(self):
        job = self.create()
        with patch('app.services.speech_service.comfy.get_history') as network:
            self.assertEqual(self.service.list_jobs()[0]['id'], job['id'])
            network.assert_not_called()

    def test_worker_collects_audio_without_page_polling(self):
        self.create()
        entry = {'status': {'completed': True}, 'outputs': {'3': {'audio': [{'filename': 'a.mp3'}]}}}
        import threading
        downloaded = threading.Event()
        def download(info, destination):
            destination.write_bytes(b'audio')
            downloaded.set()
        with patch('app.services.speech_service.comfy.get_history', return_value={'prompt-1': entry}), patch(
            'app.services.speech_service.comfy.download_output_file', side_effect=download
        ):
            self.service.start_worker()
            try:
                self.assertTrue(downloaded.wait(2))
            finally:
                self.service.stop_worker()
        self.assertEqual(self.service.list_jobs()[0]['status'], 'DONE')
    def test_video_interrupt_targets_its_prompt(self):
        from app.services.comfyui_client import interrupt_comfyui
        with patch('app.services.comfyui_client._http_request') as http:
            self.assertTrue(interrupt_comfyui('video-prompt'))
        self.assertEqual(http.call_args.kwargs['payload'], {'prompt_id': 'video-prompt'})

    def test_offline_worker_preserves_newly_accepted_submission(self):
        job = self.create()
        submitted = dict(job)
        job.update(status='SUBMITTING', prompt_id=None)
        self.service._save(job)
        def accepted_before_queue_failure(*args, **kwargs):
            self.service._save(submitted)
            raise RuntimeError('offline')
        with patch('app.services.speech_service.comfy._http_request', side_effect=accepted_before_queue_failure):
            self.service.reconcile_jobs()
        result = self.service.list_jobs()[0]
        self.assertEqual(result['prompt_id'], 'prompt-1')
        self.assertEqual(result['status'], 'PENDING')

    def test_unknown_model_rejected(self):
        with patch('app.services.speech_service.node_info', return_value=INFO):
            with self.assertRaises(SpeechError):
                self.service.create('สวัสดี', 'unknown', 42)


if __name__ == '__main__':
    unittest.main()
