# Experimental guarded worker copy

This copy combines the experimental local renderer with the access guard in `../private-access/`. It does **not** start a tunnel and has not been released or exposed. It is separate from `../integration-worker/server.py` and does not alter any currently running worker.

The worker listens only on `127.0.0.1`. When started normally it requires an exact public HTTPS origin and reads a high-entropy link key from a regular file owned by the running user with no group or other permissions. The key itself must never be passed as an argument, printed, committed, or placed in a URL query string. The URL fragment exchanged by the browser is an access credential; anyone with it can access the app. It is not individual identity.

Guarding wraps GET, POST and HEAD, including static files and the rendering endpoint. The worker and guard both enforce the same exact public Host/Origin, and the access guard accepts only loopback peers. The actual TLS proxy must pass the intended Host and Origin through unchanged and must not trust forwarded headers from arbitrary clients. Default HTTP request logging is suppressed. This prototype is only suitable for one process; sessions are in memory and disappear on restart.

## Tests

`node work/integration-worker-private/browser_smoke.cjs` starts **only** an isolated loopback HTTPS test proxy and worker, using a throwaway self-signed certificate and fake test secret. In headless Chrome it checks anonymous API/HEAD rejection, link fragment exchange and removal, cookie attributes, authenticated health, a POST with a **mock** render response, cross-origin POST rejection, logout, and access denial after logout. The test passed. It did not test actual presenter generation, the real application interface, a public TLS certificate, an actual tunnel, mobile devices or production traffic.

`python3 -m unittest discover -s work/private-access -v` checks the access guard separately. The worker's rendering proof of concept is documented under `../integration-worker/`.

## Required before any public exposure

- Review and test the integrated application with a real tunnel, trusted TLS, mobile browsers and real rendering; do not expose it based on the mock test.
- Independently review authorization and all static, model, upload, download, error, redirect and filesystem paths. In particular, review the standard library static server and prevent links in the served directory from pointing outside it.
- Add strong input/time/resource limits, cancellation, concurrency and disk quotas, and denial-of-service defenses. This worker accepts long render jobs and is not hardened for hostile clients. Ensure expired or failed jobs cannot expose files or block future jobs.
- Make session storage race-safe and durable, or explicitly accept that restarting invalidates sessions. Review privacy of temporary files, model logs and render errors.
- Verify the tunnel's account, terms, video-delivery policy, stable DNS, bandwidth, availability, and owner-controlled startup before asking the user to rely on it.
- Resolve presenter movement and quality, captions, long-form assembly and full usability. This security experiment does not make the studio complete.

## Real protected local browser test

A separate test (`node work/integration-worker-private/browser_real.cjs`) used the integrated website, browser-generated local Saudi voice, and the real experimental CPU presenter renderer, all through an isolated loopback-only self-signed HTTPS reverse proxy. It authenticated using a fake link key, entered the one-word Arabic script `أهلاً`, kept captions selected, and received a generated MP4 and an SRT download link. The resulting MP4 was 31,875 bytes, approximately 0.65 seconds, 640×360 H.264 with AAC audio. A decoded frame showed a readable Arabic caption. This one very short test does not establish natural presenter movement, voice pronunciation, long-form timing, real public networking, trusted TLS, mobile support, authentication security in production, or suitability for Grandma. The sample output is in this work directory for inspection. The HTTPS test accepted a self-signed certificate and did not use Tailscale.
