#!/usr/bin/env bash
# The Compose smokes that used to run on every push in CI, as one script so
# `make ci-smoke` runs them locally. Each brings the `tamtree` compose project
# up from TAMTREE_IMAGE, proves it, and tears it down (volumes included).
#
#   scripts/compose_smoke.sh base   # base compose: up -> health -> scripted run
#                                   # -> plugin requirements match the declared set
#   scripts/compose_smoke.sh prod   # prod overlay: TLS -> health -> scripted run
#                                   # -> only Caddy publishes ports -> no secret
#                                   # values in `docker inspect`
#
# Environment:
#   TAMTREE_IMAGE   the image under test (default tamtree:ci; `make ci-smoke`
#                   builds it)
#
# Stop the dev infra first (`make infra-down`): both use the same host ports.
# Destructive to the `tamtree` compose project and nothing else.
set -euo pipefail

cd "$(dirname "$0")/.."
REPO_ROOT="$(pwd)"
cd deploy/docker

export TAMTREE_IMAGE="${TAMTREE_IMAGE:-tamtree:ci}"
MODE="${1:-}"

step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
fail() { printf '\n[compose-smoke %s FAILED] %s\n' "$MODE" "$*" >&2; exit 1; }

on_exit() {
  local code=$?
  if [ "$code" != 0 ]; then docker compose logs --tail 200 || true; fi
  step "tear down"
  docker compose down -v >/dev/null 2>&1 || true
  exit "$code"
}

case "$MODE" in
  base)
    export TAMTREE_ROOT_KEY=ci-root-key-0123456789abcdef0123456789abcdef
    export TAMTREE_JWT_SECRET=ci-jwt-secret-0123456789abcdef0123456789abcdef
    trap on_exit EXIT
    docker compose down -v >/dev/null 2>&1 || true

    step "1/3 up (4 containers + init jobs), wait for health"
    docker compose up -d --wait --wait-timeout 300
    step "2/3 scripted API flow run (register -> publish -> run -> succeeded)"
    uv run --with httpx python "${REPO_ROOT}/scripts/deploy_smoke.py" --base-url http://localhost:8000
    # The check needs a database, which this stack already has up.
    step "3/3 plugin requirements match the declared set"
    make -C "$REPO_ROOT" --no-print-directory plugins-requirements-check
    ;;

  prod)
    export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
    # localhost is not a public name, so Caddy issues from its own internal CA
    # and makes no ACME request.
    export DOMAIN=localhost
    export TAMTREE_PUBLIC_URL=https://localhost
    # Declared with `:?` by the backup sidecar; Compose interpolates every
    # service regardless of profile.
    export RESTIC_REPOSITORY=/var/backups/repo
    trap on_exit EXIT
    docker compose down -v >/dev/null 2>&1 || true

    # File-backed secrets are what this overlay exists to prove, so run the
    # same init script an operator does. Idempotent; the files are gitignored.
    step "1/5 secret files, then up behind Caddy"
    ./secrets/init.sh >/dev/null
    docker compose up -d --wait --wait-timeout 420

    step "2/5 studio and API answer over TLS; plain HTTP redirects"
    # -k: the certificate is from Caddy's internal CA. Termination is under
    # test here, not the trust chain.
    [ "$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/)" = 200 ] || fail "https://localhost/ is not 200"
    [ "$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/api/health)" = 200 ] || fail "/api/health is not 200"
    [ "$(curl -s -o /dev/null -w '%{http_code}' http://localhost/)" = 308 ] || fail "plain HTTP does not redirect with 308"

    step "3/5 scripted flow run over TLS"
    uv run --with httpx python "${REPO_ROOT}/scripts/deploy_smoke.py" --base-url https://localhost --insecure

    step "4/5 only Caddy publishes ports"
    leaked=$(docker ps --filter "label=com.docker.compose.project=tamtree" \
      --format '{{.Names}} {{.Ports}}' | grep -- '->' | grep -v caddy || true)
    [ -z "$leaked" ] || fail "app ports are published to the host: ${leaked}"

    step "5/5 no secret values in docker inspect"
    inspect=$(docker inspect tamtree-tamtree-1)
    for f in root_key jwt_secret database_url_runtime engine_database_url; do
      if printf '%s' "$inspect" | grep -qF "$(cat "secrets/$f.txt")"; then
        fail "$f leaked into the container environment"
      fi
    done
    # Prove the indirection is in use, so empty secrets cannot pass by leaking
    # nothing at all.
    printf '%s' "$inspect" | grep -q 'TAMTREE_ROOT_KEY_FILE=/run/secrets/root_key' ||
      fail "TAMTREE_ROOT_KEY_FILE is not set in the container"
    ;;

  *)
    printf 'usage: %s base|prod\n' "$0" >&2
    exit 2
    ;;
esac

step "compose-smoke ${MODE} passed"
