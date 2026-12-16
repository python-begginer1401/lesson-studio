"""Manual loopback-only HTTP smoke test. Does not expose any public address."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.client import HTTPConnection
from threading import Thread
import json
from http_server_adapter import GuardedHTTPMixin, make_http_guard

class Handler(GuardedHTTPMixin, BaseHTTPRequestHandler):
    def do_GET(self):
        if self.access_guard_check():
            data = b'private content'
            self.send_response(200)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    def do_POST(self):
        if self.access_guard_check():
            self.send_response(204)
            self.send_header('Content-Length', '0')
            self.end_headers()

def main():
    secret = 'example_only_random_secret_0123456789ABCDEFG'
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.access_guard = make_http_guard(origin='https://studio.example.ts.net', link_secret=secret)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    def req(method, path, body=None, headers=None):
        conn = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
        h = {'Host': 'studio.example.ts.net'}
        h.update(headers or {})
        conn.request(method, path, body, h)
        resp = conn.getresponse()
        output = (resp.status, {k.lower(): v for k, v in resp.getheaders()}, resp.read())
        conn.close()
        return output
    try:
        assert req('GET', '/private')[0] == 401
        data = json.dumps({'access': secret})
        status, headers, _ = req('POST', '/_access/session', data, {'Origin': 'https://studio.example.ts.net', 'Content-Type': 'application/json'})
        assert status == 204
        cookie = headers['set-cookie'].split(';', 1)[0]
        status, _, body = req('GET', '/private', headers={'Cookie': cookie})
        assert status == 200 and body == b'private content'
        assert req('POST', '/private', headers={'Cookie': cookie, 'Origin': 'https://bad.example'})[0] == 403
        print('Localhost smoke test passed.')
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

if __name__ == '__main__':
    main()
