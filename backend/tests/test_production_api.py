import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers import production
from app.services.production_service import ProductionStore
from test_production import FakeComfy, GRAPH


class ProductionApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.comfy = FakeComfy()
        self.store = ProductionStore(Path(self.tmp.name), self.comfy)
        patcher = patch.object(production, 'store', self.store)
        patcher.start()
        self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(production.router, prefix='/api/production')
        self.client = TestClient(app)

    def test_offline_validation_and_bad_input_do_not_submit(self):
        self.assertEqual(self.client.get('/api/production/profiles').json(), [])
        self.assertEqual(self.client.post('/api/production/profiles', json={'name': 'x', 'stage': 'music', 'workflow': {'nodes': []}}).status_code, 400)
        self.assertEqual(self.client.post('/api/production/profiles', json={'name': 'x', 'stage': 'unknown', 'workflow': GRAPH}).status_code, 422)
        with patch.object(self.comfy, 'object_info', side_effect=RuntimeError('offline')):
            self.assertEqual(self.client.post('/api/production/preflight', json={'workflow': GRAPH}).status_code, 502)
        self.assertEqual(self.comfy.submissions, 0)

    def test_saved_profile_run_and_recorded_asset_only(self):
        profile = self.client.post('/api/production/profiles', json={'name': 'image', 'stage': 'storyboard', 'workflow': GRAPH}).json()
        self.assertTrue(profile['id'])
        response = self.client.post('/api/production/jobs', json={'profile_id': profile['id'], 'request_id': 'api-request-1'})
        self.assertEqual(response.status_code, 202)
        job = response.json()
        self.comfy.entry = {'status': {'completed': True, 'status_str': 'success'}, 'outputs': {'2': {'images': [{'filename': 'image.png'}]}}}
        self.assertEqual(self.client.post(f'/api/production/jobs/{job["id"]}/refresh').json()['status'], 'completed')
        self.assertEqual(self.client.get(f'/api/production/jobs/{job["id"]}/assets/0').content, b'output')
        self.assertEqual(self.client.get(f'/api/production/jobs/{job["id"]}/assets/8').status_code, 400)
        self.assertEqual(self.client.get('/api/production/jobs/no-such-job').status_code, 400)

    def test_editor_transfer_calls_existing_importer_with_recorded_file(self):
        profile = self.store.save_profile(production.WorkflowProfile(name='image', stage='storyboard', workflow=GRAPH))
        job = self.store.run(production.RunRequest(profile_id=profile['id'], request_id='api-request-2'))
        self.comfy.entry = {'status': {'completed': True}, 'outputs': {'2': {'images': [{'filename': 'image.png'}]}}}
        self.store.refresh(job['id'])
        with patch('app.routers.editor.media_service.import_file', return_value={'path': 'videos/import.mp4'}) as importer:
            result = self.client.post(f'/api/production/jobs/{job["id"]}/editor', json={'asset_index': 0, 'image_seconds': 8})
            self.assertEqual(result.status_code, 201)
            self.assertEqual(importer.call_args.args[2], 8)
