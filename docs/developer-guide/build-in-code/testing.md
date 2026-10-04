# Testing your work

Test workflows and extensions with pytest, with nothing else running, no API keys and no cost.

!!! info "Before you start"
    For developers and packagers. You need pytest, the `tamtree-testkit` package, and a workflow or step you want to test. Takes about 15 minutes.

## What it is

There are three kinds of test, each cheaper than the next:

| Kind | Tool | Needs | Answers |
|---|---|---|---|
| Workflow behaviour | `tamtree_testkit` | nothing: no running services, no keys | "does this workflow produce the right items?" |
| Regression against saved results | golden files | nothing | "did a change alter what an example workflow produces?" |
| The product itself | Playwright (`e2e/`) | a running development setup | "does the app still work?" |

Most tests a developer or packager writes belong in the first kind.

```mermaid
flowchart LR
    W["Workflow YAML<br/>or a builder"] --> R["run_flow<br/>in-memory engine"]
    F["fake_model<br/>scripted replies"] -. "for Agent steps" .-> R
    R --> A["RunResult<br/>assert on outputs"]
```

## `tamtree_testkit`

`run_flow` runs a compiled workflow on a temporary engine held in memory, with no Postgres, Redis, Temporal server or API keys, and gives back a typed result to check. It is the same engine, with the same validation and the same step code, so a plugin's tests run anywhere, without keys or cost.

```python
from tamtree_testkit import run_flow

def test_committed_pipeline_runs():
    result = run_flow("dist/flows/intake.yaml")
    assert result.ok, result.error
    items = result.output("sentiment")
    assert items[0]["json"]["sentiment"] == "neutral"
```

`run_flow` takes a path to a workflow YAML or JSON file, such as one `tamtree compile` wrote to `dist/flows/` (it unwraps the `spec:` envelope for you), or a `FlowDefinition`. `output()` takes a step's id. In the builder, a step's id is the `name` you gave it, or the last part of its type when you gave none, so `nodes.sentiment(...)` is `sentiment`; a repeated id gets `-2`, `-3` and so on. `sentiment` in these examples is a custom step from a plugin, so it must be installed (see below). You can build a workflow in code and run it without writing a file:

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
| `.ok` | true only if the run ended `succeeded` |
| `.status` | how the run ended |
| `.output(node_id, port="main")` | the items a step produced (empty if none) |
| `.answer` | the final answer of a crew lead that ran as a Crew step, where there is one |
| `.error`, `.failed_node_id` | why it stopped, and at which step |

Check `.ok` with `.error` as the message: `assert result.ok, result.error` shows the engine's own explanation when a test fails, instead of a bare `False`.

This runner reports step outputs and how the run ended. It does not add up costs or record events; check those against a running instance.

### Agent steps without a model bill

`fake_model` scripts a chat model's replies and stands in for the model behind every Agent and Crew step in the workflow. Pass plain strings for plain answers, or LangChain `AIMessage` objects carrying `tool_calls` for tool calls. Replies play back in order, across all the agent steps, and running out of replies is an error. A workflow with an agent in it then gives the same result every time, and costs nothing:

```python
from tamtree_testkit import fake_model, run_flow

def test_agent_step_answers():
    # a pipeline with an Agent step in it
    result = run_flow("dist/flows/summarise.yaml", model=fake_model(["Escalating."]))
    assert result.ok
```

A `tamtree_instance` pytest fixture gives you the same runner as an object, for test suites that prefer to inject it.

## Golden files

The example workflows guard against regressions in the engine itself, and the same pattern works for your own workflows. Each `examples/*.flow.json` has a committed `*.golden.json` holding every step's output; the test runs the workflow and checks the outputs match exactly.

```sh
uv run pytest packages/nodes/tests/test_goldens.py           # check
UPDATE_GOLDENS=1 uv run pytest packages/nodes/tests/test_goldens.py   # re-record
```

Re-record only when you meant to change the output, and read the diff before you commit it. For your own workflows, follow the same pattern: save each workflow's outputs from a good run as a JSON file, and assert that a new run matches it.

## Testing a plugin

`tamtree plugin test` checks the manifest and runs the SDK's contract tests: the shared tests every extension of that family must pass. Passing them is the bar for publishing. They catch problems that only show up when Tamtree loads the plugin: a malformed manifest, a missing entry point, a method with the wrong shape.

```sh
tamtree plugin test            # in the plugin directory
```

Run it alongside your own tests. Contract tests show your extension loads and fits the contract; they cannot show it does the right thing.

## End-to-end tests

`e2e/` holds 33 Playwright tests of the app itself. You only need them if you change Tamtree; a developer building on it does not. They need the development setup running:

```sh
make dev          # API + Vite
make worker       # the Temporal workers
pnpm --filter e2e test
```

## Things to know

- `run_flow` runs pipelines only. A crew workflow needs a conversation and a place to keep it, so test a crew end to end against an instance. The example in `examples/packages/support-triage-suite` splits its tests this way and is worth reading before you design your own.
- Install custom steps before you compile or test. `nodes.sentiment` comes from the installed step definitions, so run `pip install -e ../plugin` before `tamtree compile` and before the tests.
- A trigger produces no data here. The runner cannot fill in a trigger's output, so add a Set Fields step (`nodes.set`) after it, as the example above does.
- `tamtree eval run` is a different thing. The test kit checks that a workflow works; evaluations score how good its answers are, and decide whether a version may go live.

## Next

- [Code-first flows and crews](code-first.md): where `Pipeline` and `nodes.*` come from.
- [Writing nodes and tools](../add-capabilities/nodes-and-tools.md): the step you are testing.
- [Using the CLI](../connect/cli.md#day-to-day-work): `tamtree dev`, `run --watch` and `eval run`.
