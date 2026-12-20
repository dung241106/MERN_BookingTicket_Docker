#!/usr/bin/env bash
set -euo pipefail

REPORT_DIR="docs/security-reports"
mkdir -p "${REPORT_DIR}"

echo "==> [1/4] Secret scanning with Gitleaks..."
docker run --rm -v "$(pwd):/repo" zricethezav/gitleaks:latest \
  detect --source="/repo" --report-format=json \
  --report-path="/repo/${REPORT_DIR}/gitleaks-report.json" --no-banner || true

echo "==> [2/4] Dockerfile linting with Hadolint..."
{
  for df in client/Dockerfile server/Dockerfile server/Dockerfile.worker backup/Dockerfile ai-agent/Dockerfile; do
    if [[ -f "${df}" ]]; then
      echo "=== Hadolint: ${df} ==="
      docker run --rm -i hadolint/hadolint < "${df}" || true
    fi
  done
} | tee "${REPORT_DIR}/hadolint.txt"

echo "==> [3/4] Filesystem, Dependencies & IaC scanning with Trivy..."
docker run --rm -v "$(pwd):/repo" aquasec/trivy:latest \
  fs --scanners vuln,misconfig,secret --severity HIGH,CRITICAL \
  --format table /repo | tee "${REPORT_DIR}/trivy-fs.txt"

echo "==> [4/4] npm audit check (production deps)..."
(cd server && npm audit --omit=dev || true) > "${REPORT_DIR}/npm-audit-server.txt"
(cd client && npm audit --omit=dev || true) > "${REPORT_DIR}/npm-audit-client.txt"

echo "Source & supply-chain security scan finished. Reports saved to ${REPORT_DIR}/"
