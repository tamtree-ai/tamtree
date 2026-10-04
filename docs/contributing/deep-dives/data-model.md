# Data model

*For: developers touching the app Postgres schema. · Assumes: you've read
[Repository map](../find-your-way/repo-map.md). This page orients; the column-level spec is
normative in [Architecture](../../architecture.md) §10 — this page links to it
rather than restating it.*

## The one invariant

**Every tenant-scoped table carries `workspace_id uuid NOT NULL` and Row-Level
Security.** `users` is the sole exception, because it has no workspace until
a membership row exists. The RLS policy is the same template everywhere
(architecture.md §10.3):

```sql
ALTER TABLE t ENABLE ROW LEVEL SECURITY;
ALTER TABLE t FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON t
  USING (workspace_id = current_setting('app.workspace_id')::uuid);
```

The app connects as `tamtree_app`, which is **not** the table owner and does
**not** have `BYPASSRLS`, so the policy actually binds — a superuser
connection would silently skip it, which is exactly the mistake this role
split prevents. `SET LOCAL app.workspace_id` happens once per request/activity
scope; there is no code path that queries across workspaces by accident.

**The one documented exception.** LangGraph's checkpointer tables
(`checkpoints`, `checkpoint_writes`, `checkpoint_blobs`) can't carry the RLS
template — they're keyed only by `thread_id`, and they hold the
highest-sensitivity data in the system. Compensating isolation is structural
instead: a dedicated Postgres schema (`threads`), a dedicated role
(`tamtree_threads`, granted only to ai-workers), and thread keys *derived*
from `workspace_id` so a leaked `conversation_id` can never address another
workspace's thread. See `packages/ai/checkpointer.py` (`TenantCheckpointer`)
and architecture.md §10.3 for the full mechanism.

## Table ownership

Every table has exactly one **migration owner** — the package whose Alembic
revisions may alter it — and an explicit **write-grant set**, enforced at the
Postgres `GRANT` layer, not just by convention:

| Migration owner | Tables (representative) | Connects as |
|---|---|---|
| `engine` | `flows`, `flow_versions`, `triggers`, `webhooks`, `runs`, `run_steps` | `tamtree_engine` |
| `ai` | `agents`, `model_profiles`, `conversations`, `agent_memories`, `skills`, `tools` | (no process — see below) |
| `evals` (batch) | `eval_suites`, `eval_runs`, `feedback`, `change_proposals` | `tamtree_batch` |
| `guardrails` | `guardrail_events` | append-only, `tamtree_ai` + `tamtree_batch` |
| `server` | `users`, `workspaces`, `credentials`, `templates`, `budgets`, `audit_log` | `tamtree_app` |
| shared | `usage_ledger` | append-only, all worker roles |
| `ai` (isolated schema) | `threads.*` | `tamtree_threads` |

**There is no `ai` process.** `tamtree_ai` names a package's tables in the
map above, not a role anything connects as — the AI harness runs *inside* the
worker, so its writes land as `tamtree_engine`. `provision-roles` (`make
provision-roles`) mints logins for exactly three roles: `tamtree_app`,
`tamtree_engine`, `tamtree_threads`.

**Admission is a verb split, not a table split.** The API holds `INSERT` on
engine- and ai-owned tables at their *entry* points (`runs`, `conversations`,
`flow_versions`) and a narrow, column-scoped `UPDATE` — never a run's
`status`, never a `run_steps` row, never any row's `workspace_id`. The worker
owns the rest of a row's lifecycle. An ungranted request-path write is a 500,
not a silent downgrade, because the API process holds exactly one database
connection role.

A grants test connects as each role and asserts a write to a non-owned table
fails at the DB layer (`test_app_role_admission_grants.py`,
`test_worker_role_runtime_grants.py`); adding a table without an ownership row
fails a CI schema-inventory check.

## Migrations

Alembic, one linear chain, `packages/server/tamtree_server/migrations/`. Check
the live count and head rather than trusting a number in prose — it moves
every week:

```sh
ls packages/server/tamtree_server/migrations/versions/*.py | wc -l
uv run --directory packages/server alembic -c tamtree_server/migrations/alembic.ini heads
```

At the time this page was written the chain ran to `0084` (84 revisions) —
that number will already be wrong by the time you read it, which is the kind
of drift this page deliberately doesn't try to freeze. Architecture.md §10.1
cites the revision that introduced a given table's *behavior* instead, which
is a more durable claim than a running total.

**Revision ids are Unix timestamps, not sequential numbers** (`make
migration m="short_slug"` mints `date +%s`), specifically so two branches
adding "the next" migration never collide — a timestamp can't, where two
`0085`s can. The history stays linear by policy, not by luck: three separate
mechanisms enforce it, detailed in
[Gates and boundaries](../ship-it/gates.md#migration-hygiene-101).
Landed migrations are **append-only** — re-point your own branch's
`down_revision`, never one already on `main`; re-parenting a landed
migration to "tidy" the chain silently skips it on every database already
past that point, which is a worse bug than the fork it was meant to fix.

**Partitioning is decided at table-creation time, not retrofitted.**
`run_steps`, `guardrail_events`, `usage_ledger`, `online_eval_samples` are
declared `PARTITION BY RANGE (created_at)`, monthly, in the migration that
creates them — retrofitting partitions onto a large live table is
prohibitively painful, so a new high-volume table needs this decision made
before it ships, not after.

## Retention and pruning

`workspaces.settings.retention_days` (OSS default 365; `null` = forever)
drives a monthly `RetentionPurgeWorkflow` that drops expired partitions,
deletes the matching object-store prefixes, prunes LangGraph checkpoints to
the last 20 per thread, and sweeps expired `idempotency_keys` rows. Full
detail: architecture.md §10.4.

## See also

- [Architecture](../../architecture.md) §10 — column-level schema, normative.
- [Repository map](../find-your-way/repo-map.md) — which package owns which table, restated
  from the package side.
- [Gates and boundaries](../ship-it/gates.md) — the grants tests and
  schema-inventory check that enforce this page's claims.
