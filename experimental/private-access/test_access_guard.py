import asyncio
import json
import unittest
from access_guard import AccessGuard

ORIGIN = 'https://studio.example.ts.net'
HOST = 'studio.example.ts.net'
SECRET = 'example_only_random_secret_0123456789ABCDEFG'

async def app(scope, receive, send):
    await send({'type': 'http.response.start', 'status': 200, 'headers': [(b'content-type', b'text/plain'), (b'cache-control', b'public')]})
    await send({'type': 'http.response.body', 'body': b'private lesson'})

class GuardTest(unittest.TestCase):
    def setUp(self):
        self.guard = AccessGuard(app, origin=ORIGIN, link_secret=SECRET)
    def req(self, method, path, body=b'', headers=None, client='127.0.0.1'):
        h = {'host': HOST}
        h.update(headers or {})
        scope = {'type': 'http', 'method': method, 'path': path, 'client': (client, 1234),
                 'headers': [(k.lower().encode(), v.encode()) for k, v in h.items()]}
        received = False
        messages = []
        async def receive():
            nonlocal received
            if received:
                return {'type': 'http.disconnect'}
            received = True
            return {'type': 'http.request', 'body': body if isinstance(body, bytes) else body.encode(), 'more_body': False}
        async def send(message):
            messages.append(message)
        asyncio.run(self.guard(scope, receive, send))
        first, output = messages
        return first['status'], {k.decode(): v.decode() for k,v in first['headers']}, output.get('body', b'')
    def login(self):
        return self.req('POST', '/_access/session', json.dumps({'access': SECRET}), {'origin': ORIGIN, 'content-type': 'application/json'})
    def test_bootstrap_and_protected_page(self):
        status, headers, body = self.req('GET', '/')
        self.assertEqual(status, 200)
        self.assertIn(b'history.replaceState', body)
        self.assertNotIn(SECRET.encode(), body)
        self.assertIn('script-src', headers['content-security-policy'])
        self.assertEqual(self.req('GET', '/private')[0], 401)
    def test_login_session_origin_and_logout(self):
        status, headers, body = self.login()
        self.assertEqual(status, 204)
        cookie = headers['set-cookie']
        for required in ('__Host-lesson_session=', 'Path=/', 'Secure', 'HttpOnly', 'SameSite=Strict'):
            self.assertIn(required, cookie)
        self.assertNotIn(SECRET, cookie)
        cookie = cookie.split(';', 1)[0]
        status, headers, body = self.req('GET', '/private', headers={'cookie': cookie})
        self.assertEqual((status, body), (200, b'private lesson'))
        self.assertEqual(headers['cache-control'], 'no-store')
        self.assertEqual(self.req('POST', '/private', headers={'cookie': cookie, 'origin': 'https://evil.example'})[0], 403)
        self.assertEqual(self.req('POST', '/private', headers={'cookie': cookie, 'origin': ORIGIN})[0], 200)
        self.assertEqual(self.req('POST', '/_access/logout', headers={'cookie': cookie, 'origin': ORIGIN})[0], 204)
        self.assertEqual(self.req('GET', '/private', headers={'cookie': cookie})[0], 401)
    def test_rejects_wrong_secret_origin_host_duplicate_cookie_and_nonlocal_peer(self):
        payload = json.dumps({'access': SECRET})
        self.assertEqual(self.req('POST', '/_access/session', payload, {'origin': 'https://evil.example', 'content-type': 'application/json'})[0], 403)
        self.assertEqual(self.req('POST', '/_access/session', '{"access":"wrong"}', {'origin': ORIGIN, 'content-type': 'application/json'})[0], 403)
        self.assertEqual(self.req('POST', '/_access/session', 'x' * 513, {'origin': ORIGIN, 'content-type': 'application/json'})[0], 403)
        self.assertEqual(self.req('GET', '/', headers={'host': 'evil.example'})[0], 403)
        self.assertEqual(self.req('GET', '/', client='192.0.2.1')[0], 403)
        cookie = self.login()[1]['set-cookie'].split(';', 1)[0]
        self.assertEqual(self.req('GET', '/private', headers={'cookie': cookie + '; ' + cookie})[0], 401)
    def test_session_expiration(self):
        now = [1000]
        self.guard = AccessGuard(app, origin=ORIGIN, link_secret=SECRET, session_seconds=10, clock=lambda: now[0])
        cookie = self.login()[1]['set-cookie'].split(';', 1)[0]
        self.assertEqual(self.req('GET', '/private', headers={'cookie': cookie})[0], 200)
        now[0] += 10
        self.assertEqual(self.req('GET', '/private', headers={'cookie': cookie})[0], 401)
    def test_invalid_config_is_rejected(self):
        for origin in ('http://example.com', 'https://example.com/', 'https://example.com/path', 'https://u@example.com'):
            with self.assertRaises(ValueError):
                AccessGuard(app, origin=origin, link_secret=SECRET)
        with self.assertRaises(ValueError):
            AccessGuard(app, origin=ORIGIN, link_secret='weak')

class HttpAdapterTest(unittest.TestCase):
    def test_session_and_protected_dispatch_without_socket(self):
        import email.message
        import io
        from http_server_adapter import GuardedHTTPMixin, make_http_guard
        class Fake(GuardedHTTPMixin):
            def __init__(self, guard, method, path, headers, body=b''):
                self.server = type('Server', (), {'access_guard': guard})()
                self.command, self.path, self.client_address = method, path, ('127.0.0.1', 123)
                self.headers = email.message.Message()
                for key, value in headers:
                    self.headers[key] = value
                self.rfile, self.wfile = io.BytesIO(body), io.BytesIO()
                self.response = None
                self.response_headers = []
                self.close_connection = False
            def send_response(self, status):
                self.response = status
            def send_header(self, key, value):
                self.response_headers.append((key.lower(), value))
            def end_headers(self):
                pass
            def send_error(self, code):
                self.response = code
        guard = make_http_guard(origin=ORIGIN, link_secret=SECRET)
        body = json.dumps({'access': SECRET}).encode()
        login = Fake(guard, 'POST', '/_access/session', [('Host', HOST), ('Origin', ORIGIN), ('Content-Type', 'application/json'), ('Content-Length', str(len(body)))], body)
        self.assertFalse(login.access_guard_check())
        self.assertEqual(login.response, 204)
        cookie = dict(login.response_headers)['set-cookie'].split(';', 1)[0]
        private = Fake(guard, 'GET', '/private', [('Host', HOST), ('Cookie', cookie)])
        self.assertTrue(private.access_guard_check())
        wrong_origin = Fake(guard, 'POST', '/private', [('Host', HOST), ('Cookie', cookie), ('Origin', 'https://evil.example')])
        self.assertFalse(wrong_origin.access_guard_check())
        self.assertEqual(wrong_origin.response, 403)
        smuggle = Fake(guard, 'POST', '/private', [('Host', HOST), ('Transfer-Encoding', 'chunked')])
        self.assertFalse(smuggle.access_guard_check())
        self.assertEqual(smuggle.response, 400)

if __name__ == '__main__':
    unittest.main()
