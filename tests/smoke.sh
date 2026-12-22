#!/bin/bash
set -euo pipefail
export STUDIO_HOST=localhost STUDIO_PASSWORD_PATH="$RUNNER_TEMP/temporary-password"
openssl rand -hex 32 > "$STUDIO_PASSWORD_PATH"
chmod 444 "$STUDIO_PASSWORD_PATH"
trap 'docker compose logs studio --tail=25; docker compose down -v' EXIT
docker compose up -d --build --wait --wait-timeout 120
curl --retry 8 --retry-all-errors -ksSf https://localhost/health
npm install --no-save playwright@1.56.1
npx playwright install chromium
node tests/browser.cjs
ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,duration,sample_rate -of json evidence/test.mp4
