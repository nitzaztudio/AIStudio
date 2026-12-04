import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routers import story
from app.services.story_import import parse_story_import, MAX_IMPORT_BYTES
from app.services.story_service import StoryService, shots


def script():
    return {'title': 'จาก AI', 'chapters': [{'title': 'ตอนแรก', 'scenes': [
        {'title': 'เช้า', 'shots': [{'prompt': 'A sunrise', 'duration_seconds': 8,
        'approved': True, 'review_token': 'bad', 'job_id': 'old', 'id': 'old'}]}]}]}


class StoryImportTests(unittest.TestCase):
    def test_plain_text_is_premise(self):
        result = parse_story_import('เด็กเดินทางกลับบ้าน')
        self.assertEqual(result['plan']['premise'], 'เด็กเดินทางกลับบ้าน')
        self.assertEqual(result['counts']['shots'], 0)

    def test_fenced_json_fresh_ids_and_metadata(self):
        text = '```json\n' + json.dumps(script()) + '\n```'
        first = parse_story_import(text)
        second = parse_story_import(text)
        shot = shots(first['plan'])[0]
        self.assertFalse(shot['approved'])
        self.assertIsNone(shot['review_token'])
        self.assertIsNone(shot['job_id'])
        self.assertIsNone(shot['produced_fingerprint'])
        self.assertNotEqual(shot['id'], shots(second['plan'])[0]['id'])
        self.assertEqual(first['counts'], {'chapters': 1, 'scenes': 1, 'shots': 1})
        self.assertEqual(first['plan']['chapters'][0]['scenes'][0]['duration_seconds'], 8)

    def test_invalid_input_does_not_silently_become_plain_text(self):
        for value in ['', '{broken', '```json\n{bad}\n```', '[]', '{}',
                      '{"chapters":null}', '{"chapters":[{"scenes":"bad"}]}',
                      json.dumps({'unknown': 'ignored?'}),
                      json.dumps({'chapters': [], 'shot_seconds': 900}),
                      'x' * (MAX_IMPORT_BYTES + 1)]:
            with self.subTest(value=value[:70]), self.assertRaises(ValueError):
                parse_story_import(value)

    def test_characters_must_exist_in_selected_project(self):
        cast = [{'id': 'a' * 32, 'outfits': []}]
        data = script()
        data['characters'] = [{'id': 'a' * 32}]
        data['chapters'][0]['scenes'][0]['shots'][0]['characters'] = [{'id': 'a' * 32}]
        text = json.dumps(data)
        with self.assertRaises(ValueError):
            parse_story_import(text)
        result = parse_story_import(text, 'project', lambda project: cast)
        self.assertEqual(result['plan']['project_id'], 'project')
        with self.assertRaises(ValueError):
            parse_story_import(text, 'project', lambda project: [])

    def test_deeply_nested_field_is_a_validation_error(self):
        content = '{"premise":' + '[' * 600 + '0' + ']' * 600 + '}'
        with self.assertRaises(ValueError):
            parse_story_import(content)

    def test_preview_and_save_use_same_validation_and_never_generate(self):
        with tempfile.TemporaryDirectory() as root:
            service = StoryService(Path(root))
            with patch.object(story, 'story_service', service):
                app = FastAPI()
                app.include_router(story.router, prefix='/api/story')
                client = TestClient(app)
                body = {'content': json.dumps(script())}
                preview = client.post('/api/story/import/preview', json=body)
                self.assertEqual(preview.status_code, 200, preview.text)
                self.assertEqual(service.list_plans(), [])
                saved = client.post('/api/story/import', json=body)
                self.assertEqual(saved.status_code, 201, saved.text)
                self.assertEqual(saved.json()['title'], preview.json()['plan']['title'])
                self.assertFalse(shots(saved.json())[0]['approved'])
                self.assertEqual(service.list_jobs(), [])
                self.assertEqual(len(service.list_plans()), 1)
                for endpoint in ('/import', '/import/preview'):
                    self.assertEqual(client.post('/api/story' + endpoint, json={'content': '{bad'}).status_code, 400)
                    nested = '{"premise":' + '[' * 600 + '0' + ']' * 600 + '}'
                    self.assertEqual(client.post('/api/story' + endpoint, json={'content': nested}).status_code, 400)
                template = client.get('/api/story/import/template')
                self.assertEqual(template.status_code, 200)
                self.assertIn('chapters', template.json()['example'])


if __name__ == '__main__':
    unittest.main()
