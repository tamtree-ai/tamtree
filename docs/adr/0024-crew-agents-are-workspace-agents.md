# ADR 0024 — Every agent in a crew is a workspace agent

**Status** Accepted · **Decided** 2026-11-02 · **Accepted** 2026-11-04 (merged to `main` as `7a25d449`)

*Planned in the `2026-11-02-lead-agent-authoring` planning subproject (tasks LA1–LA4, LA7–LA9; local labels D1–D12). Reverses CW3's inline crew members. Citations are pinned to `7a25d449`, the merge commit.*

---

## Context

A crew had two ways to define an agent, and users had to learn both:

- The **lead** was reference-only in practice. Migration `0015_migrate_agent_root_configs` turned every inline lead into a workspace agent, and crew-essentials (CE16–CE24) built **Based on** plus **Use base / Override** on that. But the lead's `agent_id` was not required, and publish only checked that an Agent node existed. A crew with no lead agent published and ran through a leftover inline branch.
- A **member** could be **blank**, with instructions, model, tools and the rest written on the member entry (CW3), or **based on** an agent (CW-MC 2.2, added later as an option).

A blank member had no feature a based-on member lacked: members ignore `memory_mode` and `allow_general_subagents` either way (CW10). The difference was only in how the product explains itself.

## Decision

**Every agent in a crew is a workspace agent.** The lead and every member name one with `agent_id`. Nothing in a crew is defined from scratch.

- **A crew's changes stay in the flow.** Use base / Override (CE22–CE24) is unchanged: the lead's changes live in its `overrides` record, a member's as its own keys on the entry (D7 keeps that flat shape). They go live when the workflow is published, like any other flow edit. Reusing them elsewhere is an explicit **Save as new agent**, which makes a plain agent with no link back to its base (D8). That action ships in the follow-up (LA5–LA6), not here.
- **Every producer writes agents.** The editor's agent pickers end with **＋ New agent…** (LA3). **Add member**'s **New agent** card asks for a name, a description and instructions before creating the agent, so it is never created empty (LA4, D9). The Composer writes a `new_agent` record when no listed agent fits, and the server creates the agent when the user applies the turn, through `POST /api/flows/{id}/composer/agents` (`packages/server/tamtree_server/composer_api.py:324 @ 7a25d449`) (LA7, D6/D11). Template export bundles member agents; import maps them back and converts legacy packages' inline members (LA8). The authoring builders refuse a member without `agent_id`.
- **Enforced at publish, not at save** (LA2, D2). `tamtree_engine.check_crew_agents` (`packages/engine/tamtree_engine/graph.py:933 @ 7a25d449`) runs from `stage_publish` (`packages/server/tamtree_server/publishing.py:164 @ 7a25d449`), so publish, rollback and `/v1` create-and-publish all refuse an agent-less lead (`field="agent_id"`) or member (`field="members[i]"` on the lead node) with one new code, `workflow.crew_agent_missing` (`packages/kernel/tamtree_kernel/errors.py:87 @ 7a25d449`). It is distinct from `workflow.missing_agent_root` (no Agent node at all), which needs a different fix. It is deliberately **not** part of `validate_flow`: that runs on every save, restore and test run, and would refuse saving a half-built crew. The canvas lint `crewAgentLint` (`packages/frontend/src/editor/flow-lint.ts:468 @ 7a25d449`) is an error that blocks Publish, kept apart from `crewLint` for the same reason. The lead manifest's `agent_id` is `required`.
- **Existing data is converted** (LA1, D3, D4). Migration `1793100000_migrate_blank_crew_members` (`packages/server/tamtree_server/migrations/versions/1793100000_migrate_blank_crew_members.py @ 7a25d449`) creates one agent per (flow, member), shared by the draft and the published snapshot, named *{crew} · {member}* and made unique. It writes a new active `flow_versions` row rather than mutating a snapshot (0015's rule). Draft-only differences stay on the member as overrides. Resolved persona and policy text become persona and policy rows, so a converted member ends on Use base. Legacy `tools` specs with no catalog row behind them stay on the member as overrides, because no agent can hold them.
- **Old versions come back converted** (D10). Restoring a version to the draft (`packages/server/tamtree_server/studio.py:2811 @ 7a25d449`) and rolling back (`studio.py:2325 @ 7a25d449`) both run `materialize_blank_members` (`packages/server/tamtree_server/crew_member_agents.py:229 @ 7a25d449`; the server twin of the migration, also used by template import at `packages/server/tamtree_server/template_io.py:2239 @ 7a25d449`), so a version from before the rule is publishable again in one click.

## Why not the alternatives

- **Variant agents tied to one workflow**, visible in the Agents grid but not reusable. A second kind of agent with a rule nothing technical requires, a new grid card for every small tweak, and lifecycle work on delete, duplicate and template export.
- **Agent variants with no crew overrides.** The purest model, but every per-crew tweak would need a new named agent, and it would undo CE16–CE24.
- **Keeping blank members as an option.** Two patterns for one thing, which is the confusion this decision exists to remove.

## Consequences

- **More agents in the Agents list**, one per former blank member and one per member created in a crew. The follow-up's "Used by: none" filter (LA6) makes unused ones easy to find. A Composer turn that is applied and then undone leaves its agents behind (accepted in D6).
- **Migrated names are starting labels.** *{crew} · {member}* does not follow later renames of the crew or the member.
- **The harness keeps its inline paths for now** (D12). Every crew segment, a resume included, re-reads the run's pinned definition, and the worker can't write agents to convert one at load. So the inline lead branch, the member no-`agent_id` fallbacks and the CW-MC 1.2 `tools`-dicts path stay, for runs parked on a definition from before the migration, and no run-time refusal is added. They are deleted in the follow-up once no such run can remain (D1). Until then, `'standalone'` in the editor's `member-capabilities.ts` (`packages/frontend/src/editor/member-capabilities.ts:244 @ 7a25d449`) also stays.
- **Agent delete has no server guard** for an agent a crew member references; only the agent page warns, through `/usage`. Every member now has an agent, so this matters more. It is tracked for the follow-up.
- **Contracts.** One append-only error code (`workflow.crew_agent_missing`). Additive `/v1` OpenAPI schemas `ComposerAgentsIn/Out`. No `CONTRACTS_VERSION` bump.
