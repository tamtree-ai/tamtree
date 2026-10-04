# Testing your work

*For: Builders and Packagers · Assumes: pytest, and a flow or node you want to
hold still.*

## What it is

Three layers, each cheaper than the one below it:

| Layer | Tool | Needs | Use it for |
|---|---|---|---|
| **Flow behaviour** | `tamtree_testkit` | nothing — no stack, no keys | "does this flow produce the right items?" |
| **Corpus regression** | golden files | nothing | "did a change alter what an example flow emits?" |
| **The product** | Playwright (`e2e/`) | a running dev stack | "does the studio still work?" |

Most of what a Builder or Packager writes belongs in the first layer.

## `tamtree_testkit`

`run_flow` executes a compiled flow on an **ephemeral, in-memory engine** — no
Postgres, no Redis, no Temporal server, no API keys — and hands back a typed
result to assert on. That is what lets a plugin's test suite run in any CI, on
any machine, for free.

```python
from tamtree_testkit import run_flow

def test_committed_pipeline_runs():
    result = run_flow("dist/flows/intake.yaml")
    assert result.ok, result.error
    items = result.output("sentiment")
    assert items[0]["json"]["sentiment"] == "neutral"
```

`run_flow` takes a path to a flow YAML or JSON file (the `spec:` envelope is
unwrapped for you), or a `FlowDefinition` — which means you can build a flow in
code and run it without ever writing a file:

```python
from tamtree_authoring import Pipeline, node, nodes
from tamtree_testkit import run_flow

def test_sentiment_classifies_a_complaint():
    pipeline = Pipeline("intake-test")
    ticket = pipeline.add(node("tamtree.manual_trigger", name="ticket"))
    inject = pipeline.add(nodes.set(fields={"body": "This is broken, I want a refund"}))
    classify = pipeline.add(nodes.sentiment(text_field="body"))
    ticket >> inject >> classify

    result = run_flow(pipeline.compile())
    assert result.ok, result.error
    assert result.output("sentiment")[0]["json"]["sentiment"] == "negative"
```

### What you get back

| On `RunResult` | What it is |
|---|---|
| `.ok` | true iff the run reached `succeeded` |
| `.status` | the terminal status |
| `.output(node_id, port="main")` | the item dicts a node emitted (empty if none) |
| `.answer` | a crew's final answer, where there is one |
| `.error`, `.failed_node_id` | why it stopped, and where |

Assert on `.ok` **with `.error` as the message** — `assert result.ok,
result.error` turns an opaque failure into the engine's own explanation.

### Agents without a model bill

`fake_model` scripts a chat model's turns, including tool calls, so a flow with
an agent in it stays deterministic and costs nothing:

```python
from tamtree_testkit import fake_model, run_flow

def test_agent_answers():
    result = run_flow("dist/flows/triage-crew.yaml", model=fake_model(["Escalating."]))
    assert result.ok
```

A `tamtree_instance` pytest fixture hands back the same runner as an object, for
suites that would rather inject than import.

## Golden files

The example corpus is a regression net for the engine itself, and the same
pattern works for your own flows. Each `examples/*.flow.json` has a committed
`*.golden.json` holding its per-node outputs; the test runs the flow and asserts
the outputs match exactly.

```sh
uv run pytest packages/nodes/tests/test_goldens.py           # check
UPDATE_GOLDENS=1 uv run pytest packages/nodes/tests/test_goldens.py   # re-record
```

The discipline that makes goldens useful rather than annoying: **re-record only
when you meant to change the output**, and read the diff before you commit it. A
golden you regenerate without reading is a test you have deleted.

## Testing a plugin

`tamtree plugin test` validates the manifest and runs the SDK's **contract
tests** — the shared conformance suite every extension of that family must pass.
Green here is the bar for publishing, and it catches the failures that only show
up at load time: a malformed manifest, a missing entry point, a protocol method
with the wrong shape.

```sh
tamtree plugin test            # in the plugin directory
```

Run it alongside your own unit tests, not instead of them: contract tests prove
your extension *loads and conforms*, never that it is correct.

## End-to-end

`e2e/` holds 33 Playwright specs covering the studio itself. You need these only
if you are changing the product; a Builder extending Tamtree does not. They need
a running dev stack:

```sh
make dev          # API + Vite
make worker       # the Temporal workers
pnpm --filter e2e test
```

## Gotchas

- **The in-memory runner does not model everything.** It runs pipelines. Crews
  need a conversation and a thread store, so a crew flow is exercised by an
  end-to-end journey rather than by `run_flow` — the worked example in
  `examples/packages/support-triage-suite` does exactly this split and is worth
  reading before you design your own suite.
- **Custom nodes must be installed to be found.** `nodes.sentiment` resolves at
  compile time from the registry, so `pip install -e ../plugin` comes before
  `tamtree compile` and before the tests.
- **A trigger produces no payload here.** The runner cannot seed a trigger's
  output; stand one in with a `set` node, as the example above does.
- **`tamtree eval run` is a different thing.** Testkit asserts on mechanics;
  evals score quality and gate promotion. You want both.

## See also

- **[Code-first crews](code-first.md)** — where `Pipeline` and `nodes.*`
  come from.
- **[Authoring nodes & tools](../add-capabilities/nodes-and-tools.md)** — the node under test.
- **[CLI](../connect/cli.md#day-to-day-work)** — `tamtree dev`, `run --watch`, `eval run`.
