# checklist-planner-desk

A **template package**: a chat desk over the **Checkolo MCP server** — an
already-connected external checklist/task app whose own vocabulary calls a
checklist a "planner" (`create_checklist`'s description literally reads
"Create a new checklist (planner)"). One Tamtree **Agent**, given all 41
Checkolo tools, talked to through a crew flow and a demo widget. No custom
node, no bundled MCP server, no knowledge base — everything this package
does is one agent's instructions plus an `mcp` requirement slot.

## Why this shape

Checkolo is a real external MCP server the importer already has registered
and connected (unlike `support-triage-suite`'s `orders-mcp` and
`delivery-exception-suite`'s `delivery-ops` MCP tool, both of which are
fixture servers **this package ships as code**). There is nothing to write —
the whole surface area is 41 already-implemented tools (checklists,
sections, items, boards, assignment, comments, custom fields, routines) that
just need an agent that reliably calls them. That is exactly a
`requires.mcp` slot (§17.9 v2, `https://docs.tamtree.io/developer-guide/package/templates/`): the package
declares the dependency and the tool names it expects; the importer binds an
already-registered MCP server at install.

| Live thing | This package |
|---|---|
| Checkolo's `create_checklist` etc. (41 tools) | `requires.mcp` slot `checkolo`, all 41 tool names listed for the install-time presence check |
| A chat agent that uses them | `template/agents/checklist-desk.yaml` — explicit, tool-by-tool instructions (see "Known platform issue" for why this had to be explicit) |
| Tone | `template/personas/planner-voice.yaml` — concise, ops-desk register |
| Guardrail on one-way-door actions | `template/policies/confirm-before-destructive.yaml` — mandatory, covers `archive_checklist`/`delete_checklist(hard=true)`/`delete_item`/`delete_section` |
| Something to talk to it with | `template/flows/checklist-desk-crew.yaml` (Agent root) + `demo/checklist-desk.html` |

## Package contents

| Path | What it is |
|---|---|
| `README.md` | This file |
| `how-to.md` | Condensed step-by-step command reference |
| `template/template.yaml` | The manifest: `requires` (model + mcp slots) + resource list |
| `template/personas/planner-voice.yaml` | Voice, separate from task instructions |
| `template/policies/confirm-before-destructive.yaml` | Mandatory confirm-before-delete/archive rule |
| `template/agents/checklist-desk.yaml` | The agent — names the exact Checkolo tool for every kind of request |
| `template/flows/checklist-desk-crew.yaml` | The crew flow (Agent root) you talk to |
| `demo/checklist-desk.html`, `demo/widget.js`, `demo/serve.sh` | The demo storefront page + widget bundle + local server (same `:8767` pattern as `medical-knowledge-assistant`'s demo — see "Two demos, one port" below) |
| `demo/test-cases.md` | Live-verified results for 4 prompts, all currently failing the same way — see "Known platform issue" |

## Install it yourself

### 0. Prerequisites

A running dev loop (`make infra`, `uv run tamtree db upgrade`, `make dev`)
and the runs-namespace Temporal worker:

```bash
cd tamtree    # your clone of this repository
make worker
```

You need a **chat+tools** model profile in the target workspace (this
package was built and verified against the dev workspace's seeded
`OpenRouter gpt-4o-mini`, already marked default — nothing to do) and a
**Checkolo MCP server already registered and connected** in the workspace
(Studio → Tools/MCP servers, or however your instance connects external MCP
servers — this package assumes it exists, the same way
`medical-knowledge-assistant` assumes an embedding profile exists).

### 1. Install the template — via the API, not the CLI

Same reasoning as `medical-knowledge-assistant` step 1: `POST
/api/templates/import` records provenance (`template_installs`), the CLI
installer doesn't.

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

**The `mcp` slot is not bound by this call — see "Known platform issue"
below.** The agent installs with `tool_ids: []` regardless of what
`requires.mcp` declares; step 3 attaches the real tools by hand.

### 2. Publish the crew flow

```bash
FLOW_ID=$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows?limit=200" \
  | python3 -c "import sys,json;print(next(f['id'] for f in json.load(sys.stdin)['items'] if f['name']=='Checklist Desk (crew)'))")
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows/$FLOW_ID/publish"
```

### 3. Attach the real Checkolo tools to the installed agent

This is this package's equivalent of `medical-knowledge-assistant`'s "bind
the KB's embedding profile" step — a slot the install pipeline declares but
does not wire (see "Known platform issue"):

```bash
AGENT_ID=$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows/$FLOW_ID" | python3 -c "
import sys, json
# or read it off Studio's agent list — installed as 'Checklist Desk'
")
CHECKOLO_SERVER_ID=<your workspace's Checkolo MCP server id>
TOOL_IDS=$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/api/tools?mcp_server_id=$CHECKOLO_SERVER_ID&status=approved" \
  | python3 -c "import sys,json;print(json.dumps([t['id'] for t in json.load(sys.stdin)['items']]))")
curl -fsS -X PATCH -H "Authorization: Bearer $TAMTREE_API_KEY" -H "Content-Type: application/json" \
  "http://localhost:8000/api/agents/$AGENT_ID" \
  -d "{\"tool_ids\": $TOOL_IDS}"
```

### 4. Create the widget and try it

```bash
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" -H "Content-Type: application/json" \
  "http://localhost:8000/api/widgets" \
  -d "{\"name\":\"Checklist Desk\",\"flow_id\":\"$FLOW_ID\",\"allowed_origins\":[\"http://127.0.0.1:8767\"]}"
```

Copy the returned widget id into `demo/checklist-desk.html`
(`data-widget-id="..."`), then:

```bash
examples/packages/checklist-planner-desk/demo/serve.sh
```

Open http://127.0.0.1:8767/checklist-desk.html and try the prompts listed
on the page. **Read the page's own "Known issue" callout first** — every
reply you'll see right now is fabricated (see below).

## Known platform issue: Checkolo (`mcp_external`) tools are never actually invoked

Found live while verifying this package, and the reason this README leads
with it rather than burying it: **the agent never calls a real Checkolo
tool, in any test.** This is not this package's prompt — a from-scratch,
tool-by-tool-explicit agent (`checklist-desk`, this package) showed exactly
the same behavior as the far more bare-bones agent the workspace already
had before this package existed (`"You are a helpful assistant, help user
create and check status of the checklist items"`).

Four prompts, four different phrasings, all through the real `/v1/widgets/*`
pipeline (not Studio's own preview) — see `demo/test-cases.md` for the full
table. In every case the model reached for its own generic harness
scratch-tools (`write_todos`, `write_file`, `read_file`, `grep`) instead of
any of the 41 attached `mcp_external` Checkolo tools, and either:

- **fabricated a plausible answer** — asked to create a checklist and item
  and report their ids, it wrote `{"checklist_id": "1", "item_id": "1"}` to
  its own scratch file (`/large_tool_results/demo_checklist.json`) and read
  it back as if Checkolo had returned it. A follow-up question in the same
  thread re-read the same fabricated file rather than calling
  `get_checklist_progress`;
- **or refused**, defaulting to `"Sorry, this is out of my knowledge base."`
  — the unrelated `clinical-grounding` policy's mandated refusal string
  (see `demo/test-cases.md` for why that policy is even in scope here: it's
  `enforcement: mandatory` in this shared dev workspace, which
  `medical-knowledge-assistant`'s own `test-cases.md` already documents as
  auto-attaching to every agent regardless of that agent's own `policy_ids`
  — confirmed again here via `GET /api/agents/{id}` → `policy_ids: []`).

**The tool names are in the model's context, but not callably.** Asked to
list its exact tool names verbatim, the model printed the harness built-ins
correctly (`write_todos`, `ls`, `read_file`, `write_file`, `edit_file`,
`glob`, `grep`) followed by **41 lines of `[REDACTED:secret]`** — one per
Checkolo tool, in place of names like `create_checklist` or
`get_workspace_overview`. `packages/guardrails/tamtree_guardrails/detectors.py`'s
`_SECRET_TOKEN` regex (`\b[A-Za-z0-9+/_=.-]{32,}\b`, entropy-gated) is the
only thing in this codebase that redacts as `[REDACTED:secret]`; no single
Checkolo tool name is 32+ characters, so if this is the same detector firing,
it is matching something about how the 41 names are serialized into the
model's context (concatenated without a length-32 boundary, most likely),
not any one name in isolation. **Not root-caused in this pass** — this
package's job is to report the reproduction precisely, not to patch the
harness or the guardrail detector. Confirmed **not** a wiring mistake in
this package: the agent's `tool_ids` (41 entries, `kind: mcp_external`,
`review_status: approved`, `mcp_server_name: "Checkolo MCP"`) were read back
correctly via `GET /api/agents/{id}` both before and after this package's
own agent was created.

**Practical effect**: this demo is honest about what it shows today (see the
page's own callout) rather than pretending it works. Everything *around* the
model call — flow creation, publish, widget creation, the `/v1/widgets/*`
session/conversation/message/stream protocol, the crew harness itself
running to completion (`run_complete: succeeded` every time) — is verified
working. The one broken link is real MCP tool calls never reaching Checkolo.
Worth a platform-side look at: (1) whether `mcp_external` tools are actually
included in the OpenAI-style `tools` schema sent to the model when the count
is large (41), or only described in prose context; (2) why the guardrail's
secret detector is firing on that tool-name listing.

## Two demos, one port

This package's demo intentionally reuses `medical-knowledge-assistant`'s
`:8767` local-dev pattern (`python3 -m http.server` via `serve.sh`) but with
its own filename (`checklist-desk.html`, not `medical-desk.html`) and its
own directory, so **only one of the two demo servers can hold the port at a
time** — that's expected; stop whichever is running
(`lsof -nP -iTCP:8767 -sTCP:LISTEN`, then `Ctrl-C` it) before starting the
other. Neither package's files were touched by the other.

## What this package deliberately does not do

- **No `mcp-tool/` and no fixture server.** Checkolo is real, external, and
  already connected — there is no fixture to write. This is the contrast
  case to `support-triage-suite`/`delivery-exception-suite`, whose `mcp-tool/`
  folders ship a fixture MCP server because their backing APIs don't exist
  outside the demo.
- **No knowledge base.** Checkolo's own tools (`search_workspace`,
  `list_checklists`, …) are the retrieval surface; there is nothing for a
  Tamtree KB to add.
- **No eval suite.** Like the sibling packages' chat-only halves: with the
  live tool-calling bug above, an eval would currently pin *broken*
  behavior as the expected baseline. `demo/test-cases.md` documents the
  live, reproducible failure instead — re-add an eval suite once the
  platform issue is fixed, so its fixtures assert real tool calls rather
  than the fabrication pattern above.

## Uninstall

Template resources install like any other draft — archive/delete the flow
and agent from Studio. This package's own live verification instance created
its persona, policy, agent, and flow directly via API (see "Known platform
issue" — the template importer's `mcp` slot gap made a template install
strictly slower for a single verification pass, not because the template
itself is wrong); all four are named the same as the packaged resources
(`Planner desk voice`, `Confirm before destructive planner actions`,
`Checklist Desk`, `Checklist Desk (crew) v2`) and can be found and removed
the same way.
