import base64
import hashlib
import unittest
from urllib.parse import urlparse, parse_qs

from starlette.testclient import TestClient
from story_import_server import build_server

ORIGIN = 'https://h3.example.com'
SECRET = 'owner-setup-secret-' + 'x' * 40


class ImportOAuthTests(unittest.TestCase):
    def setUp(self):
        self.mcp = build_server(ORIGIN, SECRET)
        self.client = self.enterContext(TestClient(self.mcp.streamable_http_app(), base_url=ORIGIN))

    def test_unauthenticated_mcp_rejected_and_metadata_public(self):
        response = self.client.post('/mcp', json={})
        self.assertEqual(response.status_code, 401)
        self.assertIn('resource_metadata', response.headers['www-authenticate'])
        metadata = self.client.get('/.well-known/oauth-authorization-server')
        self.assertEqual(metadata.status_code, 200)
        self.assertIn('S256', metadata.json()['code_challenge_methods_supported'])

    def register(self):
        response = self.client.post('/register', json={
            'client_name': 'Test client', 'redirect_uris': ['https://client.example/callback'],
            'token_endpoint_auth_method': 'none',
            'grant_types': ['authorization_code', 'refresh_token'], 'response_types': ['code']})
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()['client_id']

    def test_owner_consent_pkce_code_replay_refresh_and_revoke(self):
        client_id = self.register()
        verifier = 'a' * 64
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        params = {'client_id': client_id, 'redirect_uri': 'https://client.example/callback',
                  'response_type': 'code', 'code_challenge': challenge, 'code_challenge_method': 'S256',
                  'state': 'roundtrip', 'resource': ORIGIN + '/mcp', 'scope': 'story:import'}
        response = self.client.get('/authorize', params=params, follow_redirects=False)
        self.assertEqual(response.status_code, 302, response.text)
        consent_url = response.headers['location']
        ticket = parse_qs(urlparse(consent_url).query)['ticket'][0]
        consent_page = self.client.get(consent_url)
        self.assertEqual(consent_page.status_code, 200)
        # Native form POSTs under no-referrer send Origin: null in browsers.
        self.assertEqual(consent_page.headers['referrer-policy'], 'same-origin')
        for origin in ('null', 'https://other.example'):
            rejected = self.client.post('/consent', headers={'Origin': origin},
                data={'ticket': ticket, 'secret': SECRET}, follow_redirects=False)
            self.assertEqual(rejected.status_code, 403)
            self.assertEqual(rejected.text, 'Invalid origin')
        self.assertEqual(self.client.post('/consent', data={'ticket': ticket, 'secret': 'wrong'}).status_code, 403)
        response = self.client.post('/consent', headers={'Origin': ORIGIN},
            data={'ticket': ticket, 'secret': SECRET}, follow_redirects=False)
        self.assertEqual(response.status_code, 303, response.text)
        self.assertEqual(response.headers['referrer-policy'], 'no-referrer')
        callback = parse_qs(urlparse(response.headers['location']).query)
        self.assertEqual(callback['state'], ['roundtrip'])
        code = callback['code'][0]
        token_data = {'grant_type': 'authorization_code', 'client_id': client_id,
                      'code': code, 'redirect_uri': params['redirect_uri'], 'code_verifier': 'bad'}
        self.assertEqual(self.client.post('/token', data=token_data).status_code, 400)
        token_data['code_verifier'] = verifier
        response = self.client.post('/token', data=token_data)
        self.assertEqual(response.status_code, 200, response.text)
        tokens = response.json()
        self.assertEqual(self.client.post('/token', data=token_data).status_code, 400)
        # Real MCP initialization through the OAuth-protected transport.
        headers = {'Authorization': 'Bearer ' + tokens['access_token'], 'Accept': 'application/json, text/event-stream'}
        self.assertEqual(self.client.post('/mcp', headers={**headers, 'Host': 'evil.example'}, json={}).status_code, 421)
        response = self.client.post('/mcp', headers=headers, json={
            'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
                'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}}})
        self.assertEqual(response.status_code, 200, response.text)
        response = self.client.post('/token', data={'grant_type': 'refresh_token', 'client_id': client_id, 'refresh_token': tokens['refresh_token']})
        self.assertEqual(response.status_code, 200, response.text)
        rotated = response.json()
        self.assertNotEqual(rotated['refresh_token'], tokens['refresh_token'])
        self.assertEqual(self.client.post('/mcp', headers=headers, json={}).status_code, 401)
        self.assertEqual(self.client.post('/token', data={'grant_type': 'refresh_token', 'client_id': client_id, 'refresh_token': tokens['refresh_token']}).status_code, 400)
        response = self.client.post('/revoke', data={'client_id': client_id, 'client_secret': '', 'token': rotated['access_token']})
        self.assertEqual(response.status_code, 200, response.text)
        headers['Authorization'] = 'Bearer ' + rotated['access_token']
        self.assertEqual(self.client.post('/mcp', headers=headers, json={}).status_code, 401)

    def test_setup_requires_https_and_long_secret(self):
        for origin, secret in [('http://example.com', SECRET), (ORIGIN, 'short')]:
            with self.assertRaises(ValueError):
                build_server(origin, secret)

    def test_foreign_resource_and_host_are_rejected(self):
        client_id = self.register()
        response = self.client.get('/authorize', params={'client_id': client_id,
            'response_type': 'code', 'code_challenge': 'x' * 43, 'code_challenge_method': 'S256',
            'resource': 'https://other.example/mcp'}, follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn('error=invalid_request', response.headers['location'])
        self.assertNotIn('/consent', response.headers['location'])


if __name__ == '__main__':
    unittest.main()
