"""The executions list's `order` (list-sort-filter LS5): `/api/runs` and
`/api/runs/grouped` sort the whole workspace server-side and page on a keyset
cursor, so "most expensive first" is the most expensive overall, not of the
pages loaded so far.

Runs are written directly, with timestamps relative to now so the default
cost/duration window (`SORT_WINDOW_DAYS`) covers them. Every order is checked
against the rule written out in Python: the figure in the asked direction,
missing figures last either way, ties broken by id in the same direction.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_kernel.ids import uuid7
from tests import test_run_grouping as grouping
from tests.test_run_grouping import Seed, _flow, _keys, _workspace_of

# The grouping tests' app and seeding fixtures, reused as they are.
api = grouping.api
object_store = grouping.object_store
registry = grouping.registry

ORDERS = ["started", "-started", "duration", "-duration", "cost", "-cost"]
NOW = datetime.now(UTC)


async def _run(
    conn: AsyncConnection,
    ws: str,
    flow_id: str,
    *,
    days_ago: float = 1,
    cost: float = 0,
    duration_ms: int | None = 1000,
    status: str = "succeeded",
    conversation_id: str | None = None,
) -> str:
    """A run created `days_ago`; `duration_ms=None` leaves it unfinished."""
    run_id = str(uuid7())
    created = NOW - timedelta(days=days_ago)
    started = created + timedelta(seconds=1)
    completed = None if duration_ms is None else started + timedelta(milliseconds=duration_ms)
    await conn.execute(
        text(
            "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status, trigger_type,"
            " conversation_id, total_cost_usd, created_at, started_at, completed_at)"
            " VALUES (:id, :ws, :flow, 1, CAST(:status AS run_status), :trigger, :conv,"
            " :cost, :created, :started, :completed)"
        ),
        {
            "id": run_id,
            "ws": ws,
            "flow": flow_id,
            "status": status,
            "trigger": "chat" if conversation_id else "webhook",
            "conv": conversation_id,
            "cost": cost,
            "created": created,
            "started": started,
            "completed": completed,
        },
    )
    if conversation_id is not None:
        await conn.execute(
            text(
                "UPDATE conversations SET last_active_at = GREATEST(last_active_at, :at)"
                " WHERE id = :id"
            ),
            {"at": created, "id": conversation_id},
        )
    return run_id


async def _other_workspace_run(conn: AsyncConnection) -> None:
    """The most expensive, longest run anywhere, in someone else's workspace:
    any order that leaked past the tenant would put it first."""
    other_ws = str(uuid.uuid4())
    await conn.execute(
        text("INSERT INTO workspaces (id, name, slug) VALUES (:id, 'other', :slug)"),
        {"id": other_ws, "slug": f"other-{other_ws[:8]}"},
    )
    other_flow = str(uuid.uuid4())
    await conn.execute(
        text("INSERT INTO flows (id, workspace_id, name) VALUES (:id, :ws, 'theirs')"),
        {"id": other_flow, "ws": other_ws},
    )
    await _run(conn, other_ws, other_flow, cost=999, duration_ms=10**9)


async def _page_through(api: httpx.AsyncClient, path: str, limit: int) -> list[str]:
    """Every key the list returns, following `next_cursor` to the end."""
    seen: list[str] = []
    cursor: str | None = None
    for _ in range(50):
        query = f"{path}&limit={limit}" + (f"&cursor={cursor}" if cursor else "")
        response = await api.get(query)
        assert response.status_code == 200, response.text
        page = response.json()
        seen += _keys(page) if "/grouped" in path else [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            return seen
    raise AssertionError("paging never ended")


def _expected(rows: dict[str, tuple[Any, ...]], order: str) -> list[str]:
    """The LS5 rule over `{key: (started, duration, cost, kind_rank)}`:
    the figure in the asked direction, missing figures last either way, then
    kind (a run above a chat when descending) and id in the same direction."""
    descending = order.startswith("-")
    column = {"started": 0, "duration": 1, "cost": 2}[order.lstrip("-")]
    present = [key for key, row in rows.items() if row[column] is not None]
    missing = [key for key, row in rows.items() if row[column] is None]

    def by(key: str) -> tuple[Any, ...]:
        row = rows[key]
        return (row[column], row[3], uuid.UUID(key))

    def tail(key: str) -> tuple[Any, ...]:
        return (rows[key][3], uuid.UUID(key))

    return sorted(present, key=by, reverse=descending) + sorted(
        missing, key=tail, reverse=descending
    )


@pytest.fixture
async def flat(api: httpx.AsyncClient, admin_engine: AsyncEngine) -> dict[str, Any]:
    """Seven runs: ties on cost and on duration, two still going (no figure),
    one older than the default window."""
    flow = await _flow(api, "sorted flow")
    ws = await _workspace_of(admin_engine, flow["id"])
    rows: dict[str, tuple[Any, ...]] = {}
    seeds: list[dict[str, Any]] = [
        {"cost": 0.5, "duration_ms": 1000},
        {"cost": 0.5, "duration_ms": 3000},
        {"cost": 1.0, "duration_ms": 2000},
        {"status": "running", "duration_ms": None},
        {"status": "queued", "duration_ms": None},
        {"cost": 0.1, "duration_ms": 1000},
    ]
    async with admin_engine.begin() as conn:
        for index, seed in enumerate(seeds):
            run_id = await _run(conn, ws, flow["id"], days_ago=6 - index, **seed)
            moving = seed.get("status") in ("running", "queued")
            rows[run_id] = (
                uuid.UUID(run_id),  # `started` is the run id (uuid7)
                seed["duration_ms"],
                None if moving else Decimal(str(seed["cost"])),
                1,
            )
        old = await _run(conn, ws, flow["id"], days_ago=40, cost=2.0, duration_ms=9000)
        await _other_workspace_run(conn)
    return {"rows": rows, "old": old, "flow": flow["id"]}


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("limit", [1, 2, 3])
async def test_the_flat_list_pages_in_order_with_no_gaps_or_repeats(
    api: httpx.AsyncClient, flat: dict[str, Any], order: str, limit: int
) -> None:
    rows = flat["rows"]
    if order.lstrip("-") == "started":
        # `started` honours whatever window the caller sent; send the same one
        # the figure orders default to, so all three compare like for like.
        path = f"/api/runs?order={order}&since=30"
    else:
        path = f"/api/runs?order={order}"

    seen = await _page_through(api, path, limit)

    assert seen == _expected(rows, order)
    assert len(seen) == len(set(seen))


async def test_a_figure_order_reads_the_default_window_unless_told_otherwise(
    api: httpx.AsyncClient, flat: dict[str, Any]
) -> None:
    """No index serves cost or duration, so without `since` they read the last
    30 days (decision O1). A wider window is the caller's to ask for."""
    default = (await api.get("/api/runs?order=-cost")).json()
    assert flat["old"] not in [item["id"] for item in default["items"]]

    wider = (await api.get("/api/runs?order=-cost&since=90")).json()
    assert wider["items"][0]["id"] == flat["old"]


async def test_the_default_order_is_unchanged(api: httpx.AsyncClient, flat: dict[str, Any]) -> None:
    explicit = (await api.get("/api/runs?order=-started&since=90")).json()
    implicit = (await api.get("/api/runs?since=90")).json()
    assert explicit == implicit
    ids = [item["id"] for item in implicit["items"]]
    assert ids == sorted(ids, key=uuid.UUID, reverse=True)


@pytest.mark.parametrize("path", ["/api/runs", "/api/runs/grouped"])
async def test_an_unknown_order_is_refused(api: httpx.AsyncClient, path: str) -> None:
    for bad in ("name", "--cost", "-", "Cost"):
        response = await api.get(f"{path}?order={bad}")
        assert response.status_code == 422, bad


@pytest.mark.parametrize("path", ["/api/runs", "/api/runs/grouped"])
async def test_a_cursor_from_another_order_is_refused(
    api: httpx.AsyncClient, flat: dict[str, Any], path: str
) -> None:
    """A cursor names a place in one order; replayed under another it is a
    422, not a page that silently skips or repeats rows."""
    by_started = (await api.get(f"{path}?limit=1&since=30")).json()
    by_cost = (await api.get(f"{path}?limit=1&order=-cost")).json()

    crossed = await api.get(f"{path}?limit=1&order=-cost&cursor={by_started['next_cursor']}")
    assert crossed.status_code == 422
    crossed = await api.get(f"{path}?limit=1&order=-started&cursor={by_cost['next_cursor']}")
    assert crossed.status_code == 422


@pytest.fixture
async def grouped(api: httpx.AsyncClient, admin_engine: AsyncEngine) -> dict[str, Any]:
    """Runs outside any chat and two chats, ranked by their totals:

    - chat A: three turns costing 0.25 + 0.5 + 0.25 = 1.0, 6000 ms in all
    - chat B: one turn, still running — cost 0, duration 0 (a chat's totals
      are never missing, only the turns that finished count)
    - runs: 1.0 (ties chat A), 0.3, and one still going (no figure)
    """
    hooks = await _flow(api, "webhook flow")
    crew = await _flow(api, "support crew")
    ws = await _workspace_of(admin_engine, hooks["id"])
    rows: dict[str, tuple[Any, ...]] = {}
    async with admin_engine.begin() as conn:
        seed = Seed(conn, ws)
        chat_a = await seed.conversation(crew["id"])
        chat_b = await seed.conversation(crew["id"])
        for days, cost in ((5, 0.25), (4, 0.5), (3, 0.25)):
            await _run(
                conn,
                ws,
                crew["id"],
                days_ago=days,
                cost=cost,
                duration_ms=2000,
                conversation_id=chat_a,
            )
        await _run(
            conn,
            ws,
            crew["id"],
            days_ago=1,
            status="running",
            duration_ms=None,
            conversation_id=chat_b,
        )
        tie = await _run(conn, ws, hooks["id"], days_ago=6, cost=1.0, duration_ms=6000)
        cheap = await _run(conn, ws, hooks["id"], days_ago=2, cost=0.3, duration_ms=500)
        going = await _run(conn, ws, hooks["id"], days_ago=0.5, status="running", duration_ms=None)
        await _other_workspace_run(conn)
        last_active = {
            str(row.id): row.last_active_at
            for row in await conn.execute(
                text("SELECT id, last_active_at FROM conversations WHERE workspace_id = :ws"),
                {"ws": ws},
            )
        }
    created = {tie: 6, cheap: 2, going: 0.5}
    # kind rank: 0 conversation, 1 run (`run` sorts above at a tie when descending)
    rows[chat_a] = (last_active[chat_a], 6000, Decimal("1.0"), 0)
    rows[chat_b] = (last_active[chat_b], 0, Decimal("0"), 0)
    rows[tie] = (NOW - timedelta(days=created[tie]), 6000, Decimal("1.0"), 1)
    rows[cheap] = (NOW - timedelta(days=created[cheap]), 500, Decimal("0.3"), 1)
    rows[going] = (NOW - timedelta(days=created[going]), None, None, 1)
    return {"rows": rows, "chat_a": chat_a, "tie": tie}


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("limit", [1, 2])
async def test_the_grouped_list_follows_the_same_order(
    api: httpx.AsyncClient, grouped: dict[str, Any], order: str, limit: int
) -> None:
    seen = await _page_through(api, f"/api/runs/grouped?order={order}&since=30", limit)

    assert seen == _expected(grouped["rows"], order)
    assert len(seen) == len(set(seen))


async def test_a_chat_ranks_by_the_totals_its_row_shows(
    api: httpx.AsyncClient, grouped: dict[str, Any]
) -> None:
    page = (await api.get("/api/runs/grouped?order=-cost")).json()
    # A run and a chat both at 1.0: the run first, as at an equal `started`.
    assert _keys(page)[:2] == [grouped["tie"], grouped["chat_a"]]
    chat = page["items"][1]["conversation"]
    assert chat["total_cost_usd"] == pytest.approx(1.0)
    assert chat["duration_ms"] == 6000
