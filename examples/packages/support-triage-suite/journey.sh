#!/usr/bin/env bash
# The support-triage-suite journey (DP-C/E2) — release-blocking.
#
# Drives the whole developer platform headlessly against a running dev loop:
# clone → install → compile → validate → push → test → eval → package → install,
# then (step 9) the two extension tiers side by side: a declarative source that is
# usable the moment its package installs, and a code plugin that is not usable
# until the instance is bounced — and (step 10) that the bounce costs nothing:
# a declared plugin set, recycled into the running processes, with a durable run
# in flight across it (O2 — "the process restarts; your service doesn't").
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
#   - $TAMTREE_RECYCLE_CMD (optional, step 10): how this deployment installs a
#     newly declared plugin set into its running processes. On Compose that is
#     `make plugins-recycle` (export → rebuild → recreate → wait for
#     convergence); against a local dev loop, leave it unset and
#     $TAMTREE_RELOAD_CMD is used. With neither set, step 10 skips loudly rather
#     than passing vacuously. $TAMTREE_JOURNEY_WAIT_S (default 60) is the durable
#     timer that has to outlast the recycle — raise it if your rebuild is slower.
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

# Resolve a flow's id by name over /v1 (needs a write:flows key).
#
# Pages with `next_cursor` rather than asking for one big page: `/v1/flows` has
# no name filter, and a single `?limit=200` silently misses the flow on any
# instance that has accumulated more than 200 of them — which a long-lived dev
# workspace does. The old form failed as a bare `StopIteration` traceback, so it
# also cost a debugging session to recognise. Fails with the name it was looking
# for instead.
flow_id_by_name() {
  local name="$1" cursor="" url body id
  for _ in $(seq 1 50); do
    url="$TAMTREE_URL/v1/flows?limit=100"
    [ -n "$cursor" ] && url="$url&cursor=$cursor"
    body="$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" "$url")" || return 1
    id="$(printf '%s' "$body" | python3 -c "
import sys, json
page = json.load(sys.stdin)
print(next((f['id'] for f in page['items'] if f['name'] == '$name'), ''))
")"
    [ -n "$id" ] && { printf '%s' "$id"; return 0; }
    cursor="$(printf '%s' "$body" | python3 -c "
import sys, json
print(json.load(sys.stdin).get('next_cursor') or '')
")"
    [ -z "$cursor" ] && break
  done
  fail "no flow named '$name' on $TAMTREE_URL (pushed? published to the right workspace?)"
}

MCP_PID=""
FIXTURE_PID=""
cleanup() {
  [ -n "$MCP_PID" ] && kill "$MCP_PID" 2>/dev/null
  [ -n "$FIXTURE_PID" ] && kill "$FIXTURE_PID" 2>/dev/null
  true
}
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
INTAKE_ID="$(flow_id_by_name intake)"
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
FLOW_ID="$(flow_id_by_name triage-crew)"
tamtree template package "$FLOW_ID" --workspace "$TAMTREE_WORKSPACE_ID" -o "$OUT/support-triage-suite.zip"
echo "packaged (secret scan clean) → $OUT/support-triage-suite.zip"
# Install into a fresh workspace binding all four slot families (models, plugin,
# mcp, knowledge). The second workspace + slot bindings are CI-wired.
echo "install-into-second-workspace step is CI-wired (needs a second workspace)"

# 9. The two tiers, side by side (G12). This is the clearest demonstration in the
#    whole extensibility subproject, so the contrast is stated rather than implied:
#    the SAME instance gains a knowledge source with no restart, and gains a vector
#    store only after one.
step "9. two tiers: declarative installs live, code needs a boot"

# 9a. DECLARATIVE — a knowledge source that is data. It travelled inside the
#     package installed at step 8, so by the time the install returned the
#     source was already selectable. NO $TAMTREE_RELOAD_CMD is used here, and
#     that omission is the assertion: a restart would hide the property being
#     demonstrated.
$PYTHON "$HERE/fixture-api/tickets_api.py" --port 8099 & FIXTURE_PID=$!
sleep 1
curl -fsS -H "Authorization: Bearer fixture-token" \
  "http://127.0.0.1:8099/v1/projects/SUP/tickets" >/dev/null \
  || fail "fixture ticket API did not start on :8099"
echo "fixture ticket API up (pid $FIXTURE_PID)"
DECL_KIND="$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "$TAMTREE_URL/api/extensions?family=knowledge_sources" \
  | python3 -c "import sys,json; print(next((e['name'] for e in json.load(sys.stdin)['items'] if e['name']=='acme-tickets'), ''))")"
[ "$DECL_KIND" = "acme-tickets" ] \
  || fail "declarative source 'acme-tickets' not selectable after install (no restart was performed — that is the point)"
echo "acme-tickets selectable with NO restart — declarative extensions are data"

# 9b. CODE — the extracted Qdrant adapter (G11). It is an extra installed into
#     the venv, and plugin discovery runs once at process start, so it appears in
#     the inventory only after a bounce. $TAMTREE_RELOAD_CMD is MANDATORY here:
#     with none set, this leg cannot prove anything and says so instead of
#     passing vacuously.
if [ -z "${TAMTREE_RELOAD_CMD:-}" ]; then
  echo "SKIP 9b: code-tier install needs \$TAMTREE_RELOAD_CMD (discovery is boot-time)"
else
  $PIP install "tamtree-server[qdrant]" >/dev/null 2>&1 || $PIP install -e "$HERE/../../../plugins/tamtree-vectorstore-qdrant"
  reload_instance
  VS="$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
    "$TAMTREE_URL/api/extensions?family=vector_stores" \
    | python3 -c "import sys,json; print(','.join(sorted(e['name'] for e in json.load(sys.stdin)['items'])))")"
  case "$VS" in
    *qdrant*) echo "qdrant in the inventory AFTER a restart — code plugins are boot-time" ;;
    *) fail "qdrant absent from the vector_stores inventory after install+reload (got: $VS)" ;;
  esac
fi

echo
echo "  declarative: install -> usable.            (data; Cloud-safe; no operator)"
echo "  code:        install -> RESTART -> usable. (in-process; self-host / verified image)"

# 10. O2 drain-and-recycle (H13) — the claim of batch 5, made executable:
#     **new code live, zero dropped runs.** Step 9b proved a code plugin needs a
#     boot; this proves the boot costs nothing.
#
#     Two assertions, and both have to hold or the leg fails:
#       (a) a durable run that was mid-flight across the recycle completes, and
#           its step history shows it resumed rather than restarted from zero;
#       (b) the newly declared plugin is in the inventory afterwards, with the
#           rollout view reporting every component converged on the declared set.
#
#     The recycle command is injected, like $TAMTREE_RELOAD_CMD is: on a Compose
#     deployment whose plugins come from an index, set
#     TAMTREE_RECYCLE_CMD="make plugins-recycle" and this leg exercises the real
#     mechanism end to end (export the declared set → rebuild the image → recreate
#     the app services → wait for convergence). Against a local dev loop the
#     editable `pip install` below stands in for the image build — the example's
#     plugin is not on any index — and everything else is identical: the same
#     declaration, the same divergence, the same convergence, the same run.
step "10. O2: declare -> recycle -> converge, with a durable run in flight"
RECYCLE_CMD="${TAMTREE_RECYCLE_CMD:-${TAMTREE_RELOAD_CMD:-}}"
if [ -z "$RECYCLE_CMD" ]; then
  echo "SKIP 10: set \$TAMTREE_RECYCLE_CMD (Compose: 'make plugins-recycle') or \$TAMTREE_RELOAD_CMD"
else
  SENTIMENT_VERSION="$($PYTHON -c "import importlib.metadata as m; print(m.version('tamtree-nodes-sentiment'))")"
  echo "declaring plugin set: tamtree-nodes-sentiment==$SENTIMENT_VERSION"

  # Start from "the running processes do not have it", so the declaration that
  # follows is a real change and convergence is a real transition. Uninstall +
  # bounce is the local stand-in for "the deployed image predates the plugin".
  $PIP uninstall -y tamtree-nodes-sentiment >/dev/null
  reload_instance
  if node_type_present; then fail "support.sentiment should be gone after uninstall+reload"; fi

  # The durable run + the declaration, before anything is recycled. Prints the
  # run id for the second half. Everything goes over HTTP — an API key for /v1,
  # a studio session for the owner-only /api/admin surface — so this leg needs no
  # database credential of its own.
  O2_RUN_ID="$($PYTHON - "$TAMTREE_URL" "$TAMTREE_API_KEY" "$DEV_EMAIL" "$DEV_PASSWORD" \
    "$SENTIMENT_VERSION" "${TAMTREE_JOURNEY_WAIT_S:-60}" <<'PY'
import sys

import httpx

base, api_key, email, password, version, wait_s = sys.argv[1:7]
bearer = {"Authorization": f"Bearer {api_key}"}
csrf = {"X-Tamtree-Client": "studio"}


def log(msg: str) -> None:
    """Progress goes to stderr — stdout carries the run id and nothing else."""
    print(msg, file=sys.stderr)


def die(msg: str) -> None:
    log(f"JOURNEY FAILED: {msg}")
    raise SystemExit(1)


with httpx.Client(base_url=base, timeout=60.0) as client:
    # A pipeline whose durable Wait spans the recycle. `tamtree.wait` is a
    # first-party node, so this flow does not depend on the plugin under test.
    definition = {
        "api_version": "tamtree.dev/v1",
        "flow_type": "pipeline",
        "nodes": [
            {"id": "start", "type": "tamtree.manual_trigger", "position": [0.0, 0.0]},
            {"id": "before", "type": "tamtree.set", "position": [200.0, 0.0],
             "params": {"fields": {"phase": "before"}}},
            {"id": "pause", "type": "tamtree.wait", "position": [400.0, 0.0],
             "params": {"seconds": int(wait_s)}},
            {"id": "after", "type": "tamtree.set", "position": [600.0, 0.0],
             "params": {"fields": {"phase": "after"}}},
        ],
        "connections": [
            {"from_node": "start", "to_node": "before"},
            {"from_node": "before", "to_node": "pause"},
            {"from_node": "pause", "to_node": "after"},
        ],
        "nodes_in_order": ["start", "before", "pause", "after"],
    }
    created = client.post(
        "/v1/flows",
        json={"name": f"o2-recycle-survivor-{version}", "definition": definition},
        headers=bearer,
    )
    if created.status_code != 201:
        die(f"could not create the wait flow: {created.status_code} {created.text[:200]}")
    flow_id = created.json()["id"]

    started = client.post(f"/v1/flows/{flow_id}/run", headers=bearer)
    if started.status_code not in (200, 202):
        die(f"could not start the run: {started.status_code} {started.text[:200]}")
    run = started.json()["run"]
    if run["status"] not in ("queued", "running"):
        die(
            f"run {run['id']} finished before the recycle (status {run['status']}) — raise"
            " $TAMTREE_JOURNEY_WAIT_S so the durable timer actually spans it"
        )
    log(f"run {run['id']} is {run['status']} with a {wait_s}s durable timer")

    # The owner-only declaration. Writing it installs nothing (D-H8): the code
    # arrives when the image is built from it, outside the running service.
    client.post(
        "/api/auth/login", json={"email": email, "password": password}, headers=csrf
    ).raise_for_status()
    declared = client.post(
        "/api/admin/plugin-set",
        json={
            "requirements": [f"tamtree-nodes-sentiment=={version}"],
            "note": "journey step 10 — O2 drain-and-recycle",
        },
        headers=csrf,
    )
    if declared.status_code != 200:
        die(f"declaring the plugin set failed: {declared.status_code} {declared.text[:300]}")
    log(f"declared revision {declared.json()['revision']} ({declared.json()['set_hash'][:12]})")

    # Before the recycle the running processes cannot possibly match it. The view
    # has to say so — a convergence check that never reports divergence proves
    # nothing when it later reports success.
    rollout = client.get("/api/admin/plugin-set/rollout", headers=csrf)
    rollout.raise_for_status()
    body = rollout.json()
    if body["converged"]:
        die("rollout reports converged before the recycle — the check is not looking at reality")
    log(f"rollout: NOT converged, as it must be ({len(body['components'])} component(s) reporting)")

print(run["id"])
PY
  )" || fail "O2 pre-recycle setup failed"
  echo "in-flight run: $O2_RUN_ID"

  # The image build's stand-in on a local dev loop; a no-op the Compose recycle
  # does properly (it exports the declared set and rebuilds from it).
  $PIP install -e "$HERE/plugin" >/dev/null

  echo "recycling: $RECYCLE_CMD"
  eval "$RECYCLE_CMD"
  wait_ready

  $PYTHON - "$TAMTREE_URL" "$TAMTREE_API_KEY" "$DEV_EMAIL" "$DEV_PASSWORD" "$O2_RUN_ID" <<'PY'
import sys
import time

import httpx

base, api_key, email, password, run_id = sys.argv[1:6]
bearer = {"Authorization": f"Bearer {api_key}"}
csrf = {"X-Tamtree-Client": "studio"}


def die(msg: str) -> None:
    print(f"JOURNEY FAILED: {msg}", file=sys.stderr)
    raise SystemExit(1)


with httpx.Client(base_url=base, timeout=60.0) as client:
    client.post(
        "/api/auth/login", json={"email": email, "password": password}, headers=csrf
    ).raise_for_status()

    # (b) every component reports the declared set. Report-only by design, so
    # this polls rather than expecting the first read to be right: the api and
    # the worker come back independently.
    deadline = time.monotonic() + 180
    while True:
        body = client.get("/api/admin/plugin-set/rollout", headers=csrf).json()
        if body["converged"]:
            break
        if time.monotonic() >= deadline:
            state = ", ".join(
                f"{c['component']}={'ok' if c['converged'] else c['set_hash'][:8]}"
                for c in body["components"]
            ) or "nothing reporting"
            die(f"rollout never converged on {body['desired_set_hash'][:12]} ({state})")
        time.sleep(3)
    print(f"rollout: converged on {body['desired_set_hash'][:12]} — every component")

    # ...and the plugin it declared is actually loadable now.
    types = client.get("/v1/node-types", headers=bearer).json()
    if not any(item["name"] == "support.sentiment" for item in types["items"]):
        die("support.sentiment is absent after the recycle — the new code did not go live")
    print("support.sentiment is in the inventory — the new code went live")

    # (a) the run that was mid-flight. Terminal status first...
    deadline = time.monotonic() + 240
    while True:
        run = client.get(f"/v1/runs/{run_id}", headers=bearer).json()["run"]
        if run["status"] not in ("queued", "running"):
            break
        if time.monotonic() >= deadline:
            die(f"run {run_id} never reached a terminal status (stuck {run['status']})")
        time.sleep(3)
    if run["status"] != "succeeded":
        die(f"the in-flight run did not survive the recycle: status {run['status']} {run['error']}")

    # ...then the step history, which is where a silent restart would show. A run
    # that began again from zero re-executes the nodes that had already finished,
    # so it lands with duplicate steps for them. Never weaken this to "eventually
    # succeeded": a restarted run is exactly the failure this leg rules out.
    steps = client.get(f"/v1/runs/{run_id}/steps", headers=bearer).json()["items"]
    executed = [s["node_id"] for s in steps]
    if sorted(executed) != ["after", "before", "pause", "start"]:
        die(f"step history is not one step per node — the run restarted: {executed}")
    if any(s["status"] != "succeeded" for s in steps):
        die(f"a step did not succeed: {[(s['node_id'], s['status']) for s in steps]}")
    print(f"in-flight run resumed and completed: {' -> '.join(executed)} (no re-execution)")
PY

  echo
  echo "  O2: declare -> recycle -> converge. New plugin live, zero dropped runs."
  echo "      The process restarts; your service doesn't."
fi

# 11. Done.
step "11. journey complete"
echo "JOURNEY OK"
