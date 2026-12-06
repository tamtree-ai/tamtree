# shellcheck shell=bash
# Shared helpers for the quick-setup scripts. Sourced, never run.
#
# Every stack is keyed by a slug derived from its git tag, and acts only on
# resources named after that slug: Compose project `tt-<slug>`, Kubernetes
# namespace `tt-<slug>`, a port block in the registry. Nothing here runs a
# `prune`, and nothing removes data except `down.sh --purge` for its own slug.
#
# State lives under $STATE (default ~/.tamtree-quick-setup):
#   worktrees/<tag>/        detached checkout of the tag; its deploy/ is used
#   compose/<slug>/         env (secrets, chmod 600) + ports.override.yml
#   helm/<slug>/            port-forward pid + log
#   ports.tsv               registry: slug<TAB>target<TAB>base-port
#   .lock/                  mkdir lock around registry updates

QS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(git -C "$QS_DIR" rev-parse --show-toplevel)"
STATE="${TAMTREE_QUICK_STATE:-$HOME/.tamtree-quick-setup}"
REGISTRY="$STATE/ports.tsv"
LOCK_DIR="$STATE/.lock"

# Each stack takes a block of PORT_BLOCK ports starting at PORT_START.
# Layout inside a block: +0 api, +1 webhook, +2 qdrant, +3 ollama.
PORT_START="${TAMTREE_QUICK_PORT_START:-18000}"
PORT_BLOCK=10
PORT_USED=4
PORT_MAX_BLOCKS=100

OFFLINE=0
REBUILD=0
_LOCK_HELD=0

step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
info() { printf '   %s\n' "$*"; }
fail() { printf '\n[quick-setup FAILED] %s\n' "$*" >&2; exit 1; }

need() {
  local cmd
  for cmd in "$@"; do
    command -v "$cmd" >/dev/null 2>&1 || fail "'$cmd' is required but not on PATH"
  done
}

# A script may define qs_on_fail (e.g. to dump its stack's logs); it runs on a
# non-zero exit. The registry lock is always released.
qs_on_exit() {
  local code=$?
  if [ "$code" != 0 ] && declare -F qs_on_fail >/dev/null; then
    qs_on_fail || true
  fi
  _release_lock
  exit "$code"
}
trap qs_on_exit EXIT

# ---- tag -> SHA, SLUG, IMAGE --------------------------------------------------

slug_of() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | tr '._' '--'
}

resolve_tag() {
  TAG="${1:-}"
  [ -n "$TAG" ] || fail "no tag given"
  [[ "$TAG" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || fail "'$TAG' is not a valid tag name"

  if [ "$OFFLINE" = 0 ]; then
    step "fetch tags from origin"
    git -C "$REPO_ROOT" fetch --tags --quiet origin || fail "git fetch --tags failed (use --offline to skip)"
  fi
  SHA="$(git -C "$REPO_ROOT" rev-parse --verify --quiet "refs/tags/$TAG^{commit}")" ||
    fail "unknown tag '$TAG' (git tag --list shows the known ones)"

  SLUG="$(slug_of "$TAG")"
  # tt-<slug> must be a DNS label (namespace) and a Compose project name.
  if ! [[ "$SLUG" =~ ^[a-z0-9]([a-z0-9-]*[a-z0-9])?$ ]] || [ "${#SLUG}" -gt 60 ]; then
    fail "tag '$TAG' gives slug '$SLUG', which is not a valid DNS label"
  fi
  IMAGE="tamtree:$TAG"
  # Re-tagging to tamtree:<tag> is safe: the tag is immutable, so the image is
  # shared read-only by every stack of that tag.
}

# ---- worktree ------------------------------------------------------------------

prepare_worktree() {
  WT="$STATE/worktrees/$TAG"
  mkdir -p "$STATE/worktrees"
  if [ -e "$WT" ]; then
    local head
    head="$(git -C "$WT" rev-parse --verify --quiet HEAD 2>/dev/null)" ||
      fail "$WT exists but is not a git worktree; move it aside"
    if [ "$head" = "$SHA" ]; then
      info "worktree $WT is at $TAG (${SHA:0:12}), reusing"
      return
    fi
    # The tag was moved upstream. Only follow it on a clean worktree.
    [ -z "$(git -C "$WT" status --porcelain)" ] || fail "$WT has local changes; refusing to move it to $TAG"
    step "move worktree to $TAG (${SHA:0:12})"
    git -C "$WT" checkout --quiet --detach "$SHA"
    return
  fi
  step "worktree for $TAG (${SHA:0:12})"
  # --force: the path may still be registered from a worktree deleted by hand.
  git -C "$REPO_ROOT" worktree add --quiet --force --detach "$WT" "$SHA"
}

# ---- image ---------------------------------------------------------------------

image_revision() {
  docker image inspect -f '{{ index .Config.Labels "org.opencontainers.image.revision" }}' "$1" 2>/dev/null || true
}

build_image() {
  if [ "$REBUILD" = 0 ] && [ "$(image_revision "$IMAGE")" = "$SHA" ]; then
    info "image $IMAGE already built from ${SHA:0:12}, skipping build (--rebuild forces it)"
    return
  fi
  step "build $IMAGE from $TAG (${SHA:0:12})"
  docker build \
    -f "$WT/deploy/docker/Dockerfile" \
    -t "$IMAGE" \
    --label "org.opencontainers.image.revision=$SHA" \
    --label "org.opencontainers.image.version=$TAG" \
    "$WT"
  [ "$(image_revision "$IMAGE")" = "$SHA" ] || fail "built $IMAGE but its revision label is not $SHA"
}

# ---- port registry ---------------------------------------------------------------

_acquire_lock() {
  mkdir -p "$STATE"
  local tries=0 pid
  until mkdir "$LOCK_DIR" 2>/dev/null; do
    # A lock left by a run that was killed outright: its pid is gone.
    pid="$(cat "$LOCK_DIR/pid" 2>/dev/null || true)"
    if [ -n "$pid" ] && ! kill -0 "$pid" 2>/dev/null; then
      rm -rf "$LOCK_DIR"
      continue
    fi
    tries=$((tries + 1))
    [ "$tries" -lt 60 ] || fail "registry lock $LOCK_DIR held for 30s by pid ${pid:-?}"
    sleep 0.5
  done
  echo "$$" >"$LOCK_DIR/pid"
  _LOCK_HELD=1
}

_release_lock() {
  if [ "$_LOCK_HELD" = 1 ]; then
    rm -rf "$LOCK_DIR"
    _LOCK_HELD=0
  fi
}

# Prints the base port registered for SLUG + TARGET, or nothing.
registry_base() {
  [ -f "$REGISTRY" ] || return 0
  awk -F'\t' -v s="$1" -v t="$2" '$1 == s && $2 == t { print $3; exit }' "$REGISTRY"
}

_port_listening() {
  lsof -nP -iTCP:"$1" -sTCP:LISTEN -t >/dev/null 2>&1
}

_block_free() {
  local base=$1 p
  if [ -f "$REGISTRY" ] && awk -F'\t' -v b="$base" '$3 == b { found = 1 } END { exit !found }' "$REGISTRY"; then
    return 1
  fi
  for ((p = base; p < base + PORT_USED; p++)); do
    _port_listening "$p" && return 1
  done
  return 0
}

# alloc_ports TARGET  -> sets BASE (and the per-service ports) for $SLUG.
# shellcheck disable=SC2034  # PORT_* and PUBLIC_URL are read by the scripts.
alloc_ports() {
  local target=$1 i base
  BASE="$(registry_base "$SLUG" "$target")"
  if [ -z "$BASE" ]; then
    _acquire_lock
    # Re-read under the lock: a run started together may have just taken one.
    BASE="$(registry_base "$SLUG" "$target")"
    if [ -z "$BASE" ]; then
      for ((i = 0; i < PORT_MAX_BLOCKS; i++)); do
        base=$((PORT_START + i * PORT_BLOCK))
        if _block_free "$base"; then
          BASE=$base
          break
        fi
      done
      [ -n "$BASE" ] || fail "no free block of $PORT_BLOCK ports from $PORT_START"
      printf '%s\t%s\t%s\n' "$SLUG" "$target" "$BASE" >>"$REGISTRY"
      info "allocated ports $BASE-$((BASE + PORT_BLOCK - 1)) to $SLUG ($target)"
    fi
    _release_lock
  else
    info "ports $BASE-$((BASE + PORT_BLOCK - 1)) already belong to $SLUG ($target)"
  fi
  PORT_API=$BASE
  PORT_WEBHOOK=$((BASE + 1))
  PORT_QDRANT=$((BASE + 2))
  PORT_OLLAMA=$((BASE + 3))
  PUBLIC_URL="http://$SLUG.localhost:$PORT_API"
}

# free_ports SLUG TARGET  -> drops the registry row (down --purge only).
free_ports() {
  [ -f "$REGISTRY" ] || return 0
  _acquire_lock
  awk -F'\t' -v s="$1" -v t="$2" '!($1 == s && $2 == t)' "$REGISTRY" >"$REGISTRY.tmp"
  mv "$REGISTRY.tmp" "$REGISTRY"
  _release_lock
}

# ---- misc ------------------------------------------------------------------------

gen_secret() { openssl rand -base64 32; }

# write_meta DIR [KEY=VALUE]...  -> what ls.sh and down.sh read about a stack.
write_meta() {
  local dir=$1
  shift
  mkdir -p "$dir"
  {
    echo "TAG=$TAG"
    echo "SHA=$SHA"
    echo "URL=$PUBLIC_URL"
    local kv
    for kv in "$@"; do echo "$kv"; done
  } >"$dir/meta"
}

# meta_get DIR KEY
meta_get() {
  [ -f "$1/meta" ] || return 0
  sed -n "s/^$2=//p" "$1/meta" | tail -n 1
}

# wait_health URL [SECONDS]
wait_health() {
  local url=$1 deadline=$((SECONDS + ${2:-120}))
  until curl -fs -o /dev/null --max-time 5 "$url"; do
    [ "$SECONDS" -lt "$deadline" ] || return 1
    sleep 2
  done
}

# ensure_admin DIR  -> sets ADMIN_EMAIL / ADMIN_PASSWORD for the stack.
#
# `tamtree seed --dev` (what `make dev` prints a sign-in from) refuses under
# TAMTREE_ENV=prod, which release stacks run as, and its password is public.
# So on a stack's first run we create the first account through the app's own
# sign-up, with a generated password, and keep it in DIR/admin (mode 600).
# Sign-up closes after the first account, so a 403 means someone already made
# one (e.g. in the browser); then there is nothing to print.
ensure_admin() {
  local dir=$1 file="$1/admin" password code body
  ADMIN_EMAIL=""
  ADMIN_PASSWORD=""
  if [ -s "$file" ]; then
    ADMIN_EMAIL="$(sed -n 's/^EMAIL=//p' "$file")"
    ADMIN_PASSWORD="$(sed -n 's/^PASSWORD=//p' "$file")"
    return 0
  fi
  password="$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-20)"
  body="$(printf '{"name":"Admin","email":"admin@tamtree.test","password":"%s"}' "$password")"
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 30 \
    -H 'X-Tamtree-Client: studio' -H 'Content-Type: application/json' \
    -d "$body" "http://localhost:$PORT_API/api/auth/register" || true)"
  case "$code" in
    200|201)
      (
        umask 077
        printf 'EMAIL=%s\nPASSWORD=%s\n' "admin@tamtree.test" "$password" >"$file"
      )
      ADMIN_EMAIL="admin@tamtree.test"
      ADMIN_PASSWORD="$password"
      ;;
    403) info "an account already exists on this stack (sign-up closes after the first); sign in with it" ;;
    *) info "could not create the first account (HTTP ${code:-no answer}); create it in the browser" ;;
  esac
}

# print_summary WHAT STATE_DIR TARGET
print_summary() {
  step "$1 for $TAG is up"
  info "url      $PUBLIC_URL"
  if [ -n "${ADMIN_EMAIL:-}" ]; then
    info "email    $ADMIN_EMAIL"
    info "password $ADMIN_PASSWORD"
  fi
  info "tag      $TAG"
  info "sha      $SHA"
  info "image    $IMAGE"
  info "state    $2"
}

# print_lifecycle TARGET  -> the make commands to list, stop and delete it.
print_lifecycle() {
  local t=$1
  info "list     make quick-ls"
  info "stop     make quick-down TAG=$TAG ARGS=--$t                (data kept; re-run to start again)"
  info "cleanup  make quick-down TAG=$TAG ARGS=\"--$t --purge\"      (deletes its data, secrets and port block)"
}
