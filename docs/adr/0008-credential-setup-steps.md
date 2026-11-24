# ADR 0008 — A credential type declares its setup as steps; computed guidance comes from a setup provider

**Status** Accepted · **Decided** 2026-10-09 · **Accepted** 2026-10-10 (merged to `main` as `2b7817ee`)

*Planned in the `2026-10-09-credential-setup-steps` planning subproject. Citations in Context describe the code this changed and are pinned to `854112b3`, the `main` it branched from; the code that implements the decision is pinned to the merge, `2b7817ee`.*

---

## Context

A `CredentialTypeSpec` describes a flat list of fields (`packages/plugin-sdk/tamtree_plugin_sdk/credential_types.py:47 @ 854112b3`). That fits an API key. It doesn't fit a credential whose creation is a **handshake**:

1. Save, so Tamtree can generate a value (an AWS External ID).
2. Act outside Tamtree with values only Tamtree has.
3. Bring a value back (a Role ARN).
4. Check it.

Two built-in families already work that way, and each is hand-coded:

- **AWS role.**
  - The frontend checks `type === 'aws_role'` twice: once to redirect after save (`packages/frontend/src/pages/CredentialNewPage.tsx:91 @ 854112b3`), and once to mount a bespoke setup section (`CredentialEditPage.tsx:303 @ 854112b3`).
  - The server builds a bespoke response (`packages/server/tamtree_server/functions_api.py:230 @ 854112b3`).
  - Users reported (2026-10-09) that the result isn't seamless:
    - Role ARN is asked for before the role can exist.
    - The setup appears only after an unexplained save, in the middle of the page.
    - Nothing in the UI says where to find the ARN.
    - The CLI command has no `--region` or `--profile`.
- **OAuth.** Save, then sign in with the provider. This is keyed on `auth_kind === 'oauth2'` in five frontend modules (`CredentialNewPage.tsx:82,140`, `CredentialEditPage.tsx:208`, `CredentialFields.tsx:85`, `lib/credential-card.ts:26`, `components/fields/paramFields.tsx:365 @ 854112b3`).

A **contributed** type has no way to say any of this. A plugin whose credential needs a token minted in a vendor console, or a webhook URL registered with the vendor, can only rely on its field `placeholder`s and external docs.

Three constraints shape the answer:

- **Credential types arrive by two carriers** (§17.8 tier matrix): `spec.credential_types` on a template package (declarative, which also works on a hosted, multi-tenant install), or the `tamtree.credential_types` entry point (code tier). Anything added to the spec must stay **data**.
- **The entry-point groups are a closed set.** `groups.py:1 @ 854112b3` says "the complete set; no ad-hoc groups", and §17.8 says it again. Computed setup content needs code, so it needs either a new group or a built-in-only seam.
- **Setup content is shown in the browser.** Whatever produces it must never be handed a secret field, and must not be able to inject markup.

## Decision

1. **Setup is data on the spec.** `CredentialTypeSpec` gains `setup: list[CredentialSetupStep] | None`. A step has:
   - an `id`, `title` and `description`;
   - a `stage`: `create` steps render before the credential exists, `setup` steps after;
   - the `fields` it collects;
   - static `blocks`;
   - an optional `provider`;
   - an optional `choice`, a radio whose value is passed to the provider;
   - an optional `action`: `authorize` or `test`;
   - a `done_when`: `fields`, `authorized` or `never`.

   This is data, so both carriers can declare steps. A template-package type on Cloud gets a guided setup with static guidance.
2. **Computed guidance comes from a `CredentialSetupProvider`.** This is a Protocol in the SDK, registered under a new entry-point group, **`tamtree.credential_setup`**:
   - The group is added to `ENTRY_POINT_GROUPS` and `_FAMILY_PROTOCOLS`.
   - The server's built-in providers merge with contributed ones, and a name clash is refused at boot, the same rule as for credential types.
   - Providers are code-tier only.
   - A step naming a provider that isn't installed is refused when the spec is loaded: at boot for entry points, and at import for template packages.
3. **A closed vocabulary, and no secrets.**
   - A provider's `SetupContext` exposes only **non-secret** field values (`secret=False`, including `generated` ones), plus the credential id and the public URL.
   - It returns a list of blocks from a closed, discriminated vocabulary: `text`, `value`, `command` (with declared `placeholders`), `link`, `download`, `notice`, `howto`.
   - It never returns HTML or markdown.
   - A `link` must be `https:`, and a `download` body is size-capped.
   - The renderer therefore knows no credential type, and no plugin can put a script on the page.
4. **Every type has steps.** For a spec without `setup`, the server derives defaults:
   - a `create` step "Secret" with all non-generated fields;
   - for `auth_kind == "oauth2"`, also a `setup` step with `action=authorize, done_when=authorized`.

   `GET /api/credentials/types` always returns the effective steps. The frontend's per-type and per-auth-kind branches are removed. OAuth moves in this change, and its routes and callback stay as they are.
5. **Field edits merge, and only what changed is sent.** A new `PATCH /api/credentials/{id}/data` merges the given fields into the stored blob. It refuses `generated` fields, as create and update already do, and refuses blanking a required field. The edit page saves every field change through it and keeps `PUT` (`credentials_api.py:315 @ 854112b3`, replace-everything) for the rename only. So replacing one value never means retyping the others, and a later step can never wipe what an earlier one stored.
6. **The edit page shows what is stored, without revealing secrets.** `GET /api/credentials/{id}/fields` reports each non-generated field as stored or not, with a preview:
   - a plain field's value;
   - `••••••••` plus the last four characters for a field marked `CredentialFieldSpec.masked` (new; not a secret, but not for display, like an AWS Role ARN);
   - nothing for a `secret` field.
7. **Completion is computed on the server.** `CredentialOut.setup_pending` is the id of the first step not done, judged by its `done_when`. It drives the "Finish setup" state in the listing and where the edit page opens. It doesn't change what the API accepts, and validation on create is unchanged.
8. **AWS role is the first explicit user.** Its spec declares one create step and three setup steps:
   - `region` (create): the default region, optional. It is known before anything exists in AWS, so the new form asks for it.
   - `create-role`: provider, plus a purpose choice.
   - `connect`: `role_arn` (masked), plus a provider "where to find the ARN" howto.
   - `test`.

   Its CLI commands carry the stored region from the first view, and a `--profile` placeholder (`<region>` too when none was given). The existing `/aws-setup` routes stay as wrappers over the provider.

`CONTRACTS_VERSION` 2.2.0 → **2.3.0** (additive: a new optional spec field, new models, a new Protocol and a new group).

## Where it lives

- The step model and block vocabulary: `CredentialSetupStep`
  (`packages/plugin-sdk/tamtree_plugin_sdk/credential_setup.py:202 @ 2b7817ee`), the provider
  Protocol (`:265 @ 2b7817ee`), and the derived defaults, `CredentialTypeSpec.effective_setup`
  (`packages/plugin-sdk/tamtree_plugin_sdk/credential_types.py:120 @ 2b7817ee`).
- The host: the boot check `refuse_setup_misconfiguration` and `setup_pending`
  (`packages/server/tamtree_server/credential_setup.py:70, :143 @ 2b7817ee`); the merge-write and
  the stored-field preview (`packages/server/tamtree_server/credentials_api.py:436, :475 @ 2b7817ee`).
- The `aws_role` provider (`packages/server/tamtree_server/credential_setup_aws.py:189 @ 2b7817ee`).
- The one renderer (`packages/frontend/src/pages/CredentialSetupStep.tsx:83 @ 2b7817ee`).

## Consequences

- **Positive:**
  - Any credential type, built in or contributed, declarative or code, gets a numbered, resumable setup with no frontend change.
  - The half-made credential becomes visible: "Finish setup" in the listing.
  - The AWS role and OAuth special cases leave the frontend.
- **The closed group list grows by one.** This ADR is the record for that, and §17.8's list and tier matrix are updated alongside it. The matrix gains a row: *Credential setup guidance: ✅ static `blocks` on a template-package type · ✅ `tamtree.credential_setup` for computed content.*
- **The block vocabulary is now a contract.** Adding a block kind is additive. Changing one is a breaking SDK change.
- **There are now two update routes,** `PUT` (replace) and `PATCH …/data` (merge). The UI uses `PUT` only to rename. One behaviour change follows: editing an OAuth type's client fields now keeps its stored tokens, where the replace used to drop them. Reconnect stays one click away in the type's sign-in step.
- **`?purpose=` becomes `?choice=`** on credential links. `purpose` is read as an alias for one release.

## Alternatives considered

- **Keep AWS role special-cased and just reorder it.** This is the smallest fix, and it was the first plan. It was rejected (2026-10-09): the next multi-step type would repeat the work, and contributed types would still have no way in.
- **Built-in providers only, with no new group.** This avoids touching §17.8's closed set. Static `blocks` would still reach contributed types. It was rejected by Prasad (2026-10-09): a code-tier plugin should be able to compute guidance the same way core does.
- **Let a provider return markdown or HTML.** It's more flexible, but it lets a plugin inject markup and ties the renderer to a format. A closed vocabulary covers every case we know of.
- **Generate the External ID client-side, or on a "draft" credential before save,** so AWS setup could happen on `/new`. Rejected: the server refuses a client-chosen generated value on purpose (`credentials_api.py:196 @ 854112b3`, the confused-deputy guard), and drafts would leave orphan credentials. The `create`/`setup` stage split makes the save explicit instead.
