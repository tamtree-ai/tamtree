# Backup sidecar (D-DI7): scheduled pg_dump + restic, in one small image.
#
# One container rather than three, because the schedule, the dump and the
# pruning have to agree with each other — splitting them means three places to
# get the retention policy wrong.
#
#   supercronic  Apache-2.0  cron that runs as PID 1 in a container, logs to
#                            stdout, and does not need root or a syslog
#   restic       BSD-2       encrypted, deduplicated, incremental backups to
#                            S3-compatible / SFTP / local targets
#   pg_dump      PostgreSQL  from the base image, version-matched to the server
#
# Base is postgres:16-alpine so pg_dump matches the pgvector/pgvector:pg16
# server exactly. A newer client can read an older server, but an older client
# cannot read a newer one, and a version mismatch surfaces at restore time —
# the worst possible moment to discover it.
FROM postgres:16-alpine

ARG TARGETARCH
ARG SUPERCRONIC_VERSION=v0.2.48

RUN set -eux; \
    apk add --no-cache restic ca-certificates tzdata; \
    case "${TARGETARCH}" in \
      amd64) sha="88c1b66b94c486f972fdd1a4d1f901e3e75ff04f749cddd60c5db573e3a33c6c" ;; \
      arm64) sha="50ae8755e04fa72812d0a1bc47a112a856811cc91cce7b6c875c378a850788bc" ;; \
      *) echo "unsupported TARGETARCH: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    wget -qO /usr/local/bin/supercronic \
      "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/supercronic-linux-${TARGETARCH}"; \
    echo "${sha}  /usr/local/bin/supercronic" | sha256sum -c -; \
    chmod 0755 /usr/local/bin/supercronic; \
    restic version; \
    pg_dump --version

COPY --chmod=0755 backup.sh restore.sh schedule.sh /usr/local/bin/
COPY --chmod=0644 crontab /etc/supercronic/crontab

# Where dumps are staged before restic picks them up. A volume in compose, so a
# large dump does not fill the container layer.
ENV BACKUP_STAGING=/var/backups/tamtree
# chown the whole /var/backups tree, not just the staging subdirectory: compose
# mounts a named volume at /var/backups, and Docker seeds a volume's ownership
# from the image directory at the MOUNT POINT. Chowning only the child leaves
# the mount point root-owned, and a non-root restic cannot then create its
# repository there. (Same trap as /data/objects in the app image.)
RUN mkdir -p "${BACKUP_STAGING}" && chown -R postgres:postgres /var/backups

# The base image ships an unprivileged `postgres` user; use it. Nothing here
# needs root, and a backup container holds every credential in the deployment.
USER postgres

# CMD, not ENTRYPOINT: `docker compose run --rm backup backup.sh` has to be able
# to replace it. An inline `ENTRYPOINT ["/bin/sh","-c",...]` would swallow that
# argument and start the scheduler instead, which presents as a hang.
CMD ["/usr/local/bin/schedule.sh"]
