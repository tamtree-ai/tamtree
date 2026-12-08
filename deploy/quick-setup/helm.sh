#!/usr/bin/env bash
# Bring up a release tag with Helm, in its own namespace, isolated from the rest.
#
#   deploy/quick-setup/helm.sh TAG [--context CTX] [--values FILE] [--set K=V]... [--rebuild] [--offline]
#
# Builds tamtree:TAG from a worktree of the tag, then installs that tag's own
# chart as release `tt` in namespace tt-<slug> and port-forwards the API to
# this stack's port (from 18000, on 127.0.0.1). Re-running the same tag is a
# `helm upgrade` of that release: same secrets, same port, PVCs kept.
#
#   --context CTX  kube context (default docker-desktop); kind-* contexts get
#                  the image through `kind load docker-image`
#   --values FILE  values preset instead of the chart's values-small.yaml
#   --set K=V      passed to helm after everything else (repeatable)
#   --rebuild      build the image even if tamtree:TAG is already at the tag
#   --offline      don't `git fetch --tags` first
set -euo pipefail

# shellcheck source=deploy/quick-setup/lib.sh
. "$(dirname "$0")/lib.sh"

usage() { sed -n '2,17s/^# \{0,1\}//p' "$0"; exit 2; }

TAG=""
CONTEXT="docker-desktop"
VALUES=""
SET_ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --context) [ $# -ge 2 ] || usage; CONTEXT=$2; shift 2 ;;
    --context=*) CONTEXT=${1#--context=}; shift ;;
    --values) [ $# -ge 2 ] || usage; VALUES=$2; shift 2 ;;
    --values=*) VALUES=${1#--values=}; shift ;;
    --set) [ $# -ge 2 ] || usage; SET_ARGS+=(--set "$2"); shift 2 ;;
    --set=*) SET_ARGS+=(--set "${1#--set=}"); shift ;;
    --rebuild) REBUILD=1; shift ;;
    --offline) OFFLINE=1; shift ;;
    -h|--help) usage ;;
    -*) printf 'unknown option %s\n' "$1" >&2; usage ;;
    *) [ -z "$TAG" ] || usage; TAG=$1; shift ;;
  esac
done
[ -n "$TAG" ] || usage
if [ -n "$VALUES" ]; then
  [ -f "$VALUES" ] || fail "values file $VALUES not found"
  VALUES="$(cd "$(dirname "$VALUES")" && pwd)/$(basename "$VALUES")"
fi

need git docker helm kubectl lsof openssl curl
kubectl config get-contexts -o name | grep -qx -- "$CONTEXT" || fail "unknown kube context '$CONTEXT'"

resolve_tag "$TAG"
NS="tt-$SLUG"
RELEASE="tt"
FULLNAME="$RELEASE-tamtree"
STACK_DIR="$STATE/helm/$SLUG"
SECRETS_FILE="$STACK_DIR/secrets.values.yaml"
PF_PID="$STACK_DIR/pf.pid"
PF_LOG="$STACK_DIR/pf.log"
LABEL_KEY="tamtree.io/quick-setup"

# Every cluster call names the context and the namespace explicitly.
k() { kubectl --context "$CONTEXT" -n "$NS" "$@"; }
h() { helm --kube-context "$CONTEXT" -n "$NS" "$@"; }

HELM_STARTED=0
qs_on_fail() {
  [ "$HELM_STARTED" = 1 ] || return 0
  printf '\n--- state of %s ---\n' "$NS" >&2
  k get pods,jobs >&2 || true
  k logs -l app.kubernetes.io/component=api --tail 100 >&2 || true
}

prepare_worktree
CHART="$WT/deploy/helm/tamtree"
[ -d "$CHART" ] || fail "$TAG has no deploy/helm/tamtree chart"
[ -n "$VALUES" ] || VALUES="$CHART/values-small.yaml"
build_image
alloc_ports helm

if [[ "$CONTEXT" == kind-* ]]; then
  step "load $IMAGE into kind cluster ${CONTEXT#kind-}"
  kind load docker-image "$IMAGE" --name "${CONTEXT#kind-}"
fi

# ---- namespace: create it labelled, or refuse one this script didn't make ---------
step "namespace $NS on $CONTEXT"
if kubectl --context "$CONTEXT" get namespace "$NS" >/dev/null 2>&1; then
  owner="$(kubectl --context "$CONTEXT" get namespace "$NS" -o "jsonpath={.metadata.labels.tamtree\.io/quick-setup}")"
  [ "$owner" = "$TAG" ] || fail "namespace $NS exists but is not labelled $LABEL_KEY=$TAG; refusing to touch it"
  info "exists, labelled for $TAG"
  stopped="$(kubectl --context "$CONTEXT" get namespace "$NS" -o "jsonpath={.metadata.annotations.tamtree\.io/quick-setup-stopped}")"
  if [ "$stopped" = true ]; then
    # Stopped by down.sh. The pre-upgrade hooks need Postgres, so bring every
    # Deployment back to 1 first; the upgrade then sets the chart's counts.
    info "stopped by down.sh: starting its Deployments before the upgrade"
    k scale deploy --all --replicas=1 >/dev/null
    kubectl --context "$CONTEXT" annotate namespace "$NS" tamtree.io/quick-setup-stopped- >/dev/null
  fi
else
  kubectl --context "$CONTEXT" create namespace "$NS" >/dev/null
  kubectl --context "$CONTEXT" label namespace "$NS" "$LABEL_KEY=$TAG" >/dev/null
  info "created"
fi

# ---- secrets: local file, else read back from the release, else generate ----------
step "secrets $SECRETS_FILE"
mkdir -p "$STACK_DIR"
chmod 700 "$STACK_DIR"
if [ ! -s "$SECRETS_FILE" ]; then
  secret_key() {
    k get secret "$FULLNAME-secret" -o "jsonpath={.data.$1}" 2>/dev/null | base64 -d 2>/dev/null || true
  }
  ROOT_KEY="$(secret_key TAMTREE_ROOT_KEY)"
  JWT_SECRET="$(secret_key TAMTREE_JWT_SECRET)"
  if [ -n "$ROOT_KEY" ] && [ -n "$JWT_SECRET" ]; then
    info "read back from Secret $FULLNAME-secret"
  else
    ROOT_KEY="$(gen_secret)"
    JWT_SECRET="$(gen_secret)"
    info "generated"
  fi
  (
    umask 077
    printf 'secrets:\n  rootKey: "%s"\n  jwtSecret: "%s"\n' "$ROOT_KEY" "$JWT_SECRET" >"$SECRETS_FILE"
  )
else
  info "reusing"
fi
chmod 600 "$SECRETS_FILE"
write_meta "$STACK_DIR" "CONTEXT=$CONTEXT"

# ---- install / upgrade --------------------------------------------------------------
# Flags as in CI's kind job. No --wait: workers only become Ready once the
# post-install namespaces hook has run; helm still blocks on the hook Jobs.
step "helm upgrade --install $RELEASE ($CHART)"
HELM_STARTED=1
h upgrade --install "$RELEASE" "$CHART" \
  -f "$VALUES" \
  -f "$SECRETS_FILE" \
  --set image.repository=tamtree \
  --set-string image.tag="$TAG" \
  --set image.pullPolicy=Never \
  --set keda.enabled=false \
  --set-string config.publicUrl="$PUBLIC_URL" \
  ${SET_ARGS[@]+"${SET_ARGS[@]}"} \
  --timeout 600s
k annotate --overwrite "secret/$FULLNAME-secret" "$LABEL_KEY/sha=$SHA" >/dev/null 2>&1 || true

# `wait --for=condition=Available` rather than `rollout status`: after a failed
# first install the Deployments can carry a stale ProgressDeadlineExceeded,
# which makes `rollout status` give up at once even when the pods are fine.
step "wait for api and default worker"
k rollout status "deploy/$FULLNAME-api" --timeout=300s >/dev/null 2>&1 || true
k wait --for=condition=Available --timeout=300s "deploy/$FULLNAME-api" "deploy/$FULLNAME-worker-default"

# ---- port-forward (restarted every run: pods roll on upgrade) ------------------------
step "port-forward 127.0.0.1:$PORT_API -> svc/$FULLNAME-api:8000"
if [ -f "$PF_PID" ]; then
  old="$(cat "$PF_PID")"
  # Only kill it if it is still our port-forward (pids get reused).
  if ps -p "$old" -o command= 2>/dev/null | grep -qF -- "-n $NS port-forward"; then
    kill "$old" 2>/dev/null || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$old" 2>/dev/null || break; sleep 0.5; done
  fi
  rm -f "$PF_PID"
fi
if lsof -nP -iTCP:"$PORT_API" -sTCP:LISTEN -t >/dev/null 2>&1; then
  fail "port $PORT_API is in use by something else (lsof -nP -iTCP:$PORT_API)"
fi
nohup kubectl --context "$CONTEXT" -n "$NS" port-forward --address 127.0.0.1 \
  "svc/$FULLNAME-api" "$PORT_API:8000" >"$PF_LOG" 2>&1 &
echo $! >"$PF_PID"
disown || true

step "probe /api/health"
wait_health "http://localhost:$PORT_API/api/health" 60 ||
  fail "http://localhost:$PORT_API/api/health did not answer (port-forward log: $PF_LOG)"

ensure_admin "$STACK_DIR"
print_summary "helm release $RELEASE in namespace $NS ($CONTEXT)" "$STACK_DIR"
info "pods     kubectl --context $CONTEXT -n $NS get pods"
print_lifecycle helm
info "note     the port-forward stops if the api pod restarts; re-run make setup-helm TAG=$TAG to restore it"
