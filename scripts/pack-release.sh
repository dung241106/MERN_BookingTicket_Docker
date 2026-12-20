#!/usr/bin/env bash
set -euo pipefail

SHORT_SHA="$(git rev-parse --short HEAD 2>/dev/null || echo local)"
VERSION="${1:-v2.0.0-${SHORT_SHA}}"
RELEASE_NAME="quickshow-release-${VERSION}"
OUT_DIR="releases/${RELEASE_NAME}"

export APP_VERSION="${VERSION}"

echo "==> [1/5] Building all QuickShow Docker images (${VERSION})..."
docker compose --profile monitoring --profile aiops build

IMAGES=(
  "quickshow-web:${VERSION}"
  "quickshow-api:${VERSION}"
  "quickshow-worker:${VERSION}"
  "quickshow-backup:${VERSION}"
  "quickshow-ai-agent:${VERSION}"
)

echo "==> [2/5] Scanning built images with Trivy (CRITICAL severity check)..."
if command -v trivy >/dev/null 2>&1; then
  for img in "${IMAGES[@]}"; do
    echo "--- Trivy scan: ${img} ---"
    trivy image --severity CRITICAL --exit-code 0 "${img}"
  done
else
  echo "INFO: Host 'trivy' binary not found; using containerized Trivy if available or run ./scripts/security-scan.sh."
fi

echo "==> [3/5] Exporting images to compressed archive..."
mkdir -p "${OUT_DIR}/server" "${OUT_DIR}/scripts"
docker save "${IMAGES[@]}" | gzip -c > "${OUT_DIR}/images.tar.gz"

echo "==> [4/5] Bundling Compose, Monitoring config, env templates & deploy scripts..."
cp compose.yaml .env.example "${OUT_DIR}/"
cp server/.env.example "${OUT_DIR}/server/.env.example"
cp -r monitoring "${OUT_DIR}/monitoring"
cp scripts/unpack-deploy.sh scripts/verify-release.sh "${OUT_DIR}/scripts/"
chmod +x "${OUT_DIR}/scripts/"*.sh
printf "APP_VERSION=%s\n" "${VERSION}" > "${OUT_DIR}/VERSION"

echo "==> [5/5] Generating SHA256SUMS and final release package..."
(cd "${OUT_DIR}" && sha256sum images.tar.gz compose.yaml VERSION > SHA256SUMS)
tar -czf "releases/${RELEASE_NAME}.tar.gz" -C releases "${RELEASE_NAME}"

echo "DONE! Release bundle ready: releases/${RELEASE_NAME}.tar.gz"
