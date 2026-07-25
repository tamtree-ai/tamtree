# expense-review-kit

A second worked example, deliberately the **opposite shape** to
[`support-triage-suite/`](../support-triage-suite/): no plugin to install, no
MCP server to run, no compile step, no model, no credentials. It is **pure
config-as-code** — one flow and one eval suite — so you can install it by hand
in about a minute and watch every surface of the platform react.

| | `support-triage-suite` | `expense-review-kit` (this one) |
|---|---|---|
| Install | `pip install -e plugin`, restart the instance | `tamtree push` — nothing to install |
| Authoring | code-first (`tamtree compile` → `dist/`) | declarative YAML, pushed as-is |
| Needs a model | yes (crew) | **no** |
| Needs credentials | no | no |
| Determinism | the sentiment node | arithmetic thresholds |

## What it does

An expense claim arrives; a policy band is computed from its amount; a switch
routes it to one of three terminal outcomes.

```
claim ──▶ policy ──▶ route ──┬──▶ approved    (< 50)    → queue: payouts
(trigger)  (set)    (switch) ├──▶ queued      (< 500)   → queue: finance-review
                             └──▶ escalated   (>= 500)  → queue: controller
```

Thresholds are exclusive (`<`), so exactly 50 and exactly 500 fall into the
*higher* band — the eval suite pins both boundaries.

## Files

| Path | What it is |
|---|---|
| `flows/expense-review.yaml` | The flow, in the WS7 git-sync layout (`flows/` at the package root, so `tamtree push --dir .` just works) |
| `eval-suite.yaml` | Five deterministic cases — three bands plus both boundaries |

---

## Install it yourself

### 0. Prerequisites

A running dev loop and a CLI context. If you have neither:

```bash
cd ~/sites/tamtree
make infra                      # Postgres + Redis + Temporal + MailPit
uv run tamtree db upgrade
uv run tamtree seed --dev       # prints the /v1 key ONCE — copy it
uv run tamtree all              # api + webhook + BOTH workers
```

`tamtree all` matters: the eval fan-out (`EvalRunWorkflow`) runs in the
`tamtree-system` namespace, so `make dev` + a single worker leaves step 4
queued forever.

If `seed --dev` prints `already provisioned` instead of a key, the key exists
and is unrecoverable — revoke it and re-seed to get a fresh one:

```bash
uv run python -c "
import asyncio; from sqlalchemy import text
from tamtree_server.settings import Settings; from tamtree_server.db import create_engine
async def m():
    e = create_engine(Settings().database_url)
    async with e.begin() as c:
        r = await c.execute(text(\"UPDATE api_keys SET revoked_at=now() WHERE name='dev (seeded)' AND revoked_at IS NULL\"))
        print('revoked', r.rowcount)
    await e.dispose()
asyncio.run(m())"
uv run tamtree seed --dev
```

Then point the CLI at it:

```bash
export TAMTREE_API_KEY=ttk_...          # from seed
tamtree login http://localhost:8000 --key "$TAMTREE_API_KEY" --context local
tamtree use local
```

### 1. Preview what the push will change

```bash
cd ~/sites/tamtree
tamtree diff --dir examples/packages/expense-review-kit --context local
```

Expect `+ flows/expense-review.yaml — new, a push will create it`. `diff` never
writes; it exits 1 when there is something to apply, which is what makes it
usable as a CI drift check.

### 2. Push the flow

```bash
tamtree push --dir examples/packages/expense-review-kit --context local
```

Expect `pushed 1 file(s): 1 created, 0 updated — as drafts`.

**It lands as a draft.** Git sync never activates anything — triggers stay inert
until a version is published. Re-running the push is safe: it upserts by name
and reports `0 created, 1 updated`.

### 3. Publish it

`tamtree eval run` scores a flow's *published* version and 409s without one.
There is no `tamtree publish` verb, so publish over `/v1`:

```bash
FLOW_ID=$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows?limit=200" \
  | python3 -c "import sys,json;print(next(f['id'] for f in json.load(sys.stdin)['items'] if f['name']=='expense-review'))")
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows/$FLOW_ID/publish"
```

Expect `"status": "published"`. A fresh dev workspace has no promotion gate; if
you get `pending_gate`, a gate is configured and someone must approve it.

### 4. Install the eval suite and run the gate

The `/v1` eval surface is deliberately read + run only — there is no create
endpoint — so the suite is installed over the Studio API. `install-suite.sh`
does exactly that (log in, skip if present, create suite + cases):

```bash
examples/packages/expense-review-kit/install-suite.sh
tamtree eval run expense-review --flow expense-review --min-score 1.0 --context local
```

Expect `score 1.0`, `passed: true`, five green cases. Now break it on purpose —
change `500` to `5000` in `flows/expense-review.yaml`, re-push, re-publish, and
re-run: the two escalation cases go red and the command exits non-zero. That is
the whole point of a deterministic suite.

---

## What to expect in the web interface

Sign in at **http://localhost:5173/login** with the credentials `seed --dev`
printed (`dev@tamtree.local` / `tamtree dev sandbox`).

### Workflows — `/flows`

`expense-review` appears in the list with **Type** `pipeline` and **Status**
`Draft` after step 2, flipping to published after step 3. The list supports
folders, tags, and sorting by last change.

### The canvas — `/flows/<id>/edit`

Click the flow to open the editor. You should see the six nodes laid out in the
positions the YAML gives them — trigger on the left, the `switch` fanning to
three terminal nodes on the right. Available here:

- **Save** — writes a new draft.
- **Publish** — promotes the draft. The toolbar chip reads `Draft` until you do,
  and `Gate blocked` if a promotion gate is configured and unmet.
- **Test run** — runs the flow from the canvas so you can supply a claim payload
  and watch it route live.
- **Run from here** — re-runs from a chosen node, reusing recorded upstream
  outputs (the same partial-execution path `tamtree replay --from` uses).
- **Step-by-step** — walks the run one node at a time.

Click the `policy` node to see its `fields` — this is where the `{{ ... }}`
expressions live, and the panel is the intended way to edit thresholds once the
flow is in the workspace.

### Runs — `/runs` and `/runs/<id>`

Every eval case is a real run, so after step 4 expect **five new runs**. Open
one for **"What happened, step by step"** — per-node status, inputs and outputs,
timing, and token/cost columns (zero here: no model is involved). This is the
fastest way to see the switch's behaviour — the routed branch shows items, the
other two terminal nodes show none, because an unmatched item is dropped.

### Evaluations — `/evals`

`expense-review` appears with its five cases. The page shows each suite's
**Runs** history and a **Publishing gate** control — wire this suite to the flow
and a failing score blocks publish, turning the CLI gate you ran in step 4 into
an enforced rule.

### Elsewhere

- **`/templates`** — empty for this package; it ships no template (see below).
- **`/plugins`** — unchanged. Unlike `support-triage-suite`, this kit adds no
  node types, which is why no restart is needed.
- **`/models`, `/credentials`** — untouched. Nothing here needs either.

---

## What this package deliberately does not do

- **No `template/`.** Templates exist to bind *slots* — models, plugins, MCP
  servers, knowledge bases. This kit has none, so a template would be ceremony
  with nothing to bind. See `support-triage-suite/template/` for the four slot
  families.
- **No `plugin/`.** Everything uses built-in nodes, which is what keeps install
  to a single `push` with no instance restart.

## Uninstall

Git sync is additive and never prunes, so removing the flow is a Studio action
(archive/delete on `/flows`) or SQL against the dev database. Deleting the eval
suite is a Studio action on `/evals`.
