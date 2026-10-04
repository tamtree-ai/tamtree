# The package journey

Build one complete package (a custom step, an MCP tool, a code-first workflow and the template that ties them together) and prove it works without a running instance.

!!! info "Before you start"
    For developers who want to see every kind of package working together. You need a development setup you can push to. Takes about an hour.

This is the whole developer platform in one build. You will assemble a support
triage package: a custom node, an external tool, a code-first crew, and the
template that binds them: and prove it works headlessly. It uses **zero
external credentials**, so every step runs on your machine and in CI.

The finished package lives at
[`examples/packages/support-triage-suite/`](https://github.com/tamtree/tamtree/tree/main/examples/packages/support-triage-suite);
`journey.sh` there runs everything below against a dev loop. Follow along, or
read this as the annotated version of that script.

| Part | You build | Command that exercises it |
|------|-----------|---------------------------|
| A custom node | a heuristic sentiment classifier (`plugin/`) | `pip install -e plugin` |
| An external tool | an order-lookup MCP server (`mcp-tool/`) | `orders-mcp` |
| A code-first workflow | an intake pipeline + triage crew (`workflow/`) | `tamtree compile` |
| A template | the slots that bind it all (`template/`) | `tamtree template package` |

> **Packages carry extensions too.** This one also ships a *declarative*
> extension: `knowledge-sources/acme-tickets.yaml`, a knowledge source with no
> Python at all, installable at runtime on Cloud. That contrast, against the code
> plugin in the same package, is deliberate:
> [Declarative extensions](declarative-extensions.md) walks it.

## 1. A custom node

A node is a Python class with a `manifest` and an `execute(ctx)`. The sentiment
node is deliberately dependency-free (a tiny lexicon) so it runs everywhere:

```python
class SentimentNode:
    name = MANIFEST.name          # "support.sentiment"
    manifest = MANIFEST
    async def execute(self, ctx):
        field = str(ctx.param("text_field") or "text")
        ...
```

Note `name = MANIFEST.name`. Nodes are one of the three families where
registration and resolution read different attributes: omit it and every lookup
by canonical id misses, silently ([the second of the two
traps](extension-contracts.md#two-mistakes-that-pass-boot-and-fail-at-use)).

The `tamtree.nodes` entry point in `pyproject.toml` is what the microkernel
discovers. Install it and it appears in the registry:

```bash
pip install -e plugin
```

Scaffold your own with `tamtree new plugin <name> --family nodes`; the full path
is [Code plugins](plugins.md).

## 2. An external tool over MCP

Tools that touch the outside world live behind MCP, never in-process. Keep the
logic a plain typed function and let `server.py` be a thin adapter:

```python
def lookup_order(order_id: str) -> Order: ...      # pure, unit-testable
@mcp.tool()
def lookup_order_tool(order_id: str) -> dict: ...  # thin MCP wrapper
```

```bash
pip install -e mcp-tool
orders-mcp
```

Register it in your workspace, and the template will bind it as an `mcp` slot.
Scaffold your own with `tamtree new tool <name> --mcp`.

## 3. A code-first workflow

Author flows in typed Python and compile them to the same canonical YAML the
studio saves. The intake pipeline uses the sentiment node through the authoring
SDK's `nodes.sentiment` factory:

```python
def build() -> Pipeline:
    pipeline = Pipeline("intake")
    ticket = pipeline.add(node("tamtree.manual_trigger", name="ticket"))
    classify = pipeline.add(nodes.sentiment(text_field="body"))
    ticket >> classify
    return pipeline
```

Compile and lock the output with the determinism gate:

```bash
cd workflow
tamtree compile
git diff --exit-code dist/     # compile is deterministic; dist is never hand-edited
```

Test it with testkit: no stack, no keys, a real engine run:

```python
from tamtree_testkit import run_flow

def test_sentiment_pipeline():
    result = run_flow("dist/flows/intake.yaml")
    assert result.ok
    assert result.output("sentiment")[0]["json"]["sentiment"] == "neutral"
```

```bash
uv run pytest tests
```

The authoring DSL and testkit each have their own page:
[Code-first flows and crews](../build-in-code/code-first.md) and
[Testing your work](../build-in-code/testing.md).

## 4. Validate against your target before you push

`tamtree validate` checks every compiled node pin and the `apiVersion` against a
target instance's registry: so a flow that pins a node the target doesn't have
fails *before* it ships, not at run time:

```bash
tamtree validate dist --context local     # clean while the plugin is installed
pip uninstall tamtree-nodes-sentiment
tamtree validate dist --context local     # now FAILS: support.sentiment is absent
```

That failure is the point: pins are load-bearing.

## 5. Push, run, and gate

Push the drafts (they land stamped `managed_by: code`), then gate quality
headlessly with an eval suite: the CI primitive is the exit code:

```bash
tamtree push --dir dist --context local
tamtree run intake --context local --watch          # stream think/act/observe
tamtree eval run support-triage --flow intake --min-score 1.0 --context local
```

When a run fails at a node, fix it and replay from that node: the upstream
outputs are reused, so you don't redo the work before it:

```bash
tamtree replay <run-id> --from <node-id> --watch
```

## 6. Package it

The template declares every external dependency as a slot the importer binds
at install (models, plugins, MCP servers, knowledge bases) and carries no
credentials:

```yaml
spec:
  requires:
    models:    [{capability: chat+tools, slot: primary}, {capability: embeddings, slot: embedder}]
    plugins:   [{name: tamtree-nodes-sentiment, contracts: {plugin: "^1.0"}}]
    mcp:       [{slot: orders, tools: [lookup_order_tool]}]
    knowledge: [{slot: product-docs, embedder: embedder}]
```

```bash
tamtree template package <flow-id> --workspace <workspace-id> -o suite.zip
```

Packaging runs the secret scan. Install the zip into a second workspace, bind the
four slot families to your own resources, and run it there. That round trip is the point of the whole exercise: built on one instance,
connected and run on another, with nothing but slots in between.

Every field of `template.yaml`, all six requirement families, the grants prompt
and what a package deliberately cannot carry:
[Template packages](templates.md).

## The journey, headless

Everything above is a single asserted script:

```bash
TAMTREE_API_KEY=<dev-admin-key> examples/packages/support-triage-suite/journey.sh
```

It exits non-zero the moment any guardrail breaks: a raw URL in a resource, a
secret in the template, a hand-edited `dist/`, a missing node pin.

!!! warning "It is not a CI gate today"

    This script is a local journey, not a release gate. It is referenced by no
    workflow, and the `make journey` target runs a different suite
    (`@tamtree/e2e`). Whether it *should* gate a release is open: see finding 24
    of the [deployment review](../../contributing/ship-it/deployment-review.md). Run it before you
    ship a change to the developer platform; nothing will run it for you.

## See also

- [Template packages](templates.md): the format this journey produces.
- [Code plugins](plugins.md): part 1 in full.
- [Publishing](publishing.md): getting the plugin half onto a real server.
