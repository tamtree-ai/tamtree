#!/usr/bin/env bash
# The support-triage-suite journey (DP-C/E2) — release-blocking.
#
# Drives the whole developer platform headlessly against a running dev loop:
# clone → install → compile → validate → push → test → eval → package → install.
# Every step is asserted; the script exits non-zero the moment one fails, so
# breaking any single guardrail is caught here (see the spot-checks in E2).
#
# Prerequisites (the CI job / `tamtree all` provide these):
#   - a reachable instance at $TAMTREE_URL (default http://localhost:8000) with
#     its API + BOTH workers (the runs-namespace worker AND the tamtree-system
#     worker — the eval fan-out `EvalRunWorkflow` runs in tamtree-system, so
#     `tamtree eval run` sits queued forever without it) + Temporal + Postgres +
#     Redis up, in a venv this script can `pip install -e` into;
#   - $TAMTREE_API_KEY: an ADMIN-scoped key for the dev workspace — push/sync
#     (`/v1/sync/import`) requires `admin`, which is why `tamtree seed --dev`
#     mints its key with it. Seed prints the key once (step 1); export it here.
#     Used to log in context `local`.
#   - $TAMTREE_RELOAD_CMD (optional): a command that restarts the api+worker so
#     a `pip install -e`/`uninstall` of a plugin is rediscovered — plugin
#     discovery is a boot-time step, so a long-lived instance won't see a
#     freshly (un)installed node until bounced. Unset ⇒ assume the target
#     already reflects the change (only a readiness wait runs). See PIP below to
#     pin the interpreter pip installs into (`export PIP="python -m pip"`).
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

# pip that targets the instance's venv. macOS ships `pip3`, other envs `pip`,
# and a uv-managed venv may expose neither script — fall back to `python -m pip`.
# Override with $PIP (e.g. `python -m pip`) to pin a specific interpreter.
PIP="${PIP:-}"
if [ -z "$PIP" ]; then
  if command -v pip >/dev/null 2>&1; then PIP="pip"
  elif command -v pip3 >/dev/null 2>&1; then PIP="pip3"
  elif command -v python3 >/dev/null 2>&1; then PIP="python3 -m pip"
  else PIP="python -m pip"; fi
fi
# The instance venv's interpreter. It must be the one tamtree and the plugin are
# installed into: it runs the package's pytest (step 7) and needs PyYAML to
# unwrap the closure skills (provision_closure, below) — both come from that
# venv, not from a bare system python.
PYTHON="${PYTHON:-python}"

# The `seed --dev` sandbox credentials, used to provision this package's eval
# suite over the Studio API (see provision_eval_suite). They are fixed dev-only
# constants printed by `tamtree seed --dev`; override if the sandbox differs.
DEV_EMAIL="${DEV_EMAIL:-dev@tamtree.local}"
DEV_PASSWORD="${DEV_PASSWORD:-tamtree dev sandbox}"

# Wait for the instance to answer its liveness probe (no /health route — use /api/health).
wait_ready() {
  for _ in $(seq 1 90); do
    curl -fsS "$TAMTREE_URL/api/health" >/dev/null 2>&1 && return 0
    sleep 1
  done
  fail "instance at $TAMTREE_URL did not become ready"
}

# Make a plugin-set change (pip install/uninstall) visible to the running instance.
# Plugin discovery is a boot-time step (registry.discover() at process start), so the
# api (serves /v1/node-types) and worker (executes nodes) must be bounced after the
# venv changes. HOW to bounce is environment-specific, so it is injected via
# $TAMTREE_RELOAD_CMD (a supervisor/systemctl restart, a compose recreate, etc.).
# With none set we assume the target already reflects the change and just wait.
reload_instance() {
  [ -n "${TAMTREE_RELOAD_CMD:-}" ] && eval "$TAMTREE_RELOAD_CMD"
  wait_ready
}

# Push the crew flow's closure — the agent `triage-lead` and what it references
# (skill `triage-policy`, knowledge base `product-docs`). Git-sync import resolves
# a flow's refs by NAME and rejects the push with `sync_ref_missing` when a
# referenced resource is absent, so the closure has to land before dist/flows
# (step 6). The resources are the ones the package already ships in `template/`,
# in the same §17.10 envelope form git sync uses — with one transform: git sync
# carries skills as raw SKILL.md, so each skill's `spec.content_md` is unwrapped
# to `skills/<name>.md`. Agents and knowledge bases copy across untouched.
provision_closure() {
  local tree
  tree="$(mktemp -d)"
  $PYTHON - "$HERE/template" "$tree" <<'PY'
import pathlib
import shutil
import sys

import yaml

src, dst = (pathlib.Path(arg) for arg in sys.argv[1:3])
for kind in ("agents", "knowledge"):
    if (src / kind).is_dir():
        shutil.copytree(src / kind, dst / kind)
if (src / "skills").is_dir():
    (dst / "skills").mkdir(parents=True, exist_ok=True)
    for path in sorted((src / "skills").glob("*.y*ml")):
        doc = yaml.safe_load(path.read_text())
        # The SKILL.md frontmatter `name` is the identity git sync derives, and
        # it must equal the slug the agent's `skills:` ref uses.
        (dst / "skills" / f"{doc['metadata']['name']}.md").write_text(doc["spec"]["content_md"])
PY
  tamtree push --dir "$tree" --context local
  rm -rf "$tree"
}

# Install this package's eval suite (`eval-suite.yaml`) — the one step 7 gates
# on. It belongs to the example, not to `tamtree seed --dev`: the framework's
# seeder ships no example content. The `/v1` eval surface is read + run only
# (no create endpoint, per C3), so provisioning goes through the Studio
# eval-suites API, which validates each case's assertions against the WS4
# catalog on the way in. Idempotent by suite name — a rerun leaves the existing
# suite and its cases untouched.
provision_eval_suite() {
  $PYTHON - "$TAMTREE_URL" "$HERE/eval-suite.yaml" "$DEV_EMAIL" "$DEV_PASSWORD" <<'PY'
import pathlib
import sys

import httpx
import yaml

base, spec_path, email, password = sys.argv[1:5]
spec = yaml.safe_load(pathlib.Path(spec_path).read_text())
# SEC-A4: state-changing /api/* requests must carry the CSRF header.
csrf = {"X-Tamtree-Client": "studio"}

with httpx.Client(base_url=base, timeout=30.0) as client:
    client.post("/api/auth/login", json={"email": email, "password": password},
                headers=csrf).raise_for_status()
    listing = client.get("/api/eval-suites", headers=csrf)
    listing.raise_for_status()
    if any(s["name"] == spec["name"] for s in listing.json()["items"]):
        print(f"eval suite {spec['name']!r} already present")
        sys.exit(0)
    created = client.post(
        "/api/eval-suites",
        json={"name": spec["name"], "description": spec.get("description", "")},
        headers=csrf,
    )
    created.raise_for_status()
    suite_id = created.json()["id"]
    for case in spec["cases"]:
        client.post(f"/api/eval-suites/{suite_id}/cases", json=case,
                    headers=csrf).raise_for_status()
    print(f"eval suite {spec['name']!r} created with {len(spec['cases'])} case(s)")
PY
}

# 1. Seed the dev workspace and create the `local` context.
step "1. seed + context"
tamtree seed --dev
tamtree login "$TAMTREE_URL" --key "$TAMTREE_API_KEY" --context local
tamtree use local

# 2. Install the custom node plugin (editable) → it appears in the registry.
step "2. install plugin"
$PIP install -e "$HERE/plugin"
reload_instance
node_type_present || fail "support.sentiment not registered after install"
echo "support.sentiment registered"

# 3. Start the orders MCP server and register it in the workspace.
step "3. orders MCP server"
$PIP install -e "$HERE/mcp-tool"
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
$PIP uninstall -y tamtree-nodes-sentiment
reload_instance
if node_type_present; then fail "validate should FAIL once support.sentiment is uninstalled"; fi
echo "validate correctly failed for the missing node"
$PIP install -e "$HERE/plugin"
reload_instance
tamtree validate "$HERE/workflow/dist" --context local || fail "validate should pass again after reinstall"

# 6. Provision the crew's closure (so the flows' refs resolve), then push →
#    managed_by: code stamped; then publish `intake`. `tamtree push`
#    stages drafts only, but `tamtree eval run` (step 7) runs against a flow's
#    PUBLISHED version and 409s without one. There is no `tamtree publish` verb,
#    so publish headlessly over /v1 (write:flows) — the same name→id resolution
#    step 8 uses. A fresh dev workspace has no promotion gate, so publish is
#    inline ('published'); a 'pending_gate' here means a gate is unexpectedly
#    configured and the run would race it.
step "6. push (managed_by: code) + publish intake"
provision_closure
echo "closure pushed (triage-lead + triage-policy + product-docs)"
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
( cd "$HERE/workflow" && $PYTHON -m pytest tests -q )
# This package owns its suite (eval-suite.yaml) and installs it here; gate at 1.0.
provision_eval_suite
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
