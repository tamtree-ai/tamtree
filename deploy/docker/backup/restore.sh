#!/bin/sh
# Restore from a restic snapshot (D-DI7). The half of a backup that matters.
#
#   docker compose --profile backup run --rm backup restore.sh --yes [--snapshot ID]
#
# What it does, in order:
#   1. restore the snapshot to a staging directory
#   2. pg_restore the app database, then the Temporal database
#   3. restore the object store (file:// deployments only)
#   4. run migrations — a dump from an older release restores into a newer schema
#   5. run provision-roles — cluster roles are NOT in a dump
#
# It deliberately does NOT stop or start application containers: this runs
# inside the compose project and cannot safely restart its own siblings. Stop
# them first (see https://docs.tamtree.io/self-hosting/keep-it-running/backup-restore/).
set -eu

: "${RESTIC_REPOSITORY:?set RESTIC_REPOSITORY}"
: "${RESTIC_PASSWORD_FILE:?set RESTIC_PASSWORD_FILE}"
# TAMTREE_DATABASE_URL is asserted AFTER read_secret_file below — it usually
# arrives as a mounted file, so checking it here would reject a correct setup.

SNAPSHOT="latest"
ASSUME_YES="no"
while [ $# -gt 0 ]; do
  case "$1" in
    --yes|-y) ASSUME_YES="yes" ;;
    --snapshot) shift; SNAPSHOT="${1:?--snapshot needs an ID}" ;;
    --help|-h) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

STAGING="${BACKUP_STAGING:-/var/backups/tamtree}"
RESTORE_DIR="${BACKUP_RESTORE_DIR:-/var/backups/restore}"
OBJECTS_DIR="${BACKUP_OBJECTS_DIR:-/data/objects}"

log() { echo "[restore $(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
fail() { echo "[restore ERROR] $*" >&2; exit 1; }

# Same `*_FILE` indirection the application uses (P2.2): the compose overlay
# hands this container a mounted file, not a value, so that `docker inspect` on
# a container holding every credential in the deployment shows paths. restic
# reads RESTIC_PASSWORD_FILE natively; this is the half restic does not do.
read_secret_file() {
  var="$1"
  eval "current=\${$var:-}"
  eval "path=\${${var}_FILE:-}"
  if [ -z "${current}" ] && [ -n "${path}" ]; then
    [ -r "${path}" ] || fail "${var}_FILE is set but ${path} is not readable"
    eval "export ${var}=\"$(cat "${path}")\""
  fi
}

read_secret_file TAMTREE_DATABASE_URL
: "${TAMTREE_DATABASE_URL:?set TAMTREE_DATABASE_URL (or _FILE) — the OWNER connection}"

pg_url() { echo "$1" | sed 's|postgresql+asyncpg://|postgresql://|; s|postgres+asyncpg://|postgresql://|'; }
APP_URL="$(pg_url "${TAMTREE_DATABASE_URL}")"
TEMPORAL_DB="${BACKUP_TEMPORAL_DB:-temporal}"
TEMPORAL_URL="$(echo "${APP_URL}" | sed "s|/[^/?]*\(?.*\)\{0,1\}$|/${TEMPORAL_DB}|")"

if [ "${ASSUME_YES}" != "yes" ]; then
  echo "This OVERWRITES the databases at ${APP_URL%%\?*} and the object store."
  printf "Type 'restore' to continue: "
  read -r reply
  [ "${reply}" = "restore" ] || fail "aborted"
fi

log "restoring snapshot ${SNAPSHOT} to ${RESTORE_DIR}"
rm -rf "${RESTORE_DIR}"
mkdir -p "${RESTORE_DIR}"
restic restore "${SNAPSHOT}" --target "${RESTORE_DIR}" || fail "restic restore failed"

APP_DUMP="${RESTORE_DIR}${STAGING}/app.dump"
TEMPORAL_DUMP="${RESTORE_DIR}${STAGING}/temporal.dump"
[ -f "${APP_DUMP}" ] || fail "no app.dump in the snapshot at ${APP_DUMP}"

# Recreate the target databases empty before restoring into them.
#
# The alternative — `pg_restore --clean --if-exists` into a populated database —
# cannot work cleanly here: Postgres refuses to drop a partition's inherited
# primary key, so every partitioned table (run_events, run_steps,
# guardrail_events, usage_ledger, online_eval_samples) emits errors that
# pg_restore counts and then exits non-zero on. Tolerating those means
# tolerating real errors too. Restoring into an empty database has neither
# problem, and it is what a DR procedure does anyway.
recreate_db() {
  db="$1"
  admin_url="$(echo "${APP_URL}" | sed "s|/[^/?]*\(?.*\)\{0,1\}$|/postgres|")"
  psql --no-password -d "${admin_url}" -c "DROP DATABASE IF EXISTS ${db} WITH (FORCE)" >/dev/null \
    || fail "could not drop ${db} — is something still connected to it?"
  psql --no-password -d "${admin_url}" -c "CREATE DATABASE ${db}" >/dev/null \
    || fail "could not create ${db}"
}

APP_DB="$(echo "${APP_URL}" | sed 's|.*/||; s|?.*||')"
log "recreating ${APP_DB} empty"
recreate_db "${APP_DB}"

log "restoring the app database"
# Errors are NOT ignored — `|| true` here is how a half-restored database gets
# declared a success.
pg_restore --no-owner --no-password \
  --dbname "${APP_URL}" "${APP_DUMP}" || fail "app database restore failed"

if [ -f "${TEMPORAL_DUMP}" ]; then
  log "recreating and restoring the Temporal database"
  recreate_db "${TEMPORAL_DB}"
  pg_restore --no-owner --no-password \
    --dbname "${TEMPORAL_URL}" "${TEMPORAL_DUMP}" \
    || log "WARNING: Temporal restore failed — the app data is back but in-flight
        workflows are not. Expect Temporal to report unknown workflow IDs."
else
  log "NOTE: no temporal.dump in this snapshot; in-flight workflow state is not restored."
fi

RESTORED_OBJECTS="${RESTORE_DIR}${OBJECTS_DIR}"
if [ -d "${RESTORED_OBJECTS}" ]; then
  log "restoring the object store into ${OBJECTS_DIR}"
  mkdir -p "${OBJECTS_DIR}"
  cp -a "${RESTORED_OBJECTS}/." "${OBJECTS_DIR}/" || fail "object restore failed"
  # The app runs as its own uid and must own what it reads back. Restic
  # preserves the ownership it captured, but a restore into a fresh volume (or
  # onto a host with different ids) can land anywhere — so set it explicitly
  # rather than hoping.
  chown -R "${TAMTREE_UID:-999}:${TAMTREE_GID:-999}" "${OBJECTS_DIR}" \
    || fail "could not chown the restored objects to the app uid"
else
  log "NOTE: no objects in this snapshot (s3:// deployment) — restore the bucket
      separately, from your provider's versioning or replication."
fi

log "migrating to head"
# A dump from release N−1 restores into an N deployment. Migrations are
# additive, so this is a no-op when the versions match and a forward fix when
# they do not.
tamtree db upgrade 2>/dev/null || log "NOTE: the tamtree CLI is not in this image —
      run \`docker compose run --rm migrate\` from the host before starting the app."

log "provisioning runtime roles"
# Cluster-level roles are NOT in a dump. On a fresh host they do not exist, and
# the production boot refuses a superuser runtime URL — so without this the app
# does not start at all.
tamtree db provision-roles 2>/dev/null || log "NOTE: run \`docker compose run --rm
      provision-roles\` from the host before starting the app."

cat <<'NOTE'

Restore complete. Before declaring victory:

  1. Start the application containers.
  2. Run scripts/deploy_smoke.py against it — a restore that has not served a
     request has not been tested.
  3. Check the plugin set: a restored instance claims the SOURCE instance's
     desired plugin set. If this image does not carry those plugins,
     `tamtree plugin rollout` reports divergent until you rebuild or re-declare.
  4. Check partition coverage (https://docs.tamtree.io/self-hosting/choose-a-setup/one-server/) — a restore re-runs
     the same two-month partition bootstrap.
NOTE
