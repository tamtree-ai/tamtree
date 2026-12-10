#!/usr/bin/env sh
# Create the secret files the production overlay expects.
#
#   cd deploy/docker && ./secrets/init.sh
#
# Idempotent: an existing file is never overwritten, so re-running after adding
# a service is safe and will not rotate a key out from under a running stack.
set -eu

cd "$(dirname "$0")"

PG_HOST="${PG_HOST:-postgres}"
PG_DB="${PG_DB:-tamtree}"

write() {
	name="$1"
	value="$2"
	if [ -f "$name.txt" ]; then
		echo "  = $name.txt (kept)"
		return
	fi
	printf '%s\n' "$value" >"$name.txt"
	# 644, not 600: Compose mounts these files into the containers with their
	# host mode, and the app runs as its own non-root user, which a 600 file
	# owned by whoever ran this script locks out on Linux. The directory stays
	# 700 (below), so other users on the host still cannot reach them.
	chmod 644 "$name.txt"
	echo "  + $name.txt"
}

rand() {
	openssl rand -base64 32
}

echo "Writing secrets to $(pwd):"

write root_key "$(rand)"
write jwt_secret "$(rand)"

# One password per role, generated rather than defaulted. The compose file's
# demo passwords (tamtree_app/tamtree_engine/...) are fine for a laptop and
# indefensible on a public host.
APP_PW="${APP_PW:-$(rand | tr -d '/+=' | cut -c1-24)}"
ENGINE_PW="${ENGINE_PW:-$(rand | tr -d '/+=' | cut -c1-24)}"
THREADS_PW="${THREADS_PW:-$(rand | tr -d '/+=' | cut -c1-24)}"
OWNER_PW="${OWNER_PW:-${POSTGRES_PASSWORD:-tamtree}}"

write database_url "postgresql+asyncpg://tamtree:${OWNER_PW}@${PG_HOST}:5432/${PG_DB}"
write database_url_runtime "postgresql+asyncpg://tamtree_app:${APP_PW}@${PG_HOST}:5432/${PG_DB}"
write engine_database_url "postgresql+asyncpg://tamtree_engine:${ENGINE_PW}@${PG_HOST}:5432/${PG_DB}"
write threads_database_url "postgresql+asyncpg://tamtree_threads:${THREADS_PW}@${PG_HOST}:5432/${PG_DB}"

# Only read under `--profile minio`, but cheap to have ready.
write minio_root_user "tamtree"
write minio_root_password "$(rand | tr -d '/+=' | cut -c1-32)"

# Encrypts the restic repository (--profile backup). Back this up SEPARATELY:
# without it the backups cannot be read, which is the one failure a backup
# system must not have.
write restic_password "$(rand)"

# Grafana admin password (--profile monitoring).
write grafana_password "$(rand | tr -d '/+=' | cut -c1-24)"

# The bundled Postgres's own password, on its own, for tools that take a DSN in
# pieces (postgres_exporter). Must match POSTGRES_PASSWORD in the compose file.
write postgres_password "${OWNER_PW}"

chmod 700 .

cat <<'NOTE'

Done. Two things to know:

  * The owner URL keeps the bundled Postgres's own password (POSTGRES_PASSWORD
    in .env, default `tamtree`). On a NEW install, set POSTGRES_PASSWORD in
    .env before running this and before the first `up` — Postgres applies it
    only when the volume is first created. Or point at a managed database.
  * `provision-roles` mints each runtime role's login from the password in its
    URL file, so these files are the source of truth — change one and re-run
    that job, do not ALTER ROLE by hand.
NOTE
