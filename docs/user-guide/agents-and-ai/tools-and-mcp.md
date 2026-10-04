# MCP (client & server)

Tamtree speaks the [Model Context Protocol](https://modelcontextprotocol.io) in
both directions.

## As an MCP client — use external tools in your agents

Register an external MCP server by URL; its tools are synced into the workspace,
appear in the agent tool picker, and can be attached to any agent. **The server
is the record** — it has its own detail page listing its tools, their review
state, and its credential.

### Reviewing tools

Registration is a controlled action. Every tool carries a `review_status` —
`pending_review`, `approved`, or `suspended` — and only **approved** tools can be
attached to an agent or test-run. Tamtree watches for **rug-pulls** (a server
silently changing a tool's schema or behaviour after approval): a changed tool
returns to review and cannot run until it is approved again.

Reviewing is meant to be cheap, not skipped:

- A server's tools can be reviewed in **bulk** where the server declares them
  read-only, in one action, rather than one at a time.
- MCP's own annotations (`readOnlyHint` and friends) are **captured at sync and
  never trusted**. They sort and pre-select a human's review; they never
  auto-downgrade a tool's `side_effecting` flag on their own.

### Approvals per tool

Attaching a tool to an agent does not mean the agent may call it unattended. Each
attachment carries **`allow_autonomous`**, off by default: a call pauses for
human approval unless you switch "run without asking" on for that agent's use of
that tool. The switch lives on the agent page, next to the tool.

### Credentials

A server that expects auth is linked to a credential. If that credential is
deleted or rotated, you can **relink** the server to another one without losing
its synced tools or their review state — the tools are keyed to the server, not
to the credential.

## As an MCP server — publish your flows as tools

Published flows are exposed as MCP tools at:

```
POST /v1/mcp
```

An MCP client (Claude Desktop, an IDE, another agent) that authenticates with a
Tamtree API key can list and call your published flows as tools. The endpoint is
a standard MCP server over the `/v1` surface.

## Authentication

`/v1/mcp` uses the same API-key auth as the rest of `/v1`:

```
Authorization: Bearer ttk_<workspace>_<secret>
```

Mint a key in the studio (**Settings → API keys**) or via `POST /api/keys`. Keys
carry scopes; listing and calling flows-as-tools both need the `run:flow` scope
(or `admin`). A key without it sees an empty tool list, and a call returns an
MCP error rather than ending the session. The key's rate limit, daily quota and
concurrency cap apply exactly as on the rest of `/v1`, with the same `429`
response. See the [API reference](../../developer-guide/connect/api.md).

!!! note
    Each call runs the flow as a normal run — it goes through the same
    concurrency quota, budget kill-switch, and audit trail as any other trigger.

## Building an MCP tool server

`tamtree new tool <name> --mcp` scaffolds a working MCP server project — a typed
sample tool, a pytest skeleton, and a debugger launch config. This is the
supported path for custom tools on a hosted instance, because the server is your
process rather than code loaded into a shared one; see
[Cloud extensibility](../../developer-guide/package/what-runs-where.md).
