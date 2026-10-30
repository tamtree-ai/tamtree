# ADR 0022 — The MCP authoring surface is a facade over `/v1`

**Status** Accepted · **Decided** 2026-10-29 · **Accepted** 2026-10-30 (merged to `main` as `3d5150cb`)

*Planned in the `2026-10-29-tamtree-mcp` planning subproject. Citations are pinned to `3d5150cb`, the merge commit.*

---

## Context

`/v1/mcp` exposed one run-only tool per published flow. The goal is to let an
agent (Claude Code first) build and run workflows in one workspace, including
production, without giving it more authority than the person behind it and
without secrets passing through the model.

## Decision

1. **No authority of its own.** Every MCP tool is the in-process twin of one
   `/v1` route: it calls that route's handler with the key's context and
   declares the same scope. A parity test fails CI when a tool has no route,
   the scopes differ, or a `/v1` route has neither a tool nor a recorded
   reason in `NOT_EXPOSED`. Security review happens once, on REST.
   (`packages/server/tamtree_server/mcp/registry.py:60 @ 3d5150cb`,
   `packages/server/tests/test_mcp_authoring.py:515 @ 3d5150cb`,
   `packages/server/tests/test_mcp_authoring.py:535 @ 3d5150cb`.)
2. **A key is never more than its owner.** `api_keys.created_by` +
   `expires_at` (migration `1792800000`). Effective scopes = declared scopes
   (plus implications) ∩ what the creator's *current* role allows, resolved on
   every request; a creator with no membership resolves the key to 401
   (`packages/server/tamtree_server/key_scopes.py:75 @ 3d5150cb`,
   `packages/server/tamtree_server/auth.py:148 @ 3d5150cb`). Pre-existing keys
   are unchanged.
3. **Drafts by default.** `draft:flows` writes drafts, validates, restores and
   installs templates as drafts; it can never publish, delete or activate.
   `write:flows` keeps those and implies `draft:flows` + `read:workspace`.
4. **Secrets never via the model.** No tool takes or returns a secret.
   Credential setup returns a studio deep link
   (`/credentials/new?type=…&name=…`); the person types the secret or signs
   in. API keys are listed and revoked over MCP, minted only in the studio.
5. **No approval decisions.** `approvals_list` is read-only and no tool
   answers a gate. On StickStage that gate is the only thing before public
   posts on three platforms.
6. **Test runs are dry by default.** `POST /v1/flows/{id}/test-run` maps onto
   the studio's existing dry-run machinery: every `side_effecting` step builds
   its request and skips the call unless named in `allow_side_effects`
   (`packages/server/tamtree_server/v1_authoring.py:461 @ 3d5150cb`).
7. **Mount hardening.** `/v1/mcp` refuses `admin`-scoped keys and any browser
   `Origin` other than `TAMTREE_PUBLIC_URL`'s
   (`packages/server/tamtree_server/mcp/server.py:282 @ 3d5150cb`,
   `packages/server/tamtree_server/mcp/server.py:326 @ 3d5150cb`).

## Consequences

- One surface to secure; the REST twins also serve the CLI, generated clients
  and CI.
- Audit rows written over a key carry `surface` (`v1`|`mcp`) and the key's
  `created_by`, via a request-scoped context var read by `record_audit`
  (`packages/server/tamtree_server/audit.py:60 @ 3d5150cb`).
- URL-mode elicitation is not used: `/v1/mcp` is stateless Streamable HTTP, so
  a server-to-client request cannot be correlated with the client's answer.
  The setup link is returned as tool output.
- OAuth for remote connectors (claude.ai/Desktop) is still deferred; it
  would only replace how the principal is resolved.
- `/api/keys` is admin-only in the authz matrix, so editors cannot mint an MCP
  key yet; the mint-time role check is defence in depth until that changes.

## Alternatives rejected

A local stdio wrapper over HTTP (a second package, same missing routes);
calling studio `/api` handlers with a synthesized session (blurs the
session/key boundary); an OAuth server now (not needed for Claude Code).
