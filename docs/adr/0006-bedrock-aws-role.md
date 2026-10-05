# ADR 0006 — A Bedrock model may reach the customer's AWS through a role Tamtree assumes; Tamtree never signs the call itself

**Status** Accepted · **Decided** 2026-10-05 · **Accepted** 2026-10-05 (merged to `main` as `3222a579`)

*Planned in the `2026-10-05-bedrock-aws-role` planning subproject. Code citations are pinned to
`3222a579`, the merge that shipped it.*

---

## Context

A Bedrock model in Tamtree accepts **access keys only**. `missing_credential`
(`packages/ai/tamtree_ai/models.py:178 @ 3222a579`) refuses a Bedrock profile without both halves
of a key pair, and the API refuses to save one. The rule behind it was set during the Cloud
Functions build: **a Bedrock call never falls back to the host's AWS identity**. Without it,
LiteLLM signs with the host's credential chain, so a workspace's model runs on, and bills, the
operator's account, and its errors name the operator's IAM identity.

Customers ask to reach Bedrock the way Cloud Function steps already reach Lambda: through an **AWS
role connection** in their own account, which Tamtree assumes with an External ID it generated. No
long-lived key leaves the customer's account. The machinery exists:
`aws_credentials_for` / `assume_role`
(`packages/nodes/tamtree_nodes/functions/aws_identity.py:154, :55 @ 3222a579`), with a 900 s
session cached per role until 80 % of its life.

Two facts shape the decision:

1. **A resolved profile can outlive any fixed credential.** An agent segment builds one chat model
   for the whole segment (`packages/ai/tamtree_ai/harness.py:983 @ 3222a579`), a knowledge-base
   ingestion holds one Router for a whole document (`packages/ai/tamtree_ai/embeddings.py:185 @
   3222a579`), and a step's `timeout_s` is capped only by a ceiling the operator sets
   (`TAMTREE_MAX_STEP_TIMEOUT_S`, 900 s by default;
   `packages/engine/tamtree_engine/runtime.py:60 @ 3222a579`). Temporary keys resolved once would
   expire mid-call.
2. **LiteLLM fixes a deployment's params when the Router is built**, but runs a process-wide
   `async_pre_call_deployment_hook` on every async call, after it has picked the deployment. A
   prototype against the pinned LiteLLM 1.91 (2026-10-05) showed a custom key in a deployment's
   `litellm_params` reaches the hook, the hook can pop it and inject keys, and Bedrock's signer then
   receives the injected key and token, for `acompletion` and `aembedding`; `arerank` passes
   through the same `@client` wrapper.

## Decision

**Tamtree's own AWS identity may be used to assume a workspace's role**, with that connection's
External ID. **It is never used to sign a Bedrock call**, and a Bedrock call never falls back to it.

How a role-backed call gets its keys:

- The model references a shared **`aws_role` connection** through its existing `credential_id`. No
  new column, no migration. The model API only ever repoints to an `aws_role` row; it never
  overwrites, renames or deletes one.
- At resolve time, the profile carries only a **non-secret role reference** (connection, role ARN,
  External ID) and the region. No STS call happens there, and no temporary key is stored on a
  profile.
- **On every async call**, a Tamtree `CustomLogger`'s `async_pre_call_deployment_hook` pops the
  reference, asks a registered source for keys, and injects `aws_access_key_id`,
  `aws_secret_access_key` and `aws_session_token`. `tamtree_ai` defines the hook and the
  registration point (`packages/ai/tamtree_ai/aws_role_credentials.py:81, :95 @ 3222a579`);
  `tamtree_server` registers a source that calls `aws_credentials_for`, so `tamtree_ai` never
  imports `tamtree_nodes`. The source is registered when the model resolver is constructed
  (`packages/server/tamtree_server/modelresolver.py:128 @ 3222a579`): the resolver is the only
  thing that produces a role reference, so the api, the worker and every CLI command that resolves
  models are covered. The callback is **appended** to `litellm.callbacks`, beside the OpenRouter
  cost capture (`packages/ai/tamtree_ai/models.py:47 @ 3222a579`), never replacing it.
- The one Bedrock call outside the Router, the reranker's direct `arerank`, calls the same function
  the hook does (`apply_aws_role_keys`) just before it calls AWS, so the two paths cannot drift.
- Model sessions use the fixed session name **`tamtree-models`**, and the `assume_role` cache key
  includes the purpose, so CloudTrail separates a connection's Bedrock calls from its Cloud
  Function calls.

**It fails closed, in three layers:**

1. A role-backed deployment carries explicit **empty** keys and token. If the hook did not run, the
   call is signed with nothing and AWS rejects it.
2. The hook refuses any `bedrock/` call that has neither keys nor a role reference, and refuses
   with a clear message when no source is registered.
3. LiteLLM's **sync** path has no deployment hook, so `TamtreeChatModel._generate` / `_stream`
   (`packages/ai/tamtree_ai/providers.py:224 @ 3222a579`) refuse a role-backed profile
   outright: role-backed Bedrock models are async-only.

Independently of the role path, LiteLLM's own `AWS_*` names (`AWS_PROFILE_NAME`, `AWS_ROLE_NAME`,
`AWS_WEB_IDENTITY_TOKEN` and four more) are removed from the process environment at import, and a
Bedrock call without its own session token passes an empty one. Before this, any of those on the
worker turned a workspace's keyed call into the host's.

## Consequences

**Better:**

- Tamtree holds no long-lived AWS key for a role-backed model.
- Keys are fresh on every call, so neither a long agent segment nor a long ingestion can outlive
  them. The cache makes this one AssumeRole per role per about 12 minutes.
- One connection serves both Cloud Functions and Bedrock, with one CloudFormation template (a
  `BedrockModels` parameter adds the Bedrock statement; `LambdaFunctions` gates the Lambda one).
- Git sync, the resolver join and the foreign key already work through `credential_id`.

**Costs:**

- A process-global LiteLLM callback, which every process that calls Bedrock must install.
- Role-backed Bedrock models are async-only.
- An STS error raised inside the hook comes back through LiteLLM's wrapper. It must reach Tamtree
  as a typed error: transient errors retry, and permanent ones (`IdentityUnavailable`, a trust
  failure) refuse with the trust-policy message, never a silent fail-over in a collection.
- An editor can repoint the connection a model uses, as with Cloud Functions today.
- The operator must republish the role template.

**Not changed:**

- Access keys remain a supported way in. The no-fallback rule still holds for them, and is
  tightened against LiteLLM's environment reads.
- `/v1` gains no path. The model routes are studio `/api` routes, but their schemas reach the
  `/v1` OpenAPI document as components, and the generated clients with them. The optional
  `connection_id` and `credential` are therefore an additive `CONTRACTS_VERSION` minor bump
  (2.2.0). No schema migration.
- On hosted, a role in Tamtree's own account is still refused (`refuse_own_account`,
  `packages/nodes/tamtree_nodes/functions/aws_identity.py:292 @ 3222a579`), and the worker's
  `sts:AssumeRole` stays scoped by name prefix. A Bedrock-only role is named `tamtree-bedrock-…`,
  so an operator's policy must list `tamtree-bedrock-*` beside `tamtree-functions-*`.

## Alternatives considered

- **Let LiteLLM assume the role** (`aws_role_name`, `aws_external_id` in `litellm_params`).
  Rejected: LiteLLM assumes with whatever identity it finds, including the host chain and its own
  environment reads, and caches outside Tamtree's control. It would move the trust boundary into a
  dependency and lose `refuse_own_account` and the provider-role check.
- **Resolve temporary keys at resolve time and inject a refresher** into the profile. Rejected: the
  Router fixes params when it is built, so a refresher needs a Router rebuild or a mutable
  deployment, and every long-held path (segment, ingestion) needs teaching.
- **Hour-long sessions with a minimum remaining life at resolve time.** Rejected: the step ceiling
  is the operator's to raise and ingestion is long, so any fixed lifetime can be outlived; it also needs every
  customer role's `MaxSessionDuration` raised.
- **A separate column, or an ownership marker, for the model's connection.** Rejected for this
  feature: the column needs git sync, the resolver join and `has_credential` taught, and the marker
  fixes the wider problem of who owns a model's key, which needs its own product decision about
  the Credentials page and would put a migration on this path. That problem gets its own
  subproject.
