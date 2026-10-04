# Client SDKs

*For: Builders · Assumes: an API key with the scopes your calls need — see
[API reference](api.md).*

## What they are

Two typed clients for the public `/v1` API, **generated** from the committed
OpenAPI schema and published independently of the server:

| Language | Package | Shape |
|---|---|---|
| Python | `tamtree-client` | httpx-based, sync **and** async, attrs models |
| TypeScript | `@tamtree/client` | types only — pair with `openapi-fetch` |

They are the supported way to call Tamtree from your own service. You do not
have to use them — `/v1` is ordinary REST and the OpenAPI document is served by
every instance — but they save you writing the models.

## When you'd use them

- **Kick off a flow from your application** and wait for, or poll, the result.
- **Follow a run** as it happens, then read its steps.
- **Resume a run that stopped for a person** — the human-in-the-loop decision
  endpoint.
- **Move workspace config between instances** in a deploy script, without
  shelling out to the CLI.

If you are scripting rather than integrating, the [CLI](cli.md) is usually less
work.

## Walkthrough

=== "Python"

    ```python
    from tamtree_client import AuthenticatedClient
    from tamtree_client.api.default import run_flow, get_run

    client = AuthenticatedClient(
        base_url="https://tamtree.example",
        token="ttk_...",              # sent as `Authorization: Bearer …`
    )

    with client as client:
        run = run_flow.sync(flow_id=FLOW_ID, client=client)
        detail = get_run.sync(run_id=run.id, client=client)
        print(detail.status)
    ```

    Every operation module exposes four callables: `sync`, `sync_detailed`,
    `asyncio` and `asyncio_detailed`. The `_detailed` pair returns the full
    `Response` including the status code, which is what you want when a
    `202` (still running) has to be told apart from a `200` (finished inside
    the synchronous window).

=== "TypeScript"

    ```ts
    import createClient from "openapi-fetch";
    import type { paths } from "@tamtree/client";

    const client = createClient<paths>({
      baseUrl: "https://tamtree.example",
      headers: { Authorization: `Bearer ${process.env.TAMTREE_API_KEY}` },
    });

    const { data, error } = await client.POST("/v1/flows/{flow_id}/run", {
      params: { path: { flow_id: flowId } },
    });
    ```

    `@tamtree/client` ships **types, not runtime code** — a single `index.d.ts`
    with no side effects. `openapi-fetch` is a peer dependency and supplies the
    runtime; the types make every path, parameter and response body checked at
    compile time.

## What they cover

25 operations across the `/v1` surface:

| Area | Operations |
|---|---|
| Flows | `list_flows`, `create_flow`, `get_flow`, `update_flow`, `delete_flow`, `publish_flow` |
| Runs | `run_flow`, `get_run`, `get_run_steps`, `stream_run`, `replay_run`, `list_runs` |
| Human-in-the-loop | `post_run_decision` |
| Conversations | `create_conversation`, `get_conversation`, `post_conversation_message` |
| Evals | `list_suites`, `trigger_eval_run`, `get_eval_run`, `list_eval_runs` |
| Workspace sync | `sync_export`, `sync_import` |
| Other | `list_node_types`, `create_feedback` |

That is the integration surface, not the whole product: workspace
administration, knowledge bases, credentials and the rest of the studio live on
`/api/*`, which is deliberately not client-generated.

## How it works

Generation runs from `packages/server/tests/data/openapi_v1.json` — the schema
snapshot that CI asserts against the live app — using
[openapi-python-client](https://github.com/openapi-generators/openapi-python-client)
and [openapi-typescript](https://github.com/openapi-ts/openapi-typescript), both
MIT and both pinned.

```sh
make clients          # regenerate both
make clients-check    # CI gate: fail if the committed output is stale
```

Because generation is deterministic and the output is committed, `clients/` in
the repository **is** the source of truth — there is no publish step that could
produce something different from what you can read.

## Gotchas

- **Never hand-edit generated code.** The next `make clients` overwrites it, and
  CI would have failed the change anyway. Wrap it instead.
- **Schema changes are a two-step regeneration.** Update the OpenAPI snapshot
  first, then rerun `make clients`, both in the same change — otherwise the
  determinism gate goes red on someone else's branch.
- **These are standalone packages**, not Tamtree workspace members: they carry
  their own `pyproject.toml` / `package.json` and their own versions, and they do
  not depend on any `tamtree-*` package.
- **`stream_run` is SSE.** The generated signature can open it, but consuming an
  event stream is not what a generated client is good at — read
  [run events](../../reference/run-events.md) and use an SSE client.

## See also

- **[API reference](api.md)** — authentication, scopes, pagination, errors.
- **[Run events](../../reference/run-events.md)** — the event vocabulary the stream
  emits.
- **[CLI](cli.md)** — the same API, driven from a terminal.
