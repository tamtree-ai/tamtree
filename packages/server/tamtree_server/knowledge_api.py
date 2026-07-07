"""P6.1 knowledge bases CRUD (`/api/knowledge-bases`) — WS3 RAG (§17.5).

A KB is a retrieval collection: an embedding profile + chunking config plus a
set of ingested documents (added and ingested in P6.1b). This module owns the
KB config surface; documents, ingestion, and the managed `knowledge.search`
tool live alongside the `KbIngestWorkflow`.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk.ids import uuid7

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["knowledge_router"]

knowledge_router = APIRouter(
    prefix="/api/knowledge-bases", dependencies=[Depends(require_workspace)]
)


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


class KbCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    embed_profile: str = ""
    chunk_target_tokens: int = Field(default=800, ge=64, le=4000)
    chunk_overlap_pct: int = Field(default=15, ge=0, le=50)
    retriever_mode: str = Field(default="hybrid", pattern="^(hybrid|dense|keyword)$")


class KbUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    embed_profile: str | None = None
    chunk_target_tokens: int | None = Field(default=None, ge=64, le=4000)
    chunk_overlap_pct: int | None = Field(default=None, ge=0, le=50)
    retriever_mode: str | None = Field(default=None, pattern="^(hybrid|dense|keyword)$")


class KbOut(BaseModel):
    id: str
    name: str
    description: str
    embed_profile: str
    embed_dim: int
    chunk_target_tokens: int
    chunk_overlap_pct: int
    retriever_mode: str
    document_count: int
    chunk_count: int
    created_at: datetime
    updated_at: datetime


class KbPage(BaseModel):
    items: list[KbOut]


_SELECT = (
    "SELECT k.id, k.name, k.description, k.embed_profile, k.embed_dim,"
    " k.chunk_target_tokens, k.chunk_overlap_pct, k.retriever_mode,"
    " k.created_at, k.updated_at,"
    " (SELECT count(*) FROM kb_documents d WHERE d.kb_id = k.id) AS document_count,"
    " (SELECT count(*) FROM kb_chunks c WHERE c.kb_id = k.id) AS chunk_count"
    " FROM knowledge_bases k"
)


def _kb_out(row: object) -> KbOut:
    r = row  # a SQLAlchemy Row; attribute access mirrors the SELECT above
    return KbOut(
        id=str(r.id),  # type: ignore[attr-defined]
        name=str(r.name),  # type: ignore[attr-defined]
        description=str(r.description or ""),  # type: ignore[attr-defined]
        embed_profile=str(r.embed_profile or ""),  # type: ignore[attr-defined]
        embed_dim=int(r.embed_dim),  # type: ignore[attr-defined]
        chunk_target_tokens=int(r.chunk_target_tokens),  # type: ignore[attr-defined]
        chunk_overlap_pct=int(r.chunk_overlap_pct),  # type: ignore[attr-defined]
        retriever_mode=str(r.retriever_mode),  # type: ignore[attr-defined]
        document_count=int(r.document_count),  # type: ignore[attr-defined]
        chunk_count=int(r.chunk_count),  # type: ignore[attr-defined]
        created_at=r.created_at,  # type: ignore[attr-defined]
        updated_at=r.updated_at,  # type: ignore[attr-defined]
    )


async def _load(conn: AsyncConnection, kb_id: str) -> KbOut:
    row = (await conn.execute(text(f"{_SELECT} WHERE k.id = :id"), {"id": kb_id})).first()
    if row is None:
        raise ApiError(404, "not_found", f"knowledge base {kb_id} not found")
    return _kb_out(row)


@knowledge_router.get("")
async def list_kbs(ctx: WorkspaceDep, deps: DepsDep) -> KbPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (await conn.execute(text(f"{_SELECT} ORDER BY k.name"))).all()
    return KbPage(items=[_kb_out(row) for row in rows])


@knowledge_router.post("", status_code=201)
async def create_kb(body: KbCreate, ctx: WorkspaceDep, deps: DepsDep) -> KbOut:
    kb_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        try:
            await conn.execute(
                text(
                    "INSERT INTO knowledge_bases"
                    " (id, workspace_id, name, description, embed_profile,"
                    " chunk_target_tokens, chunk_overlap_pct, retriever_mode)"
                    " VALUES (:id, :workspace_id, :name, :description, :embed_profile,"
                    " :chunk_target_tokens, :chunk_overlap_pct, :retriever_mode)"
                ),
                {
                    "id": kb_id,
                    "workspace_id": ctx.workspace_id,
                    "name": body.name,
                    "description": body.description,
                    "embed_profile": body.embed_profile,
                    "chunk_target_tokens": body.chunk_target_tokens,
                    "chunk_overlap_pct": body.chunk_overlap_pct,
                    "retriever_mode": body.retriever_mode,
                },
            )
        except IntegrityError as error:
            raise ApiError(
                409, "conflict", f"a knowledge base named {body.name!r} already exists"
            ) from error
        return await _load(conn, kb_id)


@knowledge_router.get("/{kb_id}")
async def get_kb(kb_id: str, ctx: WorkspaceDep, deps: DepsDep) -> KbOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        return await _load(conn, kb_id)


@knowledge_router.patch("/{kb_id}")
async def update_kb(kb_id: str, body: KbUpdate, ctx: WorkspaceDep, deps: DepsDep) -> KbOut:
    fields = body.model_dump(exclude_none=True)
    async with _tx(deps, ctx.workspace_id) as conn:
        existing = (
            await conn.execute(
                text("SELECT embed_profile FROM knowledge_bases WHERE id = :id"),
                {"id": kb_id},
            )
        ).first()
        if existing is None:
            raise ApiError(404, "not_found", f"knowledge base {kb_id} not found")
        if fields:
            # Changing the embedding profile invalidates existing vectors — clear
            # embed_dim so the next ingest (or a reindex) re-establishes it (P6.1b).
            if "embed_profile" in fields and fields["embed_profile"] != existing.embed_profile:
                fields["embed_dim"] = 0
            assignments = ", ".join(f"{key} = :{key}" for key in fields)
            try:
                await conn.execute(
                    text(
                        f"UPDATE knowledge_bases SET {assignments}, updated_at = now()"
                        " WHERE id = :id"
                    ),
                    {**fields, "id": kb_id},
                )
            except IntegrityError as error:
                raise ApiError(
                    409, "conflict", f"a knowledge base named {body.name!r} already exists"
                ) from error
        return await _load(conn, kb_id)


@knowledge_router.delete("/{kb_id}", status_code=204, response_class=Response)
async def delete_kb(kb_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM knowledge_bases WHERE id = :id RETURNING id"), {"id": kb_id}
        )
        if result.first() is None:
            raise ApiError(404, "not_found", f"knowledge base {kb_id} not found")
    return Response(status_code=204)
