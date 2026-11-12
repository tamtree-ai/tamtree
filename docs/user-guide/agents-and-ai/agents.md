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

1. Open **Agents** in the left menu and click **New agent**.
2. Fill in the sections below. Only a name is required.
3. Click **Create agent**.

| Section | What to set |
|---|---|
| Model | The model the agent thinks with. Leave it on *Workspace default*, pick a profile, or choose **＋ New model profile…** to add one. |
| Instructions (System Prompt) | The agent's *Name* and its instructions: what it reads before every reply. Describe its job, how it should work, and what it must not do. |
| Built-in tools | Tools that come with Tamtree and need nothing connected: *Read web pages*, *Search the web*, *Check the date and time*, *Send HTTP requests* and *Run code*. Turn each on or off with its switch. A new agent starts with *Read web pages* and *Check the date and time* on. See [Built-in tools](tools-and-mcp.md#built-in-tools). |
| Tools | What the agent is allowed to do. Click **Add tool**. With no tools, the agent can only read and write text. Each tool has a switch, *Let this agent use {tool} without asking*. It starts off, and while it is off every call waits for a person to approve it. Tools come from [MCP servers](tools-and-mcp.md) your admin connected, or are built in. |
| Skills | Written know-how it follows. Click **Add skill**. The agent keeps the version of the skill you attached. To use a newer version, remove the skill and add it again; see [Skills](skills.md). |
| Knowledge | Documents it can search before answering. Click **Add knowledge**; see [Knowledge bases](knowledge-bases.md). |
| Voice & rules | *Persona — how it sounds*: *Its own voice*, or a [persona](personas-and-policies.md). *Always applied* lists the mandatory trust rules, which every agent follows. *Optional policies* holds the extra rules you add with **Add policy**. | <!-- docs-lint: quote -->
| Advanced settings | *How much this agent remembers*, from *No memory* through *This conversation only* and *Summary + long-term* to *Full long-term memory*, which keeps [facts about the people it talks to](../../get-started/key-ideas.md#memory) between conversations. And *Let it create helpers on the fly*. |

Only approved tools appear in the tool picker. A workspace admin approves tools from [MCP servers](tools-and-mcp.md) and the built-in ones. Only skills that passed their safety check can be attached.

In each picker, type a name to search, or browse. Tools are grouped by MCP server. To attach all of a server's tools at once, tick the box on the server's heading; Tamtree shows you the server's tools before it attaches them.

## Versions

Each time you save a change to the agent's instructions, model or anything it uses, Tamtree saves a new version. Old versions never change. Changing only the name or description does not make a version, because nothing that runs reads them.

The agent's page shows its current version (such as `v4`) and a *Version history* card with the latest versions and what changed in each; **Show all** lists every version. Open a version to see its full setup.

**Restore this version** saves that version's setup as a new version; nothing is deleted. Tamtree checks that everything that version used can still be attached. If a tool or knowledge base was removed or suspended since, or a skill was [quarantined](skills.md#how-a-skill-gets-to-an-agent), restoring fails and the message names the missing item.

## Where agents are used

### The pattern in a crew

Every agent in a crew, the lead and each member, is an agent from this page. Pick one, or create one where you need it: every agent list in the crew editor ends with **＋ New agent…**, which opens the new agent's page in a new tab, and **Add member** offers **New agent**, which asks for a name, a description and instructions and adds a member based on it. To change an agent for one crew only, use *Override* on its panel, described below. The crew keeps those changes; the agent stays as it is.

A crew can't be published until the lead and every member are based on an agent. The editor marks each one that isn't, and **Publish** names it.

In a crew, an agent is the lead or a member, and can do everything: call tools in a loop, hand work to members, remember, search knowledge and stop to ask a person. In the crew editor, **Add member** adds one. The lead and each member are *Based on* an agent. Their panels show the same cards: instructions, model, built-in tools, tools, skills, and voice & rules. Under *Based on*, choose **Use base** to run the agent as it is, read-only, so this crew gets the agent's updates; or **Override** to change it section by section. Under Override, each card has its own *Use base* / *Override* switch: overriding a card starts from the agent's value, and the change applies in this crew only, leaving the agent itself as it is. If the agent later changes a card you overrode, the card says so and offers to compare, go back to the agent's, or keep yours. Going back to *Use base* for the whole agent discards the crew's changes, after asking. Policies you add here are added to the agent's, never instead of them. To change the agent everywhere it's used, use the pencil beside *Based on*, which opens the agent's page in a new tab. A published workflow keeps running the agent version it was published with: saving the agent changes every draft and *Try it* straight away, and a live workflow when you next publish it. Until then, the editor says the agent has a newer version and counts it as a change to publish.

In a pipeline, the Agent step makes one call and gets one reply. The agent's instructions, persona, policies, skills and model shape that call. Leave the step's *Input* empty and it works on whatever the step before it handed over, for example to summarise it and pass the summary on. Fill in its **Answer shape** when the next step needs fields rather than a paragraph; see [Crew as a step](../workflows/workflows-together.md#crew-as-a-step). The Agent step has no tools, memory, conversation history or approvals yet. Use a crew when the job needs any of those.

To have an agent answer customers, make it the lead of a crew and put the crew behind a [chat widget](../workspace/widget.md) or a chat trigger.

## Who uses this agent

The top of the agent's page shows how many workflows use it, such as *Used by 2 workflows · edits apply everywhere*, and lists them. The count only includes published workflows. A draft that uses the agent is not counted.

To delete an agent, open the **…** menu and choose **Delete**. If workflows still use it, you must type its name to confirm, and Tamtree lists the workflows that will no longer find it.

**Duplicate** creates a new agent called *Copy of {name}* from the form as it is now, including changes you have not saved. It does not change the original, and does not copy its version history.

To keep an agent at the top of the list, pin it from its card or row menu. Pins are kept in your browser only; they are not shared with your other devices or your teammates.

## Next

- [Skills](skills.md), [Knowledge bases](knowledge-bases.md) and [Tools and MCP servers](tools-and-mcp.md) cover what you can give an agent.
- [Personas and trust rules](personas-and-policies.md) covers voice and rules.
- Developers can manage agents over the API: `GET/POST /api/agents`, `GET/PATCH/DELETE /api/agents/{id}`, `GET /api/agents/{id}/versions[/{version}]`, `GET /api/agents/{id}/usage` and `GET /api/agents/{id}/insights`. See [API](../../developer-guide/connect/api.md).
