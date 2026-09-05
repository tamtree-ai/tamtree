"""T3 — the shared `usage_ledger` writer.

Seeded on the table owner, written on the NOBYPASSRLS `tamtree_engine` role —
the same split as `test_host_services_db`, and for the same reason: the ledger
is the worker's table, and a row written on a `rolbypassrls` connection proves
nothing about RLS.

The property worth pinning here is the one the five gateway call sites depend
on and cannot each re-derive: a NULL `run_id` still deduplicates. `NULL = NULL`
is NULL in SQL, so a guard written with `=` instead of `IS NOT DISTINCT FROM`
passes every time and silently stops deduplicating for exactly the authoring
spend this writer exists to record.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.usage_ledger import NS_GUARDRAIL, node_id, record_usage


async def _seed_workspace(engine: AsyncEngine, label: str) -> str:
    workspace_id = str(uuid.uuid4())
    async with engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :name, :slug)"),
            {"id": workspace_id, "name": label, "slug": f"{label}-{uuid.uuid4().hex[:10]}"},
        )
    return workspace_id


async def _rows(engine: AsyncEngine, workspace_id: str) -> list[Any]:
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        return list(
            (
                await conn.execute(
                    text(
                        "SELECT node_id, run_id, provider, tokens_in, tokens_out"
                        " FROM usage_ledger WHERE workspace_id = :ws ORDER BY node_id"
                    ),
                    {"ws": workspace_id},
                )
            ).all()
        )


def test_node_id_namespaces_are_distinct() -> None:
    """A collision here silently drops the second namespace's spend, because
    the ledger's dedupe key is `(run_id, node_id)`."""
    from tamtree_server import usage_ledger

    namespaces = [
        value
        for name, value in vars(usage_ledger).items()
        if name.startswith("NS_") and isinstance(value, str)
    ]
    assert len(namespaces) == len(set(namespaces))
    assert namespaces, "the namespace constants must not vanish"


def test_node_id_joins_its_parts() -> None:
    assert node_id(NS_GUARDRAIL, "step-1", "2") == "guardrail:step-1:2"


@pytest.mark.asyncio
async def test_a_call_with_no_tokens_writes_nothing(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Nothing to bill is not a row. A zero-token row would be
    indistinguishable from an unpriced one until `cost_source` lands."""
    workspace_id = await _seed_workspace(admin_engine, "no-tokens")
    await record_usage(
        engine_role_engine, workspace_id=workspace_id, node_id="guardrail:x:1", model="m"
    )
    assert await _rows(engine_role_engine, workspace_id) == []


@pytest.mark.asyncio
async def test_authoring_spend_ledgers_with_a_null_run_id_and_dedupes(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The case `host.ledger` cannot express at all, since `UsageEntry`
    requires a `run_id`: spend that happened outside any run."""
    workspace_id = await _seed_workspace(admin_engine, "authoring")

    async def write() -> None:
        await record_usage(
            engine_role_engine,
            workspace_id=workspace_id,
            node_id="composer:turn-7",
            provider="openrouter",
            model="openai/gpt-4o-mini",
            tokens_in=120,
            tokens_out=40,
        )

    await write()
    await write()  # `IS NOT DISTINCT FROM`, not `=` — or this lands twice

    rows = await _rows(engine_role_engine, workspace_id)
    assert len(rows) == 1
    assert rows[0].run_id is None
    assert rows[0].provider == "openrouter"
    assert (rows[0].tokens_in, rows[0].tokens_out) == (120, 40)


@pytest.mark.asyncio
async def test_distinct_node_ids_each_land(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """N judge calls in one step are N rows. The per-closure counter in the
    gateways exists for this: without it the dedupe guard would keep the first
    call's cost and throw the rest away."""
    workspace_id = await _seed_workspace(admin_engine, "many-calls")
    for call in (1, 2, 3):
        await record_usage(
            engine_role_engine,
            workspace_id=workspace_id,
            node_id=node_id(NS_GUARDRAIL, "step-a", str(call)),
            model="judge",
            tokens_in=10,
            tokens_out=1,
        )
    rows = await _rows(engine_role_engine, workspace_id)
    assert [row.node_id for row in rows] == [
        "guardrail:step-a:1",
        "guardrail:step-a:2",
        "guardrail:step-a:3",
    ]


@pytest.mark.asyncio
async def test_a_failed_write_never_reaches_the_caller(engine_role_engine: AsyncEngine) -> None:
    """Best-effort by contract: a guardrail check, an eval or a generated
    skill must not fail because its cost row could not be written."""
    await record_usage(
        engine_role_engine,
        workspace_id=str(uuid.uuid4()),  # no such workspace — the FK rejects it
        node_id="guardrail:x:1",
        tokens_in=1,
    )
