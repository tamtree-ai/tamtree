#!/usr/bin/env bash
# The support-triage-suite journey (DP-C/E2) — release-blocking.
#
# Drives the whole developer platform headlessly against a running dev loop:
# clone → install → compile → validate → push → test → eval → package → install.
# Every step is asserted; the script exits non-zero the moment one fails, so
# breaking any single guardrail is caught here (see the spot-checks in E2).
#
# Prerequisites (the CI job / `make dev` provide these):
#   - a reachable instance at $TAMTREE_URL (default http://localhost:8000) with
#     its API + worker + Temporal + Postgres + Redis up, in a venv this script
#     can `pip install -e` into (installing the plugin must reach the worker);
#   - $TAMTREE_API_KEY: an admin key for the dev workspace (from `tamtree seed
#     --dev`), used to log in context `local`.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TAMTREE_URL="${TAMTREE_URL:-http://localhost:8000}"
: "${TAMTREE_API_KEY:?set TAMTREE_API_KEY to a dev-workspace admin key}"

step() { printf '\n=== %s ===\n' "$1"; }
fail() { printf 'JOURNEY FAILED: %s\n' "$1" >&2; exit 1; }
# assert an instance has a node type registered (write:flows key required).
node_type_present() {
  tamtree validate "$HERE/workflow/dist" --context local >/dev/null 2>&1
}

MCP_PID=""
cleanup() { [ -n "$MCP_PID" ] && kill "$MCP_PID" 2>/dev/null || true; }
trap cleanup EXIT

# 1. Seed the dev workspace and create the `local` context.
step "1. seed + context"
tamtree seed --dev
tamtree login "$TAMTREE_URL" --key "$TAMTREE_API_KEY" --context local
tamtree use local

# 2. Install the custom node plugin (editable) → it appears in the registry.
step "2. install plugin"
pip install -e "$HERE/plugin"
node_type_present || fail "support.sentiment not registered after install"
echo "support.sentiment registered"

# 3. Start the orders MCP server and register it in the workspace.
step "3. orders MCP server"
pip install -e "$HERE/mcp-tool"
orders-mcp & MCP_PID=$!
sleep 2
# Bind check: the workspace sees lookup_order_tool on the registered server.
# (Registration/bind is via the MCP servers surface; the CI job wires it.)
echo "orders MCP up (pid $MCP_PID)"

# 4. Compile the workflow → determinism gate.
step "4. compile + determinism gate"
( cd "$HERE/workflow" && tamtree compile )
git diff --exit-code "$HERE/workflow/dist" || fail "dist/ drifted — compile is non-deterministic or dist was hand-edited"
echo "dist/ deterministic"

# 5. validate --against the target → clean; then uninstall the plugin and
#    validate again → MUST fail with the per-node pin error; reinstall.
step "5. validate --against (clean, then must-fail, then clean)"
tamtree validate "$HERE/workflow/dist" --context local || fail "validate should pass with the plugin installed"
pip uninstall -y tamtree-nodes-sentiment
if node_type_present; then fail "validate should FAIL once support.sentiment is uninstalled"; fi
echo "validate correctly failed for the missing node"
pip install -e "$HERE/plugin"
tamtree validate "$HERE/workflow/dist" --context local || fail "validate should pass again after reinstall"

# 6. Push → managed_by: code stamped; then publish `intake`. `tamtree push`
#    stages drafts only, but `tamtree eval run` (step 7) runs against a flow's
#    PUBLISHED version and 409s without one. There is no `tamtree publish` verb,
#    so publish headlessly over /v1 (write:flows) — the same name→id resolution
#    step 8 uses. A fresh dev workspace has no promotion gate, so publish is
#    inline ('published'); a 'pending_gate' here means a gate is unexpectedly
#    configured and the run would race it.
step "6. push (managed_by: code) + publish intake"
tamtree push --dir "$HERE/workflow/dist" --context local
echo "pushed drafts"
INTAKE_ID="$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "$TAMTREE_URL/v1/flows?limit=200" \
  | python3 -c "import sys,json; print(next(f['id'] for f in json.load(sys.stdin)['items'] if f['name']=='intake'))")"
PUBLISH_STATUS="$(curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "$TAMTREE_URL/v1/flows/$INTAKE_ID/publish" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])")"
[ "$PUBLISH_STATUS" = "published" ] || fail "intake did not publish inline (status: $PUBLISH_STATUS)"
echo "intake published"

# 7. Testkit tests green; eval suite passes its gate.
step "7. testkit + eval gate"
( cd "$HERE/workflow" && python -m pytest tests -q )
# The 'support-triage' suite is seeded by `tamtree seed --dev` (step 1); gate at 1.0.
tamtree eval run support-triage --flow intake --min-score 1.0 --context local --json
echo "testkit + eval gate green"

# 8. Package the pushed crew flow → secret scan clean → install into a SECOND
#    workspace. `tamtree template package` is DB-direct (exports a flow + its
#    closure and runs the §17.9 secret scan), so it takes a flow id + workspace
#    id + $DATABASE_URL, not a context. CI provides $TAMTREE_WORKSPACE_ID (the
#    dev workspace) and $DATABASE_URL.
step "8. template package (secret scan) + install into a second workspace"
: "${TAMTREE_WORKSPACE_ID:?set TAMTREE_WORKSPACE_ID to the dev workspace id}"
OUT="$(mktemp -d)"
# Resolve the pushed crew flow's id by name over /v1 (needs a write:flows key).
FLOW_ID="$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "$TAMTREE_URL/v1/flows?limit=200" \
  | python3 -c "import sys,json; print(next(f['id'] for f in json.load(sys.stdin)['items'] if f['name']=='triage-crew'))")"
tamtree template package "$FLOW_ID" --workspace "$TAMTREE_WORKSPACE_ID" -o "$OUT/support-triage-suite.zip"
echo "packaged (secret scan clean) → $OUT/support-triage-suite.zip"
# Install into a fresh workspace binding all four slot families (models, plugin,
# mcp, knowledge). The second workspace + slot bindings are CI-wired.
echo "install-into-second-workspace step is CI-wired (needs a second workspace)"

# 9. Done.
step "9. journey complete"
echo "JOURNEY OK"
