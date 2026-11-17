# ADR 0028 — Global search reads one trigger-maintained index table in Postgres

**Status** Accepted · **Decided** 2026-11-16 · **Accepted** 2026-11-18 (merged to `main` as `839e43fc`)

*Planned in the `2026-11-16-search-box` planning subproject (its decisions O1–O4 and O8). Citations are pinned to
`839e43fc`, the merge commit.*

---

## Context

The top bar had a search box that did nothing, and each listing page filtered only its own records, most of them
on the client. People could not find a workflow without knowing which page it was on. A run could only be found
from its workflow.

There were three ways to build global search:

- **(A) Query each source table live**, one `UNION` over flows, agents, skills and the rest. This needs no new
  storage, but every kind needs its own matching and ranking SQL, ranking across kinds cannot be compared, and the
  cost of a search grows with the number of kinds.
- **(B) An external engine** (Meilisearch, OpenSearch, Typesense). This gives good relevance, but it is a new
  service for every self-hosted install to run, and it needs a sync pipeline that can fall behind or leak across
  tenants.
- **(C) One index table in Postgres**, `search_documents`, with one row per searchable thing, matched by
  `pg_trgm` and a weighted `tsvector`.

The server writes with SQLAlchemy Core from many modules: studio, `/v1`, MCP, template install, git sync and seed.
It has no ORM session, so no single Python hook sees every write.

## Decision

1. **(C), one table.** `search_documents` holds `(workspace_id, kind, entity_id)` as its key, plus title, subtitle,
   keywords, body (capped at 2000 characters), url, meta, folder and `updated_at`. A generated `tsv` weights the
   title A and the keywords B (`simple`), and the body C (`english`). GIN indexes cover `tsv` and the title's
   trigrams. It is under the same `tenant_isolation` RLS as every tenant table
   (`packages/server/tamtree_server/migrations/search/v1/00_table.sql:14 @ 839e43fc`). Migrations `1794800000` and
   `1795000000`; one SQL file per kind under `migrations/search/v1/` and `v2/`.
2. **The database fills it.** Each source table has an `AFTER` trigger that rewrites the row in the same
   transaction as the write, whichever code path made the write. A rolled-back write leaves no row. A `WHEN` clause
   on each update trigger skips writes that change nothing searchable (run counters, locks, `last_used_at`). Bulk
   child writes (agent skills, knowledge documents) use statement-level triggers with transition tables. The
   writers are `SECURITY DEFINER`, so a runtime role with only column grants on a source table still keeps the
   index current. Runtime roles can only `SELECT` the index.
3. **A safety net, not a second writer.** `search_reindex` and `search_reconcile` loop over one list,
   `search_sources()` (`packages/server/tamtree_server/migrations/search/v2/00_sources.sql:9 @ 839e43fc`). The `tamtree search reindex` CLI rebuilds a workspace. A nightly
   `SearchReconcileWorkflow` (`packages/engine/tamtree_engine/workflows.py:3576 @ 839e43fc`) inserts missing rows and deletes orphans, and logs any count above zero as a trigger
   that missed a write path. `test_search_index` fails if a registered kind's table has no trigger, or if
   `search_sources()` and the Python `SEARCH_KINDS` registry disagree.
4. **Only stable text is stored.** Live details (a workflow's last runs and 7-day counts, a knowledge base's
   document count, an eval suite's last score) are read at query time, for the returned hits only, one query per
   kind (`_live_details`, `packages/server/tamtree_server/search_api.py:406 @ 839e43fc`). **Runs are not indexed** (O2). They are found by id prefix through the primary key, and as the newest runs
   of the workflows that matched.
5. **Secrets never reach the index.** Credentials contribute their name and type only. Their SQL never names the
   secret columns, and a test checks that (`packages/server/tests/test_search_index.py:442 @ 839e43fc`). Restricted knowledge bases do not index their document titles. Model
   `params` are not read.
6. **Access is applied when reading, not when writing.** Each kind names the permission that shows it at all
   (`SearchKind.permission`, `packages/server/tamtree_server/search_index.py:56 @ 839e43fc`; assets need
   `read:assets`; applied by `_allowed`, `packages/server/tamtree_server/search_api.py:436 @ 839e43fc`). Workflows and runs are narrowed further by project through
   `Authz.list_scope` (ADR 0027). The same rules apply to recents (O4: kept server-side in `recent_items`, which
   holds keys only and is joined to the index when read).
7. **One API, two surfaces.** `GET /api/search?q=&kinds=&limit=&offset=` returns kind groups with per-kind totals.
   The ⌘K palette and the `/search` page both use it. `/v1` and an MCP tool are later work (O5).

## Consequences

- Search has no new service and no sync lag, and it cannot see another tenant's data, because RLS covers the index
  as it covers everything else.
- Adding a kind takes one SQL file in a new `vN/`, one row in `search_sources()` and one `register_kind`. Shipped
  SQL files are immutable; a change ships as a new migration. Plugin kinds (O6) cannot add triggers, so they will
  need a host-services upsert plus the reconcile before the registry is offered through the SDK.
- Every write to a source table pays for one extra upsert, which the `WHEN` clauses keep to writes that change
  text. A bulk import of N records costs N index rows inside its own transaction.
- Relevance is good enough for names and short text: exact title, then title prefix, then trigram word similarity
  (threshold 0.5, so one-letter typos match), then `ts_rank_cd`. Semantic search (O7) would sit beside this table,
  not replace it.
- **⌘↵ only navigates** (O8): the palette never starts work. This matches the run page, which has no "run again".

## Alternatives rejected

- **(A) Live union:** ranking cannot be compared across kinds, and every new kind adds cost to every search.
- **(B) External engine:** too much for the community edition to operate. It can still be added later behind the
  same API if relevance ever needs it.
- **A Python `after_flush` hook:** there is no ORM session to hook. Writes come from Core statements in many
  modules.
