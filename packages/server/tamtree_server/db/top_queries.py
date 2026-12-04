"""The slowest queries the database has seen, from `pg_stat_statements`.

The bundled Postgres (Compose and Helm) preloads the module; an external
database needs `shared_preload_libraries = 'pg_stat_statements'` set by its
operator. `tamtree db top-queries` prints this report.
"""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

__all__ = ["OrderBy", "TopQueriesUnavailable", "TopQuery", "top_queries"]

OrderBy = Literal["total", "mean", "calls"]

_ORDER_COLUMNS: dict[OrderBy, str] = {
    "total": "total_exec_time",
    "mean": "mean_exec_time",
    "calls": "calls",
}


class TopQueriesUnavailable(RuntimeError):
    """`pg_stat_statements` is not loaded, or the extension cannot be created."""


@dataclass(frozen=True)
class TopQuery:
    calls: int
    total_ms: float
    mean_ms: float
    rows: int
    shared_blks_read: int
    query: str


async def top_queries(
    engine: AsyncEngine, *, limit: int = 20, order_by: OrderBy = "total"
) -> list[TopQuery]:
    """The `limit` most expensive statements by `order_by`. Creates the
    extension when the module is preloaded but the extension is not yet
    installed in this database (needs the owner role)."""
    column = _ORDER_COLUMNS[order_by]
    async with engine.begin() as conn:
        loaded = (
            await conn.execute(
                text(
                    "SELECT 'pg_stat_statements' = ANY("
                    "string_to_array(replace(current_setting('shared_preload_libraries'),"
                    " ' ', ''), ','))"
                )
            )
        ).scalar_one()
        if not loaded:
            raise TopQueriesUnavailable(
                "pg_stat_statements is not in shared_preload_libraries; add it to the "
                "Postgres configuration and restart the database"
            )
        try:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_stat_statements"))
        except Exception as exc:
            raise TopQueriesUnavailable(
                f"could not create the pg_stat_statements extension: {exc}"
            ) from exc
        rows = (
            await conn.execute(
                text(
                    "SELECT calls, total_exec_time, mean_exec_time, rows, shared_blks_read,"
                    " query FROM pg_stat_statements"
                    " WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())"
                    f" ORDER BY {column} DESC LIMIT :limit"
                ),
                {"limit": limit},
            )
        ).all()
    return [
        TopQuery(
            calls=int(r.calls),
            total_ms=float(r.total_exec_time),
            mean_ms=float(r.mean_exec_time),
            rows=int(r.rows),
            shared_blks_read=int(r.shared_blks_read),
            query=" ".join(str(r.query).split()),
        )
        for r in rows
    ]
