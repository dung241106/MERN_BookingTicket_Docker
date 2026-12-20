#!/usr/bin/env bash
set -euo pipefail

echo "==> [1/4] Verifying SHA256SUMS integrity..."
sha256sum -c SHA256SUMS

echo "==> [2/4] Validating required .env files..."
if [[ ! -f .env || ! -f server/.env ]]; then
  echo "ERROR: Missing .env or server/.env. Copy from .env.example and server/.env.example first!" >&2
  exit 1
fi

echo "==> [3/4] Loading Docker images from images.tar.gz..."
docker load -i images.tar.gz

echo "==> [4/4] Starting QuickShow stack (--no-build)..."
# shellcheck disable=SC1091
source VERSION
export APP_VERSION
docker compose --profile monitoring --profile aiops up -d --no-build --scale api="${API_REPLICAS:-2}"

echo "==> Running post-deploy verification..."
./scripts/verify-release.sh
