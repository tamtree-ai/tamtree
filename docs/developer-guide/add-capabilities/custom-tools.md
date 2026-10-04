# Custom tools

*For: Builders · Assumes: Python, and an agent you want to give a new
capability.*

## What it is

A **tool** is what an agent calls. Tamtree gives you two ways to add one, and
which you pick is mostly a question of where the code runs:

| | MCP server | In-process tool |
|---|---|---|
| Where your code runs | its own process, which you host | inside the Tamtree worker |
| Language | anything that speaks MCP | Python |
| Works on a hosted instance | **yes** | self-host only |
| Debugging | a normal process — breakpoints work | inside the worker |
| Scaffold | `tamtree new tool --mcp` | `tamtree new plugin --family tools` |

**Start with MCP.** It is the supported path on a hosted instance, the code
stays yours to run and debug, and nothing about it is second-class: an MCP tool
appears in the agent tool picker beside the built-ins and goes through the same
approval rules.

## When you'd use it

- An internal system your agents need to read or update — a CRM, a ticketing
  system, an inventory service.
- A calculation or lookup that does not belong in a prompt.
- A capability you want to reuse across several agents without copying it.

If what you want is a *step in a pipeline* rather than something an agent
decides to call, you want a node instead — see
[Authoring nodes & tools](nodes-and-tools.md).

## Walkthrough — an MCP tool server

```sh
tamtree new tool orders-mcp --mcp
cd orders-mcp
uv sync
uv run pytest          # the scaffold's own tests pass out of the box
```

You get a working project, not a skeleton:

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

The split between `tools.py` and `server.py` is the important part of the
layout. Your logic lives in plain functions:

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

…and `server.py` is a thin adapter that exposes them over MCP. That means you
unit-test and debug your tool as ordinary Python, and never have to run the
protocol to know whether the logic is right.

### Registering it

Run the server, then register it in the workspace by URL. Its tools sync in and
land in **review** — see [MCP](../../user-guide/agents-and-ai/tools-and-mcp.md) for the review model, the untrusted-
annotation rule, and per-tool "run without asking".

For a tool that ships inside a package, declare it as a `requires.mcp` **slot**
rather than embedding an endpoint: the person installing binds the slot to their
own server. See [Template packages](../package/templates.md).

## In-process tools

When you are self-hosting and the tool genuinely needs to run inside the worker
— it needs a shared connection pool, or the latency of a second process is too
much — scaffold a code-tier plugin instead:

```sh
tamtree new plugin acme-tools --family tools
```

This is a [code plugin](../package/plugins.md): a manifest, an entry
point, and contract tests you run with `tamtree plugin test`. It is installed by
an operator into the image, not by a user into a workspace, which is exactly why
it is self-host-only — see [Cloud extensibility](../package/what-runs-where.md).

## Gotchas

- **Side-effecting tools park for approval.** A tool that changes something
  stops the run and waits for a person on an untrusted channel, unless that
  agent's use of it is explicitly marked "run without asking". Design for the
  pause rather than being surprised by it — see
  [Stopping to ask a person](../../user-guide/runs/approvals.md).
- **A changed tool must be re-reviewed.** If your server alters a tool's schema
  after approval, Tamtree treats it as a rug-pull: the tool returns to review and
  will not run until approved again. Version your tools rather than mutating
  them in place.
- **Declare what your tool reaches.** Egress from a packaged extension is
  allowlisted; a tool that quietly calls a fourth-party endpoint will be blocked
  rather than silently permitted.
- **Do not embed URLs or keys.** Everything environment-specific is a slot bound
  at install time. A raw endpoint in a packaged resource fails validation.

## See also

- **[MCP (client & server)](../../user-guide/agents-and-ai/tools-and-mcp.md)** — registration, review, credentials.
- **[Authoring nodes & tools](nodes-and-tools.md)** — the pipeline-step
  alternative.
- **[Testing your work](../build-in-code/testing.md)** — `tamtree plugin test` and the contract
  suite.
