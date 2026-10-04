# API reference

*For: Builders · Assumes: an instance you can reach and an API key.*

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

You do not have to generate your own, though: `tamtree-client` (Python) and
`@tamtree/client` (TypeScript) are generated from that same schema and gated in
CI — see **[Client SDKs](client-sdks.md)**. For terminal use rather than library
use, the [CLI](cli.md) speaks the same API.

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
| `read:usage` | month-to-date spend and budget (opt-in, not a default) |
| `read:assets` | download the files runs saved (opt-in, not a default) |
| `read:apps` | list Apps and their published versions |
| `publish:app` | publish a new version of an existing App |
| `admin` | workspace + Git-sync administration, and registering a new App |

`publish:app` deliberately does **not** cover creating an App: a CI key exists to publish one App's code on every merge, and registering a new deployable unit is the governance moment. Give a publisher `publish:app` and nothing else — notably not `write:flows`, which would let it rewrite the workflows that pin the App it publishes. See [Apps](../add-capabilities/apps.md).

Keys can carry per-key rate limits (rpm / daily quota / max concurrency). A
key with an rpm or daily limit gets these headers on every `/v1` response,
including the `429`, so a client can slow down before it is refused:

```
X-RateLimit-Limit: 600
X-RateLimit-Remaining: 597
X-RateLimit-Reset: 1789012860     # unix seconds, when the window resets
```

They describe whichever window has fewer requests left. They are **absent**
when the key has no rpm or daily limit, and when the limiter cannot reach its
store, which admits the request rather than blocking it. Absent means
unlimited, not zero. A concurrency cap alone adds no headers. The `429` body
still carries its code (`rate_limited`, `quota_exhausted`,
`too_many_concurrent`) and `retry_after_s`.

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

## Tagging runs with your own ids

Pass your own correlation keys and the user the run is for when you start it:

```sh
curl -X POST https://<host>/v1/flows/$FLOW_ID/run \
  -H "Authorization: Bearer $KEY" -H "Idempotency-Key: $UNIQUE" \
  -d '{"input": {"place_id": "ChIJ…"},
       "metadata": {"customer_id": "c_42", "ticket": "T-118"},
       "end_user_ref": "portal-user-9f3"}'
```

- **`metadata`** is stored on the run and returned on every read of it. Keys
  and values are strings: at most 32 keys, keys up to 64 characters, values up
  to 512, and 4 KiB in total. A body over any cap is a `422` that names the
  limit.
- **`end_user_ref`** is an id from your own user table, up to 256 characters.
  Tamtree maps it to one end-user identity, so the same ref always lands on the
  same person, and `RunOut.end_user_id` reports it. It does **not** make the run
  untrusted: see [Runs your app starts for its users](../../user-guide/runs/approvals.md#runs-your-app-starts-for-its-users).

Then find them again:

```sh
curl "https://<host>/v1/runs?metadata.customer_id=c_42&status=failed" \
  -H "Authorization: Bearer $KEY"
```

`GET /v1/runs` takes `flow_id`, `status` (repeat it or comma-separate to match
any of several), `since` / `until` (ISO-8601 on the run's creation time; no
offset means UTC), `metadata.<key>=<value>` (exact match; repeat for several
keys), and `end_user_id` or your own `end_user_ref`. Filters combine with AND.
An `end_user_ref` Tamtree has never seen returns an empty page, not a `404`. A
misspelt status or a malformed id is a `422`, never a silently unfiltered list.

## Approvals waiting on a person

```sh
curl "https://<host>/v1/approvals?metadata.customer_id=c_42" \
  -H "Authorization: Bearer $KEY"
# → {"items": [{"run_id": "…", "flow_name": "Refund review", "node_id": "gate",
#      "human_kind": "approval", "headline": "Refund 240 to ada@example.com?",
#      "context": "…", "subject": "…", "pending_tool": null,
#      "parked_at": "…", "expires_at": "…", "on_timeout": "reject",
#      "metadata": {…}, "end_user_id": null, "conversation_id": null}],
#    "next_cursor": null}
```

Needs `read:runs`. It lists the same runs as `GET /v1/runs?status=awaiting_human`
and takes the same filters (`flow_id`, `metadata.<key>`, `end_user_id` or
`end_user_ref`). Answer with `POST /v1/runs/{run_id}/human`, or on the
conversation when `conversation_id` is set.

- **A `409` on the answer is information, not a transient failure.** Someone
  answered first, or the deadline passed. Refetch the list; **never retry the
  decision**. Only one decision lands per gate, even when two arrive at once.
- **Silence is a decision.** `on_timeout` says which way it falls and
  `expires_at` says when. `expires_at: null` with `on_timeout` set means the
  gate waits forever. Both are null when the gate did not say, as with an
  agent's tool-call gate.

### Answering an approval

```sh
curl -X POST https://<host>/v1/runs/$RUN_ID/human \
  -H "Authorization: Bearer $TAMTREE_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"node_id": "gate", "decision": "approve", "message": "checked with finance"}'
```

`202` means accepted. `404` means the run is not in your workspace. `409` means
the run is not waiting for anyone, because someone answered first or the
deadline passed: refetch the run instead of retrying. If two answers arrive at
once, one gets `202` and the other `409`, even before the run moves on.

`decided_by` in the run's `_approval` field comes from the key that answered,
never from the request body. To be told when a run starts waiting instead of
polling, use the `run.awaiting_human` [callback](#being-told-when-a-run-finishes-callbacks).
How the Approval step works in a workflow is in
[Stopping to ask a person](../../user-guide/runs/approvals.md).

## Reading a run's result

A finished run carries what an app built on top needs, without a second system:

```sh
# Status, tokens_in / tokens_out / total_cost_usd, trigger_type, output_ref,
# pinned_steps / metered_steps / unpriced_steps, metadata, end_user_id:
curl https://<host>/v1/runs/$RUN_ID -H "Authorization: Bearer $KEY"

# The run's assembled output, grouped by port:
curl https://<host>/v1/runs/$RUN_ID/output -H "Authorization: Bearer $KEY"
# → {"output_ref": "…", "ports": {"main": [{"json": {…}, "binary": null}]}}

# The persisted trace, in seq order (filterable, pageable):
curl "https://<host>/v1/runs/$RUN_ID/events?types=awaiting_human" \
  -H "Authorization: Bearer $KEY"
```

- **Usage reads zero until the run is terminal.** The rollup is written once, on
  the terminal transition — a partial number presented as a total would be worse
  than a zero. For a live figure, sum the steps from `GET /v1/runs/{id}/steps`.
- **A zero cost is explained, not just reported.** `pinned_steps` counts steps
  that replayed pinned data (paid for in an earlier run), `metered_steps` steps
  that reported usage at all, and `unpriced_steps` calls nobody could price.
  With `unpriced_steps > 0` the total is a floor. These count live, unlike the
  rollup.
- **No output is not no run.** A run still going, one that failed, or one that
  wrote nothing returns `{"output_ref": null, "ports": {}}` with `200`. The output
  is the flow's explicit *Respond to Webhook* step if it has one, else the last
  step that wrote data.
- **Events are the stream's persisted twin.** Use them to rebuild a finished
  run's story — including what an approval gate asked — without having held
  `…/stream` open. Page with `cursor` (or `after_seq`). `token` events are never
  persisted, and captured LLM prompts are not reachable from `/v1`. New event
  types are added over time: ignore an `event` you do not recognise.

All three need `read:runs`. A run in another workspace is `404`, never `403`.

## Files a run saved

A flow that ends in a *Save Asset* step (a PDF report, a rendered video) leaves
its files in the workspace's Asset Library. List them per run, then fetch the
bytes:

```sh
curl https://<host>/v1/runs/$RUN_ID/assets -H "Authorization: Bearer $KEY"
# → {"items": [{"id": "…", "name": "business-review.pdf", "kind": "other",
#     "mime_type": "application/pdf", "size_bytes": 284119,
#     "created_at": "…", "run_id": "…"}], "next_cursor": null}

curl -LOJ https://<host>/v1/assets/$ASSET_ID/content -H "Authorization: Bearer $KEY"
```

Both need `read:assets`, which a new key does **not** carry by default.

- **Only what a run saved.** `/v1` reads assets that a run in the key's
  workspace produced, never the whole library: an uploaded logo is not
  reachable. An asset no run reaches is `404`, the same as one that does not
  exist.
- **Identical output is listed under every run that saved it.** The library
  keeps one copy of identical bytes, so a re-run that renders the same file
  lists the same asset `id` as the first run.
- **Always a download.** Content comes back as `Content-Disposition: attachment`
  with `X-Content-Type-Options: nosniff`, never inline. To show media in a
  browser, proxy the bytes through your own server rather than linking this
  URL. Some deployments answer with a `302` to a short-lived storage URL
  instead of streaming, so let your client follow redirects.

## Being told when a run finishes (callbacks)

Instead of polling, give a flow a callback URL. Tamtree POSTs to it when one of
the flow's runs finishes (`run.completed`: succeeded, failed or cancelled) and
when it stops to wait for a person (`run.awaiting_human`).

```sh
curl -X PUT https://<host>/v1/flows/$FLOW_ID/callback \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"url": "https://app.example.com/tamtree/callback"}'
# → {"flow_id": "…", "url": "…", "enabled": true, "secret": "whsec_…", …}
```

It needs `write:flows`. **The `secret` is shown once**, in this response. Store
it where your receiver can read it. After that:

- `PUT` again changes `url` or `enabled` and keeps the secret.
- `POST …/callback/rotate` issues a new secret (shown once). The old one stops
  working immediately.
- `DELETE …/callback` removes the callback.

A callback applies to runs **started after** it is set. It belongs to this
workspace's copy of the flow and is never exported or git-synced. A private or
loopback address is refused (`422`).

Each delivery looks like this:

```http
POST /tamtree/callback
Content-Type: application/json
X-Tamtree-Event: run.completed
X-Tamtree-Delivery: 0199…:completed
X-Tamtree-Timestamp: 1789012800
X-Tamtree-Signature: sha256=…

{"event": "run.completed", "run": {…the GET /v1/runs/{id} shape…}, "approval": null}
```

On `run.awaiting_human`, `approval` is the same item `GET /v1/approvals`
lists: what the gate asks, when silence decides, and which `node_id` to answer
on. Answer it with `POST /v1/runs/{id}/human`.

**Verify every delivery before you trust it.** Compute HMAC-SHA256, keyed with
your secret, over the timestamp header, a `.`, and the raw request body (the
bytes as received, before any JSON parsing). Compare the hex digest to
`X-Tamtree-Signature` in constant time, and reject a timestamp more than
300 seconds from your clock:

```python
import hashlib, hmac, time

def verify(secret: str, timestamp: str, signature: str, body: bytes) -> bool:
    if abs(time.time() - int(timestamp)) > 300:
        return False  # stale: a replayed capture
    expected = hmac.new(
        secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest("sha256=" + expected, signature)
```

Worked example: secret `whsec_example`, timestamp `1789012800`, body
`{"event":"run.completed"}` signs as
`sha256=210ad583aa738fbe5e6aea5d7332d36e6de998f26a615cd7dbc54077393b3758`.

- **Answer `2xx` quickly**, then do the work. Anything else, a timeout or a
  connection failure is retried: five attempts, 60 s each. After that the
  delivery is dropped. The run itself is never held up or failed by it.
- **Dedup on `X-Tamtree-Delivery`.** Delivery is at-least-once: a retry after
  your `2xx` got lost looks exactly like the first try.
- **Order.** A run's `run.awaiting_human` is sent before its
  `run.completed`. A park notice that is only delivered after the run has
  moved on is dropped rather than sent late, so `run.completed` is always the
  last word.
- Runs inside a Loop or Sub-workflow step report through their parent run,
  not on their own.

## Stopping a run

```sh
curl -X POST https://<host>/v1/runs/$RUN_ID/cancel -H "Authorization: Bearer $KEY"
# → 202 {"run_id": "…"}
```

Needs `run:flow`. The call asks the run to stop and returns without waiting;
poll `GET /v1/runs/{id}` until it reads `cancelled`. A run parked on an approval
cancels too, and it ends `cancelled`, not still waiting. A run that has
already finished returns `409 conflict`.

## Spend

```sh
curl https://<host>/v1/usage/summary -H "Authorization: Bearer $KEY"
# → {"month": "2026-09", "tokens_in": …, "tokens_out": …,
#    "cost_usd": 41.88, "cost_exact": 39.10, "cost_estimated": 2.78,
#    "unpriced_calls": 12, "storage_bytes": …, "budget": {…} | null}
```

Month-to-date for the key's workspace. It needs `read:usage`, which a new key
does **not** carry by default, so add it when you mint the key. The response is
the same one the studio's Budgets page reads.

- **`cost_usd` is not the whole bill.** It is `cost_exact` (the provider's own
  number) plus `cost_estimated` (priced from a public rate card).
  `unpriced_calls` counts model calls nothing could price. If you bill or
  throttle on this figure, look at all three: a zero `cost_usd` with a non-zero
  `unpriced_calls` means unmeasured spend, not free spend.
- **`storage_bytes` is all-time.** It is what the workspace holds in the Asset
  Library now, not what it added this month.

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
[config as code](config-as-code.md) is built on.

## Live run streaming

Runs and conversations emit lifecycle events over SSE; subscribe to follow a run
in real time (the stream replays from event 0, closing the subscribe race). This
is the same surface the studio and the embeddable [widget](../../user-guide/workspace/widget.md) consume.

Every event type, its fields, and the one that is excluded from replay:
**[Run events](../../reference/run-events.md)**, generated from the union itself.

## Gotchas

- **`202` is not an error.** A run that outlives the synchronous window returns
  `202` with a run id; poll `GET /v1/runs/{id}` to a terminal status. Treat
  `200` and `202` as the same success path with different follow-up.
- **Retry with `Idempotency-Key`, always.** Without it a retried trigger starts a
  second run. With it, the replay returns the original.
- **Do not scrape `/api/*`.** It is the studio's surface, session-authenticated
  and free to change with the app. If something you need is only there, that is
  worth reporting rather than depending on.
- **A stopped run is not a failed run.** A run waiting on a person sits in a
  non-terminal status indefinitely; poll loops that treat "not finished" as
  "still computing" will wait forever. See
  [Stopping to ask a person](../../user-guide/runs/approvals.md).

## See also

- **[Client SDKs](client-sdks.md)** — the generated Python and TypeScript clients.
- **[Run events](../../reference/run-events.md)** — the SSE vocabulary.
- **[Config as code](config-as-code.md)** — what the sync endpoints move.
