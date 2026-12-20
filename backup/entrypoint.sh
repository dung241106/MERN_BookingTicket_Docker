#!/usr/bin/env bash
set -euo pipefail

CRON_SCHEDULE="${BACKUP_CRON:-0 2 * * *}"
CRONTAB_FILE="/tmp/backup.crontab"

echo "${CRON_SCHEDULE} /usr/local/bin/backup.sh" > "${CRONTAB_FILE}"
echo "[backup-scheduler] Configured cron schedule: ${CRON_SCHEDULE} (retention=${BACKUP_RETENTION_COUNT:-7})"

if [[ "${RUN_ON_STARTUP:-true}" == "true" ]]; then
  echo "[backup-scheduler] Running initial startup backup..."
  /usr/local/bin/backup.sh || echo "[backup-scheduler] Initial backup failed; will retry on schedule."
fi

exec /usr/local/bin/supercronic "${CRONTAB_FILE}"
