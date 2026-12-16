"""Experimental ASGI access guard for a single household.

Mount around a trusted application served on loopback behind an HTTPS tunnel.
This module does not start a server, configure a tunnel, or store the link key.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import secrets
import time
from urllib.parse import urlsplit


_COOKIE = '__Host-lesson_session'
_SESSION_PATH = '/_access/session'
_LOGOUT_PATH = '/_access/logout'
_SAFE_METHODS = {'GET', 'HEAD', 'OPTIONS'}
_SCRIPT = r'''(()=>{const hash=location.hash.slice(1);history.replaceState(null,"",location.pathname+location.search);const key=new URLSearchParams(hash).get("access");const status=document.getElementById("status");if(!key){status.textContent="افتحي رابط الاستوديو الخاص المرسل إليكِ.";return;}fetch("/_access/session",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify({access:key})}).then(r=>{if(!r.ok)throw new Error("access");location.replace("/");}).catch(()=>{status.textContent="تعذّر فتح الاستوديو. تأكدي من استخدام الرابط الخاص الصحيح.";});})();'''
_SCRIPT_HASH = base64.b64encode(hashlib.sha256(_SCRIPT.encode()).digest()).decode()
_BOOTSTRAP = f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>استوديو الدروس</title><style>body{{font-family:system-ui,sans-serif;background:#f8f9fc;color:#171827;display:grid;min-height:90vh;place-items:center;margin:0}}main{{max-width:32rem;padding:2rem;text-align:center;line-height:1.8}}h1{{font-size:1.8rem}}p{{font-size:1.15rem}}</style></head><body><main><h1>استوديو الدروس</h1><p id="status" role="status">جارٍ فتح الاستوديو...</p></main><script>{_SCRIPT}</script></body></html>'''.encode('utf-8')


class AccessGuard:
    """Wrap an ASGI app. One worker process only: sessions live in memory.

    `origin` is the exact public HTTPS origin (without a trailing slash).
    `link_secret` is a randomly generated urlsafe string, at least 32 chars.
    App route handlers must not change state on GET/HEAD/OPTIONS.
    """

    def __init__(self, app, *, origin: str, link_secret: str, session_seconds=30*24*3600, max_sessions=32, clock=time.time):
        parsed = urlsplit(origin)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
                or parsed.path or parsed.query or parsed.fragment or origin != f'https://{parsed.netloc}'):
            raise ValueError('origin must be an exact HTTPS origin without a path or trailing slash')
        if not isinstance(link_secret, str) or len(link_secret) < 32 or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in link_secret):
            raise ValueError('link secret must be a random URL-safe string of at least 32 characters')
        if session_seconds <= 0 or not 1 <= max_sessions <= 1024:
            raise ValueError('invalid session limits')
        self.app = app
        self.origin = origin
        self.host = parsed.netloc.lower()
        self._secret_hash = hashlib.sha256(link_secret.encode()).digest()
        self._sessions = {}
        self._session_seconds = int(session_seconds)
        self._max_sessions = max_sessions
        self._clock = clock

    @staticmethod
    def _headers(scope):
        headers = {}
        for key, value in scope.get('headers', []):
            key = key.decode('latin1').lower()
            headers.setdefault(key, []).append(value.decode('latin1'))
        return headers

    @staticmethod
    def _single(headers, name):
        values = headers.get(name, [])
        return values[0] if len(values) == 1 else None

    def _session_id(self, headers):
        values = headers.get('cookie', [])
        if not values:
            return None
        candidates = []
        for part in ';'.join(values).split(';'):
            name, sep, value = part.strip().partition('=')
            if sep and name == _COOKIE:
                candidates.append(value)
        if len(candidates) != 1 or not 32 <= len(candidates[0]) <= 128:
            return None
        value = candidates[0]
        if any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in value):
            return None
        return hashlib.sha256(value.encode()).digest()

    def _prune(self):
        now = self._clock()
        for key, expiry in list(self._sessions.items()):
            if expiry <= now:
                del self._sessions[key]

    def _valid_session(self, headers):
        self._prune()
        key = self._session_id(headers)
        return key is not None and key in self._sessions

    async def _reply(self, send, status, body=b'', *, content_type=b'text/plain; charset=utf-8', extra=()):
        headers = [(b'content-type', content_type), (b'cache-control', b'no-store'),
                   (b'x-content-type-options', b'nosniff'), (b'referrer-policy', b'no-referrer'),
                   (b'content-length', str(len(body)).encode())]
        headers.extend(extra)
        await send({'type': 'http.response.start', 'status': status, 'headers': headers})
        await send({'type': 'http.response.body', 'body': body})

    async def _body(self, receive):
        chunks = bytearray()
        while True:
            event = await receive()
            if event['type'] == 'http.disconnect':
                return None
            if event['type'] != 'http.request':
                return None
            chunks.extend(event.get('body', b''))
            if len(chunks) > 512:
                return None
            if not event.get('more_body', False):
                return bytes(chunks)

    async def __call__(self, scope, receive, send):
        kind = scope['type']
        if kind == 'lifespan':
            return await self.app(scope, receive, send)
        if kind != 'http':
            if kind == 'websocket':
                await send({'type': 'websocket.close', 'code': 1008})
            return
        client = scope.get('client')
        try:
            local_client = bool(client and ipaddress.ip_address(client[0]).is_loopback)
        except ValueError:
            local_client = False
        headers = self._headers(scope)
        if not local_client or (self._single(headers, 'host') or '').lower() != self.host:
            return await self._reply(send, 403, b'Forbidden')
        method = scope.get('method', '').upper()
        path = scope.get('path', '')
        if method not in _SAFE_METHODS and self._single(headers, 'origin') != self.origin:
            return await self._reply(send, 403, b'Forbidden')
        if path == _SESSION_PATH:
            if method != 'POST' or self._single(headers, 'content-type') != 'application/json':
                return await self._reply(send, 403, b'Forbidden')
            raw = await self._body(receive)
            try:
                payload = json.loads(raw) if raw is not None else None
                supplied = payload.get('access') if isinstance(payload, dict) and set(payload) == {'access'} else None
                supplied_hash = hashlib.sha256(supplied.encode()).digest() if isinstance(supplied, str) and len(supplied) <= 256 else b'\0' * 32
            except (ValueError, UnicodeError):
                supplied_hash = b'\0' * 32
            if not hmac.compare_digest(supplied_hash, self._secret_hash):
                return await self._reply(send, 403, b'Forbidden')
            self._prune()
            while len(self._sessions) >= self._max_sessions:
                del self._sessions[next(iter(self._sessions))]
            session = secrets.token_urlsafe(32)
            self._sessions[hashlib.sha256(session.encode()).digest()] = self._clock() + self._session_seconds
            cookie = f'{_COOKIE}={session}; Path=/; Max-Age={self._session_seconds}; Secure; HttpOnly; SameSite=Strict'.encode()
            return await self._reply(send, 204, extra=[(b'set-cookie', cookie)])
        if path == _LOGOUT_PATH:
            if method != 'POST':
                return await self._reply(send, 403, b'Forbidden')
            key = self._session_id(headers)
            if key is not None:
                self._sessions.pop(key, None)
            cookie = f'{_COOKIE}=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Strict'.encode()
            return await self._reply(send, 204, extra=[(b'set-cookie', cookie)])
        if not self._valid_session(headers):
            if path == '/' and method == 'GET':
                policy = f"default-src 'none'; script-src 'sha256-{_SCRIPT_HASH}'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'".encode()
                return await self._reply(send, 200, _BOOTSTRAP, content_type=b'text/html; charset=utf-8', extra=[(b'content-security-policy', policy)])
            return await self._reply(send, 401, b'Unauthorized')

        async def protected_send(message):
            if message['type'] == 'http.response.start':
                # Disable storage of sensitive lesson content at browser and proxies.
                message = dict(message)
                hdrs = [(k, v) for k, v in message.get('headers', []) if k.lower() != b'cache-control']
                message['headers'] = hdrs + [(b'cache-control', b'no-store'), (b'referrer-policy', b'no-referrer')]
            await send(message)
        return await self.app(scope, receive, protected_send)
