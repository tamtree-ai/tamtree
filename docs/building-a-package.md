# Building a package

> **Packages carry extensions too.** A template package can ship a *declarative
> extension* — a knowledge source, for instance — as an ordinary resource: YAML,
> no Python, installable at runtime on Cloud. The worked example is
> `knowledge-sources/acme-tickets.yaml` in
> [`examples/packages/support-triage-suite/`](https://github.com/tamtree/tamtree/tree/main/examples/packages/support-triage-suite),
> and [Building a plugin](building-a-plugin.md) walks it end to end alongside the
> code tier.

This is the plugin-developer journey end to end: you will build a complete
support-triage package — a custom node, an external tool, a code-first crew, and
the template that binds them — and prove it works headlessly. It uses **zero
external credentials**, so every step here runs on your machine and in CI.

The finished package lives at
[`examples/packages/support-triage-suite/`](https://github.com/checkolo/tamtree/tree/main/examples/packages/support-triage-suite);
`journey.sh` there runs everything below against a dev loop and is wired as
release-blocking CI. Follow along, or read it as the annotated version of that
script.

## The four parts

| Part | You build | Command that exercises it |
|------|-----------|---------------------------|
| A custom **node** | a heuristic sentiment classifier (`plugin/`) | `pip install -e plugin` |
| An external **tool** | an order-lookup MCP server (`mcp-tool/`) | `orders-mcp` |
| A code-first **workflow** | an intake pipeline + triage crew (`workflow/`) | `tamtree compile` |
| A **template** | the slots that bind it all (`template/`) | `tamtree template package` |

## 1. A custom node (Path B)

A node is a Python class with a `manifest` and an `execute(ctx)`. The sentiment
node is deliberately dependency-free — a tiny lexicon — so it runs everywhere:

```python
class SentimentNode:
    name = MANIFEST.name          # "support.sentiment"
    manifest = MANIFEST
    async def execute(self, ctx):
        field = str(ctx.param("text_field") or "text")
        ...
```

The `tamtree.nodes` entry point in `pyproject.toml` is what the microkernel
discovers. Install it and it appears in the registry:

```bash
pip install -e plugin
```

Scaffold your own with `tamtree new tool --mcp <name>` (for a tool) — a node
plugin follows the same shape as the example.

## 2. An external tool over MCP (Path A)

Tools that touch the outside world live behind MCP, never in-process. Keep the
logic a plain typed function and let `server.py` be a thin adapter:

```python
def lookup_order(order_id: str) -> Order: ...   # pure, unit-testable

@mcp.tool()
def lookup_order_tool(order_id: str) -> dict: ...  # thin MCP wrapper
```

Run it with the console script and register it in your workspace:

```bash
pip install -e mcp-tool
orders-mcp
```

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

Test it with **testkit** — no stack, no keys, a real engine run:

```bash
uv run pytest tests
```

```python
from tamtree_testkit import run_flow

def test_sentiment_pipeline():
    result = run_flow("dist/flows/intake.yaml")
    assert result.ok
    assert result.output("sentiment")[0]["json"]["sentiment"] == "neutral"
```

## 4. Validate against your target before you push

`tamtree validate` checks every compiled node pin and the `apiVersion` against a
target instance's registry — so a flow that pins a node the target doesn't have
fails *before* it ships, not at run time:

```bash
tamtree validate dist --context local     # clean while the plugin is installed
pip uninstall tamtree-nodes-sentiment
tamtree validate dist --context local     # now FAILS: support.sentiment is absent
```

That failure is the point: pins are load-bearing.

## 5. Push, run, and gate

Push the drafts (they land stamped `managed_by: code`), then gate quality
headlessly with an eval suite — the CI primitive is the exit code:

```bash
tamtree push --dir dist --context local
tamtree run intake --context local --watch          # stream think/act/observe
tamtree eval run support-triage --flow intake --min-score 1.0 --context local
```

When a run fails at a node, fix it and **replay from that node** — the upstream
outputs are reused, so you don't redo the work before it:

```bash
tamtree replay <run-id> --from <node-id> --watch
```

## 6. Package the template

The template declares every external dependency as a **slot** the importer binds
at install — models, plugins, MCP servers, knowledge bases — and carries no
credentials. Packaging runs the secret scan:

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

Install the zip into a second workspace, bind the four slot families to your own
resources, and run it there. That round-trip — authored on one instance, bound
and run on another with nothing but slots in between — is the whole point.

## Shipping a second version

The two halves of a package upgrade differently, and the difference is worth
knowing before you promise anyone a release cadence.

**Resources** — flows, agents, personas, declarative extensions — re-import.
A declarative extension needs its `version` bumped or the import is refused
(D-H1): every flow already using it resolves it by name, so an unversioned edit
would change their behaviour silently. Flows and agents re-import as **drafts**;
nothing you ship activates itself.

**A code plugin does not travel in the package at all.** It is a wheel in the
image, so a new version means a rebuild and a worker restart on self-host, and
nothing at all on Cloud (in-process plugins are not a Cloud mechanism). If your
package `requires` a plugin, your users' upgrade path runs through their
operator, not through your package — say so in your README.

Neither half has an auto-update channel: nothing watches for a new version and
applies it. Consumers re-import, or their operator redeploys. See
[Upgrading a plugin, honestly](plugins.md#upgrading-a-plugin-honestly).

### Before you publish, probe it

A future marketplace submission will require a **passing probe** — the Test
button on your declarative extension, which runs one page of its operation
against the real vendor and shows what came back. Publish-gating is not built
yet, so treat it as the bar now rather than a formality later: an extension whose
`record_path` was never verified against a live response is the single most
common thing that installs cleanly and then does nothing.

## The journey, headless

Everything above is a single asserted script:

```bash
TAMTREE_API_KEY=<dev-admin-key> examples/packages/support-triage-suite/journey.sh
```

It exits non-zero the moment any guardrail breaks — a raw URL in a resource, a
secret in the template, a hand-edited `dist/`, a missing node pin — which is why
it can block a release.
