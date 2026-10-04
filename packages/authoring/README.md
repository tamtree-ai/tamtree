# `packages/authoring` (`tamtree_authoring`)

DP-B: the code-first authoring SDK behind `tamtree compile` and
[docs/developer-guide/build-in-code/code-first.md](../../docs/developer-guide/build-in-code/code-first.md).
Typed Python builders (`Pipeline`, `Crew`, `node()`, `nodes.*`) that
`.compile()` to the canonical §17.10 `FlowDefinition` YAML — the same artifact
the visual editor saves, checked by the same single function,
`tamtree_engine.graph.validate_flow`. There is no parallel format.

Deliberately developer-time only: no Tamtree service imports it, enforced by
import-linter Rule 6. Compile happens on the author's machine (or CI); only
the compiled YAML ever crosses the API.

## The DSL

- `builders.py` — `node(type, *, name=None, credentials=None, settings=None,
  **params)` builds a `NodeSpec`. `Pipeline`/`Crew` (both `_FlowBuilder`
  subclasses) collect nodes via `.add()` and wire them with `>>`
  (`NodeRef.__rshift__`, `PortRef` for named ports like `.port("true")`).
  `Crew.agent()` / the module-level `Agent()` factory add a lead-agent node.
- `nodes.py` — `NodeNamespace`/`NodeFactory`: `nodes.<type>(...)` typed
  factories generated **live** from the installed `PluginRegistry`'s
  `NodeManifest`s (not codegen'd or committed), rejecting undeclared params
  with `TypeError` at author time — a custom node must be `pip install -e`'d
  first, since resolution happens at compile time.
- `compiler.py` — `compile_flow()`: stable slugified node ids, the engine's
  own `compute_execution_order` + `validate_flow`, byte-identical YAML for
  identical source (`to_yaml`/`to_flow_resource`).
- `project.py` — a `tamtree.yaml` project manifest of named `BuildTarget`s
  (`entrypoint` = `module:callable` returning a builder); `compile_project`/
  `write_dist` implement `tamtree compile`.
- `cli.py` / `__main__.py` — `python -m tamtree_authoring compile [path]`, the
  subprocess the user-facing `tamtree compile` CLI verb shells out to.

## Contracts

Public API, all in `__init__.py`: `Pipeline`, `Crew`, `Agent`, `node`,
`nodes`, `compile_flow`, `to_yaml`, `to_flow_resource`, `compile_project`,
`write_dist`, `AuthoringError`. No plugin entry points — this is a dev tool,
not a runtime extension.

## Depends on / depended on by

Depends on `tamtree-kernel` and `tamtree-engine` — reaching "up" to the engine is
deliberate (compiling needs the engine's own validation and ordering, not a
reimplementation of it). Depended on by
`examples/packages/support-triage-suite/workflow/`, the server's
`scaffold.py` (project scaffolding), and `packages/testkit` (`run_flow(
pipeline.compile())`).

## Start here

`builders.py` for the DSL surface, then `compiler.py` for what `.compile()`
actually does. Node ids/positions are a deterministic function of declaration
order — not layout-meaningful, the canvas re-lays-out on open — which is what
makes `tamtree compile && git diff --exit-code` a valid CI gate.
