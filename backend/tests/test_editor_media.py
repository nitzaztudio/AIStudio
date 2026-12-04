import io
import asyncio
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from app.services.editor_models import EditorDraft
from app.services.editor_pipeline import EditorPipeline


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pipeline = EditorPipeline(self.root)

    def service(self):
        from app.services.editor_media import EditorMedia
        return EditorMedia(self.pipeline)

    def test_invalid_upload_does_not_publish(self):
        service = self.service()
        for name, data in [('x.exe', b'bad'), ('x.mp4', b'not video')]:
            with self.assertRaises(ValueError):
                service.import_file(name, io.BytesIO(data))
        self.assertEqual(service.list_media(), [])
        self.assertEqual(list((self.root / 'videos').glob('*')), [])

    def test_disguised_remote_playlist_cannot_be_imported(self):
        playlist = b'#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nhttps://127.0.0.1:9/private.ts\n#EXT-X-ENDLIST\n'
        with self.assertRaises(ValueError):
            self.service().import_file('disguised.mp4', io.BytesIO(playlist))
        self.assertEqual(self.service().list_media(), [])

    def test_upload_reads_chunks_and_rejects_oversized_images(self):
        class Oversized:
            def __init__(self):
                self.calls = 0
            def read(self, size):
                if size > 1024 * 1024:
                    raise AssertionError('unbounded upload read')
                self.calls += 1
                return b'x' * size
        stream = Oversized()
        with self.assertRaises(ValueError):
            self.service().import_file('huge.png', stream)
        self.assertEqual(stream.calls, 11)
        self.assertEqual(self.service().list_media(), [])

    def test_waveform_rejects_paths_outside_library(self):
        for path in ['../secret.wav', 'https://example.com/a.mp4', 'videos/../../secret.mp4']:
            with self.assertRaises(ValueError):
                self.service().waveform(path)

    def test_preflight_collects_all_missing_references(self):
        draft = EditorDraft(shots=[{'path': 'videos/missing.mp4'}],
                            music=[{'path': 'videos/missing2.mp4'}],
                            layers=[{'kind': 'video', 'path': 'videos/missing3.mp4'}],
                            end_card={'image': 'a' * 32 + '.png'})
        result = self.service().preflight(draft)
        self.assertFalse(result['ok'])
        self.assertGreaterEqual(len(result['errors']), 4)

    def test_preflight_rejects_speed_adjusted_total_and_original_output_dimensions(self):
        info = dict(video=True, audio=True, width=6000, height=3000, duration=3601)
        (self.root / 'videos').mkdir()
        (self.root / 'videos/a.mp4').touch()
        with patch.object(self.pipeline, 'probe', return_value=info), patch.object(self.pipeline, 'capabilities', return_value={'render_ready': True}):
            result = self.service().preflight(EditorDraft(shots=[{'path': 'videos/a.mp4', 'speed': .25}]))
        self.assertFalse(result['ok'])
        self.assertTrue(any('4' in error for error in result['errors']))
        self.assertTrue(any('4096' in error for error in result['errors']))

    def test_preflight_includes_end_card_in_four_hour_limit(self):
        (self.root / 'videos').mkdir()
        (self.root / 'videos/a.mp4').touch()
        card = self.root / 'editor/end-cards' / ('a'*32 + '.png')
        card.parent.mkdir(parents=True)
        card.touch()
        info = dict(video=True, audio=True, width=160, height=90, duration=14399)
        with patch.object(self.pipeline, 'probe', return_value=info), patch.object(self.pipeline, 'capabilities', return_value={'render_ready': True}):
            result = self.service().preflight(EditorDraft(shots=[{'path': 'videos/a.mp4'}], end_card={'image': card.name, 'duration': 2}))
        self.assertFalse(result['ok'])

    def test_multipart_stream_stops_before_consuming_oversized_file_or_body(self):
        from app.services.editor_upload import BoundedMediaParser, UploadTooLarge
        from starlette.datastructures import Headers
        prefix = b'--test\r\nContent-Disposition: form-data; name="file"; filename="a.png"\r\n\r\n'
        async def run(limit, body_limit):
            consumed = []
            async def chunks():
                yield prefix
                for index in range(20):
                    consumed.append(index)
                    yield b'x' * 16
            with patch('app.services.editor_upload.IMAGE_UPLOAD_LIMIT', limit), patch('app.services.editor_upload.BODY_UPLOAD_LIMIT', body_limit):
                parser = BoundedMediaParser(Headers({'content-type': 'multipart/form-data; boundary=test'}), chunks())
                with self.assertRaises(UploadTooLarge):
                    await parser.parse()
                self.assertLess(len(consumed), 20)
                self.assertTrue(all(file.closed for file in parser._files_to_close_on_error))
        asyncio.run(run(32, 1000))
        asyncio.run(run(1000, len(prefix)+32))

    def test_multipart_limits_fields_headers_and_file_count(self):
        from app.services.editor_upload import BoundedMediaParser
        from starlette.datastructures import Headers
        from starlette.formparsers import MultiPartException
        file = b'--test\r\nContent-Disposition: form-data; name="file"; filename="a.mp4"\r\n\r\nx\r\n'
        field = b'--test\r\nContent-Disposition: form-data; name="image_seconds"\r\n\r\n5\r\n'
        bodies = [file + file + b'--test--\r\n', field + field + b'--test--\r\n',
                  field.replace(b'\r\n5\r\n', b'\r\n' + b'5'*65 + b'\r\n') + b'--test--\r\n',
                  file.replace(b'filename="a.mp4"', b'filename="' + b'a'*1000 + b'.mp4"') + b'--test--\r\n']
        async def run(body):
            async def chunks():
                yield body
            parser = BoundedMediaParser(Headers({'content-type': 'multipart/form-data; boundary=test'}), chunks())
            with patch('app.services.editor_upload.HEADER_LIMIT', 512), self.assertRaises(MultiPartException):
                await parser.parse()
            self.assertTrue(all(file.closed for file in parser._files_to_close_on_error))
        for body in bodies:
            asyncio.run(run(body))

    def test_routes_reject_invalid_upload_and_export_preflight(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.routers import editor
        app = FastAPI()
        app.include_router(editor.router, prefix='/api/editor')
        with patch.object(editor, 'media_service', self.service()):
            client = TestClient(app)
            self.assertEqual(client.get('/api/editor/media').json(), [])
            self.assertEqual(client.post('/api/editor/media', files={'file': ('bad.mp4', b'nope')}).status_code, 400)
            with patch('app.services.editor_upload.IMAGE_UPLOAD_LIMIT', 32):
                self.assertEqual(client.post('/api/editor/media', files={'file': ('large.png', b'x'*33)}).status_code, 413)
            self.assertEqual(client.get('/api/editor/waveform', params={'path': '../secret'}).status_code, 400)
            with patch.object(editor.editor_service, 'get_draft', return_value=EditorDraft(shots=[{'path': 'videos/missing.mp4'}]).model_dump()):
                self.assertEqual(client.post('/api/editor/jobs', json={'draft_id': 'a'*32, 'kind': 'export'}).status_code, 400)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
    def test_video_and_still_import_persist_and_waveform_is_bounded(self):
        video = self.root / 'input.mov'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                        'color=c=red:s=80x60:r=24:d=1', '-f', 'lavfi', '-i',
                        'sine=frequency=440:duration=1', '-c:v', 'libx264', '-t', '1', str(video)], check=True)
        with video.open('rb') as stream:
            record = self.service().import_file('holiday.mov', stream)
        self.assertEqual(record['label'], 'holiday.mov')
        self.assertTrue(record['has_audio'])
        self.assertTrue((self.root / record['thumbnail_path']).is_file())
        self.assertEqual(self.service().list_media(), [record])
        waveform = self.service().waveform(record['path'])
        self.assertTrue(waveform['has_audio'])
        self.assertTrue(0 < len(waveform['peaks']) <= 512)
        self.assertGreater(max(waveform['peaks']), 0)
        self.assertTrue(all(0 <= peak <= 1 for peak in waveform['peaks']))
        image = self.root / 'still.png'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                        'color=c=blue:s=80x60', '-frames:v', '1', str(image)], check=True)
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.routers import editor
        app = FastAPI()
        app.include_router(editor.router, prefix='/api/editor')
        with patch.object(editor, 'media_service', self.service()), image.open('rb') as stream:
            response = TestClient(app).post('/api/editor/media', files={'file': ('still.png', stream)}, data={'image_seconds': '2'})
        self.assertEqual(response.status_code, 201)
        still = response.json()
        self.assertAlmostEqual(still['duration'], 2, delta=.1)
        self.assertFalse(still['has_audio'])
        self.assertEqual(self.service().waveform(still['path'])['peaks'], [])
        result = self.service().preflight(EditorDraft(shots=[{'path': record['path'], 'trim_end': 5}]))
        self.assertTrue(any('trim' in error.lower() for error in result['errors']))
