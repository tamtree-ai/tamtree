# Code-first flows and crews

Write workflows in Python instead of drawing them, and compile them to the same YAML the editor saves.

!!! info "Before you start"
    For developers who would rather write Python than draw steps. You need a Tamtree instance you can push to, and `uv`. Takes about 20 minutes.

## What it is

`tamtree_authoring` is a typed builder API. You describe a workflow in Python, and `compile` produces the same YAML the editor saves. It is a compiler, not a second engine: Tamtree still runs the compiled definition, checked by the same validation as an editor save, a Git sync or a template import.

```python
from tamtree_authoring import Pipeline, node, nodes

def build() -> Pipeline:
    pipeline = Pipeline("intake")
    ticket = pipeline.add(node("tamtree.manual_trigger", name="ticket"))
    classify = pipeline.add(nodes.sentiment(text_field="body"))
    ticket >> classify
    return pipeline
```

```mermaid
flowchart LR
    S["src/*.py<br/>your Python"] -- "tamtree compile<br/>(on your machine)" --> D["dist/flows/*.yaml"]
    D -- "tamtree push --dir dist" --> T["Tamtree<br/>as drafts"]
```

Three things follow from this design, and they are the reasons to use it:

- One result: Anything the builders can express can be shown on the canvas. There are no code-only features, so a colleague can open your workflow in the app and understand it.
- The same output every time: The same source and the same installed step definitions produce byte-identical YAML, so `tamtree compile && git diff --exit-code dist/` works as a CI check, and compiled files diff cleanly in review.
- Your code stays with you: Your authoring code runs on your machine or in CI, nowhere else. No Tamtree service ever imports it; only the compiled YAML is sent. That lets Tamtree's checks, secret scanning and package review look at a static file instead of running your code.

## When to use it

- The workflow is generated: twelve almost identical branches, one per region, built in a loop instead of by hand.
- You want workflows in code review, with types, editor completion and tests.
- The workflow is part of a package you ship, and has to build the same way every time in CI.

If you are building one workflow once, the editor is faster. Code pays off when there are many, or when the workflow has to be regenerated.

## Walk through it

```sh
tamtree new crew support-crew --python
cd support-crew
uv sync
```

The new project compiles as it is, and its committed `dist/` is exactly what a fresh compile produces, so the same-output check passes on an untouched project:

```
support-crew/
├── pyproject.toml
├── tamtree.yaml            # the project manifest: src, dist, build targets
├── src/support_crew/
│   └── crew.py             # build() returns a Crew
├── dist/flows/             # compiled YAML — the only thing you deploy
└── tests/test_crew.py
```

`tamtree.yaml` names each build target and the function that returns its builder:

```yaml
name: support-triage
src: src
dist: dist
build:
  - name: intake
    entrypoint: support_triage.pipeline:build
  - name: triage-crew
    entrypoint: support_triage.crew:build
```

Then work in this loop:

```sh
tamtree compile                       # src/ → dist/flows/*.yaml
git diff --exit-code dist/            # determinism gate
uv run pytest                         # testkit tests, no stack needed
tamtree validate --context prod       # do the node pins exist over there?
tamtree push --context prod --dir dist
```

## The builder API

| Piece | What it does |
|---|---|
| `Pipeline(name)` | a pipeline (a graph of steps) |
| `Crew(name)` | a crew; `crew.agent("agent-id")` adds the lead agent |
| `node(type, name=..., **params)` | one step, by its type name |
| `nodes.<type>(**params)` | the same, with types from the installed step definition |
| `flow.add(spec)` | adds a step and returns a handle to it |
| `a >> b` | connects `a`'s `main` output to `b` |
| `a.port("true") >> b` | connects a particular output |
| `.compile()` | returns a validated `FlowDefinition` |

`nodes.*` is generated when you import it, from the step definitions installed locally. A setting the step does not declare is an error as you write it, in your editor, not when you push. `node("tamtree.thing", ...)` is the untyped way out, for anything the typed functions cannot see.

A crew is deliberately small in code. Its real setup lives on the Agent it refers to, not in the workflow:

```python
from tamtree_authoring import Crew

def build() -> Crew:
    crew = Crew("triage-crew")
    crew.agent("triage-lead", name="lead")
    return crew
```

That keeps a packaged crew portable. The workflow names nothing tied to one environment, and the agent's knowledge base, MCP server and model are slots the person installing it connects to their own.

## Things to know

- Install custom steps before compiling. `nodes.sentiment` comes from the installed definitions, so run `pip install -e ../plugin` first; otherwise the function does not exist.
- Push `dist/`, never `src/`. `tamtree push --dir dist` sends the compiled YAML through the normal path (draft, evaluation check, publish). Your Python never leaves your machine.
- Code-managed workflows warn when edited in the app. A push from a code project marks the workflow `managed_by: code`, and the app shows a *managed by code* chip. Saving an edit there asks you to confirm, because your next `push` overwrites it. The repository is the source of truth, as with Terraform.
- `tamtree pull` gives you YAML, never Python. A workflow you change in the app does not come back into your code.
- The compiled file records each step's `type_version`. `tamtree validate --against` checks those versions exist on the target before you push, so "compiles here, unknown step version there" is a lint error, not a failed deploy.

## Next

- [Testing your work](testing.md): `run_flow` runs a compiled workflow, or a builder, with nothing else running.
- [Config as code](../connect/config-as-code.md): the YAML-first alternative, and where `push` sends the output.
- [Node types](../../reference/node-types.md): every step type and setting `nodes.*` can offer.
