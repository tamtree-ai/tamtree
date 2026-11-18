# Data model

Learn the rules the Postgres schema follows (row-level security, table ownership, migrations, retention and access control) before you add or change a table.

!!! info "Before you start"
    For people changing Tamtree's database schema. Read [Repository map](../find-your-way/repo-map.md) first. About 15 minutes.

Section numbers such as §10 refer to the [architecture document](../../architecture.md), the authoritative specification. Its §10 holds the schema column by column.

## Every workspace table has row-level security

Every table that holds workspace data has a `workspace_id uuid NOT NULL` column and Postgres row-level security (RLS). The policy is the same on every table:

```sql
ALTER TABLE t ENABLE ROW LEVEL SECURITY;
ALTER TABLE t FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON t
  USING (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid);
```

Tamtree sets `app.workspace_id` for each transaction (`set_config('app.workspace_id', …, true)`, which lasts until the transaction ends). If it is not set, the policy matches no rows. Code sets it only through `tamtree_server.db.tenant`: open a scoped transaction with `tenant_tx(engine, workspace_id)` (an API module imports `deps.workspace_tx` as its `_tx`), or scope one already open with `set_tenant(conn, workspace_id)`. `tests/test_tenant_tx_single_home.py` fails if `set_config('app.` is written anywhere else.

A few tables are not per workspace and have no `workspace_id`: `users` (a user has no workspace until a membership row exists), `workspaces`, `model_pricing`, `plugin_set_revisions` and `plugin_set_boot_reports` (per instance), and `error_reports` (operator data). `NON_TENANT_TABLES` in `packages/server/tests/test_migration_0002.py` lists them. `test_every_tenant_scoped_table_has_workspace_id_and_force_rls` in the same file checks every other table, so a new table without the column and the policy fails CI unless you add it to that list on purpose.

The policies only bind because Tamtree does not connect as the table owner. The runtime logins are created `NOSUPERUSER NOBYPASSRLS`, and the owner or a superuser would skip the policy without any warning. In production the API and the workers check their login when they start, and refuse to run if it is a superuser or can bypass RLS.

### The `threads` schema

LangGraph's checkpointer tables (`checkpoints`, `checkpoint_writes`, `checkpoint_blobs`, `checkpoint_migrations`) cannot use the policy above: they are keyed only by `thread_id`. They also hold the most sensitive data in the system, full conversations. They are kept apart in other ways instead (§10.3):

- they live in their own schema, `threads`, owned by its own role, `tamtree_threads`;
- no other role is granted access to it, so only the crew workers' thread-store connection can reach them;
- the thread key is built from the workspace, `"{workspace_id}:{conversation_id}"`, so a leaked conversation id cannot reach another workspace's thread.

See `TenantCheckpointer` in `packages/ai/tamtree_ai/checkpointer.py` and migration `0048_threads_role.py`.

## Who may write which table

§10.1 assigns every table to one owning package. Postgres grants enforce the assignment. All migrations live in one Alembic chain in `packages/server`; ownership decides which role a migration grants writes to.

| Owning package | Tables (examples) | Notes |
|---|---|---|
| `engine` | `flows`, `flow_versions`, `triggers`, `webhooks`, `runs`, `run_steps` | written by the workers |
| `ai` | `agents`, `model_profiles`, `conversations`, `agent_memories`, `skills`, `tools` | |
| `evals` | `eval_suites`, `eval_runs`, `feedback`, `change_proposals` | §10.1 names a `tamtree_batch` role; it does not exist, so batch work runs under the worker roles |
| `guardrails` | `guardrail_events` | append only: workers may `INSERT`, nobody may `UPDATE` or `DELETE` |
| `server` | `users`, `workspaces`, `credentials`, `templates`, `budgets`, `audit_log` | written by the API |
| shared | `usage_ledger` | append only: the worker roles may `INSERT` |
| `ai`, separate schema | `threads.*` | only `tamtree_threads` |

The migrations create four runtime roles: `tamtree_app`, `tamtree_engine`, `tamtree_ai` and `tamtree_threads`. Three of them are used as logins, one per connection URL:

| Login | Setting | Used by |
|---|---|---|
| `tamtree_app` | `TAMTREE_DATABASE_URL_RUNTIME` | `api` and `webhook` |
| `tamtree_engine` | `TAMTREE_ENGINE_DATABASE_URL` | the workers |
| `tamtree_threads` | `TAMTREE_THREADS_DATABASE_URL` | the workers' thread-store connection |

No process logs in as `tamtree_ai`. The agent harness runs inside the worker, so its writes arrive as `tamtree_engine`. `tamtree_ai` exists only as a target for grants. `make provision-roles` (`tamtree db provision-roles`) reads the passwords from those URLs and turns each role into a login. It touches only the four runtime roles, never the owner.

The API starts work and the workers carry it out. The API holds `INSERT` on the tables where work begins (`runs`, `conversations`, `flows`, `flow_versions`, `triggers` and others), plus `UPDATE` on named columns only, such as `conversations.current_workflow_id` and `flows.draft_definition`. It may never change a run's `status` or `metadata`, or any row's `workspace_id`. The worker owns the rest of a run's life. The API connects with one role only, so a request that writes without a grant fails with a 500, and a missing grant shows up at once.

Tests connect as each role and check that writes outside its grants fail in the database: `test_app_role_admission_grants.py` (the API's grants, including what it must be refused), `test_worker_role_runtime_grants.py` (the workers'), and `test_ownership_map_denies_cross_domain_writes` in `test_migration_0002.py`.

## Migrations

Tamtree uses Alembic, with one linear chain in `packages/server/tamtree_server/migrations/`. The number of revisions grows every week, so check it instead of trusting a figure written down:

```sh
ls packages/server/tamtree_server/migrations/versions/*.py | wc -l
uv run --directory packages/server alembic heads
```

§10.1 names the revision that introduced each table's behaviour, which stays true longer than a count.

**New revision ids are Unix timestamps.** `make migration m="short_slug"` uses `date +%s` as the id, so two branches that each add "the next" migration never pick the same id or file name. Older revisions use four-digit numbers (`0001` to `0099`). Three separate checks keep the chain linear; see [Gates and boundaries](../ship-it/gates.md#migrations-stay-linear).

**A migration on `main` never changes.** If your branch's migration has a stale `down_revision`, change your own migration. Do not re-parent one that has already landed to tidy the chain: every database already past that point would then skip it, which is a worse bug than the fork you meant to fix.

**A migration works with the previous release's code (the two-release rule).** On an upgrade the migration job runs before the new pods start, and the old pods keep serving until the rollout replaces them. `helm rollback` also returns old code to the new schema. So a release may add a table, a column or an index, and the release after may remove what the previous one stopped reading. A rename is an add in one release and a drop in the next. A statement that drops, renames, retypes or adds `NOT NULL` carries a `# two-release:` comment saying why the previous release no longer reads it; `test_migrations_linear.py` fails without one, for migrations after `1795300000`.

**Build an index on a hot table `CONCURRENTLY`.** A plain `CREATE INDEX` on `runs`, `run_steps`, `usage_ledger` or another busy table blocks every write to it until the build finishes, which on a large install stops run starts for the length of the release. Use `CREATE INDEX CONCURRENTLY` inside `with op.get_context().autocommit_block():`. The same test flags a plain one. Migrations also run with `lock_timeout` set (`TAMTREE_MIGRATION_LOCK_TIMEOUT`, 10 seconds by default), so one that cannot get its lock fails and is retried, instead of queueing every writer behind it.

**Decide partitioning when you create the table.** Five tables are partitioned by month, `PARTITION BY RANGE (created_at)`, from the migration that created them: `run_steps`, `usage_ledger`, `guardrail_events`, `online_eval_samples` and `run_events`. Adding partitions to a large live table later is very hard, so make this choice for a new high-volume table before it ships. `PartitionMaintenanceWorkflow` creates the partitions ahead of time each day ([Temporal](temporal.md#schedules)); add a new partitioned table to `PARTITIONED_TABLES` in `packages/server/tamtree_server/partitions.py`.

## What deletes old data

§10.4 describes a monthly `RetentionPurgeWorkflow`, driven by `workspaces.settings.retention_days`, that drops old partitions, deletes their files, trims checkpoints and sweeps expired idempotency keys. It has not been built. What runs today:

| What | Deleted by | When |
|---|---|---|
| Traces (`run_events`) and the model payloads they point to | `TraceRetentionWorkflow`, daily | after the workspace's `trace_retention_days` (30 by default) |
| `error_reports` | the same daily sweep | after `error_report_retention_days`, a deployment setting (90 by default) |
| Resume tokens | `ResumeTokenSweepWorkflow`, hourly | stale tokens are revoked, and rows past retention are deleted with their callback bodies |
| Unreferenced files under `binary/` | `BinaryGcWorkflow`, daily | after 30 days |
| A workspace's runs, steps and conversations | privacy erase, or deleting the workspace | on request |

Nothing drops old partitions, so `run_steps` and the other partitioned tables keep growing. `TenantCheckpointer.prune()` can trim a thread to its last 20 checkpoints, but nothing calls it yet. No sweep deletes expired `idempotency_keys` rows.

## Roles and row-level security

Two separate checks guard a workspace:

| Check | Stops | Where |
|---|---|---|
| Roles (RBAC) | a member doing something their role does not allow | one table of routes and minimum roles |
| Row-level security | any query reaching another workspace's rows | Postgres policies |

A bug in roles lets someone do too much inside their own workspace. A bug in row-level security could leak data between workspaces, which is why the API and workers refuse to start with a login that bypasses it ([above](#every-workspace-table-has-row-level-security)).

Every `/api` route has an entry in `ROUTE_TABLE` (`packages/server/tamtree_server/authz.py`) naming the permission it needs, from the catalogue in `permissions.py`. Each role is a set of those permissions, and an API key's scopes are permissions too. One dependency, `enforce_studio_authz`, applies the table to every route:

- **Deny by default.** A route with no entry is refused.
- **Matrix and routes must match exactly.** `test_matrix_and_mounted_routes_are_in_bijection` in `test_authz_matrix.py` fails CI when a route is added without an entry, or an entry has no route.
- **Handlers can only be stricter.** For example, changing a mandatory policy needs `enforce:policies` (owner or admin) and is audited, although the route needs only `write:policies`. Only an owner can grant or remove `admin` and `owner`, including through an invite. The last owner cannot be demoted or removed.

A member's session token carries their role. Changing or removing a member's role increases their `users.token_version`, which ends every live session of that user, so the change takes effect at once. Invites are single-use tokens that expire (`tti_…`), redeemed when the person registers or logs in. The invite link is shown once only.

The workspace endpoints are under `/api/*`, the app's own surface: they use a session login and change with the app. There is no `/v1` version, because workspace administration is not part of the public API.

| Endpoint | Does |
|---|---|
| `GET`, `PATCH`, `POST`, `DELETE /api/workspaces` | read, update, create, delete a workspace |
| `POST /api/workspaces/leave` | leave one |
| `GET`, `POST /api/workspaces/members`; `PATCH`, `DELETE /api/workspaces/members/{user_id}` | list, add, change role, remove |
| `GET`, `POST /api/workspaces/invites`; `DELETE /api/workspaces/invites/{invite_id}` | list, create and cancel invite links |
| `GET /api/audit` | read the audit log |

In development a single superuser connection is common, and it turns row-level security off without a sign. Test isolation with a real runtime role, as the grants tests do.

## Next

- [Architecture](../../architecture.md) §10: the schema, column by column.
- [Repository map](../find-your-way/repo-map.md): which package owns which tables, seen from the package side.
- [Gates and boundaries](../ship-it/gates.md): the checks that enforce these rules in CI.
