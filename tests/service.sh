#!/bin/bash
set -euo pipefail
export COMPOSE_FILE=compose.cloud.yaml STUDIO_HOST=localhost
export STUDIO_RENDER_TOKEN_PATH="$RUNNER_TEMP/ephemeral-fixture"
openssl rand -hex 32 > "$STUDIO_RENDER_TOKEN_PATH"
chmod 444 "$STUDIO_RENDER_TOKEN_PATH"
trap 'docker compose down -v; rm -f "$STUDIO_RENDER_TOKEN_PATH"' EXIT
docker compose up -d --build --wait --wait-timeout 150
curl --retry 6 --retry-all-errors -ksSf https://localhost/health
python tests/check_bridge.py
