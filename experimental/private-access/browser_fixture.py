"""Isolated self-signed HTTPS fixture used only by browser_smoke.cjs."""
import ssl
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http_server_adapter import GuardedHTTPMixin, make_http_guard

class Handler(GuardedHTTPMixin, BaseHTTPRequestHandler):
    def do_GET(self):
        if self.access_guard_check():
            data=b'<html><body>private content</body></html>'
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    def do_POST(self):
        self.access_guard_check()

with tempfile.TemporaryDirectory() as temp:
    key=f'{temp}/key.pem'
    cert=f'{temp}/cert.pem'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',key,'-out',cert,'-days','1','-subj','/CN=localhost'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server.access_guard=make_http_guard(origin=f'https://localhost:{server.server_port}',link_secret='example_only_random_secret_0123456789ABCDEFG')
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert,key)
    server.socket=ctx.wrap_socket(server.socket,server_side=True)
    print(server.server_port,flush=True)
    server.serve_forever()
