# ADR 0027 — Access is decided from permissions; a policy supplies grants and the core evaluates them

**Status** Accepted (amended by [ADR 0028](0028-project-scoped-access.md)) · **Decided** 2026-11-16 · **Accepted** 2026-11-16 (merged to `main` as `7f41d0ac`)

*Planned in the `2026-11-16-acl-framework` planning subproject (rulings R1, R2, R5, R6 of its core plan). Citations
are pinned to `7f41d0ac`, the merge commit.*

---

## Context

Before this change, access was decided from the member's role in about a dozen ways. The studio route matrix
compared roles on a viewer < editor < admin < owner ladder (`role_at_least`). Handlers checked roles themselves
(`require_role`, `_require_role`, `ctx.role not in _ADMIN_ROLES`, `actor_is_admin`). API keys were checked against
scope lists, with `admin` as a wildcard tested at four places and a separate table of the lowest role allowed to
hold each scope. The studio compared the session role to role names in 26 places.

That was enough for four fixed roles. It does not support what the enterprise edition sells: custom roles,
per-project grants, groups and identity-provider mapping. Every one of those would have meant changing each
place that compares roles, and any one place left unchanged would silently keep the old rule.

## Decision

1. **One vocabulary.** Every access decision is about a **permission** from one catalogue: 34 names in the core,
   `packages/server/tamtree_server/permissions.py:82 @ 7f41d0ac`. The 14 `/v1` API-key scopes keep their names. The
   four fixed roles are nested permission sets; the role `none` holds none. A trusted extension adds names with
   `register_permissions` (`permissions.py:394`) and route rows with `register_routes`
   (`packages/server/tamtree_server/authz.py:706 @ 7f41d0ac`). Both are closed by `freeze()`, which `create_app`
   calls before plugins load.

2. **The policy supplies grants; the core evaluates them (R1).** The `AuthorizationPolicy` hook has a single
   method, `grants(workspace_id, user_id, role) -> Grants`, plus a `resource_scoped` flag
   (`packages/kernel/tamtree_kernel/hooks.py:62`, `:79 @ 7f41d0ac`). Only the core turns grants into a yes or no:
   `Authz` (`authz.py:885`), and route enforcement (`enforce`, `authz.py:739`) for both `/api` and `/v1`. A policy
   cannot return a decision or a list filter of its own, so a policy bug cannot open access by answering a
   question the core should have asked. The core default, `RoleTablePolicy` (`authz.py:784`), returns the role's
   set and does no I/O.

3. **Permissions have a kind (R2).** Each permission is `workspace` or `project`. A grant on a project confers only
   project-kind permissions. The core drops a workspace-kind name found in a project set, and drops unknown
   names, before evaluating (`_sanitize`, `authz.py:816`). So a project-only member can still read the shared
   agents and models a flow needs, and a project grant can never reach workspace administration.

4. **A key's grants are its creator's, narrowed (R5).** The core computes a key's grants from its creator's
   *current* grants and the scopes it declares (`key_grants`, `packages/server/tamtree_server/key_scopes.py:30
   @ 7f41d0ac`). `admin` on a key means "everything my creator holds" and is the only wildcard. Demoting the
   creator shrinks the key. A legacy key with no creator is not narrowed.

5. **Failure answers are fixed (R6).** A target the principal cannot read answers 404, so its existence does not
   leak. A target they can read but not act on answers 403, naming the permission (`Authz.require`,
   `authz.py:950`). A policy that raises, or returns something other than `Grants`, fails the request with
   `503 authz_unavailable` (`resolve_grants`, `authz.py:832`). The core never falls back to a wider or narrower
   answer.

6. **Nothing else decides.** Outside `permissions.py`, `authz.py` and `key_scopes.py`, no code decides from
   `ctx.role` or `ctx.scopes`. `test_no_role_decisions.py` enforces this against an allow-list that gives a
   reason for each entry. The studio decides from the `permissions` list in the session (`build_me`,
   `packages/server/tamtree_server/auth.py:734 @ 7f41d0ac`) through `useCan`, and an eslint rule refuses
   comparisons of a role to a role name.

## Consequences

- With the core's policy, behaviour is unchanged. A golden snapshot of the old matrix, frozen at the branch
  point, is compared with the new table for every route and role (`test_authz_snapshot.py`). The in-handler rules
  have characterization tests written against the old code that pass unchanged (`test_authz_inhandler_parity.py`).
  Only the wording of 403 messages changed.
- Enforcing routes costs a set lookup and no query, because `RoleTablePolicy.resource_scoped` is false.
- The enterprise edition plugs in by registering one hook and adding catalogue names and route rows. It changes
  nothing else in the core. Per-project enforcement (phase 2: the project of each resource, list filtering,
  body-target checks) is core code, tested in the core. Until it lands, a policy with `resource_scoped = True` is
  refused at the route gate rather than allowed without target checks.
- `WorkspaceContext` is unchanged and plugins cannot register the hook, so `CONTRACTS_VERSION` is not affected.
  The hook belongs to the internal core/enterprise contract.
- An extension that registers a permission without `min_role` gives it to no fixed role: only a custom role can
  hold it.

## Alternatives considered

- **A policy that answers `authorize(principal, action, resource)` and `list_scope(...)`.** This was the first
  draft. Every enterprise policy would reimplement evaluation, and a policy that failed open would leak. Rejected
  for R1.
- **Keep roles and add more of them.** Every new role would need every comparison site changed, and custom roles
  would still be impossible.
- **A general policy engine (OPA, Cedar) in the core.** More expressive than the fixed roles need, and a second
  language for contributors. The grants shape leaves room for an enterprise policy to use one behind the hook.
