# Custom tools

Give agents a new tool, such as looking up an order in your own system, by writing an MCP server or, on a self-hosted instance, a plugin.

!!! info "Before you start"
    For developers. You need Python and an agent you want to give a new ability. Takes about 20 minutes.

## What it is

A [tool](../../get-started/key-ideas.md#tool) is something an agent can call. There are two ways to add one, and the choice is mostly about where your code runs:

| | MCP server | In-process tool |
|---|---|---|
| Where your code runs | in its own process, which you host | inside the Tamtree worker |
| Language | anything that speaks MCP | Python |
| Works on a hosted instance | yes | self-hosted only |
| Debugging | a normal process; breakpoints work | inside the worker |
| Starting point | `tamtree new tool --mcp` | `tamtree new plugin --family tools` |

Start with MCP. It is the supported way on a hosted instance, and the code stays yours to run and debug. An MCP tool is not second best: it appears in the agent tool picker next to the built-in tools, and follows the same approval rules.

```mermaid
flowchart LR
    A["Agent"] -- "calls lookup_order" --> T["Tamtree"]
    T -- "MCP" --> S["Your MCP server<br/>(your process)"]
    S --> Y["Your order system"]
```

## When to use it

- Your agents need to read or update an internal system, such as a CRM, a ticketing system or an inventory service.
- A calculation or lookup does not belong in a prompt.
- You want several agents to use the same ability without copying it.

If you want a step in a pipeline, not something an agent decides to call, write a step instead; see [Writing nodes and tools](nodes-and-tools.md).

## Build an MCP tool server

```sh
tamtree new tool orders-mcp --mcp
cd orders-mcp
uv sync
uv run pytest          # the scaffold's own tests pass out of the box
```

You get a working project, not an outline:

```
orders-mcp/
├── pyproject.toml
├── README.md
├── src/orders_mcp/
│   ├── tools.py          # your logic, as ordinary typed functions
│   └── server.py         # a thin MCP adapter over tools.py
├── tests/
│   ├── test_tools.py     # unit tests, no protocol involved
│   └── test_server.py    # the server lists its tool over stdio
└── .vscode/launch.json   # F5 runs the server under the debugger
```

The important part is the split between `tools.py` and `server.py`. Your logic lives in plain functions:

```python
from dataclasses import dataclass

@dataclass
class Order:
    id: str
    status: str
    total: float

def lookup_order(order_id: str) -> Order:
    """Look up one order by id."""
    ...
```

`server.py` only makes those functions available over MCP. You test and debug your tool as ordinary Python, and never need to run the protocol to know the logic is right.

### Connect it

Run the server where Tamtree can reach it, then connect it in the workspace by its address. Its tools load and wait for review; see [Tools and MCP servers](../../user-guide/agents-and-ai/tools-and-mcp.md) for how review, server descriptions and *run without asking* work.

For a tool that ships inside a package, declare it as a `requires.mcp` slot instead of naming an address. The person installing the package connects the slot to their own server; see [Template packages](../package/templates.md).

## In-process tools

On a self-hosted instance, when the tool really must run inside the worker, for example because it needs a shared connection pool or a second process adds too much delay, create a code plugin instead:

```sh
tamtree new plugin acme-tools --family tools
```

This is a [code plugin](../package/plugins.md): a manifest, an entry point, and contract tests you run with `tamtree plugin test`. An operator installs it into the image; a user cannot add it to a workspace. That is why it only works on self-hosted instances; see [What runs where](../package/what-runs-where.md).

## Things to know

- Tools that change things wait for approval. When a call comes from someone untrusted, such as a widget visitor, a tool that changes something pauses the run until a person approves it, unless that agent's use of the tool is set to run without asking. Design for the pause; see [Stopping to ask a person](../../user-guide/runs/approvals.md).
- A changed tool must be reviewed again. If your server changes a tool's schema after it was approved, Tamtree sends it back to review and it cannot run until someone approves it again. Add a new version of a tool instead of changing it in place.
- Declare what your tool reaches. Outgoing traffic from a packaged extension must be on its allowlist, so a tool that calls an undeclared address is blocked.
- Do not put addresses or keys in the code. Everything that depends on the environment is a slot, filled in at install. A packaged resource with a raw address fails validation.

## Next

- [Tools and MCP servers](../../user-guide/agents-and-ai/tools-and-mcp.md): connecting, review and credentials.
- [Writing nodes and tools](nodes-and-tools.md): the pipeline-step alternative.
- [Testing your work](../build-in-code/testing.md): `tamtree plugin test` and the contract tests.
