# MCP (client & server)

Tamtree speaks the [Model Context Protocol](https://modelcontextprotocol.io) in
both directions.

## As an MCP client — use external tools in your agents

Register an external MCP server by URL; its tools appear in the agent tool
picker and can be attached to any agent. Registration is a controlled action,
and Tamtree watches for **rug-pulls** (a server silently changing a tool's
schema/behavior after approval, SEC-F4) — a changed tool must be re-approved
before it runs again.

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
carry scopes; calling a flow-as-tool needs the `run:flow` scope. See the
[API reference](api-reference.md).

!!! note
    Each call runs the flow as a normal run — it goes through the same
    concurrency quota, budget kill-switch, and audit trail as any other trigger.
