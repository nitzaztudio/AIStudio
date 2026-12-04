import unittest
from unittest.mock import patch
import httpx
import story_import_server as server


class StoryImportMcpTests(unittest.TestCase):
    def test_import_defaults_to_preview(self):
        with patch.object(server, 'api', return_value={'counts': {'shots': 1}}) as api:
            result = server.h3_story_import('{"premise":"Story"}')
            self.assertFalse(result['saved'])
            self.assertEqual(api.call_args.args[:2], ('POST', '/api/story/import/preview'))

    def test_confirm_saves_new_draft(self):
        with patch.object(server, 'api', return_value={'id': 'a' * 32}) as api:
            result = server.h3_story_import('Story', confirm=True)
            self.assertTrue(result['saved'])
            self.assertEqual(api.call_args.args[:2], ('POST', '/api/story/import'))

    def test_client_cannot_call_production_or_arbitrary_urls(self):
        for method, path in [('POST', '/api/generations/'), ('DELETE', '/api/story/'),
                             ('GET', 'https://example.com'), ('POST', '/api/story/a/write')]:
            with self.assertRaises(ValueError):
                server.api(method, path)
        with self.assertRaises(ValueError):
            server.h3_story_import('x' * 2_000_001)

    def test_schema_and_list(self):
        with patch.object(server, 'api', return_value={'example': {}}) as api:
            server.h3_story_import_format()
            self.assertEqual(api.call_args.args[:2], ('GET', '/api/story/import/template'))
            server.h3_story_list()
            self.assertEqual(api.call_args.args[:2], ('GET', '/api/story/'))

    def test_backend_errors_are_useful_without_dumping_response_body(self):
        transport = httpx.MockTransport(lambda req: httpx.Response(400, json={'detail': 'Invalid JSON'}))
        real_client = httpx.Client
        with patch.object(server.httpx, 'Client', side_effect=lambda **kw: real_client(transport=transport, **kw)):
            with self.assertRaisesRegex(ValueError, 'Invalid JSON'):
                server.api('POST', '/api/story/import/preview', {'content': '{bad'})


if __name__ == '__main__':
    unittest.main()
