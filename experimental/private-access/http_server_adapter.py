"""Bridge AccessGuard into stdlib BaseHTTPRequestHandler (experimental).

Call `access_guard_check()` at the start of every do_* implementation. The
protected server must listen on 127.0.0.1 only and sit behind HTTPS.
"""
import asyncio
from urllib.parse import urlsplit
from access_guard import AccessGuard

async def _permit(scope, receive, send):
    scope['access_guard.allowed'] = True

def make_http_guard(*, origin, link_secret, **kwargs):
    return AccessGuard(_permit, origin=origin, link_secret=link_secret, **kwargs)

class GuardedHTTPMixin:
    """Mix in before the app's BaseHTTPRequestHandler class.

    Set server.access_guard = make_http_guard(...). Every handler for every
    HTTP method must call access_guard_check() before doing any work.
    """
    def log_message(self, format, *args):
        # Default BaseHTTPRequestHandler logs request paths. Do not log them.
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        return super().end_headers()

    def access_guard_check(self):
        # http.server does not decode chunked requests and conflicting framing
        # can desynchronize keep-alive; reject it before delegating to the app.
        lengths = self.headers.get_all('Content-Length', [])
        if self.headers.get_all('Transfer-Encoding', []) or len(lengths) > 1:
            self.close_connection = True
            self.send_error(400)
            return False
        if lengths and (not lengths[0].isascii() or not lengths[0].isdigit()):
            self.close_connection = True
            self.send_error(400)
            return False
        path = urlsplit(self.path).path
        try:
            length = int(lengths[0]) if lengths else 0
        except ValueError:
            self.close_connection = True
            self.send_error(400)
            return False
        if self.command in ('GET', 'HEAD', 'OPTIONS') and length:
            self.close_connection = True
            self.send_error(400)
            return False
        body = b''
        if path == '/_access/session':
            body = self.rfile.read(min(length, 513))
            if length > 512:
                self.close_connection = True
        scope = {
            'type': 'http',
            'method': self.command,
            'path': path,
            'client': self.client_address,
            'headers': [(k.lower().encode('latin1'), v.encode('latin1')) for k, v in self.headers.raw_items()],
        }
        seen = False
        messages = []
        async def receive():
            nonlocal seen
            if seen:
                return {'type': 'http.disconnect'}
            seen = True
            return {'type': 'http.request', 'body': body, 'more_body': False}
        async def send(message):
            messages.append(message)
        asyncio.run(self.server.access_guard(scope, receive, send))
        if scope.get('access_guard.allowed'):
            return True
        if length and path != '/_access/session':
            # An unconsumed rejected body must not be parsed as a new request.
            self.close_connection = True
        start = messages[0]
        self.send_response(start['status'])
        for key, value in start.get('headers', []):
            self.send_header(key.decode('latin1'), value.decode('latin1'))
        self.end_headers()
        if self.command != 'HEAD':
            for message in messages[1:]:
                if message['type'] == 'http.response.body':
                    self.wfile.write(message.get('body', b''))
        return False
