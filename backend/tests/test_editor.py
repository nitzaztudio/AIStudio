import tempfile
import threading
import time
import unittest
from pathlib import Path

from pydantic import ValidationError

from app.services.editor_models import EditorDraft, Subtitle, timeline_key
from app.services.editor_service import EditorService, EditorError


class FakePipeline:
    def __init__(self):
        self.started = threading.Event()
        self.release = threading.Event()

    def capabilities(self):
        return {'render_ready': True, 'transcribe_ready': True, 'burn_ready': True}

    def run(self, job, stage, cancelled):
        self.started.set()
        stage('transcribing')
        while not self.release.wait(.01):
            if cancelled():
                raise InterruptedError('cancelled')
        if cancelled():
            raise InterruptedError('cancelled')
        return {'segments': [{'start': 0, 'end': .8, 'text': 'สวัสดี'}], 'duration': 1}


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'videos').mkdir()
        (self.root / 'videos/a.mp4').write_bytes(b'fixture')
        (self.root / 'videos/b.mp4').write_bytes(b'fixture')
        self.pipeline = FakePipeline()
        self.store = EditorService(self.root, self.pipeline)
        self.addCleanup(self.store.stop_worker)

    def draft(self, **kwargs):
        return self.store.save_draft(EditorDraft(title='EP 1', shots=[{'path': 'videos/a.mp4'}], **kwargs))

    def wait_job(self, id):
        for _ in range(300):
            job = self.store.get_job(id)
            if job['status'] in ('completed', 'cancelled', 'failed'):
                return job
            time.sleep(.01)
        self.fail('worker did not finish')

    def test_draft_persistence_duplication_and_validation(self):
        draft = self.draft()
        restarted = EditorService(self.root, self.pipeline)
        self.assertEqual(restarted.get_draft(draft['id'])['title'], 'EP 1')
        copy = self.store.duplicate(draft['id'])
        self.assertNotEqual(copy['id'], draft['id'])
        self.assertEqual(copy['shots'], draft['shots'])
        for path in ['../secret', 'videos/../../secret', 'https://host/a.mp4', 'C:/secret.mp4']:
            with self.subTest(path=path), self.assertRaises((ValidationError, EditorError)):
                self.store.save_draft(EditorDraft(shots=[{'path': path}]))
        for volume in [-1, 2.01, float('nan'), float('inf')]:
            with self.assertRaises(ValidationError):
                EditorDraft(master_volume=volume)
        with self.assertRaises(ValidationError):
            Subtitle(start=2, end=1, text='bad')
        for id in ['../secret', 'unknown', 'a/b']:
            with self.assertRaises(EditorError):
                self.store.get_draft(id)

    def test_subtitles_invalidated_only_by_timeline_changes(self):
        draft = self.draft()
        data = EditorDraft.model_validate(draft)
        data.subtitle_key = timeline_key(data)
        data.subtitles = [Subtitle(start=0, end=.8, text='สวัสดี')]
        data.subtitle_duration = 1
        saved = self.store.save_draft(data, draft['id'])
        data = EditorDraft.model_validate(saved)
        data.shots[0].volume = 0
        saved = self.store.save_draft(data, draft['id'])
        self.assertEqual(len(saved['subtitles']), 1)
        data = EditorDraft.model_validate(saved)
        data.shots.append(data.shots[0].model_copy())
        result = self.store.save_draft(data, draft['id'])
        self.assertEqual(result['subtitles'][0]['text'], 'สวัสดี')
        self.assertIsNone(result['subtitle_key'])

    def test_immutable_jobs_and_stale_transcription(self):
        draft = self.draft()
        job = self.store.submit(draft['id'], 'transcribe')
        self.store.start_worker()
        self.assertTrue(self.pipeline.started.wait(2))
        data = EditorDraft.model_validate(draft)
        data.shots[0].path = 'videos/b.mp4'
        self.store.save_draft(data, draft['id'])
        self.pipeline.release.set()
        done = self.wait_job(job['id'])
        self.assertEqual(done['status'], 'completed')
        self.assertEqual(done['snapshot']['shots'][0]['path'], 'videos/a.mp4')
        self.assertEqual(self.store.get_draft(draft['id'])['subtitles'], [])
        self.assertFalse(done['result']['applied'])

    def test_cancel_queued_and_running(self):
        draft = self.draft()
        first = self.store.submit(draft['id'], 'transcribe')
        self.assertEqual(self.store.cancel(first['id'])['status'], 'cancelled')
        second = self.store.submit(draft['id'], 'transcribe')
        self.store.start_worker()
        self.assertTrue(self.pipeline.started.wait(2))
        self.store.cancel(second['id'])
        self.assertEqual(self.wait_job(second['id'])['status'], 'cancelled')

    def test_restart_preserves_queue_and_marks_interrupted(self):
        draft = self.draft()
        queued = self.store.submit(draft['id'], 'transcribe')
        interrupted = self.store.submit(draft['id'], 'export')
        self.store._update_job(interrupted['id'], status='running')
        restarted = EditorService(self.root, self.pipeline)
        restarted.recover()
        self.assertEqual(restarted.get_job(queued['id'])['status'], 'queued')
        self.assertEqual(restarted.get_job(interrupted['id'])['status'], 'failed')

    def test_stale_save_cannot_erase_completed_transcription(self):
        draft = self.draft()
        job = self.store.submit(draft['id'], 'transcribe')
        self.pipeline.release.set()
        self.store.start_worker()
        self.assertEqual(self.wait_job(job['id'])['status'], 'completed')
        stale = EditorDraft.model_validate(draft)
        stale.title = 'EP changed while transcribing'
        with self.assertRaises(EditorError) as failure:
            self.store.save_draft(stale, draft['id'])
        self.assertEqual(failure.exception.status, 409)
        self.assertEqual(len(self.store.get_draft(draft['id'])['subtitles']), 1)

    def test_history_sync_marker_persists_and_deleted_result_is_unavailable(self):
        draft = self.draft()
        job = self.store.submit(draft['id'], 'export')
        video = self.root / f'videos/editor_{job["id"]}.mp4'
        video.write_bytes(b'export fixture')
        self.store._update_job(job['id'], status='completed', result={'video_path': f'videos/{video.name}'})
        self.store.mark_history_synced(job['id'])
        restarted = EditorService(self.root, self.pipeline)
        self.assertTrue(restarted.get_job(job['id'])['history_synced'])
        video.unlink()
        self.assertFalse(restarted.get_job(job['id'])['files_available'])


if __name__ == '__main__':
    unittest.main()
