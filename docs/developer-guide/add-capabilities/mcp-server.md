# Your workflows as MCP tools

Let an outside MCP client, such as Claude Desktop, an IDE or another agent, list your published workflows and run them as tools. You can also build an MCP tool server of your own for your agents to use.

!!! info "Before you start"
    For developers. You need a Tamtree API key with the `run:flow` scope; [API](../connect/api.md) shows how to make one. To use outside tools in your own agents instead, see [Tools and MCP servers](../../user-guide/agents-and-ai/tools-and-mcp.md). Takes about 10 minutes.

## What it is

Tamtree speaks the [Model Context Protocol](https://modelcontextprotocol.io) in both directions. In the app, agents use tools from outside MCP servers. In the other direction, Tamtree is itself an MCP server: every published workflow is a tool that an MCP client can list and call.

```mermaid
flowchart LR
    C["MCP client<br/>(Claude Desktop, IDE, agent)"] -- "POST /v1/mcp<br/>Bearer API key" --> T["Tamtree"]
    T -- "lists published workflows as tools" --> C
    T -- "a call starts a normal run" --> R["Run"]
```

## Connect a client

The server address is:

```
POST /v1/mcp
```

It is a standard MCP server on the `/v1` API, and uses the same API keys as the rest of `/v1`:

```
Authorization: Bearer ttk_<workspace>_<secret>
```

1. Make a key in the app under **Settings → API keys**, or with `POST /api/keys`.
2. Give it the `run:flow` scope, or `admin`. Listing and calling workflows both need one of them. A key without it sees an empty tool list, and a call returns an MCP error without ending the session.
3. Point your MCP client at `/v1/mcp` on your Tamtree address, with the key as a bearer token.

The key's rate limit, daily quota and limit on calls at the same time apply exactly as on the rest of `/v1`, with the same `429` answer when exceeded.

Each call starts the workflow as a normal run. It counts against the same limit on runs at the same time and the same budget as any other trigger, and it appears in the audit log.

## Build your own MCP tool server

```sh
tamtree new tool <name> --mcp
```

This creates a working MCP server project: a sample tool with typed inputs, a pytest skeleton, and a debugger launch setup. Run it anywhere your Tamtree can reach, then connect it in the app as an MCP server; see [Tools and MCP servers](../../user-guide/agents-and-ai/tools-and-mcp.md).

On a hosted instance, this is the supported way to give agents custom tools, because the server is your own process and no code is loaded into a shared one. [What runs where](../package/what-runs-where.md) explains why.

## Next

- [API](../connect/api.md) covers keys, scopes and limits.
- [Custom tools](custom-tools.md) compares MCP servers with tools that run inside Tamtree.
