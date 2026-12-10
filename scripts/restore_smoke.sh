#!/usr/bin/env bash
# The gate that IS the backup phase: seed, back up, DESTROY, restore,
# and prove the data came back.
#
#   scripts/restore_smoke.sh
#
# Runs against the production overlay with the backup profile. Deliberately
# destructive to the `tamtree` compose project — it drops the databases and
# wipes the object store, which is the only way to prove a restore works.
# It touches nothing outside that project.
#
# Written as a script rather than inline CI steps so it can be run locally,
# which is how the failures it catches were found in the first place.
set -euo pipefail

cd "$(dirname "$0")/.."
REPO_ROOT="$(pwd)"
cd deploy/docker

export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
export DOMAIN="${DOMAIN:-localhost}"
export TAMTREE_PUBLIC_URL="${TAMTREE_PUBLIC_URL:-https://localhost}"
export RESTIC_REPOSITORY="${RESTIC_REPOSITORY:-/var/backups/repo}"

step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
fail() { printf '\n[restore-smoke FAILED] %s\n' "$*" >&2; exit 1; }

psql_app() {
  docker compose exec -T postgres psql -U tamtree -d tamtree -tAc "$1" 2>/dev/null | tr -d '[:space:]'
}

step "0/7 secrets and a clean stack"
[ -f secrets/root_key.txt ] || ./secrets/init.sh >/dev/null
docker compose --profile backup down -v >/dev/null 2>&1 || true
docker compose up -d --wait --wait-timeout 420

# One account for both API passes: after the first account, sign-up is by
# invitation only, so the post-restore pass logs in to the restored one.
SMOKE_EMAIL="restore-smoke@tamtree.test"

step "1/7 seed: a real flow run through the public API"
uv run --with httpx python "${REPO_ROOT}/scripts/deploy_smoke.py" \
  --base-url "${TAMTREE_PUBLIC_URL}" --insecure --email "${SMOKE_EMAIL}"

BEFORE_FLOWS="$(psql_app 'SELECT count(*) FROM flows')"
BEFORE_USERS="$(psql_app 'SELECT count(*) FROM users')"
BEFORE_RUNS="$(psql_app 'SELECT count(*) FROM runs')"
BEFORE_EVENTS="$(psql_app 'SELECT count(*) FROM run_events')"
BEFORE_OBJECTS="$(docker compose exec -T tamtree sh -c 'find /data/objects -type f | wc -l' | tr -d '[:space:]')"
echo "seeded: flows=${BEFORE_FLOWS} users=${BEFORE_USERS} runs=${BEFORE_RUNS} run_events=${BEFORE_EVENTS} objects=${BEFORE_OBJECTS}"
[ "${BEFORE_FLOWS}" -gt 0 ] || fail "seeding produced no flows — nothing to prove"
[ "${BEFORE_OBJECTS}" -gt 0 ] || fail "seeding produced no objects — the object half would be untested"

step "2/7 back up"
docker compose --profile backup run --rm backup backup.sh

step "3/7 DESTROY: drop both databases and wipe the object store"
docker compose stop tamtree caddy >/dev/null
docker compose exec -T postgres psql -U tamtree -d postgres \
  -c "DROP DATABASE tamtree WITH (FORCE)" >/dev/null
docker compose exec -T postgres psql -U tamtree -d postgres \
  -c "CREATE DATABASE tamtree" >/dev/null
docker compose --profile backup run --rm --entrypoint sh restore \
  -c 'rm -rf /data/objects/*' >/dev/null
# Prove the destruction actually happened: a restore that "succeeds" against
# undamaged data proves nothing at all.
psql_app 'SELECT count(*) FROM flows' >/dev/null 2>&1 \
  && fail "the flows table still exists — destruction did not happen, so the restore proves nothing"
echo "destroyed: app database recreated empty, object store wiped"

step "4/7 restore"
docker compose --profile backup run --rm restore restore.sh --yes
docker compose run --rm provision-roles >/dev/null

step "5/7 bring the application back"
docker compose up -d --wait --wait-timeout 420

step "6/7 assert the data came back"
AFTER_FLOWS="$(psql_app 'SELECT count(*) FROM flows')"
AFTER_USERS="$(psql_app 'SELECT count(*) FROM users')"
AFTER_RUNS="$(psql_app 'SELECT count(*) FROM runs')"
AFTER_EVENTS="$(psql_app 'SELECT count(*) FROM run_events')"
AFTER_OBJECTS="$(docker compose exec -T tamtree sh -c 'find /data/objects -type f | wc -l' | tr -d '[:space:]')"
THREADS="$(psql_app "SELECT count(*) FROM information_schema.schemata WHERE schema_name='threads'")"
PLUGIN_REVS="$(psql_app "SELECT count(*) FROM information_schema.tables WHERE table_name='plugin_set_revisions'")"

echo "restored: flows=${AFTER_FLOWS} users=${AFTER_USERS} runs=${AFTER_RUNS} run_events=${AFTER_EVENTS} objects=${AFTER_OBJECTS}"

[ "${AFTER_FLOWS}" = "${BEFORE_FLOWS}" ] || fail "flows ${BEFORE_FLOWS} -> ${AFTER_FLOWS}"
[ "${AFTER_USERS}" = "${BEFORE_USERS}" ] || fail "users ${BEFORE_USERS} -> ${AFTER_USERS}"
[ "${AFTER_RUNS}" = "${BEFORE_RUNS}" ] || fail "runs ${BEFORE_RUNS} -> ${AFTER_RUNS}"
[ "${AFTER_OBJECTS}" = "${BEFORE_OBJECTS}" ] || fail "objects ${BEFORE_OBJECTS} -> ${AFTER_OBJECTS}"
# The trap that stays invisible until a restore: a dump taken as a runtime role
# omits the threads schema entirely and still exits 0.
[ "${THREADS}" = "1" ] || fail "the 'threads' schema is missing — conversation state was not restored"
[ "${PLUGIN_REVS}" = "1" ] || fail "plugin_set_revisions is missing — the declared plugin set did not survive"
# Trace rows live in month partitions; if the dump captured the parent but not
# the partitions, the run survives and its history quietly does not.
[ "${AFTER_EVENTS}" = "${BEFORE_EVENTS}" ] || fail "run_events ${BEFORE_EVENTS} -> ${AFTER_EVENTS} (partitions lost?)"

step "7/7 the restored system serves traffic"
uv run --with httpx python "${REPO_ROOT}/scripts/deploy_smoke.py" \
  --base-url "${TAMTREE_PUBLIC_URL}" --insecure --email "${SMOKE_EMAIL}" --login

printf '\n\033[1;32mRESTORE SMOKE PASS\033[0m — destroyed and restored: %s flows, %s users, %s runs, %s run_events, %s objects\n' \
  "${AFTER_FLOWS}" "${AFTER_USERS}" "${AFTER_RUNS}" "${AFTER_EVENTS}" "${AFTER_OBJECTS}"
