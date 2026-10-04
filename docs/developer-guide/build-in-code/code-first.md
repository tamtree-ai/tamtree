# Code-first flows and crews

*For: Builders who would rather write Python than drag boxes · Assumes: a
Tamtree instance you can push to.*

## What it is

`tamtree_authoring` is a typed builder API: you describe a flow in Python, and
`compile` emits the **same canonical YAML the editor saves**. It is a compiler
front end, not a second runtime — the engine still executes the compiled
definition, validated by the same single validation function as an editor save,
a Git-sync pull, or a template import.

```python
from tamtree_authoring import Pipeline, node, nodes

def build() -> Pipeline:
    pipeline = Pipeline("intake")
    ticket = pipeline.add(node("tamtree.manual_trigger", name="ticket"))
    classify = pipeline.add(nodes.sentiment(text_field="body"))
    ticket >> classify
    return pipeline
```

Three properties follow from that design, and they are the reason to use it:

- **One artifact.** Anything the builders can express is representable on the
  canvas. There are no code-only features, so a colleague can open your flow in
  the studio and understand it.
- **Deterministic.** The same source and the same installed node manifests
  produce byte-identical YAML, so `tamtree compile && git diff --exit-code dist/`
  is a real CI gate and compiled artifacts diff cleanly in review.
- **Local-only.** Your authoring code runs on your machine or in CI and nowhere
  else. No Tamtree service ever imports it; the only thing crossing the API is
  compiled YAML. That is what lets gates, secret scanning and package review
  analyse a static artifact rather than run your code.

## When you'd use it

- The flow is **generated** — twelve near-identical branches, one per region,
  built in a loop rather than by hand.
- You want flows in **code review** with types, IDE completion and a test suite.
- The flow is part of a **package** you ship, and it needs to build reproducibly
  in CI.

If you are building one flow once, the editor is faster. This pays off when
there are many, or when the flow has to be regenerated.

## Walkthrough

```sh
tamtree new crew support-crew --python
cd support-crew
uv sync
```

The scaffold compiles out of the box, and its committed `dist/` is exactly what
a fresh compile produces — so the determinism gate passes on an untouched
project:

```
support-crew/
├── pyproject.toml
├── tamtree.yaml            # the project manifest: src, dist, build targets
├── src/support_crew/
│   └── crew.py             # build() returns a Crew
├── dist/flows/             # compiled YAML — the only thing you deploy
└── tests/test_crew.py
```

`tamtree.yaml` names each build target and the callable that returns its
builder:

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

Then the loop:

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
| `Pipeline(name)` | a node-graph flow |
| `Crew(name)` | an agent-led flow; `crew.agent("agent-id")` adds the lead |
| `node(type, name=..., **params)` | one node, by manifest type name |
| `nodes.<type>(**params)` | the same thing, typed from the installed manifest |
| `flow.add(spec)` | adds a node, returns a handle |
| `a >> b` | connects `a`'s `main` output to `b` |
| `a.port("true") >> b` | connects a specific output port |
| `.compile()` | → a validated `FlowDefinition` |

`nodes.*` is generated at import time from the local registry, so a param the
manifest does not declare is an error **at author time**, in your editor, rather
than at push. `node("tamtree.thing", ...)` is the untyped escape hatch for
anything the factories cannot see.

A crew is deliberately thin — the interesting configuration lives on the Agent
resource it references, not in the flow:

```python
from tamtree_authoring import Crew

def build() -> Crew:
    crew = Crew("triage-crew")
    crew.agent("triage-lead", name="lead")
    return crew
```

That is what keeps a packaged crew portable: the flow names nothing
environment-specific, and the agent's knowledge base, MCP server and model are
slots the installer binds.

## Gotchas

- **Custom nodes must be installed before compiling.** `nodes.sentiment` resolves
  from the registry, so `pip install -e ../plugin` comes first — otherwise the
  factory does not exist.
- **Push `dist/`, never `src/`.** `tamtree push --dir dist` deploys compiled YAML
  through the normal draft → gate → publish path. The Python never leaves your
  machine.
- **Code-managed flows warn on hand-edits.** A push from a code project stamps
  the resource `managed_by: code`; editing it in the studio requires an explicit
  override, because your next `push` would overwrite it. The repo is the source
  of truth — the Terraform discipline.
- **`tamtree pull` returns YAML, never Python.** Round-tripping through the
  studio is a one-way trip out of your codebase.
- **Compilation is pinned to what you compiled against.** The artifact records
  each node's `type_version`; `tamtree validate --against` checks those pins
  before you push, which is how "compiles here, unknown node version there"
  becomes a lint error instead of a deploy failure.

## See also

- **[Testing your work](testing.md)** — `run_flow` executes a compiled flow, or a
  builder, with no stack at all.
- **[Config as code](../connect/config-as-code.md)** — the YAML-first alternative, and where
  `push` sends the output.
- **[Node types](../../reference/node-types.md)** — every type name and parameter
  `nodes.*` can offer you.
