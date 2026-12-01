#!/usr/bin/env bash
# List every quick-setup stack in the port registry, with its live status.
#
#   deploy/quick-setup/ls.sh
#
# STATUS is what Docker / Kubernetes report; HEALTH is a GET of /api/health on
# the stack's port (for Helm, through its port-forward).
set -euo pipefail

# shellcheck source=deploy/quick-setup/lib.sh
. "$(dirname "$0")/lib.sh"

case "${1:-}" in -h|--help) sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 0 ;; esac

if [ ! -s "$REGISTRY" ]; then
  echo "no quick-setup stacks (registry $REGISTRY is empty)"
  exit 0
fi

compose_status() {
  docker compose ls --all --format json 2>/dev/null |
    jq -r --arg p "tt-$1" '[.[] | select(.Name == $p) | .Status][0] // "absent"'
}

helm_status() {
  local ctx=$1 ns=$2 out
  if ! kubectl --context "$ctx" get namespace "$ns" >/dev/null 2>&1; then
    echo "absent"
    return
  fi
  out="$(kubectl --context "$ctx" -n "$ns" get deploy \
    -o jsonpath='{range .items[*]}{.metadata.name}={.status.readyReplicas}/{.spec.replicas} {end}' 2>/dev/null || true)"
  # tt-tamtree-api=1/1 -> api=1/1
  out="$(printf '%s' "$out" | sed 's/tt-tamtree-//g; s/=\//=0\//g; s/ $//')"
  echo "${out:-no deployments}"
}

health() {
  if curl -fsS -o /dev/null --max-time 3 "http://localhost:$1/api/health" 2>/dev/null; then
    echo "up"
  else
    echo "down"
  fi
}

{
  printf 'SLUG\tTARGET\tTAG\tSHA\tURL\tHEALTH\tSTATUS\n'
  while IFS=$'\t' read -r slug target base; do
    [ -n "$slug" ] || continue
    dir="$STATE/$target/$slug"
    tag="$(meta_get "$dir" TAG)"
    sha="$(meta_get "$dir" SHA)"
    sha="${sha:0:12}"
    url="$(meta_get "$dir" URL)"
    case "$target" in
      compose) status="$(compose_status "$slug")" ;;
      helm)
        ctx="$(meta_get "$dir" CONTEXT)"
        status="$(helm_status "${ctx:-docker-desktop}" "tt-$slug") @${ctx:-docker-desktop}"
        ;;
      *) status="unknown target" ;;
    esac
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$slug" "$target" "${tag:-?}" "${sha:-?}" \
      "${url:-http://$slug.localhost:$base}" "$(health "$base")" "$status"
  done <"$REGISTRY"
} | column -t -s $'\t'
