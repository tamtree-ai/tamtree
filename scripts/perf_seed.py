#!/usr/bin/env python3
"""Build a scratch database with a synthetic multi-tenant dataset, for
`scripts/perf_check.py`.

    make perf-seed                       # full shape: 2M runs, 1M conversations
    make perf-seed PERF_SCALE=0.1        # a tenth, for a quick look

Why this exists: on a dev database one workspace owns every row and the
tables are small, so the planner picks a sequential scan everywhere and a
missing index is invisible. Plan shape only shows on data shaped like a
shared deployment: many tenants, skewed, with history. This builds that shape
in its own database (`tamtree_perf` by default) on the same server as the
owner URL, migrated to head, and never touches the dev database.

The shape, at scale 1.0:

- 2,000 workspaces, 5 flows each.
- Workspace 1 is a *quiet old* tenant: 100K runs, all more than 200 days old.
- 1.9M newer runs spread over the other workspaces with a heavy skew (a few
  tenants own most of them); the last workspace has only a few hundred.
- 300K end users and 1M conversations, each tied to one end user and one of
  that end user's workspace's flows.
- Workspace 2, the busiest (~75K runs in the last 90 days at scale 1.0), has
  a published version 1 of each flow, 30 agent nodes of ~10 KB in all (large
  enough to be TOASTed, as real definitions are), and one `usage_ledger` row
  per run of the last 90 days: what the agents page's rollup reads.

Ids are deterministic (see `perf_ids`), so the checks can name a tenant or a
flow without querying for it. The random spread is seeded, so two runs
produce the same data. Triggers and FK checks are off while seeding
(`session_replication_role = replica`): the counters they maintain are not
what is measured, and they would multiply the seeding time.

Dev/test only: refuses under `TAMTREE_ENV=prod`, and refuses a target database
whose name does not start with `tamtree_perf`.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
import time

from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

DEFAULT_ADMIN_URL = "postgresql+asyncpg://tamtree:tamtree@localhost:5432/tamtree"
DEFAULT_DB = "tamtree_perf"

# The quiet old tenant, and the small recent one, by workspace number.
OLD_TENANT = 1
BUSY_TENANT = 2
FLOWS_PER_WORKSPACE = 5


def perf_ids_sql() -> str:
    """SQL helpers that turn a number into the ids the checks use."""
    return """
CREATE OR REPLACE FUNCTION perf_ws(n bigint) RETURNS uuid LANGUAGE sql IMMUTABLE AS
  $$ SELECT ('00000000-0000-4000-8000-' || lpad(to_hex(n), 12, '0'))::uuid $$;
CREATE OR REPLACE FUNCTION perf_flow(ws bigint, k bigint) RETURNS uuid LANGUAGE sql IMMUTABLE AS
  $$ SELECT ('00000000-0000-4000-9000-' || lpad(to_hex(ws * 16 + k), 12, '0'))::uuid $$;
CREATE OR REPLACE FUNCTION perf_end_user(n bigint) RETURNS uuid LANGUAGE sql IMMUTABLE AS
  $$ SELECT ('00000000-0000-4000-a000-' || lpad(to_hex(n), 12, '0'))::uuid $$;
-- A version-7 uuid for a timestamp, so run ids are time-ordered as in the product.
CREATE OR REPLACE FUNCTION perf_uuid7(ts timestamptz) RETURNS uuid LANGUAGE sql VOLATILE AS
  $$ SELECT (lpad(to_hex((extract(epoch FROM ts) * 1000)::bigint), 12, '0')
             || '7' || substr(md5(random()::text), 1, 3)
             || '8' || substr(md5(random()::text), 1, 15))::uuid $$;
"""


def seed_sql(scale: float) -> list[tuple[str, str]]:
    last_flow = FLOWS_PER_WORKSPACE - 1
    tenants = max(10, round(2000 * scale))
    old_runs = max(1000, round(100_000 * scale))
    new_runs = max(10_000, round(1_900_000 * scale))
    end_users = max(1000, round(300_000 * scale))
    conversations = max(5000, round(1_000_000 * scale))
    small = tenants  # the last workspace: kept small and recent
    return [
        ("seed", "SELECT setseed(0.42)"),
        (
            f"{tenants} workspaces",
            f"INSERT INTO workspaces (id, name, slug)"
            f" SELECT perf_ws(g), 'perf ' || g, 'perf-' || g FROM generate_series(1, {tenants}) g",
        ),
        (
            f"{tenants * FLOWS_PER_WORKSPACE} flows",
            f"INSERT INTO flows (id, workspace_id, name, flow_type, is_active)"
            f" SELECT perf_flow(w, k), perf_ws(w), 'flow ' || w || '.' || k,"
            f" CASE WHEN k = 0 THEN 'crew' ELSE 'pipeline' END::flow_kind, true"
            f" FROM generate_series(1, {tenants}) w, generate_series(0, {last_flow}) k",
        ),
        (
            f"{old_runs} old runs (workspace {OLD_TENANT})",
            f"INSERT INTO runs (id, workspace_id, flow_id, flow_version, status, trigger_type,"
            f" created_at, started_at, completed_at, updated_at)"
            f" SELECT perf_uuid7(t), perf_ws({OLD_TENANT}),"
            f" perf_flow({OLD_TENANT}, 1 + g % {last_flow}), 1,"
            f" 'succeeded', 'api', t, t, t + interval '2 seconds', t"
            f" FROM (SELECT g, now() - interval '400 days'"
            f" + (g::float / {old_runs}) * interval '200 days' AS t"
            f" FROM generate_series(1, {old_runs}) g) s",
        ),
        (
            f"{new_runs} newer runs, skewed",
            f"INSERT INTO runs (id, workspace_id, flow_id, flow_version, status, trigger_type,"
            f" created_at, started_at, completed_at, updated_at)"
            f" SELECT perf_uuid7(t), perf_ws(w), perf_flow(w, 1 + g % {last_flow}), 1,"
            f" CASE WHEN g % 20 = 0 THEN 'failed' ELSE 'succeeded' END::run_status,"
            f" CASE WHEN g % 3 = 0 THEN 'webhook' ELSE 'api' END::trigger_kind,"
            f" t, t, t + interval '2 seconds', t"
            f" FROM (SELECT g, 2 + floor(({tenants} - 3) * power(random(), 3))::bigint AS w,"
            f" now() - interval '180 days' + (g::float / {new_runs}) * interval '180 days' AS t"
            f" FROM generate_series(1, {new_runs}) g) s",
        ),
        (
            f"recent runs for the small workspace {small}",
            f"INSERT INTO runs (id, workspace_id, flow_id, flow_version, status, trigger_type,"
            f" created_at, started_at, completed_at, updated_at)"
            f" SELECT perf_uuid7(t), perf_ws({small}), perf_flow({small}, 1), 1,"
            f" 'succeeded', 'api', t, t, t, t"
            f" FROM (SELECT now() - g * interval '1 hour' AS t FROM generate_series(1, 443) g) s",
        ),
        (
            f"{end_users} end users",
            f"INSERT INTO end_users (id, workspace_id, display_name, created_at, updated_at)"
            f" SELECT perf_end_user(g), perf_ws(1 + g % {tenants}), 'visitor ' || g,"
            f" now() - (g::float / {end_users}) * interval '180 days',"
            f" now() - (g::float / {end_users}) * interval '180 days'"
            f" FROM generate_series(1, {end_users}) g",
        ),
        (
            f"{conversations} conversations",
            # Conversation c belongs to end user e = 1 + c % end_users, so it
            # sits in that end user's workspace, on that workspace's crew flow.
            f"INSERT INTO conversations (id, workspace_id, flow_id, end_user_id, created_at,"
            f" last_active_at, updated_at)"
            f" SELECT perf_uuid7(t), perf_ws(1 + e % {tenants}), perf_flow(1 + e % {tenants}, 0),"
            f" perf_end_user(e), t, t, t"
            f" FROM (SELECT 1 + g % {end_users} AS e,"
            f" now() - (g::float / {conversations}) * interval '180 days' AS t"
            f" FROM generate_series(1, {conversations}) g) s",
        ),
        (
            f"flow versions for workspace {BUSY_TENANT}",
            # Node n of flow k names agent perf_end_user(1000 * k + n) (any
            # uuid will do). The md5 padding keeps the definition from
            # compressing below the TOAST threshold.
            f"INSERT INTO flow_versions (workspace_id, flow_id, version, definition)"
            f" SELECT perf_ws({BUSY_TENANT}), perf_flow({BUSY_TENANT}, k), 1,"
            f" jsonb_build_object('nodes', (SELECT jsonb_agg(jsonb_build_object("
            f"  'id', 'node_' || n, 'type', 'tamtree.agent_step',"
            f"  'params', jsonb_build_object('agent_id', perf_end_user(1000 * k + n)::text,"
            f"   'prompt', (SELECT string_agg(md5(k || ':' || n || ':' || i), ' ')"
            f"              FROM generate_series(1, 9) i))))"
            f"  FROM generate_series(0, 29) n))"
            f" FROM generate_series(0, {last_flow}) k",
        ),
        (
            "usage_ledger partitions for the last 90 days",
            "SELECT tamtree_ensure_partition('usage_ledger', m, m + interval '1 month')"
            " FROM generate_series(date_trunc('month', now() - interval '90 days'),"
            " date_trunc('month', now()), interval '1 month') m",
        ),
        (
            f"usage ledger for workspace {BUSY_TENANT}, last 90 days",
            f"INSERT INTO usage_ledger (workspace_id, run_id, node_id, provider, model,"
            f" tokens_in, tokens_out, cost_usd, created_at)"
            f" SELECT r.workspace_id, r.id, 'node_' || (abs(hashtext(r.id::text)) % 30),"
            f" 'openai', 'gpt-x', 100, 20, 0.001, r.created_at"
            f" FROM runs r WHERE r.workspace_id = perf_ws({BUSY_TENANT})"
            f" AND r.created_at >= now() - interval '90 days'",
        ),
    ]


async def _exec(url: str, statements: list[tuple[str, str]], *, autocommit: bool) -> None:
    engine = create_async_engine(
        url, isolation_level="AUTOCOMMIT" if autocommit else "READ COMMITTED"
    )
    try:
        async with engine.begin() as conn:
            for label, sql in statements:
                started = time.monotonic()
                await conn.execute(text(sql))
                print(f"  {label}: {time.monotonic() - started:.1f}s", flush=True)
    finally:
        await engine.dispose()


async def _seed(target_url: str, scale: float) -> None:
    engine = create_async_engine(target_url)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SET LOCAL session_replication_role = replica"))
            for statement in perf_ids_sql().strip().split(";\n"):
                if statement.strip():
                    await conn.execute(text(statement))
            for label, sql in seed_sql(scale):
                started = time.monotonic()
                await conn.execute(text(sql))
                print(f"  {label}: {time.monotonic() - started:.1f}s", flush=True)
    finally:
        await engine.dispose()
    await _exec(target_url, [("analyze", "ANALYZE")], autocommit=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--admin-url",
        default=os.environ.get("TAMTREE_DATABASE_URL", DEFAULT_ADMIN_URL),
        help="owner URL of the server to build the scratch database on",
    )
    parser.add_argument("--db", default=DEFAULT_DB, help="scratch database name")
    parser.add_argument("--scale", type=float, default=1.0, help="1.0 = 2M runs")
    args = parser.parse_args()

    if os.environ.get("TAMTREE_ENV") == "prod":
        print("refusing: TAMTREE_ENV=prod", file=sys.stderr)
        return 2
    if not args.db.startswith(DEFAULT_DB):
        print(f"refusing: the scratch database name must start with {DEFAULT_DB}", file=sys.stderr)
        return 2
    if not 0 < args.scale <= 10:
        print("refusing: --scale must be in (0, 10]", file=sys.stderr)
        return 2

    admin = make_url(args.admin_url)
    target = admin.set(database=args.db).render_as_string(hide_password=False)
    print(f"scratch database {args.db} on {admin.host}:{admin.port}")
    asyncio.run(
        _exec(
            admin.render_as_string(hide_password=False),
            [
                ("drop", f'DROP DATABASE IF EXISTS "{args.db}" WITH (FORCE)'),
                ("create", f'CREATE DATABASE "{args.db}"'),
            ],
            autocommit=True,
        )
    )
    print("migrating to head")
    env = {**os.environ, "TAMTREE_DATABASE_URL": target, "TAMTREE_ENV": "dev"}
    env.pop("TAMTREE_DATABASE_URL_RUNTIME", None)
    env.pop("TAMTREE_ENGINE_DATABASE_URL", None)
    subprocess.run(["uv", "run", "tamtree", "db", "upgrade", "--core-only"], env=env, check=True)
    print(f"seeding at scale {args.scale}")
    started = time.monotonic()
    asyncio.run(_seed(target, args.scale))
    print(f"done in {time.monotonic() - started:.0f}s; now `make perf-check`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
