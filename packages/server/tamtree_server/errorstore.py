"""D-E7 `error_reports` persistence — the `ErrorReporter` seam, on Postgres.

The activity error boundary calls this once per captured failure, *before* it
sanitizes and re-raises. That ordering is the whole point: what the tenant is
spared is on file the moment they are spared it.

Two properties this module owes the boundary:

- **It never raises at the caller.** A report that cannot be written must not
  turn one failed run into two. The boundary's fallback logs the identical
  payload, so the ref still resolves — see `activities/boundary.py::_report`.
- **It writes outside any caller transaction.** The failure being reported may
  well have poisoned the caller's transaction (the motivating incident was a
  `ProgrammingError` mid-statement); a report that shares that transaction is
  a report that rolls back with it.

No RLS context is set: `error_reports` has no tenant policy by design (see
migration 0073), and the worker role holds INSERT and nothing else.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import ErrorReport

__all__ = ["PostgresErrorReporter"]

logger = logging.getLogger(__name__)

_INSERT = text(
    "INSERT INTO error_reports"
    " (ref, code, category, workspace_id, run_id, activity, attempt,"
    "  exception_class, message, traceback, context)"
    " VALUES (:ref, :code, :category, CAST(:workspace_id AS uuid),"
    "  CAST(:run_id AS uuid), :activity, :attempt, :exception_class,"
    "  :message, :traceback, CAST(:context AS jsonb))"
    # An activity attempt can be redelivered after the insert committed
    # (at-least-once): the same ref then arrives twice and the second is a
    # no-op, not a crash. No conflict *target* — naming `(ref)` makes Postgres
    # read the index to infer it, which needs SELECT, and the whole point of
    # this table is that the worker cannot read a traceback back.
    " ON CONFLICT DO NOTHING"
)


def _uuid_or_none(value: str | None) -> str | None:
    """Coordinates are best-effort context, not keys. A payload whose
    `run_id` is a test string rather than a uuid must still produce a report —
    dropping the column beats dropping the row."""
    if not value:
        return None
    try:
        from uuid import UUID

        return str(UUID(value))
    except (ValueError, AttributeError, TypeError):
        return None


_PURGE = text(
    "DELETE FROM error_reports WHERE ref IN ("
    "  SELECT ref FROM error_reports WHERE created_at < :cutoff LIMIT :limit"
    ")"
)

#: Bound on one sweep tick. The cutoff is absolute, so a backlog simply drains
#: over several days instead of holding one long transaction.
_PURGE_LIMIT = 50_000


class PostgresErrorReporter:
    """`ErrorReporter` on the worker's engine connection."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def purge_expired(self, *, now: datetime, retention_days: int) -> int:
        """§10.4 daily sweep: drop reports past the retention window."""
        cutoff = now - timedelta(days=max(retention_days, 1))
        async with self._engine.begin() as conn:
            result = await conn.execute(_PURGE, {"cutoff": cutoff, "limit": _PURGE_LIMIT})
        return int(result.rowcount or 0)

    async def report(self, report: ErrorReport) -> None:
        params: dict[str, Any] = {
            "ref": report.ref,
            "code": report.code,
            "category": report.category,
            "workspace_id": _uuid_or_none(report.workspace_id),
            "run_id": _uuid_or_none(report.run_id),
            "activity": report.activity,
            "attempt": report.attempt,
            "exception_class": report.exception_class,
            "message": report.message,
            "traceback": report.traceback,
            "context": json.dumps(report.context, default=str),
        }
        async with self._engine.begin() as conn:
            await conn.execute(_INSERT, params)
