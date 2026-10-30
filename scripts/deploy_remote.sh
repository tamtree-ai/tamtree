#!/usr/bin/env bash
# Deploy this checkout to a single-server Tamtree host over SSH — the
# "Upgrading" steps of docs/self-hosting/choose-a-setup/one-server.md, in order, plus a rollback.
# Written for the Lightsail box; nothing in it is Lightsail-specific.
#
#   scripts/deploy_remote.sh              # build HEAD, ship it, migrate, restart
#   scripts/deploy_remote.sh --check      # show what would happen; change nothing
#   scripts/deploy_remote.sh --rollback   # back to the previously deployed image
#   scripts/deploy_remote.sh --docs       # publish the built site/ (make deploy-docs
#                                         # builds it first); the app is untouched
#
# CI runs the plain deploy (with --yes) after every green push to main: the
# `deploy` job in .github/workflows/ci.yml. Run it by hand for rollback, docs,
# or a deploy CI did not make.
#
# Options:
#   --yes          do not ask for confirmation (required under CI)
#   --force        redeploy even when the host already runs this commit (e.g. to
#                  push a compose or Caddyfile change)
#   --allow-dirty  deploy uncommitted changes (tagged <sha>-dirty-<time>)
#   --any-branch   deploy from a branch other than main
#   --skip-backup  no pre-deploy pg_dump
#
# Environment:
#   DEPLOY_HOST         ssh target                      (default tamtree-app)
#   DEPLOY_REMOTE_DIR   compose directory on the host   (default /opt/tamtree/deploy/docker)
#   DEPLOY_KEEP_IMAGES  app images kept for rollback    (default 3)
#   DEPLOY_DOCS_DIR     docs folder on the host         (default /opt/tamtree/docs-site)
#   DEPLOY_DOCS_URL     checked after --docs            (default https://docs.<app domain minus its first label>)
#
# Docs hosting itself (a Caddy site serving DEPLOY_DOCS_DIR) is set up on the
# host by hand; --docs only refreshes the files, and refuses a folder that is
# neither empty nor already a docs build, because it syncs with --delete.
#
# What it does, and why this way:
#   1. Builds the app image here, for the host's architecture. The host is a
#      small burstable box; building there is slow and memory-hungry.
#   2. Streams it over ssh (docker save | docker load). There is no registry
#      until a release publishes the image to GHCR.
#   3. rsyncs deploy/docker/ — never .env, never secrets/*.txt. Hand edits to
#      synced files on the host (the Caddyfile, say) are overwritten: make them
#      in the repo.
#   4. On the host: secrets/init.sh (idempotent; adds any new secret), makes the
#      app's secret files readable by the image's gid (compose bind-mounts them
#      with host ownership), takes a pg_dump, points TAMTREE_IMAGE at the new
#      tag, then migrate -> provision-roles -> up --wait, and restarts caddy
#      if the Caddyfile changed (validated first; `up` alone never applies it).
#   5. Checks /api/health over the public URL.
#
# Failure handling: a failure before the app is recreated restores .env and
# leaves the old containers serving. A failure after it rolls the app container
# back to the previous image.
#
# Rollback never touches the database. Migrations are additive, so the previous
# image runs against the newer schema — but that image's own `migrate` job fails
# on a revision it does not know, so rollback recreates only the app container
# (--no-deps). Until you deploy forward again, anything that runs a full `up`
# (`systemctl reload tamtree`, the unit at boot) re-runs that old migrate job
# and reports failure, even though the containers themselves keep running.
set -euo pipefail

cd "$(dirname "$0")/.."

DEPLOY_HOST="${DEPLOY_HOST:-tamtree-app}"
REMOTE_DIR="${DEPLOY_REMOTE_DIR:-/opt/tamtree/deploy/docker}"
KEEP_IMAGES="${DEPLOY_KEEP_IMAGES:-3}"
DOCS_DIR="${DEPLOY_DOCS_DIR:-/opt/tamtree/docs-site}"

MODE=deploy DOCS=0 YES=0 FORCE=0 ALLOW_DIRTY=0 ANY_BRANCH=0 SKIP_BACKUP=0
for arg in "$@"; do
  case "$arg" in
    --check) MODE=check ;;
    --rollback) MODE=rollback ;;
    --docs) DOCS=1 ;;
    --yes | -y) YES=1 ;;
    --force) FORCE=1 ;;
    --allow-dirty) ALLOW_DIRTY=1 ;;
    --any-branch) ANY_BRANCH=1 ;;
    --skip-backup) SKIP_BACKUP=1 ;;
    -h | --help) sed -n '2,/^set -euo/{/^set -euo/d;s/^# \{0,1\}//;p;}' "$0"; exit 0 ;;
    *) printf 'unknown option: %s (see --help)\n' "$arg" >&2; exit 2 ;;
  esac
done

step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
fail() { printf '\n[deploy FAILED] %s\n' "$*" >&2; exit 1; }

confirm() {
  [ "$YES" = 1 ] && return 0
  [ "${CI:-}" = true ] && fail "no terminal to confirm on in CI — pass --yes"
  local answer
  read -r -p "$1 [y/N] " answer </dev/tty
  [[ "$answer" == [yY]* ]] || { echo "aborted"; exit 1; }
}

# ---- the host side ---------------------------------------------------------
# Sent over ssh as one `bash -s` script. Everything lives inside main() so bash
# has read the whole script before anything runs, and main's stdin is
# /dev/null, so no docker command can swallow the rest of the script.
remote_lib() {
  cat <<'REMOTE'
main() {
  set -euo pipefail
  cd "$REMOTE_DIR" || { echo "no such directory: $REMOTE_DIR" >&2; exit 3; }
  [ -f .env ] || { echo "no .env in $REMOTE_DIR — do the first install by hand" >&2; exit 3; }

  say() { printf '   %s\n' "$*"; }
  env_get() { sed -n "s/^$1=//p" .env | tail -n 1; }
  env_set() { # replace or append KEY=value, atomically
    local tmp
    tmp="$(mktemp .env.XXXXXX)"
    if grep -q "^$1=" .env; then sed "s|^$1=.*|$1=$2|" .env >"$tmp"; else
      cat .env >"$tmp"
      printf '%s=%s\n' "$1" "$2" >>"$tmp"
    fi
    chmod 600 "$tmp" && mv "$tmp" .env
  }
  # .deploy-history: "<utc time> <image> <note>", one line per completed deploy.
  record() { printf '%s %s %s\n' "$(date -u +%FT%TZ)" "$1" "$2" >>.deploy-history; }
  previous_image() {
    [ -f .deploy-history ] || return 0
    awk -v cur="$(env_get TAMTREE_IMAGE)" '$2 != cur { p = $2 } END { print p }' .deploy-history
  }
  lock() {
    exec 9>/tmp/tamtree-deploy.lock
    flock -n 9 || { echo "another deploy is running on this host" >&2; exit 1; }
  }

  fix_secret_perms() { # the image's user must be able to read the secrets it mounts
    local gid files f
    gid="$(docker run --rm --entrypoint id "$1" -g)"
    files="$(docker compose config --format json | python3 -c '
import json, sys
c = json.load(sys.stdin)
used = {s["source"] for svc in ("migrate", "provision-roles", "tamtree")
        for s in c["services"].get(svc, {}).get("secrets", [])}
print("\n".join(c["secrets"][n]["file"] for n in sorted(used)))')"
    while IFS= read -r f; do
      [ -n "$f" ] || continue
      # Separate lines, not `a && b`: set -e ignores a failure on the left of &&.
      sudo -n chgrp "$gid" "$f"
      chmod 640 "$f"
    done <<<"$files"
    say "app secrets readable by gid $gid"
  }

  backup_db() {
    local dir="${BACKUP_DIR:-/opt/tamtree/backups}" out
    if ! docker compose ps --status running --services | grep -qx postgres; then
      say "postgres is not running — no dump taken"
      return 0
    fi
    mkdir -p "$dir" && chmod 700 "$dir"
    out="$dir/pre-deploy-$(date -u +%Y%m%dT%H%M%SZ).dump"
    docker compose exec -T postgres pg_dump -U tamtree -d tamtree -Fc >"$out" || {
      rm -f "$out"
      return 1
    }
    chmod 600 "$out"
    say "database dump: $out ($(du -h "$out" | cut -f1))"
    # shellcheck disable=SC2012 # our own timestamped names; ls -t is the simple sort
    ls -1t "$dir"/pre-deploy-*.dump | tail -n +6 | xargs -r rm -f --
  }

  prune_images() { # keep the newest $KEEP_IMAGES, and always the current and previous
    docker image ls "${1%%:*}" --format '{{.Repository}}:{{.Tag}}' | tail -n +"$((KEEP_IMAGES + 1))" |
      while IFS= read -r img; do
        [ "$img" = "$1" ] || [ "$img" = "$2" ] || docker rmi "$img" >/dev/null 2>&1 || true
      done
    docker image prune -f >/dev/null
  }

  # A changed Caddyfile is invisible to `up`: caddy's compose config did not
  # change, the single-file bind mount still points at the inode rsync replaced,
  # and `admin off` rules out `caddy reload`. So compare what caddy is running
  # with the file, validate the new one in a throwaway container, and restart.
  # A bad Caddyfile leaves the running caddy (and the deployed app) alone.
  #
  # A host that serves a generated Caddyfile.local instead (via a host-only
  # compose file) keeps its generator beside it; run that first so the repo's
  # Caddyfile changes still reach the generated copy.
  refresh_caddy() {
    local want=Caddyfile
    if [ -x Caddyfile.local.sh ]; then
      ./Caddyfile.local.sh >/dev/null || {
        say "! Caddyfile.local.sh failed — caddy keeps its current config"
        return 0
      }
      want=Caddyfile.local
    fi
    if docker compose exec -T caddy cat /etc/caddy/Caddyfile | cmp -s - "$want"; then return 0; fi
    if ! docker compose run --rm --no-deps -T --entrypoint caddy caddy \
      validate --config /etc/caddy/Caddyfile >/dev/null 2>&1; then
      say "! the new Caddyfile does not validate — caddy keeps its old config. Run:"
      say "!   docker compose run --rm --no-deps --entrypoint caddy caddy validate --config /etc/caddy/Caddyfile"
      return 0
    fi
    docker compose restart caddy >/dev/null
    say "caddy restarted on the new Caddyfile"
  }

  stage="" prev=""
  on_exit() {
    local rc=$?
    [ "$rc" -ne 0 ] || return 0
    case "$stage" in
      config)
        env_set TAMTREE_IMAGE "$prev"
        echo "failed before the app was recreated: .env is back on $prev and the old" >&2
        echo "containers are still serving. Read the migrate output above." >&2
        ;;
      app)
        env_set TAMTREE_IMAGE "$prev"
        echo "the new app did not come up — rolling the app container back to $prev" >&2
        docker compose up -d --wait --wait-timeout 420 --no-deps tamtree caddy ||
          echo "rollback failed too: docker compose ps; docker compose logs tamtree" >&2
        ;;
    esac
  }
  trap on_exit EXIT

  case "$1" in
    facts)
      printf 'arch=%s\n' "$(uname -m)"
      printf 'image=%s\n' "$(env_get TAMTREE_IMAGE)"
      printf 'domain=%s\n' "$(env_get DOMAIN)"
      printf 'previous=%s\n' "$(previous_image)"
      if docker image inspect "$WANT_IMAGE" >/dev/null 2>&1; then echo has_image=1; else echo has_image=0; fi
      ;;

    deploy)
      lock
      prev="$(env_get TAMTREE_IMAGE)"
      [ -s .deploy-history ] || record "$prev" baseline
      ./secrets/init.sh >/dev/null
      fix_secret_perms "$NEW_IMAGE"
      if [ "$SKIP_BACKUP" = 1 ]; then say "pre-deploy dump skipped"; else backup_db; fi

      stage=config
      env_set TAMTREE_IMAGE "$NEW_IMAGE"
      say "TAMTREE_IMAGE: $prev -> $NEW_IMAGE"
      docker compose pull --quiet --ignore-buildable
      docker compose run --rm -T migrate
      docker compose run --rm -T --no-deps provision-roles

      stage=app
      docker compose up -d --wait --wait-timeout 420
      stage=finished
      record "$NEW_IMAGE" "$NOTE"
      refresh_caddy
      prune_images "$NEW_IMAGE" "$prev"
      docker compose ps --format 'table {{.Service}}\t{{.Status}}'
      ;;

    rollback)
      lock
      prev="$(env_get TAMTREE_IMAGE)"
      target="$(previous_image)"
      [ -n "$target" ] || { echo "no previous image in .deploy-history" >&2; exit 1; }
      docker image inspect "$target" >/dev/null 2>&1 || { echo "$target is no longer on this host" >&2; exit 1; }

      stage=app
      env_set TAMTREE_IMAGE "$target"
      say "TAMTREE_IMAGE: $prev -> $target (app container only; database untouched)"
      docker compose up -d --wait --wait-timeout 420 --no-deps tamtree
      stage=finished
      record "$target" "rollback from $prev"
      docker compose ps --format 'table {{.Service}}\t{{.Status}}'
      ;;

    *) echo "unknown remote command: $1" >&2; exit 2 ;;
  esac
}
main "$@" </dev/null
REMOTE
}

remote_run() { # remote_run <command> [NAME=value ...]
  local cmd="$1"
  shift
  remote_lib | ssh -o BatchMode=yes "$DEPLOY_HOST" \
    "$(printf '%q ' env REMOTE_DIR="$REMOTE_DIR" KEEP_IMAGES="$KEEP_IMAGES" "$@")bash -s -- $cmd"
}

check_health() {
  local code
  code="$(curl -sS -o /dev/null -w '%{http_code}' --retry 5 --retry-delay 3 --retry-all-errors \
    "https://${DOMAIN}/api/health" || true)"
  if [ "$code" = 200 ]; then echo "   https://${DOMAIN}/api/health -> 200"; else
    echo "   https://${DOMAIN}/api/health -> ${code:-no answer} (the host reports healthy; check DNS or a firewall rule)" >&2
  fi
}

# ---- this side -------------------------------------------------------------
SHA="$(git rev-parse --short=8 HEAD)"
BRANCH="$(git branch --show-current)"
# Actions checks out a detached HEAD; trust its branch name only for the commit
# it says it checked out.
if [ -z "$BRANCH" ] && [ "${GITHUB_REF_TYPE:-}" = branch ] && [ "${GITHUB_SHA:-}" = "$(git rev-parse HEAD)" ]; then
  BRANCH="$GITHUB_REF_NAME"
fi
if git diff --quiet HEAD --; then
  DIRTY=0 TAG="$SHA"
else
  DIRTY=1 TAG="${SHA}-dirty-$(date -u +%Y%m%d%H%M%S)"
fi
NEW_IMAGE="tamtree:${TAG}"

step "preflight: ${DEPLOY_HOST}:${REMOTE_DIR}"
FACTS="$(remote_run facts WANT_IMAGE="$NEW_IMAGE")" || fail "cannot read the host's state (is DEPLOY_HOST=${DEPLOY_HOST} right?)"
while IFS='=' read -r key value; do
  case "$key" in
    arch) ARCH="$value" ;;
    image) CURRENT="$value" ;;
    domain) DOMAIN="$value" ;;
    previous) PREVIOUS="$value" ;;
    has_image) HOST_HAS_IMAGE="$value" ;;
  esac
done <<<"$FACTS"
case "$ARCH" in
  x86_64) PLATFORM=linux/amd64 ;;
  aarch64 | arm64) PLATFORM=linux/arm64 ;;
  *) fail "unsupported host architecture: $ARCH" ;;
esac
echo "   host runs ${CURRENT:-nothing} on ${PLATFORM}, serving https://${DOMAIN}"

if [ "$MODE" = rollback ]; then
  [ "$DOCS" = 0 ] || fail "--docs and --rollback do not combine: the docs keep no history"
  [ -n "$PREVIOUS" ] || fail "the host has no previous deploy recorded"
  echo "   rollback: ${CURRENT} -> ${PREVIOUS} (app container only; database untouched)"
  confirm "Roll back?"
  step "rolling back"
  remote_run rollback
  step "verify"
  check_health
  exit 0
fi

refuse() { if [ "$MODE" = check ]; then echo "   ! $1"; else fail "$1"; fi; }
if [ "$BRANCH" != main ] && [ "$ANY_BRANCH" = 0 ]; then
  refuse "checked out on '${BRANCH:-detached HEAD}', not main — switch, or pass --any-branch"
fi
if [ "$DIRTY" = 1 ] && [ "$ALLOW_DIRTY" = 0 ]; then
  refuse "uncommitted changes to tracked files — commit them, or pass --allow-dirty"
fi

if [ "$DOCS" = 1 ]; then
  DOCS_URL="${DEPLOY_DOCS_URL:-https://docs.${DOMAIN#*.}}"
  [ -f site/index.html ] || fail "no site/index.html — build it first: make docs-build (make deploy-docs does both)"
  # rsync --delete empties whatever folder it is pointed at, so only ever sync
  # into an existing docs build or an empty folder.
  ssh -o BatchMode=yes "$DEPLOY_HOST" "d=$(printf '%q' "$DOCS_DIR"); test -d \"\$d\" && { test -f \"\$d/index.html\" || [ -z \"\$(ls -A \"\$d\")\" ]; }" ||
    fail "${DOCS_DIR} on the host is missing or is not a docs folder — docs hosting is not set up there"
  echo "   docs:    site/ ($(du -sh site | cut -f1 | tr -d " ")), built from ${BRANCH:-detached HEAD} @ ${SHA}"
  echo "   target:  ${DEPLOY_HOST}:${DOCS_DIR} -> ${DOCS_URL}"
  echo "   changes: $(rsync -rlt --delete --dry-run --itemize-changes site/ "${DEPLOY_HOST}:${DOCS_DIR}/" | wc -l | tr -d ' ') files to add, update or delete"
  [ "$MODE" = check ] && exit 0
  confirm "Publish the docs?"

  step "sync site/ (--delete: the host mirrors this build)"
  rsync -rlt --delete --stats site/ "${DEPLOY_HOST}:${DOCS_DIR}/" |
    { grep -E '^Number of (regular )?files transferred|^Total transferred file size' || true; }
  step "verify"
  code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 15 "${DOCS_URL}/" 2>/dev/null || true)"
  case "$code" in
    200) echo "   ${DOCS_URL} -> 200" ;;
    401) echo "   ${DOCS_URL} -> 401 (password-protected, as expected)" ;;
    *) echo "   ${DOCS_URL} -> ${code:-no answer}: files are synced; check DNS, the certificate or a firewall rule" >&2 ;;
  esac
  exit 0
fi

if [ "$CURRENT" = "$NEW_IMAGE" ] && [ "$FORCE" = 0 ]; then
  echo "   already running ${NEW_IMAGE}; nothing to do (--force to redeploy it)"
  exit 0
fi

echo "   deploy:  ${CURRENT} -> ${NEW_IMAGE} (from ${BRANCH:-detached HEAD})"
OLD_SHA="${CURRENT#tamtree:}"
OLD_SHA="${OLD_SHA%%-*}"
if git cat-file -e "${OLD_SHA}^{commit}" 2>/dev/null; then
  # -n, not `| head`: under pipefail, head closing the pipe kills the script.
  echo "   commits: $(git rev-list --count "${OLD_SHA}..HEAD") (newest 20 shown)"
  git log --oneline -n 20 "${OLD_SHA}..HEAD" | sed 's/^/     /'
fi
echo "   image:   $([ "$HOST_HAS_IMAGE" = 1 ] && echo "already on the host" || echo "build for ${PLATFORM} and ship")"
echo "   backup:  $([ "$SKIP_BACKUP" = 1 ] && echo skipped || echo "pg_dump before migrating")"
[ "$MODE" = check ] && exit 0
confirm "Deploy?"

if [ "$HOST_HAS_IMAGE" = 0 ]; then
  if [ "$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$NEW_IMAGE" 2>/dev/null)" = "$PLATFORM" ]; then
    step "1/5 build: ${NEW_IMAGE} already built locally"
  else
    step "1/5 build ${NEW_IMAGE} for ${PLATFORM}"
    docker buildx build --platform "$PLATFORM" -f deploy/docker/Dockerfile -t "$NEW_IMAGE" --load .
  fi
  step "2/5 ship the image to ${DEPLOY_HOST}"
  docker save "$NEW_IMAGE" | gzip -1 | ssh -o BatchMode=yes "$DEPLOY_HOST" 'gunzip | docker load'
else
  step "1-2/5 image already on the host"
fi

step "3/5 sync deploy/docker (never .env or secrets)"
rsync -rlt --itemize-changes \
  --exclude '/.env' --exclude '/secrets/*.txt' --exclude '.gitkeep' \
  deploy/docker/ "${DEPLOY_HOST}:${REMOTE_DIR}/"

step "4/5 on the host: secrets, backup, migrate, provision-roles, up"
remote_run deploy NEW_IMAGE="$NEW_IMAGE" SKIP_BACKUP="$SKIP_BACKUP" \
  NOTE="${SHA} $(git log -1 --format=%s | cut -c1-60)"

step "5/5 verify"
check_health
echo
echo "deployed ${NEW_IMAGE} to ${DEPLOY_HOST}. Undo with: scripts/deploy_remote.sh --rollback"
