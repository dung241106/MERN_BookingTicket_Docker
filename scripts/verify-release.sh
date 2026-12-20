#!/usr/bin/env bash
set -euo pipefail

echo "==> [1/4] Checking Docker Compose service states..."
docker compose --profile monitoring --profile aiops ps

echo "==> [2/4] Verifying Nginx health & Security Headers..."
curl -fsS http://localhost:8080/healthz >/dev/null
curl -sI http://localhost:8080 | grep -iE "x-frame-options|x-content-type-options|referrer-policy"

echo "==> [3/4] Verifying API load balancing via Nginx (/api/show/all)..."
for i in 1 2 3 4; do
  UPSTREAM="$(curl -sI http://localhost:8080/api/show/all | grep -i 'x-upstream-addr' | tr -d '\r' || true)"
  echo "  Request #${i}: ${UPSTREAM:-<no header>}"
done

echo "==> [4/4] Verifying AI Ops Agent & Prometheus endpoints (if enabled)..."
if curl -fsS http://127.0.0.1:8090/health >/dev/null 2>&1; then
  echo "  ai-ops-agent: HEALTHY"
else
  echo "  ai-ops-agent: not running (enable with --profile aiops)"
fi

if curl -fsS http://127.0.0.1:9090/-/healthy >/dev/null 2>&1; then
  echo "  prometheus:   HEALTHY"
else
  echo "  prometheus:   not running (enable with --profile monitoring)"
fi

echo "Verification complete."
