# Agents

Create an agent: an AI helper with its own instructions, model and tools that any crew or workflow can reuse.

!!! info "Before you start"
    For people who set up AI in a workspace. You need a [model profile](../../get-started/key-ideas.md#model-profile), or a workspace default model. Takes about 15 minutes.

## What it is

An [agent](../../get-started/key-ideas.md#agent) is a saved setup: instructions, a model, a voice, rules to follow, and the tools, skills and knowledge it may use. Crews use agents as their lead and members, and a pipeline can use one in an Agent step. When you change an agent, every crew that uses it picks up the change on its next run.

The app lists agents on the **Agents** page.

![The Agents list: a stat strip (agent count, runs, average run time, spend), a search and filter toolbar, and a card grid showing each agent's tool/skill/knowledge counts](../../assets/screenshots/agents-list-light.png#only-light)
![The Agents list: a stat strip (agent count, runs, average run time, spend), a search and filter toolbar, and a card grid showing each agent's tool/skill/knowledge counts](../../assets/screenshots/agents-list-dark.png#only-dark)

```mermaid
flowchart LR
    I["Instructions"] --> A(("Agent"))
    M["Model"] --> A
    T["Tools"] --> A
    S["Skills"] --> A
    K["Knowledge"] --> A
    V["Voice & rules"] --> A
    A --> C["Crew lead or member"]
    A --> P["Agent step in a pipeline"]
```

## Create an agent

1. Open **Agents** and click **New agent**.
2. Fill in the sections below. Only a name is required.
3. Click **Create agent**.

| Section | What to set |
|---|---|
| Model | The model the agent thinks with. Leave it on *Workspace default*, pick a profile, or choose **＋ New model profile…** to add one. |
| Instructions (System Prompt) | The agent's *Name* and its instructions: what it reads before every reply. Describe its job, how it should work, and what it must not do. |
| Tools | What the agent is allowed to do. Click **Add tool**. With no tools, the agent can only read and write text. Each tool has a switch, *Let this agent use {tool} without asking*; while it is off, every call waits for a person to approve it. |
| Skills | Written know-how it follows. Click **Add skill**. A skill is fixed at the version you attach; see [Skills](skills.md). |
| Knowledge | Documents it can search before answering. Click **Add knowledge**; see [Knowledge bases](knowledge-bases.md). |
| Voice & rules | *How it sounds*: *Its own voice*, or a [persona](personas-and-policies.md). *Always applied* lists the mandatory trust rules, which every agent follows. *Optional policies* holds the extra rules you add with **Add policy**. |
| Advanced settings | *How much this agent remembers*: *No memory*, *This conversation only*, *Summary + long-term* or *Full long-term memory*. And *Let it create helpers on the fly*. |

Only approved tools appear in the tool picker. A workspace admin approves tools from [MCP servers](tools-and-mcp.md) and the built-in ones. Only skills that passed their safety check can be attached.

The pickers search first: type a name, or browse by where things come from. Tools are grouped by MCP server, and the box on a server's heading attaches all its tools at once. A server you have not opened yet loads its list first, so nothing is attached without you seeing it.

## Versions

Each time you save a change to the agent's instructions, model or anything it uses, Tamtree saves a new version. Old versions never change. Changing only the name or description does not make a version, because nothing that runs reads them.

The agent's page shows its current version (such as `v4`) and a *Version history* card with the latest versions and what changed in each; **Show all** lists every version. Open a version to see its full setup.

**Restore this version** saves that version's setup as a new version; nothing is deleted. Tamtree checks everything it uses again, as for a normal save. If a tool or knowledge base that version used can no longer be attached, because it was removed, suspended or quarantined, restoring fails with a message saying why, instead of quietly leaving it out.

## Where agents are used

An agent can work in two places, and they do different jobs.

In a crew, an agent is the lead or a member. It runs in full: it can call tools in a loop, hand work to members, remember, search knowledge and stop to ask a person. In the crew editor, **Add member** adds one. A member can be *Based on* an existing agent. Fields marked *Same as base* come from that agent, and anything you change applies to that member only.

In a pipeline, the Agent step makes one call and gets one reply. The agent's instructions, persona, policies, skills and model shape that call. Leave the step's *Input* empty and it works on whatever the step before it handed over, for example to summarise it and pass the summary on. The Agent step has no tools, memory, conversation history or approvals yet. Use a crew when the job needs any of those.

## Who uses this agent

The top of the agent's page shows how many workflows use it, such as *Used by 2 workflows · edits apply everywhere*, and lists them. The count only includes published workflows. A draft that uses the agent is not counted.

To delete an agent, open the **…** menu and choose **Delete**. If workflows still use it, you must type its name to confirm, and Tamtree lists the workflows that will no longer find it.

**Duplicate** creates a new agent called *Copy of {name}* from the form as it is now, including changes you have not saved. It does not change the original, and does not copy its version history.

To keep an agent at the top of the list, pin it from its card or row menu. Pins are kept in your browser only; they are not shared with your other devices or your teammates.

## Next

- [Skills](skills.md), [Knowledge bases](knowledge-bases.md) and [Tools and MCP servers](tools-and-mcp.md) cover what you can give an agent.
- [Personas and trust rules](personas-and-policies.md) covers voice and rules.
- Developers can manage agents over the API: `GET/POST /api/agents`, `GET/PATCH/DELETE /api/agents/{id}`, `GET /api/agents/{id}/versions[/{version}]`, `GET /api/agents/{id}/usage` and `GET /api/agents/{id}/insights`. See [API](../../developer-guide/connect/api.md).
