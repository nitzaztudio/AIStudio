"""Single-owner OAuth provider for the local H3 import bridge.

The SDK owns registration, redirect validation and PKCE verification. The
owner grants access by entering a setup secret on this server's consent page.
State is deliberately ephemeral: restarting revokes all connections.
"""
import html
import secrets
import time
from collections import deque
from urllib.parse import urlencode

from mcp.server.auth.provider import (
    AccessToken, AuthorizationCode, AuthorizeError, RefreshToken,
    RegistrationError, TokenError, construct_redirect_uri,
)
from mcp.shared.auth import OAuthToken
from starlette.responses import HTMLResponse, PlainTextResponse, RedirectResponse

SCOPE = 'story:import'
HEADERS = {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer',
           'Content-Security-Policy': "default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
           'X-Content-Type-Options': 'nosniff'}


class ImportOAuthProvider:
    def __init__(self, origin, secret):
        self.origin = origin
        self.resource = origin + '/mcp'
        self.secret = secret
        self.clients = {}
        self.pending = {}
        self.codes = {}
        self.access = {}
        self.refresh = {}
        self.failures = deque(maxlen=30)

    def prune(self):
        now = time.time()
        for store in (self.codes, self.access, self.refresh):
            for key, record in list(store.items()):
                if record.expires_at <= now:
                    del store[key]
        for key, (_, _, expires) in list(self.pending.items()):
            if expires <= now:
                del self.pending[key]
        for key, (_, expires) in list(self.clients.items()):
            if expires <= now:
                del self.clients[key]

    async def get_client(self, client_id):
        self.prune()
        entry = self.clients.get(client_id)
        return entry[0] if entry else None

    async def register_client(self, client_info):
        self.prune()
        if len(self.clients) >= 1024:
            raise RegistrationError('invalid_client_metadata', 'Registration capacity reached; restart the bridge.')
        self.clients[client_info.client_id] = (client_info, time.time() + 30 * 86400)

    async def authorize(self, client, params):
        self.prune()
        if params.resource not in (None, self.resource):
            raise AuthorizeError('invalid_request', 'Resource must identify this H3 MCP server.')
        if set(params.scopes or [SCOPE]) - {SCOPE}:
            raise AuthorizeError('invalid_scope', 'Unsupported scope')
        if len(self.pending) >= 128:
            raise AuthorizeError('temporarily_unavailable', 'Too many pending authorizations')
        ticket = secrets.token_urlsafe(32)
        self.pending[ticket] = (client, params, time.time() + 300)
        return self.origin + '/consent?' + urlencode({'ticket': ticket})

    async def consent(self, request):
        self.prune()
        if request.method == 'POST':
            if request.headers.get('origin') not in (None, self.origin):
                return PlainTextResponse('Invalid origin', 403, headers=HEADERS)
            if len(await request.body()) > 8192:
                return PlainTextResponse('Request too large', 413, headers=HEADERS)
            form = await request.form()
            ticket = str(form.get('ticket', ''))
        else:
            form = {}
            ticket = request.query_params.get('ticket', '')
        pending = self.pending.get(ticket)
        if not pending:
            return PlainTextResponse('Authorization expired. Reconnect from your AI app.', 400, headers=HEADERS)
        client, params, _ = pending
        if request.method == 'GET':
            name = html.escape(client.client_name or client.client_id)
            redirect = html.escape(str(params.redirect_uri))
            body = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Connect H3 Story</title><main><h1>Connect H3 Story</h1>
<p>Allow <strong>{name}</strong> to read stories and import new drafts into this H3 Studio?</p>
<p>Callback: <code>{redirect}</code></p><p>This bridge cannot approve shots or produce videos.</p>
<form method="post" action="/consent"><input type="hidden" name="ticket" value="{html.escape(ticket, quote=True)}">
<label>H3 owner setup secret <input name="secret" type="password" required autocomplete="off" maxlength="256"></label>
<button type="submit">Allow connection</button></form><p>Close this window to cancel.</p></main></html>'''
            # Preserve Origin on the same-origin native form POST. no-referrer
            # makes browsers send Origin: null, which our CSRF check rejects.
            # Keep no-referrer on the callback redirect and other responses.
            return HTMLResponse(body, headers={**HEADERS, 'Referrer-Policy': 'same-origin'})
        now = time.time()
        while self.failures and self.failures[0] < now - 60:
            self.failures.popleft()
        if len(self.failures) >= 30:
            return PlainTextResponse('Too many attempts. Wait one minute.', 429, headers=HEADERS)
        if not secrets.compare_digest(str(form.get('secret', '')).encode(), self.secret.encode()):
            self.failures.append(now)
            return PlainTextResponse('Incorrect secret. Return to the consent page and try again.', 403, headers=HEADERS)
        if len(self.codes) >= 1024:
            return PlainTextResponse('Authorization capacity reached', 503, headers=HEADERS)
        del self.pending[ticket]
        code = secrets.token_urlsafe(32)
        self.codes[code] = AuthorizationCode(
            code=code, scopes=params.scopes or [SCOPE], expires_at=now + 120,
            client_id=client.client_id, code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=self.resource, subject='h3-owner')
        return RedirectResponse(construct_redirect_uri(str(params.redirect_uri), code=code, state=params.state),
                                status_code=303, headers=HEADERS)

    async def load_authorization_code(self, client, authorization_code):
        self.prune()
        code = self.codes.get(authorization_code)
        return code if code and code.client_id == client.client_id else None

    def issue(self, client_id, scopes):
        self.prune()
        if len(self.refresh) >= 1024:
            raise TokenError('invalid_grant', 'Connection capacity reached; restart the bridge.')
        now = int(time.time())
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.access[access] = AccessToken(token=access, client_id=client_id, scopes=scopes,
            expires_at=now + 3600, resource=self.resource, subject='h3-owner')
        self.refresh[refresh] = RefreshToken(token=refresh, client_id=client_id, scopes=scopes,
            expires_at=now + 7 * 86400, resource=self.resource, subject='h3-owner')
        return OAuthToken(access_token=access, token_type='Bearer', expires_in=3600,
                          refresh_token=refresh, scope=' '.join(scopes))

    async def exchange_authorization_code(self, client, authorization_code):
        code = self.codes.pop(authorization_code.code, None)
        if not code or code.client_id != client.client_id or code.expires_at <= time.time():
            raise TokenError('invalid_grant', 'Code expired or already used')
        return self.issue(client.client_id, code.scopes)

    async def load_refresh_token(self, client, refresh_token):
        self.prune()
        token = self.refresh.get(refresh_token)
        return token if token and token.client_id == client.client_id else None

    async def exchange_refresh_token(self, client, refresh_token, scopes):
        token = self.refresh.pop(refresh_token.token, None)
        if not token or token.client_id != client.client_id or token.expires_at <= time.time():
            raise TokenError('invalid_grant', 'Refresh token expired or already used')
        if not set(scopes) <= set(token.scopes):
            raise TokenError('invalid_scope', 'Cannot expand scopes')
        await self.revoke_token(token)
        return self.issue(client.client_id, scopes)

    async def load_access_token(self, token):
        self.prune()
        return self.access.get(token)

    async def revoke_token(self, token):
        # Revoke the entire connection, including companion refresh/access tokens.
        for store in (self.access, self.refresh):
            for key, value in list(store.items()):
                if value.client_id == token.client_id:
                    del store[key]
