#!/usr/bin/env bash
# Stop a quick-setup stack. Acts only on the tag's own project / namespace.
#
#   deploy/quick-setup/down.sh TAG [--compose|--helm] [--purge] [--context CTX]
#
# Without --compose or --helm, stops every target the tag has in the registry.
#
#   default   Compose: `down` (volumes kept).  Helm: stop the port-forward and
#             scale the release's Deployments to 0 (release, PVCs and namespace
#             kept: the chart's PVCs belong to the release, so an uninstall
#             would delete the data). Re-running the tag starts it again, and
#             the port block stays reserved, so it gets the same URL.
#   --purge   delete it all: Compose volumes / `helm uninstall` and the
#             tt-<slug> namespace, plus the stack's state (secrets) and its
#             port block. Not undoable.
#   --context kube context for --helm (default: the one the stack was made on)
#
# The tag's worktree and tamtree:<tag> image are left in place (shared, cheap
# to keep, and the next run reuses them).
set -euo pipefail

# shellcheck source=deploy/quick-setup/lib.sh
. "$(dirname "$0")/lib.sh"

usage() { sed -n '2,20s/^# \{0,1\}//p' "$0"; exit 2; }

TAG=""
TARGETS=()
PURGE=0
CONTEXT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --compose) TARGETS+=(compose); shift ;;
    --helm) TARGETS+=(helm); shift ;;
    --purge) PURGE=1; shift ;;
    --context) [ $# -ge 2 ] || usage; CONTEXT=$2; shift 2 ;;
    --context=*) CONTEXT=${1#--context=}; shift ;;
    -h|--help) usage ;;
    -*) printf 'unknown option %s\n' "$1" >&2; usage ;;
    *) [ -z "$TAG" ] || usage; TAG=$1; shift ;;
  esac
done
[ -n "$TAG" ] || usage
# No git lookup: a stack can be stopped even if its tag is gone upstream.
[[ "$TAG" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || fail "'$TAG' is not a valid tag name"
SLUG="$(slug_of "$TAG")"

if [ ${#TARGETS[@]} -eq 0 ]; then
  for t in compose helm; do
    if [ -n "$(registry_base "$SLUG" "$t")" ]; then TARGETS+=("$t"); fi
  done
  [ ${#TARGETS[@]} -gt 0 ] || fail "no stack registered for $TAG (deploy/quick-setup/ls.sh lists them)"
fi

down_compose() {
  local project="tt-$SLUG" dir="$STATE/compose/$SLUG"
  step "compose project $project: down$([ "$PURGE" = 1 ] && echo ' --purge')"
  # -p alone finds the project's containers and networks by label, so this
  # works whatever profiles were enabled and even without the worktree.
  docker compose -p "$project" down --remove-orphans
  if [ "$PURGE" = 1 ]; then
    local vols
    vols="$(docker volume ls -q --filter "label=com.docker.compose.project=$project")"
    if [ -n "$vols" ]; then
      # shellcheck disable=SC2086  # one volume name per word
      docker volume rm $vols >/dev/null
      info "removed volumes: $(printf '%s' "$vols" | tr '\n' ' ')"
    fi
    rm -rf "$dir"
    free_ports "$SLUG" compose
    info "removed $dir and freed its port block"
  fi
}

down_helm() {
  local ns="tt-$SLUG" dir="$STATE/helm/$SLUG" ctx pid owner
  ctx="${CONTEXT:-$(meta_get "$dir" CONTEXT)}"
  ctx="${ctx:-docker-desktop}"
  kubectl config get-contexts -o name | grep -qx -- "$ctx" || fail "unknown kube context '$ctx'"
  step "helm release tt in $ns ($ctx): down$([ "$PURGE" = 1 ] && echo ' --purge')"

  if [ -f "$dir/pf.pid" ]; then
    pid="$(cat "$dir/pf.pid")"
    if ps -p "$pid" -o command= 2>/dev/null | grep -qF -- "-n $ns port-forward"; then
      kill "$pid" 2>/dev/null || true
      info "stopped port-forward (pid $pid)"
    fi
    rm -f "$dir/pf.pid"
  fi

  if kubectl --context "$ctx" get namespace "$ns" >/dev/null 2>&1; then
    owner="$(kubectl --context "$ctx" get namespace "$ns" -o "jsonpath={.metadata.labels.tamtree\.io/quick-setup}")"
    # Compare slugs, so the slug `quick-ls` prints works as well as the tag.
    if [ -z "$owner" ] || [ "$(slug_of "$owner")" != "$SLUG" ]; then
      fail "namespace $ns is not labelled tamtree.io/quick-setup for $TAG (label: '${owner:-none}'); refusing to touch it"
    fi
    if [ "$PURGE" = 1 ]; then
      if helm --kube-context "$ctx" -n "$ns" status tt >/dev/null 2>&1; then
        helm --kube-context "$ctx" -n "$ns" uninstall tt --wait --timeout 300s
      fi
      kubectl --context "$ctx" delete namespace "$ns" --wait=true --timeout=300s
    else
      # The next `helm upgrade` puts the chart's replica counts back.
      # Marked, so helm.sh knows to start the bundled infra again first: the
      # chart's pre-upgrade hooks (migrate) wait for Postgres, and Helm only
      # restores replica counts after the hooks have run.
      kubectl --context "$ctx" annotate --overwrite namespace "$ns" tamtree.io/quick-setup-stopped=true >/dev/null
      kubectl --context "$ctx" -n "$ns" scale deploy --all --replicas=0 >/dev/null
      info "scaled to 0; data kept. Re-run helm.sh $owner to start it again"
    fi
  else
    info "namespace $ns not found"
  fi

  if [ "$PURGE" = 1 ]; then
    rm -rf "$dir"
    free_ports "$SLUG" helm
    info "removed $dir and freed its port block"
  fi
}

for t in "${TARGETS[@]}"; do
  case "$t" in
    compose) need docker; down_compose ;;
    helm) need helm kubectl; down_helm ;;
  esac
done
step "done"
