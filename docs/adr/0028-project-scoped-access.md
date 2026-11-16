# ADR 0028 — Flows and runs belong to projects; the core checks a partial holder on every target, listing and body

**Status** Accepted · **Decided** 2026-11-16 · **Accepted** 2026-11-16 (merged to `main` as `725e0aa3`) · **Amends** [ADR 0027](0027-authorization-grants.md) (the phase 2 consequence: a `resource_scoped` policy is no longer refused at the route gate)

*Planned in the `2026-11-16-acl-framework` planning subproject (rulings R4 and R8 of its core plan, decisions AD2,
AD6 and AD8). Citations are pinned to `725e0aa3`, the merge commit.*

---

## Context

ADR 0027 moved every access decision onto one permission catalogue and let a policy hand the core a user's grants,
including grants on single projects. It stopped short of enforcing those grants. A policy with
`resource_scoped = True` was refused at the route gate, because the core could not yet tell which project a
resource belongs to, filter a listing, or check a target named in a request body.

Phase 2 had to settle four things: which resources belong to a project and which stay shared, how a resource
finds its project, what a member who holds a permission on some projects only (a *partial holder*) gets on a
route with no resource in its path, and what such a member's workspace role is.

## Decision

1. **Flows and runs are project resources; agents, credentials and knowledge stay shared (AD2).** A resource type
   that hangs off a flow or a run (versions, drafts, test cases, suites, triggers, widgets, conversations, change
   proposals) inherits its project. `RESOURCE_TYPES` lists 31 types, 12 of them project-bearing, and `PATH_PARAMS`
   maps each of the 52 path parameters to one
   (`packages/server/tamtree_server/authz.py:1184`, `:865 @ 725e0aa3`). An asset belongs to the project of any run
   linked to it.

2. **A folder tree lives in one project (R4).** A flow's project is its folder's project. There is no
   `flows.project_id` column. A folder under a parent takes the parent's project, and a body naming a different
   one is 422. Moving a folder, or changing a root's project, rewrites the subtree in the same transaction
   (`_set_descendant_projects`, `packages/server/tamtree_server/organization_api.py:258 @ 725e0aa3`).

3. **The project is AD6's unit of grant, and `none` is a role (AD8).** A member who should reach only some projects
   has the workspace role `none`, which holds no permission, and receives project grants from the policy. The
   member route accepts `none` only when the policy is `resource_scoped`. Invites keep the four fixed roles.
   Migration `1794900000_membership_role_none` adds the value.

4. **Every route is classified for a partial holder.** A route whose path names a project-bearing resource is
   checked on that target: unreadable is 404, readable but not permitted is 403 (ADR 0027, R6). A route with no
   such parameter carries `Rule.partial` (`authz.py:89 @ 725e0aa3`): `deny` (the default), `shared` (the route
   touches shared resources only) or `handler` (the handler limits it). The `WIDE_ROUTES`, `SHARED_ROUTES` and
   `HANDLER_ROUTES` sets (`authz.py:745`, `:767`, `:809`) are the only way a route leaves `deny`, so an
   unclassified route stays refused.

5. **Listings are filtered in SQL, and body targets are checked (R8).** `folder_filter`, `flow_filter` and
   `project_filter` (`authz.py:1316`–`:1335 @ 725e0aa3`) return `TRUE` under the role table, so a workspace-wide
   holder's queries are unchanged. A request body that names a flow, folder or run (flow create, organizing,
   widgets, conversations, change proposals, suite runs) is checked like a path target. Creating a flow takes an
   optional `folder_id`, which a partial holder must supply.

6. **A flow may not call a flow its author cannot read (Q4).** `check_flow_references`
   (`packages/server/tamtree_server/flow_refs.py:87 @ 725e0aa3`), which also follows agents' flow-backed tools,
   runs on draft save (`/api`, `/v1`, MCP), publish, rollback and draft test runs.

7. **The studio asks before it shows.** `POST /api/authz/check` answers up to 200 permission and resource pairs
   in one batched query per type (`packages/server/tamtree_server/authz_api.py:113 @ 725e0aa3`). The studio's
   `useCan(permission, resource)` uses it only when the session is `resource_scoped`.

## Consequences

- Under `RoleTablePolicy`, behaviour is unchanged: every grant is workspace-wide, the filters are `TRUE`, and the
  route snapshot test still passes. `test_authz_project_isolation.py` fills every route that has a project-bearing
  parameter with another project's ids, and checks that listings never show that project's rows.
- **Accepted from AD2:** a workspace-wide holder of `write:agents` or `write:credentials` can change a shared agent
  or credential that another project's flow depends on. A project-only member cannot.
- **Limits of this release:**
  - MCP tools need their permission workspace-wide (`_has`, `packages/server/tamtree_server/mcp/server.py:79
    @ 725e0aa3`), because a tool calls a `/v1` handler past the route gate. Per-project MCP access is not offered.
  - Assets (`/api/assets*`, `/v1/assets`), `POST /v1/flows` and `POST /v1/templates/install` are refused to
    partial holders.
  - A run of a published version relies on the reference check made at publish, as triggers do.
  - The isolation sweep does not cover `/v1` with a project-only member's own key.
  - The route snapshot fixture is not regenerated. `ADDED_AFTER_BASELINE` in `test_authz_snapshot.py` names the
    routes added since.
- ADR 0027's statement that a `resource_scoped` policy is refused at the route gate no longer holds; the rest of
  0027 stands.

## Alternatives considered

- **A `project_id` column on flows.** It is simpler to filter on, but a flow and its folder could then disagree,
  and every move would have to update both. R4 keeps one source.
- **Project-scoped agents and credentials.** Closer isolation, but every shared agent would need copying per
  project, and a flow in one project could not use a credential set up once. Rejected in AD2.
- **Allow unclassified routes for partial holders and filter later.** It opens every listing that has not been
  filtered yet. Refusing by default means a missed route fails closed.
