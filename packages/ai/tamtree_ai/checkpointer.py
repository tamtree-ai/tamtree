"""§10.3 `TenantCheckpointer` — the ONLY path any Tamtree code takes to the
thread store (§19.4). Wraps `AsyncPostgresSaver` configured against the
dedicated `threads` schema (part 1 of the carve-out: the connection's
`search_path` points at `threads`, owned by role `tamtree_threads` and
granted only to ai-workers).

Raw `PostgresSaver` use is prohibited anywhere else in the tree: thread ids
are DERIVED from the tenant here, so a leaked/guessed `conversation_id`
can never address another workspace's thread.
"""

from typing import Any

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool

__all__ = ["TenantCheckpointer"]

_PRUNE_SQL = """
DELETE FROM checkpoints
WHERE thread_id = %(thread_id)s
  AND checkpoint_id NOT IN (
    SELECT checkpoint_id FROM checkpoints
    WHERE thread_id = %(thread_id)s
    ORDER BY checkpoint_id DESC
    LIMIT %(keep_last)s
  )
"""

_PRUNE_WRITES_SQL = """
DELETE FROM checkpoint_writes
WHERE thread_id = %(thread_id)s
  AND checkpoint_id NOT IN (
    SELECT checkpoint_id FROM checkpoints
    WHERE thread_id = %(thread_id)s
  )
"""


# Crew step mode S4b: a member stepping in its own child workflow keeps its
# thread under the conversation's (`<conversation>/m/...`), so the erase finds
# it by that prefix. `left()` rather than `LIKE`: an id may hold `_` or `%`.
_SUB_THREADS_SQL = """
SELECT DISTINCT thread_id FROM checkpoints
WHERE left(thread_id, length(%(prefix)s)) = %(prefix)s
"""


class TenantCheckpointer:
    """The ONLY path any Tamtree code takes to the thread store (§19.4).
    Wraps AsyncPostgresSaver configured against the `threads` schema."""

    def __init__(self, saver: AsyncPostgresSaver) -> None:
        self._saver = saver

    @property
    def saver(self) -> AsyncPostgresSaver:
        """The underlying saver, for wiring into a compiled graph. Thread
        configs must still come from `config_for` — never hand-built."""
        return self._saver

    @staticmethod
    def thread_key(workspace_id: str, conversation_id: str) -> str:
        # Key is DERIVED from the tenant: a leaked/guessed conversation_id
        # can never address another workspace's thread.
        return f"{workspace_id}:{conversation_id}"

    def config_for(self, workspace_id: str, conversation_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": self.thread_key(workspace_id, conversation_id)}}

    async def setup(self) -> None:
        """Create the checkpointer tables (idempotent; boot-time on
        ai-workers, against the `threads` schema)."""
        await self._saver.setup()

    async def erase_conversation(self, workspace_id: str, conversation_id: str) -> None:
        """GDPR path: delete checkpoints/checkpoint_writes/checkpoint_blobs
        rows for the derived key; called per-thread by the privacy-erase
        sweep. The conversation's member threads (S4b, named under it) go too."""
        key = self.thread_key(workspace_id, conversation_id)
        await self._saver.adelete_thread(key)
        params = {"prefix": f"{key}/"}
        conn = self._saver.conn
        if isinstance(conn, AsyncConnectionPool):
            async with conn.connection() as pooled:
                rows = await (await pooled.execute(_SUB_THREADS_SQL, params)).fetchall()
        else:
            rows = await (await conn.execute(_SUB_THREADS_SQL, params)).fetchall()
        for row in rows:
            thread_id = row["thread_id"] if isinstance(row, dict) else row[0]
            await self._saver.adelete_thread(str(thread_id))

    async def prune(self, thread_key: str, keep_last: int = 20) -> None:
        """§10.4 checkpoint pruning: LangGraph needs only the latest
        checkpoint to resume; older ones are storage, not function. Blob
        rows are superseded-in-place by the saver; orphaned versions fall
        to the retention purge (§10.4)."""
        params = {"thread_id": thread_key, "keep_last": keep_last}
        conn = self._saver.conn
        if isinstance(conn, AsyncConnectionPool):
            async with conn.connection() as pooled:
                await pooled.execute(_PRUNE_SQL, params)
                await pooled.execute(_PRUNE_WRITES_SQL, params)
        else:
            await conn.execute(_PRUNE_SQL, params)
            await conn.execute(_PRUNE_WRITES_SQL, params)
