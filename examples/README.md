# Example flows — the golden-file corpus

Each `*.flow.json` is a canonical `FlowDefinition` (§17.10) runnable as-is:

```sh
uv run tamtree run examples/set-expressions.flow.json   # needs `make infra`
```

The same files are the engine's **golden-file corpus** (§13, P1.9): CI runs
every flow end-to-end and asserts each node's output against the committed
`*.golden.json`. After an intentional behavior change, regenerate with:

```sh
UPDATE_GOLDENS=1 uv run pytest packages/nodes/tests/test_goldens.py
```

`kernel-smoke.flow.json` doubles as the §20.1 `tamtree-kernel-smoke` release
gate (`make kernel-smoke`): the API and a worker boot with **zero plugins**
and the flow must still run through the bare kernel.

At P9.4 each example grows into a full template package (§17.9); the flow
definitions stay in this format.
