#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/backups}"
RETENTION_COUNT="${BACKUP_RETENTION_COUNT:-7}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/quickshow_${TIMESTAMP}.archive.gz"
STATUS_FILE="${BACKUP_DIR}/last_backup_status.json"

if [[ -z "${MONGO_URI:-}" ]]; then
  echo "[backup] ERROR: MONGO_URI is not set." >&2
  exit 1
fi

mkdir -p "${BACKUP_DIR}"
echo "[backup] Starting mongodump at ${TIMESTAMP}..."

START_TS="$(date +%s)"
if mongodump --uri="${MONGO_URI}" --archive="${OUT_FILE}" --gzip --quiet; then
  sha256sum "${OUT_FILE}" > "${OUT_FILE}.sha256"
  SIZE_BYTES="$(stat -c%s "${OUT_FILE}")"
  END_TS="$(date +%s)"
  DURATION="$((END_TS - START_TS))"

  # Retention policy: keep only the newest RETENTION_COUNT archives
  mapfile -t OLD_FILES < <(ls -1t "${BACKUP_DIR}"/quickshow_*.archive.gz 2>/dev/null | tail -n +"$((RETENTION_COUNT + 1))")
  for old in "${OLD_FILES[@]:-}"; do
    if [[ -n "${old}" ]]; then
      rm -f "${old}" "${old}.sha256"
      echo "[backup] Pruned old backup: $(basename "${old}")"
    fi
  done

  cat > "${STATUS_FILE}" <<EOF
{"status":"ok","timestamp":"${TIMESTAMP}","epoch":${END_TS},"file":"$(basename "${OUT_FILE}")","size_bytes":${SIZE_BYTES},"duration_seconds":${DURATION},"retention_count":${RETENTION_COUNT}}
EOF
  echo "[backup] SUCCESS: $(basename "${OUT_FILE}") (${SIZE_BYTES} bytes, ${DURATION}s)"
else
  END_TS="$(date +%s)"
  cat > "${STATUS_FILE}" <<EOF
{"status":"failed","timestamp":"${TIMESTAMP}","epoch":${END_TS}}
EOF
  echo "[backup] FAILED at ${TIMESTAMP}" >&2
  exit 1
fi
