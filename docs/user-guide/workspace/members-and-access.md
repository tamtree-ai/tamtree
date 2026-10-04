# Workspaces and access

*For: Builders and Core · Assumes: you are integrating with, or reasoning about,
who is allowed to do what.*

## What it is

A **workspace** is the tenancy boundary. Every flow, agent, run, credential and
byte of knowledge belongs to exactly one, and nothing crosses. A **user** is a
person; a **member** is that person's role in one workspace. The same person can
be an owner in one workspace and a viewer in another.

Two enforcement layers sit under that, and they are independent on purpose:

| Layer | Stops | Where |
|---|---|---|
| **RBAC** | a member doing something above their role | one central route × role matrix |
| **RLS** | any query reaching another workspace's rows | Postgres row-level security |

RBAC is about permission; RLS is about isolation. A bug in the first is a
privilege escalation inside one tenant. A bug in the second would be a
cross-tenant leak — which is why the app never connects as a superuser in
production, and boot refuses to start if the runtime role turns out to have
`BYPASSRLS`.

## The four roles

`viewer < editor < admin < owner`, each strictly containing the one before it.

| Role | Can |
|---|---|
| **viewer** | read everything — content, run traces, config listings. Credential listings are already redacted, so this is safe. |
| **editor** | build and ship: flows, agents, skills, personas, knowledge bases, evals and proposals; test-run; publish and activate; credentials and OAuth; crew conversations. |
| **admin** | configure the workspace: models, routing, guardrails, budgets, plugins, MCP servers, eval judge config, GDPR erase, members, API keys, audit, workspace settings. |
| **owner** | destructive workspace operations, managing other admins and owners, and instance-wide declarations. |

Two rules the matrix cannot express, enforced in the handlers:

- **Only an owner grants or revokes `admin`/`owner`** — including by invite. An
  admin cannot mint an owner invite.
- **The last owner can neither be demoted nor removed.** There is always someone
  who can let people back in.

!!! note "Publishing is not gated by role alone"
    An editor can publish, because the promotion gate is the real safety net: a
    publish is blocked unless every attached eval suite passes its threshold.
    Role and gate are separate controls, and the gate is the one that knows
    whether the change is *good*.

## How enforcement works

Every `/api` route is classified in **one central matrix** by the minimum role
that may call it, and a single dependency enforces it at app assembly. Three
properties follow, and they are worth relying on:

- **Default deny.** A route with no matrix entry is refused outright, not
  allowed.
- **The matrix and the mounted surface are asserted in exact bijection.** Adding
  a route without classifying it fails CI, not code review.
- **Handler rules layer on top and are stricter, never looser.** Mandatory
  policy mutations, for example, require owner/admin plus an audit record even
  though the route's matrix minimum is `editor`.

## Sessions, invites and revocation

- A member's session JWT **carries their role**. A role change or a removal
  bumps the user's token version, which revokes every live session of that user
  — the next request forces a fresh login under the new role. Role changes are
  not eventually-consistent.
- **Invites are single-use, expiring tokens** (`tti_…`), redeemed at register or
  login. The plaintext link is returned exactly once; there is no "show me that
  invite again".
- **API keys are separate from membership.** A key carries scopes
  (`run:flow`, `read:runs`, `write:flows`, `read:usage`, `read:assets`,
  `read:apps`, `publish:app`, `admin`), not a role, and is bound to a workspace.
  See [API reference](../../developer-guide/connect/api.md#authentication).

## The endpoints

| Endpoint | Purpose |
|---|---|
| `GET`/`PATCH`/`POST`/`DELETE /api/workspaces` | read, update, create, delete a workspace |
| `POST /api/workspaces/leave` | leave one |
| `GET`/`POST` `/api/workspaces/members`, `PATCH`/`DELETE` `/api/workspaces/members/{user_id}` | list, add, re-role, remove |
| `GET`/`POST` `/api/workspaces/invites`, `DELETE /api/workspaces/invites/{id}` | mint, list and revoke invite links |
| `GET /api/audit` | the audit read surface |

These live on `/api/*` — the studio surface — so they are session-authenticated
and versioned with the app. There is no `/v1` equivalent today; workspace
administration is deliberately not part of the integration contract.

## Gotchas

- **Workspace creation can be turned off.** `TAMTREE_ALLOW_WORKSPACE_CREATE`
  defaults to on for self-hosted installs and is flipped off on a metered
  deployment. Do not assume a member can make themselves a new workspace.
- **Deleting a workspace is an owner action and it is destructive.** There is no
  soft-delete to fall back on.
- **A viewer can read run traces.** If runs carry sensitive payloads, the role
  boundary is not the control you want — the object store and redaction are.
- **RLS is enforced by connecting as a non-owner role.** In development a single
  superuser connection makes RLS inert, which is exactly why the production boot
  guard exists. If you are testing isolation, test it against a real runtime
  role.

## See also

- **[API reference](../../developer-guide/connect/api.md)** — scopes, and the `/v1` vs `/api` boundary.
- **[End users and privacy](../../developer-guide/embed/end-users-and-privacy.md)** — the *other* kind of
  identity, and how to erase one.
- **[Architecture](../../architecture.md)** — the tenancy model and the RLS
  invariant in full.
