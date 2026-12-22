#!/bin/bash
set -euo pipefail
export STUDIO_HOST=localhost STUDIO_PASSWORD_PATH="$RUNNER_TEMP/temporary-password"
openssl rand -hex 32 > "$STUDIO_PASSWORD_PATH"
chmod 444 "$STUDIO_PASSWORD_PATH"
trap 'docker compose logs studio --tail=25; docker compose down -v' EXIT
if [ "${TEST_MOTION:-0}" = 1 ]; then
  export COMPOSE_FILE=compose.yaml:tests/with-motion.yaml
  docker compose pull edge
  docker compose up -d --no-build --wait --wait-timeout 180
else
  docker compose up -d --build --wait --wait-timeout 120
fi
curl --retry 8 --retry-all-errors -ksSf https://localhost/health
npm install --no-save playwright@1.56.1
npx playwright install chromium
node tests/browser.cjs
docker compose exec -T studio ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,duration,sample_rate -of json - < evidence/test.mp4
