# API reference

Tamtree exposes a stable, versioned **`/v1`** REST + SSE API. It is generated
from the code as an OpenAPI document, so the canonical, always-current reference
is served by every running instance.

!!! info "Two surfaces, one instance"
    **`/v1`** is the public, versioned, API-key-authenticated integration surface
    — flows, runs, conversations, widgets, MCP, and workspace sync. It is the one
    to build against.

    **`/api/*`** is the studio's own surface (roughly two dozen route groups —
    agents, skills, knowledge bases, models, guardrails, policies, evals,
    credentials, assets, and so on). It is session-authenticated and versioned
    with the app, not with the contract, so treat it as internal: it can change
    without a major version. Where a capability exists on both, use `/v1`.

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

## Typed clients

You do not have to generate your own. Two clients are generated from that same
committed schema, published independently, and gated in CI (`make clients-check`)
so they cannot drift from the API:

| Client | Package | Source |
|---|---|---|
| Python | `tamtree-client` | [`clients/python/`](https://github.com/tamtree/tamtree/tree/main/clients/python) |
| TypeScript | `@tamtree/client` | [`clients/typescript/`](https://github.com/tamtree/tamtree/tree/main/clients/typescript) |

They cover the integration path — kick off a flow, read run status, stream
events, resume a human-in-the-loop step. Both are standalone packages, not
Tamtree workspace members, and the generated code is never hand-edited: when the
schema changes, regenerate the OpenAPI snapshot and rerun `make clients` in the
same change.

For terminal use rather than library use, the [CLI](extend/cli.md) speaks the
same API.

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

## Pagination and errors

List endpoints page with `limit` and an opaque `cursor`; keep following the
cursor the response hands back rather than computing offsets.

Errors come back in one envelope, which is what the CLI renders when a command
fails:

```json
{"error": {"code": "sync_ref_missing", "message": "…", "detail": "…"}}
```

Match on `code`, not on `message` — the message is written for a human and may be
reworded.

## Workspace sync

`GET /v1/sync/export` and `POST /v1/sync/import` move a whole workspace's config
as YAML. Both need the `admin` scope. This is what
[config as code](extend/config-as-code.md) is built on.

## Live run streaming

Runs and conversations emit lifecycle events over SSE; subscribe to follow a run
in real time (the stream replays from event 0, closing the subscribe race). This
is the same surface the studio and the embeddable [widget](widgets.md) consume.

Every event type, its fields, and the one that is excluded from replay:
**[Run events](reference/run-events.md)**, generated from the union itself.
