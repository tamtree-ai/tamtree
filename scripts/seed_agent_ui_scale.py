#!/usr/bin/env python3
"""Seed a *large* tool catalog into the dev workspace (task 1.6, D-AI3).

    uv run python scripts/seed_agent_ui_scale.py            # 40 servers x 15 tools
    uv run python scripts/seed_agent_ui_scale.py --purge    # remove them again

Why this exists: the agent page's attachment picker is built to stay fast when a
workspace has a hundred MCP servers behind it — search runs server-side, browse
groups load lazily. `tamtree seed --dev` produces a handful of tools, which
proves none of that. This fills the same dev workspace with a catalog big enough
that a client-side filter would visibly fall over, so the CP-A1 screenshots and
the search-latency sanity check (p50 < 300 ms) are taken against a realistic
shape rather than a toy one.

Dev/test only: it refuses under `TAMTREE_ENV=prod` before opening a connection
(the SEC-A3 boot-refusal pattern), same as `tamtree seed`.

Idempotent, and reversible. Every row it writes is marked by the server URL
prefix below, so a second run converges (no duplicates) and `--purge` removes
exactly what it added and nothing a human made. Names, descriptions and the
side_effecting/review_status mix come from a fixed-seed RNG, so two runs on two
machines produce byte-identical catalogs — screenshots are comparable.
"""

from __future__ import annotations

import argparse
import asyncio
import random
import sys
import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk.ids import uuid7
from tamtree_server.dev_tools import DEV_ACTION_ENTRYPOINT

# Every seeded server's URL starts with this; it is the marker `--purge` deletes
# by (tools cascade from mcp_servers). Deliberately a `.invalid` host - nothing
# should ever try to reach one of these.
SCALE_URL_PREFIX = "https://scale-seed.invalid/mcp/"
BUILTIN_NAME_PREFIX = "Scale demo: "

DEFAULT_SERVERS = 40
DEFAULT_TOOLS_PER_SERVER = 15
DEFAULT_BUILTIN_TOOLS = 12
RNG_SEED = 20260718  # the subproject date - any fixed value would do

# Plausible-looking product names, cycled with a numeric suffix once exhausted,
# so 40 servers read like a real integrations list rather than "Server 37".
_VENDORS = (
    "GitHub",
    "Jira",
    "Slack",
    "Notion",
    "Linear",
    "Zendesk",
    "Salesforce",
    "HubSpot",
    "Stripe",
    "Shopify",
    "Intercom",
    "Asana",
    "Confluence",
    "PagerDuty",
    "Datadog",
    "Sentry",
    "Figma",
    "Airtable",
    "Dropbox",
    "Google Drive",
    "Gmail",
    "Calendar",
    "Twilio",
    "SendGrid",
    "Segment",
    "Snowflake",
    "BigQuery",
    "Looker",
    "Tableau",
    "Miro",
    "Trello",
    "Monday",
    "Freshdesk",
    "Front",
    "Zoom",
    "Box",
    "Okta",
    "Auth0",
    "Cloudflare",
    "Vercel",
)

# (verb, object) pairs -> "Create issue" / "Search issues". The verb decides
# whether the tool is side-effecting, so the amber "Asks for approval" badge
# lands on the rows a reader would expect it on.
_READ_VERBS = ("List", "Search", "Get", "Fetch", "Summarize")
_WRITE_VERBS = ("Create", "Update", "Delete", "Send", "Archive")
_OBJECTS = (
    "issue",
    "ticket",
    "message",
    "document",
    "record",
    "comment",
    "user",
    "project",
    "attachment",
    "report",
    "event",
    "channel",
    "label",
    "milestone",
    "webhook",
    "invoice",
    "contact",
    "deal",
    "board",
    "page",
)


def _vendor_name(index: int) -> str:
    base = _VENDORS[index % len(_VENDORS)]
    cycle = index // len(_VENDORS)
    return base if cycle == 0 else f"{base} ({cycle + 1})"


def _tool_names(rng: random.Random, count: int) -> list[tuple[str, bool]]:
    """`count` distinct (name, side_effecting) pairs for one server."""
    pairs: list[tuple[str, bool]] = []
    seen: set[str] = set()
    while len(pairs) < count:
        write = rng.random() < 0.45
        verb = rng.choice(_WRITE_VERBS if write else _READ_VERBS)
        obj = rng.choice(_OBJECTS)
        name = f"{verb} {obj}" if write or verb == "Get" else f"{verb} {obj}s"
        if name in seen:
            continue
        seen.add(name)
        pairs.append((name, write))
    return pairs


def _review_status(rng: random.Random) -> str:
    """Mostly approved - the picker only offers approved tools, and a catalog
    that is 30% suspended would make the picker look emptier than it is."""
    roll = rng.random()
    if roll < 0.06:
        return "suspended"
    if roll < 0.14:
        return "pending_review"
    return "approved"


async def _workspace_id(conn: AsyncConnection, slug: str) -> str:
    row = (
        await conn.execute(text("SELECT id FROM workspaces WHERE slug = :slug"), {"slug": slug})
    ).first()
    if row is None:
        raise SystemExit(f"no workspace with slug {slug!r} - run `uv run tamtree seed --dev` first")
    return str(row.id)


async def _purge(conn: AsyncConnection, workspace_id: str) -> tuple[int, int]:
    """Delete the seeded servers (their tools cascade) and the seeded natives."""
    tools = (
        await conn.execute(
            text(
                "DELETE FROM tools WHERE workspace_id = :ws AND (name LIKE :prefix"
                " OR mcp_server_id IN (SELECT id FROM mcp_servers WHERE workspace_id = :ws"
                " AND url LIKE :url))"
            ),
            {
                "ws": workspace_id,
                "prefix": f"{BUILTIN_NAME_PREFIX}%",
                "url": f"{SCALE_URL_PREFIX}%",
            },
        )
    ).rowcount
    servers = (
        await conn.execute(
            text("DELETE FROM mcp_servers WHERE workspace_id = :ws AND url LIKE :url"),
            {"ws": workspace_id, "url": f"{SCALE_URL_PREFIX}%"},
        )
    ).rowcount
    return servers, tools


async def _seed(
    conn: AsyncConnection,
    workspace_id: str,
    *,
    servers: int,
    tools_per_server: int,
    builtin_tools: int,
) -> tuple[int, int]:
    rng = random.Random(RNG_SEED)
    server_rows = []
    for index in range(servers):
        server_rows.append(
            {
                "id": str(uuid7()),
                "ws": workspace_id,
                "name": f"{_vendor_name(index)} MCP",
                "url": f"{SCALE_URL_PREFIX}{index:03d}",
                # A few unhealthy sources so the browse list's status dots have
                # something to show.
                "status": "error" if index % 13 == 7 else "healthy",
            }
        )
    if server_rows:
        await conn.execute(
            text(
                "INSERT INTO mcp_servers (id, workspace_id, name, url, status)"
                " VALUES (:id, :ws, :name, :url, CAST(:status AS mcp_server_status))"
                " ON CONFLICT (workspace_id, name) DO NOTHING"
            ),
            server_rows,
        )

    # Re-read: a rerun keeps the ids the first run wrote, not the ones just
    # generated, so the tool inserts below hang off the rows that exist.
    existing = {
        row.url: str(row.id)
        for row in (
            await conn.execute(
                text("SELECT id, url FROM mcp_servers WHERE workspace_id = :ws AND url LIKE :url"),
                {"ws": workspace_id, "url": f"{SCALE_URL_PREFIX}%"},
            )
        ).all()
    }

    mcp_rows = []
    for server in server_rows:
        server_id = existing[str(server["url"])]
        for name, side_effecting in _tool_names(rng, tools_per_server):
            action = "Takes an action on your behalf." if side_effecting else "Read-only."
            mcp_rows.append(
                {
                    "id": str(uuid7()),
                    "ws": workspace_id,
                    "name": name,
                    "desc": f"{name} in {server['name']}. {action}",
                    "server": server_id,
                    "mcp_tool_name": name.lower().replace(" ", "_"),
                    "side_effecting": side_effecting,
                    "review_status": _review_status(rng),
                }
            )
    if mcp_rows:
        # Guarded by the table's own UNIQUE (workspace_id, mcp_server_id,
        # mcp_tool_name) - a rerun writes nothing.
        await conn.execute(
            text(
                "INSERT INTO tools (id, workspace_id, name, description, kind, mcp_server_id,"
                " mcp_tool_name, side_effecting, review_status)"
                " VALUES (:id, :ws, :name, :desc, 'mcp_external', CAST(:server AS uuid),"
                " :mcp_tool_name, :side_effecting, CAST(:review_status AS tool_review_status))"
                " ON CONFLICT (workspace_id, mcp_server_id, mcp_tool_name) DO NOTHING"
            ),
            mcp_rows,
        )

    native_rows = []
    for index in range(builtin_tools):
        name, side_effecting = _tool_names(rng, 1)[0]
        action = "Takes an action." if side_effecting else "Read-only."
        native_rows.append(
            {
                "id": str(uuid7()),
                "ws": workspace_id,
                "name": f"{BUILTIN_NAME_PREFIX}{name} {index + 1}",
                "desc": f"Built-in demo tool. {action}",
                "side_effecting": side_effecting,
                "review_status": _review_status(rng),
            }
        )
    if native_rows:
        # That unique index is on a nullable column, so it does not constrain
        # rows with no server - the natives get an explicit name guard instead.
        await conn.execute(
            text(
                "INSERT INTO tools (id, workspace_id, name, description, kind, side_effecting,"
                " review_status, entrypoint)"
                " SELECT :id, :ws, :name, :desc, 'native', :side_effecting,"
                " CAST(:review_status AS tool_review_status), :entrypoint"
                " WHERE NOT EXISTS (SELECT 1 FROM tools WHERE workspace_id = :ws"
                " AND name = :name AND mcp_server_id IS NULL)"
            ),
            [row | {"entrypoint": DEV_ACTION_ENTRYPOINT} for row in native_rows],
        )
    return len(server_rows), len(mcp_rows) + len(native_rows)


async def _counts(conn: AsyncConnection, workspace_id: str) -> tuple[int, int]:
    servers = (
        await conn.execute(
            text("SELECT count(*) FROM mcp_servers WHERE workspace_id = :ws"), {"ws": workspace_id}
        )
    ).scalar_one()
    tools = (
        await conn.execute(
            text("SELECT count(*) FROM tools WHERE workspace_id = :ws"), {"ws": workspace_id}
        )
    ).scalar_one()
    return int(servers), int(tools)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--servers", type=int, default=DEFAULT_SERVERS)
    parser.add_argument("--tools-per-server", type=int, default=DEFAULT_TOOLS_PER_SERVER)
    parser.add_argument("--builtin-tools", type=int, default=DEFAULT_BUILTIN_TOOLS)
    parser.add_argument(
        "--workspace-slug",
        default="tamtree-dev",
        help="the workspace to fill (default: the dev seed's)",
    )
    parser.add_argument("--purge", action="store_true", help="delete the seeded rows and exit")
    args = parser.parse_args(argv)

    from tamtree_server.settings import Settings

    settings = Settings()
    if settings.env == "prod":
        print(
            "seed_agent_ui_scale is dev-only - refusing under TAMTREE_ENV=prod (SEC-A3)",
            file=sys.stderr,
        )
        return 2

    from tamtree_server.db import create_engine

    async def _run() -> None:
        engine = create_engine(settings.database_url)
        started = time.monotonic()
        try:
            async with engine.begin() as conn:
                workspace_id = await _workspace_id(conn, args.workspace_slug)
                # RLS context for every workspace-scoped write below, exactly as
                # `seed_dev` does it.
                await conn.execute(
                    text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
                )
                if args.purge:
                    servers, tools = await _purge(conn, workspace_id)
                    print(f"purged {servers} seeded MCP servers and {tools} tools")
                else:
                    await _seed(
                        conn,
                        workspace_id,
                        servers=args.servers,
                        tools_per_server=args.tools_per_server,
                        builtin_tools=args.builtin_tools,
                    )
                total_servers, total_tools = await _counts(conn, workspace_id)
                elapsed = time.monotonic() - started
                print(
                    f"workspace {args.workspace_slug} now holds {total_servers} MCP servers"
                    f" and {total_tools} tools ({elapsed:.1f}s)"
                )
        finally:
            await engine.dispose()

    asyncio.run(_run())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
