"""P6.8 GDPR erase (`/api/privacy`) — §7 tenant isolation, §10.3 thread-store
carve-out, §11.2 data lifecycle.

One endpoint, `POST /api/privacy/erase/{end_user_id}`, purges a data subject —
an `end_users` row — across every store that holds their data. The fan-out is
two-part:

1. **Synchronous, API-role**: the subject's runs (+ cascaded `run_steps`),
   conversations, identity rows, and `end_users` row are deleted in one
   RLS-scoped transaction (DELETE granted to `tamtree_app` by migration 0022);
   then the runs' object-store payloads (everything under
   `ws/{ws}/runs/{run_id}/`), their scope=user `agent_memories` (via the
   registry `MemoryStore`), and any named KB documents (vectors via the KB's
   adapter, rows by cascade).
2. **Dispatched**: the LangGraph thread store lives in the worker-only
   `threads` schema (§10.3) that the API role cannot reach, so the
   conversations' checkpoints are erased by the tamtree-system
   `PrivacyEraseWorkflow` on the ai-worker.

Subject key model: the request identifies the subject by `end_user_id`. KB
content has no per-subject linkage, so the request body carries an optional
`kb_document_ids` list naming the subject's uploaded documents. `feedback`
(P7.6) rides the same transaction: rows on the subject's runs cascade with
the runs delete (`feedback.run_id` FK), and rows carrying the subject's
`end_user_id` on other runs are deleted explicitly — feedback comments are
subject content. Recording the erase as an audit event is still a documented
follow-up (the `audit_log` table exists since P7.2).
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps
from tamtree_server.vectorstores import resolve_adapter

__all__ = ["privacy_router"]

_log = logging.getLogger(__name__)

privacy_router = APIRouter(prefix="/api/privacy", dependencies=[Depends(require_workspace)])


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


class PrivacyEraseRequest(BaseModel):
    kb_document_ids: list[str] = Field(default_factory=list)


class PrivacyEraseResult(BaseModel):
    end_user_id: str
    runs_deleted: int
    conversations_deleted: int
    memories_deleted: int
    feedback_deleted: int
    kb_documents_deleted: int
    threads_dispatched: int  # number of conversation threads sent for erase
    thread_erase_dispatched: bool  # False when no system Temporal client is configured


async def _erase_kb_documents(
    deps: V1Deps, conn: AsyncConnection, workspace_id: str, document_ids: list[str]
) -> int:
    """Delete the subject's named KB documents: vectors first (through the
    KB's adapter — external stores have no DB cascade), then the row (which
    cascades `kb_chunks`). RLS confines the lookup to the caller's workspace,
    so a missing or foreign document id is skipped silently."""
    deleted = 0
    for doc_id in document_ids:
        row = (
            await conn.execute(
                text(
                    "SELECT d.kb_id, k.vector_store FROM kb_documents d"
                    " JOIN knowledge_bases k ON k.id = d.kb_id WHERE d.id = :doc"
                ),
                {"doc": doc_id},
            )
        ).first()
        if row is None:
            continue
        adapter = resolve_adapter(deps.registry, str(row.vector_store))
        await adapter.delete(workspace_id, str(row.kb_id), document_id=doc_id)
        result = await conn.execute(
            text("DELETE FROM kb_documents WHERE id = :doc"), {"doc": doc_id}
        )
        if result.rowcount == 1:
            deleted += 1
    return deleted


async def _erase_memories(deps: V1Deps, workspace_id: str, end_user_id: str) -> None:
    """Drop the subject's scope=user memories through the registry
    `MemoryStore` (its own engine/connection — §17.8, same seam every memory
    writer uses). An unknown store means no memories could ever have been
    written through it, so resolution failure is logged and skipped."""
    from tamtree_server.memorystores import UnknownMemoryStoreError, resolve_store

    try:
        store = resolve_store(deps.registry)
    except UnknownMemoryStoreError:
        _log.warning("privacy erase: no memory store registered; skipping memory erase")
        return
    await store.erase(workspace_id, scope_key=end_user_id)


async def _dispatch_thread_erase(
    deps: V1Deps, workspace_id: str, end_user_id: str, conversation_ids: list[str]
) -> bool:
    """Run the worker-only slice — the `threads`-schema erase — on the
    tamtree-system namespace, awaited so the response reports a completed
    erase (mirrors `knowledge_api._trigger_ingest`, but run-and-await)."""
    if deps.temporal_system is None or not conversation_ids:
        return False
    from tamtree_engine.models import PrivacyEraseInput
    from tamtree_engine.runtime import TQ_HEAVY
    from tamtree_engine.workflows import PrivacyEraseWorkflow
    from tamtree_sdk.ids import uuid7

    await deps.temporal_system.execute_workflow(
        PrivacyEraseWorkflow.run,
        PrivacyEraseInput(workspace_id=workspace_id, conversation_ids=conversation_ids),
        id=f"privacy-erase-{end_user_id}-{uuid7()}",
        task_queue=TQ_HEAVY,
    )
    return True


@privacy_router.post("/erase/{end_user_id}")
async def erase_end_user(
    end_user_id: str, body: PrivacyEraseRequest, ctx: WorkspaceDep, deps: DepsDep
) -> PrivacyEraseResult:
    """Erase a data subject across every store. The DB purge commits in one
    RLS-scoped transaction; the object-store sweep, memory erase, and thread
    dispatch follow (they are separate systems with no shared transaction).
    RLS makes a cross-workspace `end_user_id` a 404."""
    async with _tx(deps, ctx.workspace_id) as conn:
        subject = (
            await conn.execute(text("SELECT id FROM end_users WHERE id = :eu"), {"eu": end_user_id})
        ).first()
        if subject is None:
            raise ApiError(404, "not_found", f"end user {end_user_id} not found")

        # Capture the link chain BEFORE any delete: the FKs are ON DELETE SET
        # NULL, so deleting conversations first would orphan the run history.
        conversation_ids = [
            str(row.id)
            for row in (
                await conn.execute(
                    text("SELECT id FROM conversations WHERE end_user_id = :eu"),
                    {"eu": end_user_id},
                )
            ).all()
        ]
        run_ids: list[str] = []
        if conversation_ids:
            run_ids = [
                str(row.id)
                for row in (
                    await conn.execute(
                        text(
                            "SELECT id FROM runs WHERE conversation_id = ANY(CAST(:cids AS uuid[]))"
                        ),
                        {"cids": conversation_ids},
                    )
                ).all()
            ]
        memories_deleted = int(
            (
                await conn.execute(
                    text(
                        "SELECT count(*) FROM agent_memories"
                        " WHERE scope = 'user' AND scope_key = :eu"
                    ),
                    {"eu": end_user_id},
                )
            ).scalar_one()
        )
        # Feedback (P7.6): rows on the subject's runs cascade with the runs
        # delete below; rows carrying the subject's end_user_id on other runs
        # are deleted explicitly. Count both before anything is removed.
        feedback_deleted = int(
            (
                await conn.execute(
                    text(
                        "SELECT count(*) FROM feedback WHERE end_user_id = :eu"
                        " OR run_id = ANY(CAST(:rids AS uuid[]))"
                    ),
                    {"eu": end_user_id, "rids": run_ids},
                )
            ).scalar_one()
        )
        await conn.execute(
            text("DELETE FROM feedback WHERE end_user_id = :eu"), {"eu": end_user_id}
        )

        runs_deleted = 0
        if run_ids:  # cascades run_steps (0002 FK)
            runs_deleted = (
                await conn.execute(
                    text("DELETE FROM runs WHERE id = ANY(CAST(:rids AS uuid[]))"),
                    {"rids": run_ids},
                )
            ).rowcount
        conversations_deleted = 0
        if conversation_ids:
            conversations_deleted = (
                await conn.execute(
                    text("DELETE FROM conversations WHERE id = ANY(CAST(:cids AS uuid[]))"),
                    {"cids": conversation_ids},
                )
            ).rowcount

        kb_documents_deleted = await _erase_kb_documents(
            deps, conn, ctx.workspace_id, body.kb_document_ids
        )

        await conn.execute(
            text("DELETE FROM end_user_identities WHERE end_user_id = :eu"), {"eu": end_user_id}
        )
        await conn.execute(text("DELETE FROM end_users WHERE id = :eu"), {"eu": end_user_id})

    # Past this point the DB deletes are committed; the remaining stores are
    # non-transactional and each step is idempotent.
    if deps.object_store is not None:
        for run_id in run_ids:
            await deps.object_store.delete_prefix(f"ws/{ctx.workspace_id}/runs/{run_id}/")

    await _erase_memories(deps, ctx.workspace_id, end_user_id)

    thread_erase_dispatched = await _dispatch_thread_erase(
        deps, ctx.workspace_id, end_user_id, conversation_ids
    )

    return PrivacyEraseResult(
        end_user_id=end_user_id,
        runs_deleted=runs_deleted,
        conversations_deleted=conversations_deleted,
        memories_deleted=memories_deleted,
        feedback_deleted=feedback_deleted,
        kb_documents_deleted=kb_documents_deleted,
        threads_dispatched=len(conversation_ids),
        thread_erase_dispatched=thread_erase_dispatched,
    )
