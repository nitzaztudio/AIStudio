import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers import editor
from app.services.editor_service import EditorService
from app.services.editor_pipeline import EditorPipeline
from app.services.editor_media import EditorMedia


class EditorApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'videos').mkdir()
        (self.root / 'videos/a.mp4').write_bytes(b'fixture')
        self.pipeline = EditorPipeline(self.root)
        self.store = EditorService(self.root, self.pipeline)
        self.media = EditorMedia(self.pipeline)
        for name, value in [('editor_service', self.store), ('pipeline', self.pipeline), ('media_service', self.media)]:
            patcher = patch.object(editor, name, value)
            patcher.start(); self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(editor.router, prefix='/api/editor')
        self.client = TestClient(app)

    def test_delete_draft_preserves_media_other_drafts_and_job_history(self):
        draft=self.client.post('/api/editor/drafts',json={'title':'Delete me','shots':[{'path':'videos/a.mp4'}]}).json()
        other=self.client.post('/api/editor/drafts',json={'title':'Keep me'}).json()
        with patch.object(self.pipeline,'capabilities',return_value={'render_ready':True}):
            job=self.store.submit(draft['id'],'export')
        rendered=self.root/'videos/export.mp4'
        rendered.write_bytes(b'completed video')
        self.store._update_job(job['id'],status='completed',result={'video_path':'videos/export.mp4'})
        response=self.client.delete(f'/api/editor/drafts/{draft["id"]}',params={'revision':draft['revision']})
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.json()['deleted'])
        self.assertEqual(self.client.get(f'/api/editor/drafts/{draft["id"]}').status_code,404)
        self.assertEqual([item['id'] for item in self.client.get('/api/editor/drafts').json()],[other['id']])
        self.assertEqual((self.root/'videos/a.mp4').read_bytes(),b'fixture')
        self.assertEqual(rendered.read_bytes(),b'completed video')
        self.assertEqual(self.client.get(f'/api/editor/jobs/{job["id"]}/download/video').status_code,200)

    def test_delete_requires_current_revision_and_no_active_jobs(self):
        draft=self.client.post('/api/editor/drafts',json={'shots':[{'path':'videos/a.mp4'}]}).json()
        endpoint=f'/api/editor/drafts/{draft["id"]}'
        self.assertEqual(self.client.delete(endpoint,params={'revision':99}).status_code,409)
        with patch.object(self.pipeline,'capabilities',return_value={'render_ready':True,'transcribe_ready':True}):
            for kind in ('export','transcribe'):
                job=self.store.submit(draft['id'],kind)
                for status in ('queued','running'):
                    self.store._update_job(job['id'],status=status)
                    self.assertEqual(self.client.delete(endpoint,params={'revision':draft['revision']}).status_code,409)
                    self.assertEqual(self.client.get(endpoint).status_code,200)
                self.store._update_job(job['id'],status='cancelled')
        self.assertEqual(self.client.delete(endpoint,params={'revision':draft['revision']}).status_code,200)
        self.assertEqual(self.client.post(f'/api/editor/jobs/{job["id"]}/retry').status_code,404)
        self.assertEqual(self.client.delete(endpoint,params={'revision':draft['revision']}).status_code,404)
        self.assertEqual(self.client.delete('/api/editor/drafts/invalid',params={'revision':1}).status_code,404)

    def test_save_submit_snapshot_duplicate_and_cancel(self):
        payload = {'title': 'EP 1', 'shots': [{'path': 'videos/a.mp4'}]}
        response = self.client.post('/api/editor/drafts', json=payload)
        self.assertEqual(response.status_code, 201)
        draft = response.json()
        with patch.object(self.pipeline, 'capabilities', return_value={'render_ready': True}), \
                patch.object(self.media, 'preflight', return_value={'ok': True, 'errors': [], 'warnings': []}):
            job = self.client.post('/api/editor/jobs', json={'draft_id': draft['id'], 'kind': 'export'})
            self.assertEqual(job.status_code, 202)
        copied = self.client.post(f'/api/editor/drafts/{draft["id"]}/duplicate')
        self.assertEqual(copied.status_code, 201)
        self.assertNotEqual(copied.json()['id'], draft['id'])
        self.assertEqual(self.client.post(f'/api/editor/jobs/{job.json()["id"]}/cancel').json()['status'], 'cancelled')
        self.assertEqual(self.client.get('/api/editor/jobs').status_code, 200)

    def test_layers_persist_duplicate_and_snapshot_without_mutating_saved_jobs(self):
        payload={'shots':[{'path':'videos/a.mp4'}], 'layers':[
            {'kind':'video','path':'videos/a.mp4','start':0,'end':1},
            {'kind':'text','text':'ข้อความไทย','start':0,'end':1}]}
        response=self.client.post('/api/editor/drafts',json=payload)
        self.assertEqual(response.status_code,201)
        draft=response.json()
        with patch.object(self.pipeline,'capabilities',return_value={'render_ready':True,'layers_ready':True}):
            job=self.store.submit(draft['id'],'export')
        draft['layers'][1]['text']='แก้แล้ว'
        saved=self.client.put(f'/api/editor/drafts/{draft["id"]}',json=draft)
        self.assertEqual(saved.status_code,200)
        self.assertEqual(self.store.get_job(job['id'])['snapshot']['layers'][1]['text'],'ข้อความไทย')
        copied=self.client.post(f'/api/editor/drafts/{draft["id"]}/duplicate').json()
        self.assertEqual(copied['layers'],saved.json()['layers'])
        draft=saved.json();draft['layers'][0]['path']='videos/missing.mp4'
        self.assertEqual(self.client.put(f'/api/editor/drafts/{draft["id"]}',json=draft).status_code,404)

    def test_text_requires_font_capability_and_font_paths_are_not_user_controlled(self):
        draft=self.client.post('/api/editor/drafts',json={'shots':[{'path':'videos/a.mp4'}],
                'layers':[{'kind':'text','text':'ทดสอบ'}]}).json()
        with patch.object(self.pipeline,'capabilities',return_value={'render_ready':True,'layers_ready':False}):
            self.assertEqual(self.client.post('/api/editor/jobs',json={'draft_id':draft['id'],'kind':'export'}).status_code,400)
        self.assertEqual(self.client.get('/api/editor/fonts/secret').status_code,422)

    def test_invalid_inputs_and_no_partial_download(self):
        for payload in [{'shots': [{'path': '../secret.mp4'}]}, {'master_volume': -1}, {'end_card': {'image': '../secret', 'duration': 5}}]:
            self.assertEqual(self.client.post('/api/editor/drafts', json=payload).status_code, 422)
        self.assertEqual(self.client.get('/api/editor/drafts/unknown').status_code, 404)
        self.assertEqual(self.client.post('/api/editor/end-cards', files={'file': ('bad.png', b'bad', 'image/png')}).status_code, 400)
        self.assertEqual(self.client.post('/api/editor/audio', files={'file': ('bad.mp3', b'bad', 'audio/mpeg')}).status_code, 400)
        draft = self.client.post('/api/editor/drafts', json={'shots': [{'path': 'videos/a.mp4'}]}).json()
        self.assertEqual(self.client.get(f'/api/editor/drafts/{draft["id"]}/subtitles').status_code, 409)
        with patch.object(self.pipeline, 'capabilities', return_value={'render_ready': True}):
            job = self.store.submit(draft['id'], 'export')
        self.assertEqual(self.client.get(f'/api/editor/jobs/{job["id"]}/download/video').status_code, 409)


if __name__ == '__main__':
    unittest.main()
