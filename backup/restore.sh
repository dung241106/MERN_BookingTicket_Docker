#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/backups}"
TARGET_FILE="${1:-}"

if [[ -z "${MONGO_URI:-}" ]]; then
  echo "[restore] ERROR: MONGO_URI is not set." >&2
  exit 1
fi

if [[ -z "${TARGET_FILE}" ]]; then
  TARGET_FILE="$(ls -1t "${BACKUP_DIR}"/quickshow_*.archive.gz 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${TARGET_FILE}" || ! -f "${TARGET_FILE}" ]]; then
  echo "[restore] ERROR: No backup archive found to restore." >&2
  exit 1
fi

if [[ -f "${TARGET_FILE}.sha256" ]]; then
  echo "[restore] Verifying SHA256 checksum for $(basename "${TARGET_FILE}")..."
  sha256sum -c "${TARGET_FILE}.sha256"
fi

echo "[restore] Restoring $(basename "${TARGET_FILE}") into MongoDB (drop existing collections)..."
mongorestore --uri="${MONGO_URI}" --archive="${TARGET_FILE}" --gzip --drop
echo "[restore] Restore completed successfully."
