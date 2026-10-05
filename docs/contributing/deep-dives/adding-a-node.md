# Adding a node type

Add a new step to the set every Tamtree instance ships with, from the Python class to its icon in the editor.

!!! info "Before you start"
    For people changing what a stock Tamtree instance offers. Read [Repository map](../find-your-way/repo-map.md), and be able to run the checks in [Get set up](../get-set-up.md). About 20 minutes.

A *node type* is a kind of step, such as Sort or HTTP Request; a *node* is one step of that type in a workflow. Nodes are one of the fifteen extension families: the kinds of part a package can plug into Tamtree, such as nodes, tools and guardrails. Nodes touch the most layers (the manifest, the registry, the engine, the editor and the generated reference), so they make the best worked example. The other fourteen follow the same shape, and [Where a change goes](../find-your-way/where-a-change-goes.md) maps all of them, plus the core files that are not families.

To ship a node as a package other people install, rather than in Tamtree itself, read [Nodes and tools](../../developer-guide/add-capabilities/nodes-and-tools.md) instead.

Section numbers such as §17.2 refer to the [architecture document](../../architecture.md), the authoritative specification.

## Decide where it belongs

The kernel ships no nodes of its own. Every node in the palette, built-in or not, arrives through the same `tamtree.nodes` entry point a third-party plugin uses. Being built in is a decision about distribution; it gives a node no extra powers.

| Where | What goes there |
|---|---|
| `packages/nodes` | anything a stock instance must have with nothing extra installed: triggers, control flow, data shaping, HTTP, running code, the launch set of connectors. Its only Tamtree dependencies are `tamtree-kernel` and `tamtree-exec`. |
| `packages/ai` | nodes that call a model (`AI_NODES`), kept out of the dependencies of `engine` and `server` so a kernel-only start never imports LangChain or LiteLLM |
| `plugins/` | built by the Tamtree team but optional: something Tamtree ships that the kernel does not need. Nothing in `packages/*` may import it (import-linter Rule 7). |
| a package outside this repo | everything else. A node is built in only if a stock instance would be wrong without it, not because it would be nice to have. |

If it should be a plugin, read [Code plugins](../../developer-guide/package/plugins.md) instead. The class you write is the same; only the packaging differs.

## A node has two halves

A node is a Python class with a manifest, plus an icon in the editor. The editor does not learn everything on its own. Manifests are served to the app by `GET /api/node-types`, so the palette lists a new node as soon as it is registered. But a built-in node's icon, and any editor check that names it, live in TypeScript maps you edit by hand. A node added only on the Python side works, but looks unfinished.

### The Python half

Every node is a class with a `manifest` class attribute and an `async execute`, which together satisfy the `Node` protocol in `tamtree_plugin_sdk.context`. `ProgrammaticNode` (`packages/plugin-sdk/tamtree_plugin_sdk/nodes.py`) is a convenient base class, but the protocol is the real contract, so a plain class works too. The real Sort node, in `packages/nodes/tamtree_nodes/data.py`, is a plain class:

```python
class SortNode:
    name: ClassVar[str] = "tamtree.sort"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.sort",
        display_name="Sort",
        description="Reorders items by one or more fields.",
        category="Data",
        params=[{"name": "keys", "label": "Sort by", "type": "json", "required": True}],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        return {"main": sorted(ctx.input_items(), key=...)}
```

`_manifest()` in `packages/nodes/tamtree_nodes/utility.py` fills in the defaults (`kind: action`, one `main` input, one `main` output), so a manifest states only what is unusual about it. Connectors use `connector_manifest()` in `connectors/_helpers.py` for the same reason.

The editor builds the step's settings panel, its palette entry and its generated reference page from the manifest. A param's `description` is what a workflow author reads in the editor, so write it as a sentence for them, not for a developer.

The class attribute `name` and `manifest.name` must be the same string. The entry point yields the whole `UTILITY_NODES` list, and the registry registers each node in it under its class attribute (`getattr(instance, "name", entry_point.name)`), while the palette and the reference page show the manifest. If they differ, the editor offers the node under one name and the engine looks for it under the other. For built-in nodes, `packages/nodes/tests/test_utility.py` checks every entry in `UTILITY_NODES`; nothing checks a plugin's nodes.

How to write `execute`:

- **Return a map of ports to items**, `dict[port_name, list[Item]]`. If you put nothing on a port, the steps connected to it are skipped entirely. That is how If and Switch route items.
- **Call `ctx.param(name, item=item)` once per item.** Params can hold `{{ }}` expressions that are worked out against the item being processed. If you call it once outside the loop, per-item expressions stop working and nothing warns you.
- **Use `ctx.http()` for any URL a user supplies, never `httpx` directly.** It is the client that blocks requests to private addresses and hosts off the allowlist (security findings SEC-C1 and SEC-C2), and §19.4 forbids bypassing it anywhere. Connectors that do not use HTTP, such as S3 and Postgres, call `ctx.validate_egress(host)` to apply the same policy.
- **Store files with `ctx.put_binary` and read them with `ctx.get_binary`.** Bytes never go inline into a step's stored JSON; items carry named `BinaryRef`s that point into the object store.
- **Raise the right error.** How the run reports a failure depends on what you raise:

| You raise | Retried? | What the author sees |
|---|---|---|
| `NodeConfigurationError` (from `tamtree_plugin_sdk`) | no | your message, as a problem with the workflow's settings |
| `StepExecutionError` | yes, within the step's retry settings | your message, as the step failing |
| anything else | yes, within the step's retry settings | a generic error with a reference for the operator |

Use `NodeConfigurationError` for anything a retry cannot fix, such as a required setting left blank. Any other exception is retried first, and its real message is hidden from the author behind `RETRY_STATE_MAXIMUM_ATTEMPTS_REACHED` and a generic sentence.

### The editor half

This applies to a node built into this repo, in `packages/nodes` or `packages/ai`. A plugin's node needs no change here: it sets `icon` on its manifest to an SVG file bundled in its package ([Icon](../../developer-guide/package/manifest-and-capabilities.md#icon)), and the editor uses that before anything else. A built-in node has no package of its own to bundle an icon in, so it needs a frontend change.

Three files in `packages/frontend/src/editor/`. Every built-in node needs the first two; the third is only for special cases:

- **`node-icons.tsx`**: add a lucide icon to `TYPE_ICON`. If the node is for a real-world brand with an official logo (a new connector, say), add its slug to `BRAND_ICON_TYPE` instead:
    1. download the logo with `npx @thesvg/cli add <slug>` into `packages/frontend/src/editor/brand-marks/`;
    2. fix the generated file by hand as the header of that folder's `index.ts` describes (it must not spread `{...props}`, and `style="…"` strings often need to become objects);
    3. add it to `BRAND_ICON` in that `index.ts`.

    Without an entry, the node falls back to its category's icon instead of breaking.
- **`node-icons.test.tsx`**: add the type to `REGISTERED_TYPES`, the list of types the editor has icons for. Once it is there, a missing icon fails a test instead of going unnoticed.
- **`flow-lint.ts`**: only if the editor must reason about your node by name. Sets such as `LOOP_TYPES`, `RESPOND_TYPES` and `VARIABLE_WRITER_TYPES` each name one type. Needing an entry here is a warning sign; see [When a node needs the engine](#when-a-node-needs-the-engine).

## Every file a new node touches

| File | What to add |
|---|---|
| `packages/nodes/tamtree_nodes/<module>.py` | the class and manifest, and its name in the module's `__all__` |
| `packages/nodes/tamtree_nodes/__init__.py` | import it, and add it to the `UtilityNode` type union, to `UTILITY_NODES` and to `__all__` (in code, the built-in nodes are called utility nodes) |
| `packages/nodes/tests/test_<module>.py` | unit tests using `FakeContext` |
| `packages/nodes/tests/test_discovery.py` | its type name in `EXPECTED_NODES`. The test only checks that these are present, so leaving it out passes, but the list is there to record them. |
| `packages/frontend/src/editor/node-icons.tsx` | a `TYPE_ICON` entry, or `BRAND_ICON_TYPE` for a real-world brand. Built-in nodes only. |
| `packages/frontend/src/editor/node-icons.test.tsx` | a `REGISTERED_TYPES` entry |
| `docs/reference/node-types.md` | never by hand: run `make docs-reference` |
| `docs/architecture.md` | the node's behaviour; the repo's `CLAUDE.md` makes this document the authority on behaviour |

`pyproject.toml` and `tamtree-plugin.toml` need no change. Both point the `tamtree.nodes` entry point at `tamtree_nodes:UTILITY_NODES`, so adding to that list registers the node. `packages/ai` does the same with `AI_NODES`.

There is no migration and no server change. A node type is not a row in any table: `FlowDefinition` stores the type name as a string, and the registry looks it up when the run's plan is built.

## A new category

`category` only affects display. It is never stored in a `FlowDefinition`, a `run_steps` row or a port contract. The palette has nine categories, in this order: Triggers, AI, Knowledge, Logic, Data, Human, Connectors, Files & media, Flow. A category the editor does not know sorts after all of them, takes its colour from the node's `kind` instead of its category, and shows a text character where the icon would be.

To add one, edit three maps in `packages/frontend/src/editor/`:

- `palette-mode.ts`, `CATEGORY_ORDER`. The order teaches a newcomer: what starts a workflow, what does the work, how it branches, how results go out. Categories not listed sort alphabetically after it. Plugin categories behave that way on purpose, so never add a plugin's category to this list.
- `tiles.ts`, `CATEGORY_TILE`, which gives the category its colour.
- `node-icons.tsx`, `CATEGORY_ICON`, the fallback for a type with no icon of its own.

`TILED_CATEGORIES` lets `tiles.test.ts` check that `CATEGORY_ORDER` and `CATEGORY_TILE` agree. Prefer an existing category: nine sections is already about as many as a palette can show.

## Versions

`NodeManifest.version` is a whole number. A workflow records it as `NodeInstance.type_version` when the step is added. `GET /v1/node-types` returns both, so `tamtree validate --against <url>` can check a compiled workflow's versions before a push.

Increase it when an existing workflow, run again unchanged, would behave differently: a param renamed or removed, a default changed in a way that changes the output, a port renamed. Do not increase it for a new optional param, a better description, or a bug fix that makes the node do what it always claimed. Every increase invalidates the version each author's workflows recorded.

`CONTRACTS_VERSION` (`packages/plugin-sdk/tamtree_plugin_sdk/_version.py`) is a different number. It changes only when the shapes in §17.2 and §17.3 change, such as a new `ParamType` or a new `ExecutionContext` member, so adding a node never changes it. If your node needs a new `ParamType`, that is a contract change: increase `CONTRACTS_VERSION`, and add a renderer for the new type in `ParamPanel.tsx`, or the editor shows a plain text box for it.

## When a node needs the engine

Most nodes are self-contained: the engine runs them through the registry and never learns their names. A few are not. They are named in sets at the top of `packages/engine/tamtree_engine/activities/pipeline.py` (`WAIT_NODE_TYPES`, `APPROVAL_NODE_TYPES`, `CREW_NODE_TYPES`, `SUBFLOW_NODE_TYPES`, `LOOP_NODE_TYPES`) and in `graph.py` (`DEFAULT_LOOP_TYPES` and its neighbours).

A node that needs an entry there needs the Temporal workflow to do something for it: a durable timer, a pause until a person answers, a child workflow. That makes it an engine change, one that affects how replays stay deterministic. Discuss the design before you start a branch. [Engine internals](engine.md) explains the engine, and §6 of the architecture document is the specification.

## Testing it

There are three layers, cheapest first.

- **Unit tests.** `FakeContext` (also importable as `NodeTestContext` from `tamtree_nodes.testing`) runs `execute` directly, with no engine and no network. Pin the node's behaviour here.
- **Discovery.** `test_discovery.py` checks the node arrives through real entry points, the same way a third-party plugin's would.
- **Goldens.** A workflow in `examples/*.flow.json` runs end to end on a real Temporal test environment, and each step's output is compared with a saved copy. Add one when an author would use the node in a realistic workflow. To accept an intended change, run `UPDATE_GOLDENS=1 uv run pytest packages/nodes/tests/test_goldens.py`, then read the diff, which records what you changed.

A unit test looks like this:

```python
from tamtree_plugin_sdk.testing import FakeContext

async def test_sort_orders_by_the_named_field() -> None:
    ctx = FakeContext(inputs={"main": _items({"n": 2}, {"n": 1})},
                      params={"keys": [{"field": "n", "order": "asc"}]})
    outputs = await SortNode().execute(ctx)
    assert [i.json_["n"] for i in outputs["main"]] == [1, 2]
```

A manifest `default` is only shown in the editor; it is never stored with the workflow. When the author leaves a param unset, `ctx.param` returns `None`, in the engine and in `FakeContext` alike. So `execute` must apply the default itself, as Sort does with `ctx.param("keys") or []`. To test that, leave the param out of `params`.

## Before you commit

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
uv run lint-imports
pnpm lint && pnpm typecheck && pnpm test && pnpm build
make docs-reference     # regenerate docs/reference/node-types.md
```

`docs/reference/node-types.md` is generated from the manifests of every installed plugin through `PluginRegistry`, so it matches the palette as long as you regenerate it in the same commit. `make docs-check` is the CI check that catches a stale reference. Like `schemas-check` and `clients-check`, it is not part of `make gates` (lint plus tests), so a stale reference is only caught in CI.

## Next

- [Where a change goes](../find-your-way/where-a-change-goes.md): the other fourteen families, and the core files that are not families.
- [Nodes and tools](../../developer-guide/add-capabilities/nodes-and-tools.md): the same class, shipped as a package someone installs.
- [Node types](../../reference/node-types.md): every built-in manifest, generated. Reading one that ships is the best way to see a well-formed manifest.
- [Architecture](../../architecture.md) §17.2 and §17.3: the manifest and execution-context contracts; §6.6 for each step's error and routing rules.
- [Gates and boundaries](../ship-it/gates.md): what enforces the package layering this page assumes.
- [`packages/nodes/README.md`](https://github.com/tamtree/tamtree/blob/main/packages/nodes/README.md): a file-by-file guide to the package.
