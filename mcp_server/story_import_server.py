"""ChatGPT/Claude import bridge. Only new-draft imports and bounded reads."""
import argparse
import os
import re
from urllib.parse import urlsplit

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from story_import_auth import ImportOAuthProvider, SCOPE

BACKEND = 'http://127.0.0.1:8000'
MAX_BYTES = 2_000_000


def api(method, path, payload=None):
    allowed = ((method == 'GET' and (path in ('/api/story/', '/api/story/import/template', '/api/projects')
               or re.fullmatch(r'/api/story/[a-f0-9]{32}', path)
               or re.fullmatch(r'/api/characters/[A-Za-z0-9_-]{1,100}', path)))
               or (method == 'POST' and path in ('/api/story/import', '/api/story/import/preview')))
    if not allowed:
        raise ValueError('Endpoint forbidden')
    base = 'http://127.0.0.1:3000' if path == '/api/projects' else BACKEND
    with httpx.Client(timeout=30, trust_env=False, follow_redirects=False) as client:
        with client.stream(method, base + path, json=payload) as response:
            body = bytearray()
            for chunk in response.iter_bytes():
                body.extend(chunk)
                if len(body) > 8_000_000:
                    raise ValueError('Response too large')
            import json
            try:
                data = json.loads(body)
            except ValueError as exc:
                raise ValueError('H3 backend returned a non-JSON response. Check that H3 is running.') from exc
            if not response.is_success:
                detail = data.get('detail', 'H3 request failed') if isinstance(data, dict) else 'H3 request failed'
                raise ValueError(str(detail)[:1800])
            return data


def h3_story_import_format():
    """Read the supported JSON example and writing instructions before preparing an import."""
    return api('GET', '/api/story/import/template')


def h3_story_import(content: str, project_id: str = '', confirm: bool = False):
    """Import plain text or JSON as a NEW draft. Default is validation/preview only.

    Call with confirm=true only after the user requests saving the draft.
    Never overwrites existing stories, approves shots, or produces video.
    """
    if not content.strip() or len(content.encode('utf-8')) > MAX_BYTES:
        raise ValueError('Content is empty or exceeds 2 MB')
    if project_id and not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', project_id):
        raise ValueError('Invalid project ID')
    path = '/api/story/import' + ('' if confirm else '/preview')
    result = api('POST', path, {'content': content, 'project_id': project_id or None})
    return {'saved': confirm, 'story' if confirm else 'preview': result}


def h3_story_list():
    """List saved stories, including newly imported drafts."""
    return api('GET', '/api/story/')


def h3_story_get(story_id: str):
    """Read a saved Story draft. Does not change it."""
    if not re.fullmatch(r'[a-f0-9]{32}', story_id):
        raise ValueError('Invalid story ID')
    return api('GET', '/api/story/' + story_id)


def h3_story_projects():
    """List projects so the user can choose where to import."""
    return api('GET', '/api/projects')


def h3_story_characters(project_id: str):
    """Read real character IDs for a selected project; never invent character IDs."""
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', project_id):
        raise ValueError('Invalid project ID')
    return api('GET', '/api/characters/' + project_id)


def build_server(public_url=None, owner_secret=None, port=8766):
    options = {}
    provider = None
    if public_url:
        parsed = urlsplit(public_url)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
                or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
            raise ValueError('H3_MCP_PUBLIC_URL must be an HTTPS origin without a path')
        if not owner_secret or not 32 <= len(owner_secret) <= 256:
            raise ValueError('H3_MCP_OWNER_SECRET must contain 32–256 characters')
        origin = public_url.rstrip('/')
        provider = ImportOAuthProvider(origin, owner_secret)
        options.update(auth_server_provider=provider, auth=AuthSettings(
            issuer_url=origin, resource_server_url=origin + '/mcp', validate_token_resource=True,
            required_scopes=[SCOPE], client_registration_options=ClientRegistrationOptions(
                enabled=True, valid_scopes=[SCOPE], default_scopes=[SCOPE]),
            revocation_options=RevocationOptions(enabled=True)),
            transport_security=TransportSecuritySettings(
                enable_dns_rebinding_protection=True,
                allowed_hosts=[parsed.netloc, '127.0.0.1:*', 'localhost:*'],
                allowed_origins=[origin]))
    server = FastMCP('h3-story-import', host='127.0.0.1', port=port,
        stateless_http=True, json_response=True,
        instructions='Prepare scripts using h3_story_import_format. Preview before saving. Imports create new drafts; no video production.',
        **options)
    for tool in (h3_story_import_format, h3_story_import, h3_story_list, h3_story_get,
                 h3_story_projects, h3_story_characters):
        server.tool(annotations=ToolAnnotations(readOnlyHint=tool is not h3_story_import,
            destructiveHint=False, idempotentHint=tool is not h3_story_import,
            openWorldHint=False))(tool)
    if provider:
        server.custom_route('/consent', methods=['GET', 'POST'])(provider.consent)
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--http', action='store_true', help='OAuth-protected Streamable HTTP on loopback')
    parser.add_argument('--port', type=int, default=8766)
    args = parser.parse_args()
    public_url = os.environ.get('H3_MCP_PUBLIC_URL') if args.http else None
    if args.http and not public_url:
        parser.error('Set H3_MCP_PUBLIC_URL to the tunnel HTTPS origin first')
    mcp = build_server(public_url, os.environ.get('H3_MCP_OWNER_SECRET'), args.port)
    mcp.run(transport='streamable-http' if args.http else 'stdio')
