# Experimental household access guard

This is a prototype for protecting one household's future site. It does not configure Tailscale, start a server, publish a site, or persist sessions. No real credentials are included. It must not be treated as production-ready without the integration and review below.

The browser receives a link of this form: `https://EXACT-PUBLIC-HOST/#access=RANDOM-SECRET`. Fragments are not sent in normal HTTP requests; the bootstrap page removes the fragment from browser history and exchanges it for a random server-side session. The `__Host-lesson_session` cookie is Secure, HttpOnly, SameSite=Strict, host-only and has Path=/ (30 days by default). Both the bootstrap and responses pass `no-store`. The high-entropy link is a bearer credential: anyone who obtains it can access the application. Generate it with `secrets.token_urlsafe(32)` once using a secure owner-only setup process; do not use the fake example in the tests. Never store it in Git, logs, a URL query string, a command argument, or a publicly served file. Use a private file with owner-only permissions or an OS secrets store, and do not print it. Secret validation compares fixed-length hashes using `hmac.compare_digest`.

## Integration with an existing `http.server` application

`http_server_adapter.py` wraps the shared `AccessGuard` for `BaseHTTPRequestHandler`. Put this directory on the Python import path, then use the mixin **before** the existing handler in the method-resolution order:

```python
from http.server import ThreadingHTTPServer
from http_server_adapter import GuardedHTTPMixin, make_http_guard

class ProtectedHandler(GuardedHTTPMixin, ExistingHandler):
    def do_GET(self):
        if self.access_guard_check():
            return super().do_GET()
    def do_POST(self):
        if self.access_guard_check():
            return super().do_POST()
    # Wrap every other implemented do_* method as well.

server = ThreadingHTTPServer(('127.0.0.1', 8080), ProtectedHandler)
server.access_guard = make_http_guard(
    origin='https://the-exact-actual-tunnel-host',
    link_secret=secret_loaded_from_private_storage,
)
server.serve_forever()
```

The trusted tunnel must connect to this loopback listener. Only the given exact Host is accepted; POST and all other unsafe methods also need an exact matching Origin. Do not enable a server option that replaces the peer address with untrusted forwarded values: the guard requires a loopback TCP peer. The adapter rejects chunked transfer and duplicate Content-Length headers because the stdlib server does not safely support them. Default access logging is suppressed. The caller must ensure **all** supported methods run through the guard and that GET, HEAD, and OPTIONS perform no mutations. Do not proxy any unguarded ports, routes, or static file servers.

The standard library test suite can be run with `python3 -m unittest discover -s work/private-access -v` from the project root. It uses synthetic ASGI messages and in-memory request objects. A separate loopback-only HTTP smoke test (`python3 work/private-access/local_http_smoke.py`) passed outside the restricted execution sandbox. An isolated Chrome/Playwright test (`node work/private-access/browser_smoke.cjs`) also passed over a self-signed HTTPS server bound to 127.0.0.1. It verified fragment exchange/removal, protected content, cookie attributes, anonymous rejection and cross-origin POST rejection. It used an entirely fake secret and Chrome was configured to accept the local test certificate. These checks do not verify trusted public TLS, real Tailscale routing, rendering integration, rate limiting, multiple users, or hostile public traffic.

## Before public use

- Integrate the mixin in the actual rendering server and audit every route, upload/download, error page, redirect, and request log for authorization, content disclosure and path traversal.
- Perform an independent security review and actual end-to-end HTTPS browser tests through a configured tunnel, including iPhone and Android, file uploads, previews, downloads, cookies, errors, session expiration, revocation and server restart.
- Add durable, race-safe session storage or explicitly accept that each process restart logs the user out; this prototype supports one process only and stores sessions in memory. Do not use multiple worker processes as-is.
- Add bounded request/file sizes, job cancellation, generation concurrency and disk limits, request timeouts, and meaningful abuse throttling in the rendering server. Do not assume the bearer link alone prevents denial of service. Protect temporary files and enforce job ownership if multiple users are added.
- A new `AccessGuard` instance with a newly generated link secret invalidates old links and existing in-memory sessions; revoke a single session with `POST /_access/logout` using an authenticated same-origin request. Never place lesson data or secrets in request paths/query strings or logs.
- Protect the owner's private link against forwarding and browser/clipboard leaks. If stronger identity or recovery is required, use an appropriate identity system; this shared-link design is not per-person identity.
- A tunnel and TLS do not secure a vulnerable app. Confirm provider eligibility, bandwidth, uptime, and terms for delivery of generated videos. Keep the Mac online and awake while providing service.

## Current experimental worker origin checks

The current `work/integration-worker/server.py` `allowed_origin()` accepts only local HTTP origins and local Host values. It will reject the public HTTPS Host and Origin used by this guard and an eventual tunnel. Reconcile the two checks deliberately when integrating: both must use the exact same configured public HTTPS origin and host, while the actual TCP listener remains bound to loopback. Do not disable origin checking or blindly trust forwarded headers. No changes have been made to that worker by this prototype.
