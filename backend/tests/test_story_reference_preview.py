import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers import uploads


class ReferencePreviewTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(uploads.router, prefix='/api/uploads')
        self.client = TestClient(app)

    def test_local_preview_is_bounded_to_input_images(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(uploads.config, 'COMFYUI_IS_REMOTE', False), patch.object(uploads.config, 'COMFYUI_INPUT_DIR', Path(directory)):
            (Path(directory) / 'sample.png').write_bytes(b'png-image')
            response = self.client.get('/api/uploads/reference-image', params={'name': 'sample.png'})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, b'png-image')
            self.assertEqual(response.headers['x-content-type-options'], 'nosniff')
            for name in ('../secret.png', '/secret.png', 'a.svg', 'a.mp4'):
                self.assertEqual(self.client.get('/api/uploads/reference-image', params={'name': name}).status_code, 400)
            self.assertEqual(self.client.get('/api/uploads/reference-image', params={'name': 'missing.png'}).status_code, 404)

    def test_remote_preview_uses_comfy_input_view(self):
        with patch.object(uploads.config, 'COMFYUI_IS_REMOTE', True), patch.object(uploads.comfyui_client, 'get_input_image', return_value=(b'image', 'image/png')) as view:
            response = self.client.get('/api/uploads/reference-image', params={'name': 'folder/sample.png'})
            self.assertEqual(response.status_code, 200)
            view.assert_called_once_with('folder/sample.png')
            self.assertEqual(response.content, b'image')
