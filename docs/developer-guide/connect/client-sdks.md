# Client SDKs

Call Tamtree's `/v1` API from Python or TypeScript with typed clients, instead of writing the requests and models yourself.

!!! info "Before you start"
    For developers integrating Tamtree into their own service. You need an API key with the scopes your calls need; [API](api.md) explains keys and scopes. Takes about 10 minutes.

## What they are

There are two typed clients for the public `/v1` API. Both are generated from the committed OpenAPI schema and published separately from the server:

| Language | Package | What you get |
|---|---|---|
| Python | `tamtree-client` | based on httpx; both sync and async; attrs models |
| TypeScript | `@tamtree/client` | types only; use it with `openapi-fetch` |

They are the supported way to call Tamtree from your own service. You do not have to use them, because `/v1` is ordinary REST and every instance serves its OpenAPI document, but they save you writing the models.

## When to use them

- Start a workflow from your application, and wait for or poll the result.
- Follow a run as it happens, then read its steps.
- Answer a run that stopped for a person (the approval decision endpoint).
- Move workspace config between instances in a deploy script, without calling the CLI.

If you are writing a script rather than an integration, the [CLI](cli.md) is usually less work.

## Use them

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

    Every operation module has four functions: `sync`, `sync_detailed`, `asyncio` and `asyncio_detailed`. The `_detailed` pair returns the full `Response`, including the status code. Use them when you need to tell a `202` (still running) from a `200` (finished within the synchronous window).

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

    `@tamtree/client` contains types, not runtime code: a single `index.d.ts` with no side effects. `openapi-fetch` is a peer dependency that does the actual calls, and the types check every path, parameter and response body when you compile.

## What they cover

There are 25 operations:

| Area | Operations |
|---|---|
| Flows | `list_flows`, `create_flow`, `get_flow`, `update_flow`, `delete_flow`, `publish_flow` |
| Runs | `run_flow`, `get_run`, `get_run_steps`, `stream_run`, `replay_run`, `list_runs` |
| Approvals | `post_run_decision` |
| Conversations | `create_conversation`, `get_conversation`, `post_conversation_message` |
| Evaluations | `list_suites`, `trigger_eval_run`, `get_eval_run`, `list_eval_runs` |
| Workspace sync | `sync_export`, `sync_import` |
| Other | `list_node_types`, `create_feedback` |

That is the integration interface, not the whole product. Workspace administration, knowledge bases, credentials and the rest of the app live on `/api/*`, which has no generated client on purpose.

## How they are made

They are generated from `packages/server/tests/data/openapi_v1.json`, the schema snapshot that CI checks against the live app, using [openapi-python-client](https://github.com/openapi-generators/openapi-python-client) and [openapi-typescript](https://github.com/openapi-ts/openapi-typescript). Both tools are MIT licensed and pinned.

```sh
make clients          # regenerate both
make clients-check    # CI gate: fail if the committed output is stale
```

Generation always gives the same output and that output is committed, so `clients/` in the repository is the source of truth. No publish step can produce something different from what you can read there.

## Things to know

- Never edit the generated code by hand. The next `make clients` overwrites it, and CI would fail the change anyway. Wrap it instead.
- A schema change needs two steps in the same change: update the OpenAPI snapshot, then run `make clients`. Otherwise the check fails on someone else's branch.
- These are standalone packages, not part of the Tamtree workspace. They have their own `pyproject.toml` and `package.json` and their own versions, and they depend on no `tamtree-*` package.
- `stream_run` is a server-sent-events stream. The generated function can open it, but a generated client is poor at reading an event stream. Read [Run events](../../reference/run-events.md) and use an SSE client.

## Next

- [API](api.md) covers authentication, scopes, paging and errors.
- [Run events](../../reference/run-events.md) lists every event a run stream sends.
- [Using the CLI](cli.md) drives the same API from a terminal.
