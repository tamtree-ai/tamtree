# Authoring nodes & tools

Nodes are the building blocks of a pipeline; tools are what agents call. Both are
authored against the SDK and ship either in-tree or as a **plugin package** (see
[Plugins](plugins.md)).

## A node in two styles

- **Programmatic** — a Python class implementing `execute(ctx) -> outputs`. This
  is the path every launch connector uses.
- **Declarative** — an `http` operation spec on the manifest (URL/method/body
  templates with `{param}` / `{credential.field}` placeholders) run by a generic
  HTTP executor. The manifest field is frozen in the schema now; the generic
  executor lands in a later release.

Every node carries a **`NodeManifest`** (§17.2) that drives the editor's
parameter panel: display name, description, typed params, inputs/outputs.

```python
from tamtree_sdk import NodeManifest, ...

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

## Test it with NodeTestKit

`NodeTestKit` is an in-process harness with recorded request/response cassettes —
a connector contract test is about ten lines. Test the node in isolation before
any flow uses it; the same kit is re-exported from `tamtree_plugin_sdk.testing`
for out-of-tree plugins.

## Registering a node

In-tree launch connectors register through the `tamtree.nodes` entry point.
Community nodes ship as pip packages with a `tamtree-plugin.toml` manifest
(§17.8) declaring the same entry point — see [Plugins](plugins.md).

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
