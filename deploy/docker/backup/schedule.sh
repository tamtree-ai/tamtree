#!/bin/sh
# Default command: render the crontab from BACKUP_CRON and hand off to
# supercronic. Kept as a script rather than an inline ENTRYPOINT so that
# `docker compose run --rm backup backup.sh` overrides it — an inline
# `ENTRYPOINT ["/bin/sh","-c",...]` swallows the command argument and starts the
# scheduler instead, which looks exactly like a hang.
set -eu
CRON="${BACKUP_CRON:-0 3 * * *}"
echo "[backup] schedule: ${CRON}"
printf '%s /usr/local/bin/backup.sh\n' "${CRON}" > /tmp/crontab
exec supercronic /tmp/crontab
