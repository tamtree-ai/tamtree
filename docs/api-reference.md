# API reference

Tamtree exposes a stable, versioned **`/v1`** REST + SSE API. It is generated
from the code as an OpenAPI document, so the canonical, always-current reference
is served by every running instance.

## Interactive & machine-readable

| What | Where |
|---|---|
| Interactive docs (Swagger UI) | `https://<host>/docs` |
| OpenAPI document (JSON) | `https://<host>/v1/openapi.json` |
| Committed snapshot | [`packages/server/tests/data/openapi_v1.json`](https://github.com/tamtree/tamtree/blob/main/packages/server/tests/data/openapi_v1.json) |

The snapshot is asserted against the live app in CI, so it never drifts from the
running surface. Export the spec from your instance to generate a client:

```sh
curl -s https://<host>/v1/openapi.json > openapi.json
```

## Authentication

Every `/v1` route requires an API key:

```
Authorization: Bearer ttk_<workspace>_<secret>
```

Mint one in the studio (**Settings → API keys**) or via `POST /api/keys`. The
plaintext is shown exactly once. Keys carry **scopes** and are default-deny —
every route declares the scope it needs:

| Scope | Grants |
|---|---|
| `run:flow` | trigger runs, open conversations, call flows-as-MCP-tools |
| `read:runs` | read runs, steps, conversation state |
| `write:flows` | create / update / publish flows |
| `admin` | workspace + Git-sync administration |

Keys can carry per-key rate limits (rpm / daily quota / max concurrency).

## The core flow

```sh
# Create + publish a flow (ungated workspaces publish v1 immediately):
curl -X POST https://<host>/v1/flows -H "Authorization: Bearer $KEY" \
  -H 'Content-Type: application/json' \
  -d '{"name":"hello","definition":{ ... }}'

# Run it (200 = finished within the sync window, 202 = poll):
curl -X POST https://<host>/v1/flows/$FLOW_ID/run -H "Authorization: Bearer $KEY"

# Poll a run to a terminal status:
curl https://<host>/v1/runs/$RUN_ID -H "Authorization: Bearer $KEY"
```

Pass an `Idempotency-Key` header on run/trigger requests to make retries safe —
a replay returns the original run instead of starting a new one.

## Live run streaming

Runs and conversations emit `§17.4` lifecycle events over SSE; subscribe to
follow a run in real time (the stream replays from event 0, closing the
subscribe race). This is the same surface the studio and the embeddable
[widget](widgets.md) consume.
