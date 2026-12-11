#!/usr/bin/env bash
# Runs ON the server (piped over SSH by .github/workflows/ci.yml).
#   bash -s -- <release file name> <git-sha>  < deploy/remote_deploy.sh
# The release archive must already be in ~/.astra-releases (mode 700, owned by the deploy user),
# never in a shared directory such as /tmp where another account could plant or swap it.
#
# 1. keeps the running image as :previous and the current code in ~/.astra-voice-kyc-prev
# 2. replaces the code in ~/astra-voice-kyc (the server-only .env is never touched)
# 3. rebuilds and restarts the container
# 4. waits for /api/health; if it never turns healthy, puts the previous image AND code back, and fails
set -euo pipefail

RELEASE_DIR="$HOME/.astra-releases"
RELEASE_TAR="$RELEASE_DIR/$(basename "$1")"
SHA="$2"
APP="$HOME/astra-voice-kyc"
PREV="$HOME/.astra-voice-kyc-prev"
PROJECT="astra-voice-kyc"
IMAGE="astra-voice-kyc-astra-voice"
PORT="${ASTRA_LOCAL_PORT:-3005}"

cd "$APP"
[ -f .env ] || { echo "ERROR: $APP/.env is missing; create it on the server first (see deploy/README.md)"; exit 1; }
[ -f "$RELEASE_TAR" ] || { echo "ERROR: release archive $RELEASE_TAR not found"; exit 1; }
# Refuse anything another account could have written.
[ "$(stat -c '%U %a' "$RELEASE_DIR")" = "$(id -un) 700" ] || { echo "ERROR: $RELEASE_DIR must be mode 700 and owned by $(id -un)"; exit 1; }
[ "$(stat -c %U "$RELEASE_TAR")" = "$(id -un)" ] && [ ! -L "$RELEASE_TAR" ] || { echo "ERROR: unexpected owner or symlink: $RELEASE_TAR"; exit 1; }

compose() { docker compose -p "$PROJECT" -f docker-compose.yml -f deploy/docker-compose.server.yml "$@"; }

healthy() {
  for _ in $(seq 1 30); do
    if curl -sf "http://127.0.0.1:$PORT/api/health" >/dev/null; then return 0; fi
    sleep 2
  done
  return 1
}

had_previous=false
if docker image inspect "$IMAGE:latest" >/dev/null 2>&1; then
  docker tag "$IMAGE:latest" "$IMAGE:previous"
  had_previous=true
fi

echo "==> Unpacking release $SHA"
staging="$(mktemp -d)"
trap 'rm -rf "$staging" "$RELEASE_TAR"' EXIT
tar -xf "$RELEASE_TAR" -C "$staging"
[ -f "$staging/docker-compose.yml" ] || { echo "ERROR: archive has no docker-compose.yml"; exit 1; }
# Keep the current code for rollback, then replace everything except the server's own files.
code_files() { find "$APP" -mindepth 1 -maxdepth 1 ! -name .env ! -name .deployed-sha "$@"; }
rm -rf "$PREV" && mkdir -p "$PREV"
code_files -exec mv -t "$PREV" {} +
cp -a "$staging"/. "$APP"/

echo "==> Building and starting"
if compose up -d --build && healthy; then
  echo "$SHA" > .deployed-sha
  docker image prune -f >/dev/null
  echo "==> Deployed $SHA"
  exit 0
fi

echo "!!! New version did not become healthy; recent logs:"
compose logs --tail 40 astra-voice || true
if $had_previous; then
  echo "==> Rolling back to the previous image and code"
  code_files -exec rm -rf {} +
  cp -a "$PREV"/. "$APP"/
  docker tag "$IMAGE:previous" "$IMAGE:latest"
  compose up -d --no-build --force-recreate
  if healthy; then echo "==> Rollback OK: the previous version is serving"; else echo "!!! Rollback is not healthy either; check the server"; fi
fi
exit 1
