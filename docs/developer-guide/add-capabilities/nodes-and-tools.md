# Authoring nodes & tools

Nodes are the building blocks of a pipeline; tools are what agents call. Both are
authored against the SDK and ship either in-tree or as a **plugin package** (see
[Extension contracts](../package/extension-contracts.md)).

*This page is for building **on** Tamtree — a node you ship and other people
install. Adding one to the built-in set a stock instance offers is a different
job with a different checklist: see
[Adding a node type](../../contributing/deep-dives/adding-a-node.md).*

## A node in two styles

- **Programmatic** — a Python class implementing `execute(ctx) -> outputs`. This
  is the path every launch connector uses, and the only path when the node needs
  real logic.
- **Declarative** — an `http` operation spec on the manifest (URL/method/body
  templates with `{param}` / `{credential.field}` placeholders) run by a shared
  generic HTTP executor. **Both halves ship**: the same executor backs
  declarative knowledge sources and declarative nodes on the canvas, so a
  straightforward REST integration needs no Python at all. It handles HTTP,
  pagination and record shapes; anything beyond that is the programmatic path.

Scaffold either one rather than starting from a blank directory:

```sh
tamtree new plugin acme-tickets --family nodes            # code tier
tamtree new extension acme-tickets --declarative --family nodes   # YAML tier
tamtree new tool orders-mcp --mcp                          # an MCP tool server
```

A declarative extension is not a dead end: `tamtree extension eject` converts one
into a code-tier plugin project when it outgrows the spec. It is one-way.

Every node carries a **`NodeManifest`** (§17.2) that drives the editor's
parameter panel: display name, description, typed params, inputs/outputs.

```python
from tamtree_plugin_sdk import NodeManifest, ...

class UppercaseNode:
    name = "acme.uppercase"
    manifest = NodeManifest(
        name="acme.uppercase",
        display_name="Uppercase",
        params=[{"name": "field", "label": "Field", "type": "string", "required": True}],
    )

    async def execute(self, ctx):
        field = ctx.params["field"]
        return {"main": [{"json": {**item["json"], field: item["json"][field].upper()}}
                         for item in ctx.input_items("main")]}
```

## Test it

`tamtree_testkit` runs a compiled flow on an ephemeral in-memory engine with a
scripted model — **no API keys and no running stack**, so a node's test is
ordinary pytest:

```python
from tamtree_testkit import run_flow

def test_uppercase():
    result = run_flow("dist/flows/greet.yaml")
    assert result.ok
    assert result.output("uppercase")[0]["greeting"] == "HI"
```

`fake_model` scripts chat turns (including tool calls) for any agent node in the
flow, which is what keeps a suite deterministic and free in CI. A
`tamtree_instance` pytest fixture hands back the same runner as an object.

For a whole plugin, `tamtree plugin test` validates the manifest and runs the SDK
contract tests — that is the conformance bar a package has to clear.

## Registering a node

In-tree launch connectors register through the `tamtree.nodes` entry point.
Community nodes ship as pip packages with a `tamtree-plugin.toml` manifest
(§17.8) declaring the same entry point — see [Extension contracts](../package/extension-contracts.md).

## Credentials & egress

- Credential types: API key / basic / bearer / **OAuth2** (managed redirect +
  auto-refresh). A node reads a bound credential via `{credential.field}`
  placeholders or `ctx`; it never sees the raw secret in logs, the event stream,
  or persisted step output (secret redaction is applied at those choke points).
- Outbound HTTP goes through the SDK's safe HTTP client (SSRF guards; private
  ranges blocked in prod by default).

## Binary data

Items carry named `BinaryRef`s; bytes live in the object store, never inline in
step JSON. Use `ctx.get_binary` / `ctx.put_binary`.

## Reference

- **[Node types](../../reference/node-types.md)** — every built-in manifest, generated
  from the registry. The best way to see what a well-formed manifest looks like
  is to read one that ships.
- **[Expression scope](../../reference/expression-scope.md)** — what resolves inside a
  param's `{{ }}` before your node ever sees it.
