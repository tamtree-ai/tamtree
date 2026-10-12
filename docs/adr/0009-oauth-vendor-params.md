# ADR 0009 — An OAuth credential type may rename the client id, and token refresh is serialized per credential; no vendor code enters the core

**Status** Accepted · **Decided** 2026-10-09 · **Accepted** 2026-10-12 (merged to `main` as `ebc15987`)

*Planned in the `2026-09-27-tamshoot-social-share` planning subproject (TikTok plan, part A).
Citations in Context describe the code this changed and are pinned to `2869c40c`, the `main` it
branched from. The code that implements the decision is pinned to the merge, `ebc15987`.*

---

## Context

TikTok's OAuth 2.0 is standard except for two details, and either one alone breaks the generic flow.

1. **It calls the client id `client_key`.** That name is used in the authorize query and in the
   token endpoint's form, for both the code exchange and the refresh. `build_authorize_url`
   (`packages/server/tamtree_server/oauth.py:74 @ 2869c40c`), `exchange_code` (`:97`) and
   `refresh_access_token` hard-coded `client_id`, so a TikTok credential could not connect.
2. **It rotates the refresh token on every refresh.** The old token is retired as soon as the new
   one is issued.
   - The credential read path (`EnvelopeEncryptionProvider.get`,
     `packages/server/tamtree_server/credentials.py:84 @ 2869c40c`) decrypted the credential,
     refreshed it (`:126`) and wrote it back in separate transactions, with nothing serializing
     them.
   - Two steps reading an expiring credential at once would both refresh with the same token.
     Either one call fails, or the slower write stores a token the vendor has already retired,
     and every later run fails until a person reconnects.
   - The race was there for every OAuth type. Rotation makes it certain rather than occasional.

The rule set for the work from the start was that no vendor code goes into the core.

## Decision

- **`CredentialTypeSpec.client_id_param: str = "client_id"`**
  (`packages/plugin-sdk/tamtree_plugin_sdk/credential_types.py:91 @ ebc15987`).
  - It is the wire name of the client id in the authorize query and in both token-endpoint forms
    (`packages/server/tamtree_server/oauth.py:74, :98, :127 @ ebc15987`).
  - The two OAuth call sites pass `spec.client_id_param`
    (`packages/server/tamtree_server/oauth_api.py:83, :210 @ ebc15987`).
  - The stored field is still `client_id`, so no credential is migrated. Every existing type
    keeps the default and sends exactly what it sent before.
- **The refresh is serialized per credential.**
  - `get()` asks `needs_refresh(data)` (`oauth.py:235 @ ebc15987`) whether a refresh is due.
  - If one is due, `_refresh_serialized` (`credentials.py:153 @ ebc15987`) takes
    `pg_advisory_xact_lock(hashtextextended('credential-refresh:<id>', 0))` (`:184`).
  - Inside the lock it re-reads and re-audits the payload, recording `purpose: oauth_refresh`,
    refreshes only if a refresh is still due, and writes the result back in the same
    transaction.
  - A step that had to wait finds its predecessor's fresh token and makes no vendor call.
- **Scope separators need no change.** `build_authorize_url` passes `scopes` through verbatim, so
  TikTok's comma-separated list is just the credential type's default value.
- **`CONTRACTS_VERSION` 2.3.0 → 2.4.0, additive.** The field reaches the `/v1` OpenAPI document
  and the generated clients as an optional property.

## Consequences

- A vendor that renames the client id is a data change in its credential type, not a core
  change. The first user is the social-publish plugin's `tiktok_oauth`.
- At most one refresh is in flight per credential, for every OAuth type, not only TikTok.
- **The vendor call now runs while an advisory lock and a pooled connection are held.**
  - The HTTP client's timeout bounds it, and it happens only on the rare read of an expiring
    credential.
  - Releasing the lock between the read and the write would reopen the race.
  - Reads of a credential that is not expiring are unchanged: one transaction, no lock.
- **Not covered:**
  - a vendor that wants the client credentials in an HTTP Basic header instead of the form
  - PKCE

  TikTok's web flow needs neither. Each would be a field of its own, following the same pattern.

## Alternatives considered

- **TikTok-specific code in `oauth.py`.** Rejected: it breaks the no-vendor-code rule, and the
  next vendor would add another branch.
- **A plugin-supplied token exchange.** It gives plugin code a place on the auth path, with
  access to every credential's secrets. Rejected for a problem one string solves.
- **A row lock (`SELECT … FOR UPDATE`) instead of an advisory lock.** It would work, but it blocks
  unrelated writes to the row, such as a rename or a key rotation, for as long as a vendor call
  takes. The advisory lock serializes only the refreshers.
