"""Real renderer HTTPS reverse proxy and guarded worker, both bound to loopback."""
import functools
import http.client
import importlib.util
import json
import ssl
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

here=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('private_worker', here/'server.py')
worker=importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)

class Proxy(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_proxy(self):
        conn=http.client.HTTPConnection('127.0.0.1',self.server.backend_port,timeout=600)
        try:
            length=int(self.headers.get('Content-Length', '0'))
            body=self.rfile.read(length) if length else None
            headers={k:v for k,v in self.headers.items() if k.lower() not in ('connection','transfer-encoding')}
            conn.request(self.command,self.path,body,headers)
            response=conn.getresponse()
            payload=response.read()
            self.send_response_only(response.status)
            for key,value in response.getheaders():
                if key.lower() not in ('connection', 'transfer-encoding'):
                    self.send_header(key,value)
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(payload)
        finally:
            conn.close()
    do_GET=do_POST=do_HEAD=do_proxy

with tempfile.TemporaryDirectory() as temp:
    temp=Path(temp)
    dist=here.parent/'lesson-studio-integrated/dist'
    if not (dist/'index.html').is_file():
        raise RuntimeError('Integrated website build is missing')
    key=temp/'key.pem';cert=temp/'cert.pem'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),'-out',str(cert),'-days','1','-subj','/CN=localhost'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    proxy=ThreadingHTTPServer(('127.0.0.1',0),Proxy)
    backend=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(worker.Handler,directory=str(dist)))
    origin=f'https://localhost:{proxy.server_port}'
    backend.access_guard=worker.make_http_guard(origin=origin,link_secret='example_only_random_secret_0123456789ABCDEFG')
    backend.public_host=backend.access_guard.host
    backend.public_origin=origin
    worker.DEPENDENCIES_OK=worker.verify_dependencies()
    if not worker.ready():
        raise RuntimeError('Real rendering dependencies are not ready')
    proxy.backend_port=backend.server_port
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(str(cert),str(key));proxy.socket=ctx.wrap_socket(proxy.socket,server_side=True)
    thread=threading.Thread(target=backend.serve_forever,daemon=True);thread.start()
    print(proxy.server_port,flush=True)
    try:
        proxy.serve_forever()
    finally:
        backend.shutdown();backend.server_close();thread.join();proxy.server_close()
