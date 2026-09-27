# ADR 0002 — App identity: BFF now, end-user tokens later

**Status** Accepted · **Decided** 2026-09-15 · **Accepted** 2026-09-26 (merged to `main` as `fcbb7c88`)

*Planned in the `2026-09-15-engine-api` planning subproject. Code citations are pinned to
`dd0c3634`, the `main` this decision was taken against.*

---

## Context

An app on Tamtree has end users of its own — the customers using a review portal, the agents
using a triage desk. Tamtree has to decide whether it knows about them.

Three identity mechanisms exist today:

| Mechanism | Token | Who it identifies | Where |
|---|---|---|---|
| Session cookie | `tamtree_session` (HS256 JWT, 24 h, `tv` revocation) | a **studio user** | `auth.py:75-78 @ dd0c3634`, SEC-A3 |
| API key | `ttk_<workspace>_<secret>` | a **workspace**, not a person | `auth.py:95-118 @ dd0c3634`, SEC-A5 |
| Visitor token | `vt_…` (HMAC JWT, 7 d, origin re-validated per connect) | a **widget visitor** | SEC-E4, `widget_runtime.py` |

The widget already solves nearly this exact problem: a browser on someone else's origin talks
straight to `/v1/widgets/*`, holding a short-lived token minted after an origin check, mapped
to an `end_users` row that survives across sessions via a localStorage visitor id.

But it solves it **only for the widget**. A custom frontend has no equivalent. And
`end_user_id` hangs off the **conversation**, not the run (`0002_core_schema.py:309 @ dd0c3634`; the
comment at `runstore.py:275 @ dd0c3634` spells this out), so a *pipeline* run triggered from a portal
carries no identity at all — there is nowhere to put one.

## Options

1. **BFF only.** The app runs its own backend, holds one workspace API key server-side, owns
   its own end-user auth, and proxies. Tamtree never sees portal users.
2. **Per-end-user tokens.** Tamtree mints short-lived scoped tokens — the `vt_…` shape
   generalised past widgets — so the app's browser calls `/v1` directly, SSE included.
3. **Full app identity.** An `apps` table, per-workspace install, app-issued credentials,
   install/uninstall lifecycle — the model
   the hot-loadable-extensions planning note (§8) sketches.

## Decision

**Option 1 now, option 2 designed, option 3 out of scope.**

**Why BFF first.** It needs no new auth mechanics at all — the existing API key, scopes and
rate limits already work — so the whole of the `2026-09-15-engine-api` subproject reduces to closing
data gaps. Every app this is being built for (an agency delivering a portal to one client) has
a backend already, because it has its own domain model and its own users. The token path
would be new security surface bought before anyone needs it.

**Why not BFF forever.** Three costs land eventually: SSE must be proxied through the app's
backend, which is the hop most likely to be got wrong; Tamtree cannot attribute anything to an
end user, so per-user memory, per-user spend and per-user rate limits are unavailable; and
SEC-F3's channel-trust model cannot see that a *customer* pressed the button rather than an
operator. (Decided 2026-09-25, before this merged: API-key runs stay trusted-channel
even when they carry `end_user_ref`; an app puts an explicit Approval step in the flow when a
person must confirm a side effect.)

**What is built now for later's sake: `runs.end_user_id`.** Batch B adds it, plus
`runs.metadata`, and `RunFlowIn` grows an optional `end_user_ref` resolved through the existing
`endusers_api` merge path. Under the BFF model the app supplies that reference from its own
user table; under a future token model the token supplies it. **Same column, same semantics,
different provider.** A portal user and a widget visitor can then be merged into one
`end_users` identity, which is the whole point of that table.

This is the one thing that would be genuinely painful to retrofit — backfilling identity onto
historical runs is not possible — so it lands now even though nothing consumes it yet.

**What the token design must satisfy when it is built** (recorded so it is not re-derived):

- Minted by the app's backend via its API key, never by the browser.
- Short TTL with rotation past 50 % — the SEC-E4 pattern, which already re-rolls visitor tokens.
- Origin recorded as a claim and **re-validated on every connect**, not only at mint. SSE
  connections are long-lived; an origin checked once is an origin not checked.
- Scoped below the minting key, never equal to it: a per-end-user token reaches that end user's
  runs and nothing else.
- Carries `end_user_ref` so `runs.end_user_id` fills itself.
- Revocable without rotating the workspace key.

## Consequences

- **The app owns its own authz.** Tamtree sees one workspace principal and cannot tell one
  portal user from another. An app that leaks run ids across its users has a bug Tamtree cannot
  catch for it — this must be said plainly in `docs/extend/`, not left implied.
- **`GET /v1/runs` returns the whole workspace's runs.** Per-user scoping is the app's job,
  via `metadata` or `end_user_id` filters (B3). This is the sharpest edge of the BFF model and
  the clearest argument for option 2 later.
- **`read:assets` is run-scoped for this reason** (batch D): an unreachable asset id returns
  404, not 403, so the surface is not an enumeration oracle across customers sharing a
  workspace.
- **No browser talks to `/v1` directly under this decision** except the widget, which has its
  own shipped path and is unaffected.
- CORS on `/v1` already reflects origins without credentials, so nothing in the ingress layer
  blocks option 2 when it arrives.

## Notes

`/v1/mcp` is a third consumer shape worth remembering: a customer whose team uses an agent can
call their workflows as MCP tools with no frontend and no integration written. For some
customers that is the whole product, and it needs neither this decision nor a portal.
