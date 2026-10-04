# Adding a node type

*For: developers adding a node to Tamtree itself — the built-in set the
palette ships with. · Assumes: you've read [Repository map](../find-your-way/repo-map.md) and
can run the gates from [Contributing](../get-set-up.md).*

Nodes are **one of fifteen extension families**, and this page walks that one
end to end because it touches the most layers — manifest, registry, engine,
studio, generated docs. Read it as the worked example: the shape it follows is
the shape the other thirteen follow.
[Where a change goes](../find-your-way/where-a-change-goes.md) is the map of all of them, plus the
core surfaces that aren't families at all.

[Authoring nodes & tools](../../developer-guide/add-capabilities/nodes-and-tools.md) answers a different
question again. It is for someone building **on** Tamtree, who ships their node
as a package other people install. This page is for changing what a stock
instance offers out of the box.

## First: does it belong in-tree?

The kernel ships **zero** nodes of its own. Everything in the palette arrives
through the same `tamtree.nodes` entry point a third-party plugin uses, so
"first-party" is a distribution decision, not a technical privilege.

| Where | What goes there |
|---|---|
| `packages/nodes` | Anything a stock instance must have with no extras installed: triggers, control flow, data shaping, HTTP, code execution, the launch connector set. Depends on `tamtree-kernel` and nothing else. |
| `packages/ai` | Nodes that call a model (`AI_NODES`). Kept out of `engine`'s and `server`'s hard dependency graph so a kernel-only boot never imports langchain/litellm. |
| `plugins/` | First-party but **optional** — something Tamtree ships that the kernel doesn't need. Nothing in `packages/*` may import it (import-linter Rule 7). |
| A package outside this repo | Everything else. The bar for the built-in set is "a stock instance is wrong without it", not "it would be nice to have". |

If the answer is a plugin, stop here and read
[Code plugins](../../developer-guide/package/plugins.md) instead — the class you write is
identical, only the packaging differs.

## The two halves

A node is a Python manifest plus a class, and a drawing in the frontend. **The
frontend learns nothing automatically.** Manifests live in Python and reach the
studio over `GET /api/node-types`, so the palette will list a new node the
moment it's registered — but its icon, its category colour and any lint rule
that names it are separate, hand-maintained maps in TypeScript. A node added on
the Python side alone works and looks half-finished.

### The Python half

Every node is a class with a `manifest` class var and an `async execute`,
satisfying the `Node` protocol in `tamtree_kernel.context`. `ProgrammaticNode`
(`packages/kernel/tamtree_kernel/nodes.py`) is the convenience base; the protocol is
the actual contract, so a plain class works too.

```python
class SortNode(ProgrammaticNode):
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

`_manifest()` in `packages/nodes/tamtree_nodes/utility.py` fills the defaults
(`kind: action`, one `main` in, one `main` out) so a manifest states only what
is unusual about it. Connectors use `connector_manifest()` in
`connectors/_helpers.py` for the same reason.

The manifest is not documentation — it **is** the editor's parameter panel, the
palette entry, and the generated reference page. A param's `description` is
what an author reads in the studio, which is why the ones that ship read as
sentences aimed at a workflow author rather than at you.

**The class-level `name` and `manifest.name` must be the same string**, and
nothing checks that they are. `PluginRegistry` keys the node on the class
attribute (`getattr(instance, "name", entry_point.name)`) while the palette and
the reference page render the manifest, so a mismatch ships a node the studio
offers under one name and the engine cannot resolve under the other. It costs
one line to state it twice; it costs an afternoon to find.

Things the shape of `execute` decides for you:

- **Return a port map**, `dict[port_name, list[Item]]`. Emit nothing on a port
  and everything downstream of it is pruned from the plan rather than executed
  and discarded — that's how `If`/`Switch` route.
- **`ctx.param(name, item=item)` per item**, not once. Params carry `{{ }}`
  expressions that resolve against the item being processed; hoisting the call
  out of the loop silently breaks per-item expressions.
- **`ctx.http()`, never raw `httpx`** for a user-supplied URL — that's the
  SSRF seam (SEC-C1/C2), and §19.4 prohibits bypassing it anywhere in the
  tree. Non-HTTP connectors (S3, Postgres) call `ctx.validate_egress(host)`
  to land under the same policy.
- **Binaries go through `ctx.put_binary` / `ctx.get_binary`.** Bytes never
  inline into step JSON; items carry named `BinaryRef`s into the object store.
- **Raise `NodeConfigurationError` for anything a retry cannot fix.** A plain
  raise is treated as transient and burns the retry budget before surfacing as
  `RETRY_STATE_MAXIMUM_ATTEMPTS_REACHED`, which buries the message the author
  needs. A misconfiguration is not a flaky API.

### The frontend half

This section is for a node landing **in this repo** — `packages/nodes` or
`packages/ai`. A plugin author shipping a node from their own package does
**not** touch any of this: set `manifest.icon` to a bundled SVG path instead
(`docs/developer-guide/package/manifest-and-capabilities.md#icon`) and the palette resolves
it with no core-repo commit and no frontend PR. What follows is the
first-party path only — it still needs a frontend change because a built-in
node has no package of its own to bundle an icon into.

Three files in `packages/frontend/src/editor/`, and only the first is
mandatory:

- **`node-icons.tsx`** — a lucide component in `TYPE_ICON` (W2.6: this used to
  be a hand-drawn glyph in a `GLYPHS` record; the tile shrink to 60px gave
  every category its own ink border and wash, so colour now carries the
  differentiation the drawings used to carry alone, and lucide is what the
  rest of the app's chrome already uses — see the module's own header for the
  full reasoning). If the node type is a real-world brand with an official
  mark (a new connector, say), add its slug to `BRAND_ICON_TYPE` instead —
  vendor it first via `npx @thesvg/cli add <slug>` into
  `packages/frontend/src/editor/brand-marks/`, hand-fix the generated file per
  that folder's `index.ts` header (it never spreads `{...props}`, and often
  needs `style="…"` strings converted to objects), then wire it into
  `BRAND_ICON` there. A missing `TYPE_ICON`/`BRAND_ICON_TYPE` entry degrades
  to the category icon rather than breaking.
- **`node-icons.test.tsx`** — add the type to `REGISTERED_TYPES`. The list is
  the frontend's record of what it has drawings for, and adding it there is
  what turns "no icon" from invisible into a failing test.
- **`flow-lint.ts`** — only if the editor must reason about your node
  specifically (`LOOP_TYPES`, `RESPOND_TYPES`, `VARIABLE_WRITER_TYPES` and
  friends are one-element sets naming a type). Needing an entry here is a
  signal — see [When it isn't just a node](#when-it-isnt-just-a-node).

## Every file a new node touches

| File | What to add |
|---|---|
| `packages/nodes/tamtree_nodes/<module>.py` | The class + manifest, and its name in the module's `__all__` |
| `packages/nodes/tamtree_nodes/__init__.py` | Import it, add it to the `UtilityNode` union, to `UTILITY_NODES`, and to `__all__` |
| `packages/nodes/tests/test_<module>.py` | Unit tests against `FakeContext` |
| `packages/nodes/tests/test_discovery.py` | Its type name in `EXPECTED_NODES` (optional — the assertion is `>=` — but that's the point of the list) |
| `packages/frontend/src/editor/node-icons.tsx` | `TYPE_ICON` entry (or `BRAND_ICON_TYPE` for a real-world brand) — **first-party only**; a plugin sets `manifest.icon` instead and touches no frontend file |
| `packages/frontend/src/editor/node-icons.test.tsx` | `REGISTERED_TYPES` entry |
| `docs/reference/node-types.md` | **Never by hand** — `make docs-reference` |
| `docs/architecture.md` | The behaviour, per the rule in `CLAUDE.md` |

`pyproject.toml` and `tamtree-plugin.toml` need no edit: both point the
`tamtree.nodes` entry point at `tamtree_nodes:UTILITY_NODES`, so appending to
that list is the registration. `packages/ai` does the same with `AI_NODES`.

There is no migration and no server change. A node type is not a row in any
table — `FlowDefinition` stores the type name as a string, and the registry
resolves it at plan time.

## A new category

`category` is display-only — it is never persisted in a `FlowDefinition`, a
`run_steps` row, or a port contract — but a category the frontend has never
heard of silently gets grey and sorts last. Adding one means three more
entries, all in `packages/frontend/src/editor/`:

- `palette-mode.ts` → `CATEGORY_ORDER`, which is a learner's ladder (what
  starts a flow → what does the work → how it branches → how it ships), not
  alphabetical. Categories not named there append alphabetically, which is
  deliberately how a *plugin* category behaves: never hard-code one in.
- `tiles.ts` → `CATEGORY_TILE`, or the section renders in the neutral wash.
- `node-icons.tsx` → `CATEGORY_ICON`, the fallback for a type with no icon of
  its own.

`TILED_CATEGORIES` exists so a test can pin the first two lists together.
Prefer an existing category: nine sections is already at the limit of what a
palette can present, and the cost of a tenth is paid by every author.

## Versioning

`NodeManifest.version` is an integer a flow pins as `NodeInstance.type_version`
when it is authored. `GET /v1/node-types` serves the pair so
`tamtree validate --against <url>` can check a compiled flow's pins before a
push.

Bump it when an existing flow, replayed unchanged, would behave differently:
a param renamed or removed, a default whose change alters output, a port
renamed. Do **not** bump for a new optional param, a better description, or a
bug fix that makes the node do what it always claimed — a bump invalidates
every author's pin, so spending one on a typo is a tax on them.

`CONTRACTS_VERSION` (`packages/kernel/tamtree_kernel/_version.py`) is a different
number and moves only when the §17.2/§17.3 *shapes* move — a new `ParamType`, a
new `ExecutionContext` member. Adding a node never touches it. If you do move
it, a new `ParamType` also needs a renderer arm in `ParamPanel.tsx`, or the
studio falls through to a text box for it.

## When it isn't just a node

Most nodes are self-contained: the engine dispatches them through the registry
and never learns their names. A handful are not, and they are named in
frozensets at the top of `packages/engine/tamtree_engine/activities/pipeline.py`
— `WAIT_NODE_TYPES`, `APPROVAL_NODE_TYPES`, `CREW_NODE_TYPES`,
`SUBFLOW_NODE_TYPES`, `LOOP_NODE_TYPES` — plus `DEFAULT_LOOP_TYPES` in
`graph.py`.

Needing an entry in one of those means your node needs the *workflow* to do
something for it: a durable timer, a park-and-resume, a child workflow. That is
a change to the engine with a change to its determinism story, not a node
addition, and it belongs in a design discussion before it belongs in a branch.
[Engine internals](engine.md) is the orientation; architecture.md §6 is the
normative spec.

## Testing it

Three layers, cheapest first:

```python
from tamtree_plugin_sdk.testing import FakeContext

async def test_sort_orders_by_the_named_field() -> None:
    ctx = FakeContext(inputs={"main": _items({"n": 2}, {"n": 1})},
                      params={"keys": [{"field": "n", "order": "asc"}]})
    outputs = await SortNode().execute(ctx)
    assert [i.json_["n"] for i in outputs["main"]] == [1, 2]
```

- **Unit** — `FakeContext` (aliased `NodeTestContext` in
  `tamtree_nodes.testing`) drives `execute` directly with no engine and no
  network. This is where the behaviour is pinned. Note that `ctx.param` returns
  `None` for a param a flow never set: the engine resolves against stored
  params, not manifest defaults, so a test that cares about a default must
  leave the param out rather than restate it.
- **Discovery** — `test_discovery.py` proves the node arrives through real
  entry points, the same path a third-party plugin takes.
- **Golden** — a flow in `examples/*.flow.json` runs end-to-end on a real
  Temporal test environment and its per-node output is diffed against a
  committed golden. Worth adding when the node is something an author would
  reach for in a realistic flow. Regenerate an intentional change with
  `UPDATE_GOLDENS=1 uv run pytest packages/nodes/tests/test_goldens.py`, and
  read the diff — that file is the record of what you changed.

## Before you commit

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
uv run lint-imports
pnpm lint && pnpm typecheck && pnpm test && pnpm build
make docs-reference     # regenerate docs/reference/node-types.md
```

`docs/reference/node-types.md` is generated from the manifests of *every
installed plugin* via `PluginRegistry`, so it and the palette cannot disagree —
which only holds if you regenerate in the same commit. `make docs-check` is the
CI gate that catches you, and like `schemas-check` and `clients-check` nothing
else runs it locally: a break survives until CI says so.

## See also

- [Where a change goes](../find-your-way/where-a-change-goes.md) — the other thirteen families and
  the core surfaces that aren't families.
- [Authoring nodes & tools](../../developer-guide/add-capabilities/nodes-and-tools.md) — the same class,
  shipped as a package someone installs.
- [Node types](../../reference/node-types.md) — every built-in manifest,
  generated. The best way to see a well-formed manifest is to read one that
  ships.
- [Architecture](../../architecture.md) §17.2–17.3 — the normative manifest and
  execution-context contracts; §6.6 for the per-node error and routing table.
- [Gates and boundaries](../ship-it/gates.md) — what enforces the package
  layering this page assumes.
- [`packages/nodes/README.md`](https://github.com/tamtree/tamtree/blob/main/packages/nodes/README.md)
  — file-by-file orientation for the package.
