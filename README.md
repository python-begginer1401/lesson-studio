# Lesson Studio | استوديو الدروس

Private Arabic lesson renderer, with a standalone bilingual studio and a service-only profile. This development branch leaves the existing Pages site unchanged. A permanent family deployment has not been provisioned.

## Verified runs

- [CPU service, access control and browser checks](https://github.com/python-begginer1401/lesson-studio/actions/runs/51141779392) include the separate HTTPS worker and signed downloads.
- [Synthetic presentations](https://github.com/python-begginer1401/lesson-studio/actions/runs/51138694111) cover 30.4 seconds, 5 minutes and 30 minutes. Long fixtures repeat a short script to test timing and interruption boundaries.
- [Short motion submission](https://github.com/python-begginer1401/lesson-studio/actions/runs/51137609338) exercises the isolated avatar image. [15-second integration check](https://github.com/python-begginer1401/lesson-studio/actions/runs/51141779717) uses five independently computed segments. The same Docker-based verification now runs in the main motion trial to avoid host package installation failures.

These are disposable CPU checks. All public workflows use synthetic inputs and pre-existing public portrait derivatives. Never submit family text, private portraits, personal accounts or tokens to those fixtures.

## Server configuration

Use a private Linux host with a durable volume and HTTPS. The default Dockerfile builds a CPU image with digest-checked Arabic narration weights and FFmpeg. The worker processes a single job at a time, persists checkpoints on the data volume and restores interrupted jobs on restart. Do not run two replicas on the same volume.

- The standalone profile in compose.yaml reads STUDIO_HOST and a private STUDIO_PASSWORD_PATH outside this checkout. Direct account mode instead requires STUDIO_OWNER_EMAIL, STUDIO_MAIL_HOST, STUDIO_MAIL_FROM, STUDIO_MAIL_USER and STUDIO_MAIL_PASSWORD_FILE. Supply those only to the backend using a managed secret store. The owner gets a one-time mailbox link. No public account claims.
- The service-only profile in compose.cloud.yaml exposes HTTPS through Caddy and disables local logins. It reads STUDIO_HOST and STUDIO_RENDER_TOKEN_PATH. The authenticated application server must provide the matching random secret and trusted user ID. Only the trusted server should use POST /studio/v1. Never include the secret in a browser bundle. Signed export URLs are bearer links valid for 15 minutes. Do not log query strings.
- Default generation uses CPU narration and a still educational presentation. ENABLE_AVATARS stays off until the motion image, dependencies and motion quality have been validated on the selected host. The motion variant uses neural mouth animation and eyelid movement with fixed head and body.
- Azure is optional and off by default. Standalone support requires a verified F0 resource, AZURE_SPEECH_KEY_FILE, AZURE_SPEECH_REGION, STUDIO_AZURE_F0_CONFIRMED for the UTC year and month and a positive STUDIO_AZURE_CHAR_LIMIT. The service-only bridge permits only self-hosted voices. No paid tier is enabled here.

## Attribution

The baseline voice and vowel predictor use [Jata-AI Jata-Talk-Mini](https://huggingface.co/Jata-AI/Jata-Talk-Mini) under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The speaker adapter preserves supplied marks and uses word timing. Two other speakers use [oddadmix Tiny Voca Arabic v2.1](https://huggingface.co/oddadmix/tiny-voca-arabic-v2.1) under Apache 2.0 with the same vowel predictor. Keep this configuration for credited noncommercial use. The test renderer uses the [MuseTalk ONNX pack](https://huggingface.co/nextgenomni/ngo-media-assets) and [Ampixa](https://huggingface.co/ampixa/talkinghead) expression profiles. Review each dependency and the installed notices before redistribution.
