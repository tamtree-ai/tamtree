# Tools and MCP servers

Give your agents tools from an outside MCP server, review those tools before any agent uses them, and decide which calls need a person's approval.

!!! info "Before you start"
    For people who set up agents. Connecting a server and reviewing tools needs the admin [role](../../get-started/key-ideas.md#member-and-role). To let an MCP client such as Claude Code build and run your workflows, see [Tamtree as an MCP server](../../developer-guide/add-capabilities/mcp-server.md). Takes about 10 minutes.

## What it is

A [tool](../../get-started/key-ideas.md#tool) is something an agent can do besides write text. Many tools come from MCP servers: outside services that offer tools through the [Model Context Protocol](https://modelcontextprotocol.io). You connect a server once, by its address, and its tools appear in Tamtree. The app lists servers and their tools on the **Tools & MCP** page.

Each server has its own page, listing its tools, whether each one is approved, and the credential it signs in with.

```mermaid
flowchart LR
    S["MCP server"] -- "sync" --> P["Tools: pending review"]
    P -- "an admin approves" --> A["Approved"]
    A -- "attached to an agent" --> G["Agent can use it"]
    A -- "server changes the tool" --> P
```

## Built-in tools

Some tools come with Tamtree and need no server. Turn them on for an agent under *Built-in tools* on the agent's page. To change them for one crew member only, override the card in the member's panel.

| Tool | What it does | Asks a person first |
|---|---|---|
| *Read web pages* | Opens a page by its address and reads its text. | No |
| *Search the web* | Finds pages for a question. It needs a Tavily API key in the workspace: add a credential of the type *Tavily API key* under **Credentials**. Tavily's free plan covers 1,000 searches a month. | No |
| *Check the date and time* | Knows today's date and the time in any timezone. | No |
| *Send HTTP requests* | Calls any web API. It sends no stored credential. | Yes, unless you turn on *Without asking* under it |
| *Run code* | Writes and runs a short Python program, for exact sums, reshaping data or reading a file the agent saved. It is off until an admin allows it (see [Run code](#run-code)). | You choose, under *Ask first* |

A new agent starts with *Read web pages* and *Check the date and time* on. Agents created before built-in tools existed have none on until you turn them on.

A web page or search result can carry text written to mislead an agent. So once an agent has read one, every later call to a tool that changes something waits for a person to approve it, even in a test chat. The approval card says the agent read content from the web. A tool you allowed to run without asking still runs.

Reading the page can also be used to leak data without changing anything, by asking the agent to fetch an address with your data in it. So after a web read, a tool that sends data out of the workspace (a web fetch, or any tool on an MCP server) also waits for approval when the agent chose the address itself. Following a link that appeared in a page or in your message runs without asking. When a run starts from outside the workspace, such as a webhook or a form, this applies from the first message, because that message is someone else's text.

On a production Tamtree, built-in tools cannot reach private network addresses, the same rule MCP servers follow.

### Run code

*Run code* lets an agent work things out exactly instead of in its head: add up a column, reshape a CSV, parse a file. An admin must first allow it for the workspace: **Settings** › **Code security** › *Agents may run code*. Then turn it on for an agent like any built-in tool.

*Ask first* sets when a person approves the code before it runs. The approval card shows the code.

| *Ask first* | Waits for approval |
|---|---|
| *After it reads the web* (the default) | Once the agent has read a web page or search result in the run, since it may be acting on what it read. |
| *Every time* | Before every program. |
| *Never* | Never. |

On a chat or webhook run, *Run code* always asks unless it is set to *Never*.

What the code can do is fixed by Tamtree, not by the agent or its author:

- It runs on a Tamtree worker in a sandbox, never beside the agent's model keys, with no internet access, no stored credentials or secrets, and no way to install packages.
- It can import only standard Python modules for data work, such as `json`, `csv`, `math`, `statistics`, `decimal`, `datetime` and `re`.
- Each program runs for at most 30 seconds with 256 MB of memory, and an agent can run at most 20 programs before a person replies again.
- Files the agent saved can be passed in, and files the code writes to `./out/` are saved back for the agent to read.

Tamtree checks each program before running it, and refuses imports and tricks it does not allow, with a reason the agent can act on. Python cannot be made safe by checking it, though: those checks only make refusals readable. What keeps the code contained is the sandbox and the fixed limits.

Every program is recorded on the run as a *Run code* step, with the code, what it returned and how long it took, including programs that were refused. Turning *Agents may run code* off stops agents that already have *Run code* at their next program. Hosted Tamtree does not offer *Run code* yet.

## Connect a server

1. Open **Tools & MCP** and click **Connect MCP server**. You can also do this from an agent's tool picker, with **Connect an MCP server**, without leaving the agent.
2. Enter a *Name* and the *Server URL*.
3. Under *Authentication*, pick the *Method*: *None — public server*, *API key*, *Bearer token* or *OAuth 2.0 — sign in*. For a key or token, pick or add a [credential](../../get-started/key-ideas.md#credential). <!-- docs-lint: quote -->
4. Click **Connect & sync**. The server's tools load straight away. For OAuth the button is **Save & sign in**: the provider's sign-in page opens in a new tab, and once you have signed in, click **Sync** on the server's page.

## Review the tools

Every tool starts as pending review; the **Needs review** tab on **Tools & MCP** lists them. Only an approved tool can be attached to an agent or tried out. A tool can also be suspended, which stops it being used.

If a server changes a tool after you approved it, Tamtree puts the tool back to review and pauses it. The server's page says *N tools changed and need your review*, with a **Review** button, and lists them under *Changed — paused*. Agents cannot use them until an admin approves them again with **Approve changes**. This stops a server from quietly changing what an approved tool does. <!-- docs-lint: quote -->

Reviewing should be quick, not skipped:

- When a server marks tools as read-only, you can approve them all at once.
- Servers can describe their own tools, for example as read-only. Tamtree records these descriptions and uses them to sort and pre-select the review list, but never trusts them: a server's description alone never marks a tool as safe.

## Ask before a tool runs

Attaching a tool to an agent does not let the agent call it unattended. By default, each call pauses and waits for a person to approve it. To let an agent use a tool without asking, turn on the switch *Let this agent use {tool} without asking* next to that tool on the agent's page. The switch applies to that agent and that tool only. A server's page groups the tools that still ask under *Asks a person*.

## Change a server's credential

If a server's credential is deleted or replaced, link the server to another credential. Its tools and their review status stay as they are, because they belong to the server, not to the credential.

## Next

- [Agents](agents.md) shows how to attach tools to an agent.
- [Custom tools](../../developer-guide/add-capabilities/custom-tools.md) shows developers how to build a tool.
