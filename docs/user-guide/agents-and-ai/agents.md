# Agents

An **agent** is a reusable, versioned configuration — instructions, a model,
a persona, guardrail policies, and the tools/skills/knowledge it can use. A
crew's lead (and any crew member) references an agent by id; editing the
agent changes every crew that uses it, the next time each one runs.

The agent page's **Instructions (System Prompt)** section is that system
prompt — what the agent reads before every reply.

![The Agents list: a stat strip (agent count, runs, average run time, spend), a search and filter toolbar, and a card grid showing each agent's tool/skill/knowledge counts](../../assets/screenshots/agents-list-light.png#only-light)
![The Agents list: a stat strip (agent count, runs, average run time, spend), a search and filter toolbar, and a card grid showing each agent's tool/skill/knowledge counts](../../assets/screenshots/agents-list-dark.png#only-dark)

## The attach model

An agent's capabilities are additive rows, not a single blob:

- **Tools** — what it's allowed to *do*. Only approved tools can be
  attached; a workspace admin approves tools registered from an
  [MCP server](tools-and-mcp.md) or built in.
- **[Skills](skills.md)** — written know-how it follows. Attaching pins the
  exact **version** of the skill — a later edit to that skill does not change
  this agent until you re-attach it, and only a skill that has passed its
  safety check can be attached at all.
- **Knowledge** — sources it can search before answering.
- **Policies** — guardrail rules. Mandatory policies always apply and
  aren't listed on the agent; advisory policies are opt-in per agent.

Each is added through a search-first picker (find by name, or browse by
source) rather than a flat checkbox list — a workspace with hundreds of
tools behind dozens of MCP servers stays searchable rather than becoming one
long list to scroll. Browsing groups tools by their MCP server; a server's
own checkbox in its group header attaches every tool it offers in one move
(a partial selection shows as indeterminate) rather than ticking each one —
a collapsed, not-yet-expanded server fetches its tool list first, so nothing
attaches sight-unseen.

### Connecting a new MCP server

The tool picker's "Connect an MCP server" link opens a form in place,
without losing your position in the picker: give it a URL and, if it
needs auth, a credential. A server with no auth (or an API key/bearer
token) syncs its tool catalog immediately; an OAuth server opens the
provider's consent screen in a new tab (never navigating your agent edit
away) and syncs once you finish signing in and click **Sync**. See
[MCP](tools-and-mcp.md) for the protocol details and the rug-pull re-approval rule.

## The agent list

Pin an agent (from its card or row menu) to keep it at the top of the list,
above every sort order — pins are stored per browser, not synced across
devices or teammates.

## Versions

Every save that changes a capability or the instructions publishes a new,
**immutable** version — `agent_versions` never rewrites a row, it only adds
one. A save that only changes the agent's name or description does *not*
publish a version: those are identity, not behavior, and nothing at runtime
reads them.

The **Version history** card on the agent page lists the last few versions
with a plain-language summary of what changed (model, persona, memory,
routing tier, or the tool/skill/knowledge counts) — "Show all" opens the
full history. Opening a version shows its full configuration, read-only.

### Restoring a version

**Restore this version** publishes a **new** version with that version's
settings — it never deletes anything, including the versions in between.
Restoring re-validates every attachment the same way a normal save does
(`attach_checks`): if a tool or knowledge base that version referenced is no
longer attachable (removed, suspended, quarantined), the restore fails with
a plain-language error rather than silently dropping it.

## Where an agent runs

Two places reference an agent, and they are not the same job:

- **A crew's lead (or member)**, in a crew workflow — the full harness: a
  loop over tools, delegation to members, memory, knowledge, and human
  input.
- **An Agent step**, in a pipeline — one call, one reply. The agent's
  instructions, persona, policies, skills and model shape the call; blank
  the step's **Input** and it summarizes whatever the previous node handed
  it. This is the "summarize the last node's output and pass it on" job that
  needs no crew of its own.

An Agent step is deliberately narrower than a crew lead: no tools yet, no
memory, no conversation history, no human-in-the-loop. Reach for a crew when
the work needs any of those.

## Where it's used

The agent header shows how many workflows currently reference it — "Used by
2 workflows · edits apply everywhere after you save" — with a popover
linking to each one. This counts a workflow's **current, published** graph
only; an unpublished draft that references the agent doesn't count, and
isn't listed. Deleting an agent that's still in use requires typing its name
to confirm, and names which workflows will fail to resolve it; deleting an
unused agent is a plain confirm.

**Duplicate** copies the form as currently edited (including any unsaved
changes) into a brand-new agent named "Copy of {name}" — it does not touch
the original, and does not copy its version history.

## API

`GET/POST /api/agents`, `GET/PATCH/DELETE /api/agents/{id}`,
`GET /api/agents/{id}/versions[/{version}]`, `GET /api/agents/{id}/usage`,
`GET /api/agents/{id}/insights`. See the [API reference](../../developer-guide/connect/api.md)
for the full request/response shapes.
