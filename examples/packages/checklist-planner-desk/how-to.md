# How to install and try it — quick reference

The narrative version (why this shape, the live tool-calling finding) is in
`README.md`. This is the condensed command sequence — what this package's
own verification pass actually ran, in order. **Read the README's "Known
platform issue" section before you rely on any reply the demo gives you —
Checkolo tool calls do not currently reach the real server.**

## 0. Prerequisites

```bash
cd tamtree    # your clone of this repository
make infra
uv run tamtree db upgrade
uv run tamtree seed --dev       # prints the /v1 key ONCE — copy it
make dev
make worker
```

A **chat+tools** model profile (dev workspace's seeded `OpenRouter
gpt-4o-mini` works) and a **Checkolo MCP server already registered and
connected** in the target workspace — this package assumes both exist.

## 1. Install the template — via the API (for provenance)

```bash
cd tamtree    # your clone of this repository
python3 - <<'PY'
import base64, io, pathlib, zipfile, httpx

root = pathlib.Path("examples/packages/checklist-planner-desk/template")
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(root.rglob("*.yaml")):
        zf.write(f, str(f.relative_to(root)))
b64 = base64.b64encode(buf.getvalue()).decode()

csrf = {"X-Tamtree-Client": "studio"}
with httpx.Client(base_url="http://localhost:8000", timeout=30.0) as client:
    client.post("/api/auth/login", json={"email": "dev@tamtree.local",
                                          "password": "tamtree dev sandbox"}, headers=csrf).raise_for_status()
    r = client.post("/api/templates/import", json={
        "data_base64": b64,
        "models": {"primary": "<chat-model-profile-id>"},
        "acknowledged_grants": True,
    }, headers=csrf)
    print(r.status_code, r.json())
PY
```

409 `resource_exists` → delete the same-named leftover resource first.

## 2. Publish the crew flow

```bash
FLOW_ID=$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows?limit=200" \
  | python3 -c "import sys,json;print(next(f['id'] for f in json.load(sys.stdin)['items'] if f['name']=='Checklist Desk (crew)'))")
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows/$FLOW_ID/publish"
```

## 3. Attach the real Checkolo tools (the `mcp` slot isn't wired by install)

```bash
AGENT_ID=<the installed 'Checklist Desk' agent's id — Studio, or the templates/installs response>
CHECKOLO_SERVER_ID=<your workspace's Checkolo MCP server id>
TOOL_IDS=$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/api/tools?mcp_server_id=$CHECKOLO_SERVER_ID&status=approved" \
  | python3 -c "import sys,json;print(json.dumps([t['id'] for t in json.load(sys.stdin)['items']]))")
curl -fsS -X PATCH -H "Authorization: Bearer $TAMTREE_API_KEY" -H "Content-Type: application/json" \
  "http://localhost:8000/api/agents/$AGENT_ID" \
  -d "{\"tool_ids\": $TOOL_IDS}"
```

## 4. Create the widget and try it

```bash
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" -H "Content-Type: application/json" \
  "http://localhost:8000/api/widgets" \
  -d "{\"name\":\"Checklist Desk\",\"flow_id\":\"$FLOW_ID\",\"allowed_origins\":[\"http://127.0.0.1:8767\"]}"
```

Copy the returned id into `demo/checklist-desk.html` (`data-widget-id="..."`), then:

```bash
examples/packages/checklist-planner-desk/demo/serve.sh
```

Open http://127.0.0.1:8767/checklist-desk.html. If `medical-knowledge-assistant`'s
demo server is already holding `:8767`, stop it first
(`lsof -nP -iTCP:8767 -sTCP:LISTEN`, then `Ctrl-C`).

## Sanity checks along the way

```bash
# confirm the agent actually has the Checkolo tools attached
curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows/$FLOW_ID" | python3 -m json.tool
```

```bash
# widget config reachable from the demo origin
curl -fsS -H "Origin: http://127.0.0.1:8767" \
  "http://localhost:8000/v1/widgets/<widget-id>/config"
```

Reproducing the live finding yourself (no setup beyond the above): open the
widget and ask "Call get_workspace_overview right now and paste its raw
output." Expect a real JSON summary; as of this pass you'll get a `grep`
call against the harness's own scratch filesystem and then a non sequitur
refusal. See `demo/test-cases.md` for three more prompts that reproduce it,
and README's "Known platform issue" for the full write-up.
