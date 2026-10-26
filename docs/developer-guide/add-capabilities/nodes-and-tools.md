# Writing nodes and tools

Write a new kind of step for pipelines, or a tool for agents, and ship it as a package other people install.

!!! info "Before you start"
    For developers building on Tamtree. To add a step to the built-in set that ships with Tamtree itself, follow [Adding a node type](../../contributing/deep-dives/adding-a-node.md) instead; it has a different checklist. Takes about 20 minutes.

## What it is

Steps (called nodes in code) are the building blocks of a pipeline; tools are what agents call. You write both against the plugin SDK and ship them as a plugin package; see [Extension contracts](../package/extension-contracts.md).

A step comes in one of two styles:

- **Programmatic**: a Python class with `execute(ctx) -> outputs`. Every launch connector is written this way, and it is the only way when the step needs real logic.
- **Declarative**: an `http` operation described in the manifest, with address, method and body templates using `{param}` and `{credential.field}` placeholders. A shared HTTP engine runs it. The same engine runs declarative knowledge sources and declarative steps on the canvas, so a plain REST integration needs no Python at all. It handles HTTP, paging and the shape of records; anything more needs the programmatic style.

```mermaid
flowchart LR
    D["Declarative<br/>YAML manifest"] -- "tamtree extension eject<br/>(one way)" --> P["Programmatic<br/>Python class"]
    D --> R["Registered through<br/>the tamtree.nodes entry point"]
    P --> R
```

Start from a generated project, not an empty folder:

```sh
tamtree new plugin acme-tickets --family nodes            # code tier
tamtree new extension acme-tickets --declarative --family nodes   # YAML tier
tamtree new tool orders-mcp --mcp                          # an MCP tool server
```

A declarative extension can grow up. `tamtree extension eject` turns one into a code plugin project when it outgrows the format. There is no way back.

## The manifest

Every step has a `NodeManifest`. The editor builds the step's settings panel from it: the display name, the description, the typed settings, and the inputs and outputs.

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

The best way to see a well-formed manifest is to read the built-in ones in [Node types](../../reference/node-types.md).

Any `{{ }}` [expression](../build-in-code/expressions.md) in a setting is worked out before your step runs, so `ctx.params` holds final values.

## Test it

`tamtree_testkit` runs a compiled workflow on a temporary engine in memory, with a scripted model, so a step's test is ordinary pytest with no API keys and nothing else running:

```python
from tamtree_testkit import run_flow

def test_uppercase():
    result = run_flow("dist/flows/greet.yaml")
    assert result.ok, result.error
    assert result.output("uppercase")[0]["json"]["greeting"] == "HI"
```

`fake_model` scripts chat replies, including tool calls, for any Agent step in the workflow, so a test suite gives the same result every time and costs nothing in CI. A `tamtree_instance` pytest fixture gives you the same runner as an object. [Testing your work](../build-in-code/testing.md) covers it in full.

For a whole plugin, `tamtree plugin test` checks the manifest and runs the SDK's contract tests. Passing them is the bar a package has to clear.

## Register a step

Built-in launch connectors register through the `tamtree.nodes` entry point. Community steps ship as pip packages with a `tamtree-plugin.toml` manifest that declares the same entry point; see [Manifest and capabilities](../package/manifest-and-capabilities.md) and [Extension contracts](../package/extension-contracts.md).

## Credentials and outgoing calls

- Credential types are API key, basic auth, bearer token and OAuth2 (Tamtree handles the sign-in redirect and refreshes the token). A step reads its credential through `{credential.field}` placeholders or `ctx`. The raw secret never appears in logs, the event stream or saved step output, because Tamtree removes it at each of those points.
- Outgoing HTTP goes through the SDK's safe HTTP client, which blocks requests aimed at internal addresses. Private address ranges are blocked in production by default.

## Steps that send: dry runs

Editor test runs are dry runs by default. A node that sends, posts, writes or charges says so in its manifest, and then has to honour a dry run itself:

```python
manifest = NodeManifest(
    ...,
    side_effecting=True,                    # it reaches the outside world
    supports_dry_run=True,                  # it can build its request without sending it
    safe_when={"method": ["GET", "HEAD"]},  # optional: settings under which it is harmless
)
```

With `side_effecting=True` and `supports_dry_run=False` (the default), a dry run refuses the step before it runs. When `ctx.dry_run()` is true, build the request, report it, skip the call, and return your output's usual shape with `status: "dry_run"`. For HTTP calls the SDK does the first three:

```python
from tamtree_plugin_sdk.sent import SentLog, dry_run_json, send_or_dry_run

sent = SentLog()
response = await send_or_dry_run(ctx, sent, "POST", url, json=body)
if response is None:  # a dry run: nothing went out
    outputs.append({"json": dry_run_json(headers={}, body=None)})
sent.report(ctx)      # shows on the step's Sent tab, marked as a dry run
```

For anything that is not HTTP, check `ctx.dry_run()` before the side effect and call `ctx.report_sent({...})` with what it would have done.

In a dry run, the step's HTTP client refuses any method other than GET, HEAD and OPTIONS with `DryRunSendError`. A call that only gets a credential, such as an OAuth token exchange, can pass `extensions=AUTH_REQUEST` (from `tamtree_plugin_sdk.http_client`) to go through. Never mark a call that sends, writes or charges.

To show where a live send goes in the editor's plan and confirm window, add a `describe_target` class method that reads the stored params and returns a few words, such as `"POST api.example.com"`. Return `None` when a param is an expression, because its value is only known when the step runs.

```python
@classmethod
def describe_target(cls, params):
    return f"POST {urlparse(params.get('url', '')).hostname or ''}".strip()
```

Test the dry run with `NodeTestKit(...).dry_run()` and `.responses([])`: any request then fails the test, and `kit.sent` holds what the step reported.

## Files

Items carry named `BinaryRef` references. The file contents live in the object store, never inside a step's JSON. Use `ctx.get_binary` and `ctx.put_binary`.

## Next

- [Node types](../../reference/node-types.md): every built-in manifest, generated from the registry.
- [Expression scope](../../reference/expression-scope.md): what a setting's `{{ }}` can use before your step sees it.
- [Code plugins](../package/plugins.md): building, testing and publishing the package.
