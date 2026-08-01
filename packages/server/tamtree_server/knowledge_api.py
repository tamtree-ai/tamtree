"""P6.1 knowledge bases CRUD (`/api/knowledge-bases`) — WS3 RAG (§17.5).

A KB is a retrieval collection: an embedding profile + chunking config plus a
set of ingested documents (added and ingested in P6.1b). This module owns the
KB config surface; documents, ingestion, and the managed `knowledge.search`
tool live alongside the `KbIngestWorkflow`.
"""

import base64
import binascii
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_nodes.chunking import STRATEGIES
from tamtree_sdk.ids import uuid7
from tamtree_sdk.vectorstore import DEFAULT_DISTANCE_METRIC, DISTANCE_METRICS

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.knowledge_retrieval import (
    MAX_K,
    MAX_NEIGHBOR_RADIUS,
    MIN_K,
    KnowledgeBaseNotFoundError,
    KnowledgeRetrievalService,
)
from tamtree_server.v1 import ApiError, DepsDep, V1Deps
from tamtree_server.vectorstores import UnknownVectorStoreError, resolve_adapter

__all__ = ["knowledge_router"]

_log = logging.getLogger(__name__)

# Built from the SDK's own list so the API surface cannot drift from the
# contract adapters implement — and so adding a metric is one edit, not three.
_METRIC_PATTERN = f"^({'|'.join(DISTANCE_METRICS)})$"
# P3.1 (D-K3). Sourced from the chunker rather than restated, so the DTO,
# the module and migration 0070's CHECK cannot drift apart.
_STRATEGY_PATTERN = f"^({'|'.join(STRATEGIES)})$"


def _validate_store(deps: V1Deps, name: str) -> None:
    """Reject a KB whose vector store no adapter provides (§17.5) with a 422
    listing the registered stores."""
    try:
        resolve_adapter(deps.registry, name)
    except UnknownVectorStoreError as error:
        raise ApiError(422, "validation_error", str(error)) from error


def _guard_metric_change(deps: V1Deps, vector_store: str, chunk_count: int) -> None:
    """Refuse a distance-metric change a populated KB's store cannot honour (D-K2).

    Some stores bind the distance function when the collection is created and
    cannot change it in place; letting the KB row drift would leave the setting
    claiming one thing while the store computes another. The decision is driven
    off `AdapterCapabilities.fixed_metric`, **never off a store name** (BC5), so
    it already holds for adapters that do not exist yet.

    An empty KB is always free to change: there is no collection worth keeping,
    and the next ingest creates one under the new metric. Likewise a store that
    resolves to nothing here is not blocked — the write is validated elsewhere,
    and a missing adapter is not evidence that the metric is fixed.
    """
    if chunk_count == 0:
        return
    try:
        adapter = resolve_adapter(deps.registry, vector_store)
    except UnknownVectorStoreError:
        return
    if getattr(adapter.capabilities, "fixed_metric", False):
        raise ApiError(
            409,
            "conflict",
            "This knowledge base's storage fixes the distance metric when it is"
            " created. Re-index to change the distance metric.",
        )


async def _best_effort_purge(
    deps: V1Deps, workspace_id: str, kb_id: str, vector_store: str
) -> None:
    """Drop a KB's vectors from its (previous) store before the row is deleted
    or repointed. External stores have no DB cascade; pgvector is cascaded
    anyway, so this is harmless duplicate work there. Never fails the request —
    the store may be down or since-unregistered."""
    try:
        adapter = resolve_adapter(deps.registry, vector_store)
        await adapter.delete(workspace_id, kb_id)
    except Exception:  # best-effort cleanup: a store failure must not fail the op
        _log.warning(
            "best-effort vector purge failed for kb %s on store %r",
            kb_id,
            vector_store,
            exc_info=True,
        )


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


# Retriever-filter values are metadata equality matches. Only string / integer /
# boolean scalars are allowed (P6.7): the typed field rejects anything else as a
# clean 422, and these are exactly the types both the pgvector jsonb `@>` filter
# and the Qdrant `MatchValue` accept — floats are excluded because Qdrant's
# MatchValue rejects them and float equality on metadata is fragile anyway.
_FilterScalar = str | int | bool


class KbCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    embed_profile: str = ""
    chunk_target_tokens: int = Field(default=800, ge=64, le=4000)
    chunk_overlap_pct: int = Field(default=15, ge=0, le=50)
    chunk_strategy: str = Field(default="auto", pattern=_STRATEGY_PATTERN)
    retriever_mode: str = Field(default="hybrid", pattern="^(hybrid|dense|keyword)$")
    retriever_top_k: int = Field(default=5, ge=1, le=50)
    retriever_min_score: float | None = Field(default=None, ge=0)
    retriever_filters: dict[str, _FilterScalar] = Field(default_factory=dict)
    # D-K1: the lexical↔neural balance. NULL (the default) means "unweighted",
    # which retrieves identically to the pre-P1.1 fusion — see migration 0066.
    retriever_hybrid_alpha: float | None = Field(default=None, ge=0, le=1)
    retriever_neighbor_radius: int = Field(default=0, ge=0, le=MAX_NEIGHBOR_RADIUS)
    distance_metric: str = Field(default=DEFAULT_DISTANCE_METRIC, pattern=_METRIC_PATTERN)
    vector_store: str = "pgvector"


class KbUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    embed_profile: str | None = None
    chunk_target_tokens: int | None = Field(default=None, ge=64, le=4000)
    chunk_overlap_pct: int | None = Field(default=None, ge=0, le=50)
    chunk_strategy: str | None = Field(default=None, pattern=_STRATEGY_PATTERN)
    retriever_mode: str | None = Field(default=None, pattern="^(hybrid|dense|keyword)$")
    retriever_top_k: int | None = Field(default=None, ge=1, le=50)
    retriever_min_score: float | None = Field(default=None, ge=0)
    retriever_filters: dict[str, _FilterScalar] | None = None
    retriever_hybrid_alpha: float | None = Field(default=None, ge=0, le=1)
    retriever_neighbor_radius: int | None = Field(default=None, ge=0, le=MAX_NEIGHBOR_RADIUS)
    distance_metric: str | None = Field(default=None, pattern=_METRIC_PATTERN)
    vector_store: str | None = None


class KbOut(BaseModel):
    id: str
    name: str
    description: str
    embed_profile: str
    embed_dim: int
    chunk_target_tokens: int
    chunk_overlap_pct: int
    chunk_strategy: str
    retriever_mode: str
    retriever_top_k: int
    retriever_min_score: float | None
    retriever_filters: dict[str, object]
    retriever_hybrid_alpha: float | None
    retriever_neighbor_radius: int
    distance_metric: str
    vector_store: str
    #: P3.4: the `provider/model` this KB's vectors were produced with;
    #: `""` until its first successful ingest records one.
    embed_model: str
    document_count: int
    chunk_count: int
    created_at: datetime
    updated_at: datetime


class KbPage(BaseModel):
    items: list[KbOut]


_SELECT = (
    "SELECT k.id, k.name, k.description, k.embed_profile, k.embed_dim,"
    " k.chunk_target_tokens, k.chunk_overlap_pct, k.chunk_strategy, k.retriever_mode,"
    " k.retriever_top_k, k.retriever_min_score, k.retriever_filters,"
    " k.retriever_hybrid_alpha, k.retriever_neighbor_radius,"
    " k.distance_metric, k.vector_store, k.embed_model,"
    " k.created_at, k.updated_at,"
    " (SELECT count(*) FROM kb_documents d WHERE d.kb_id = k.id) AS document_count,"
    " (SELECT count(*) FROM kb_chunks c WHERE c.kb_id = k.id) AS chunk_count"
    " FROM knowledge_bases k"
)


def _as_dict(value: object) -> dict[str, object]:
    """A jsonb column comes back as a str (asyncpg) or already-parsed dict."""
    if isinstance(value, str):
        return dict(json.loads(value))
    return dict(value) if isinstance(value, dict) else {}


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
        chunk_strategy=str(r.chunk_strategy),  # type: ignore[attr-defined]
        retriever_mode=str(r.retriever_mode),  # type: ignore[attr-defined]
        retriever_top_k=int(r.retriever_top_k),  # type: ignore[attr-defined]
        retriever_min_score=(
            float(r.retriever_min_score) if r.retriever_min_score is not None else None  # type: ignore[attr-defined]
        ),
        retriever_filters=_as_dict(r.retriever_filters),  # type: ignore[attr-defined]
        retriever_hybrid_alpha=(
            float(r.retriever_hybrid_alpha) if r.retriever_hybrid_alpha is not None else None  # type: ignore[attr-defined]
        ),
        retriever_neighbor_radius=int(r.retriever_neighbor_radius),  # type: ignore[attr-defined]
        distance_metric=str(r.distance_metric),  # type: ignore[attr-defined]
        vector_store=str(r.vector_store),  # type: ignore[attr-defined]
        embed_model=str(r.embed_model or ""),  # type: ignore[attr-defined]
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
    _validate_store(deps, body.vector_store)
    kb_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        try:
            await conn.execute(
                text(
                    "INSERT INTO knowledge_bases"
                    " (id, workspace_id, name, description, embed_profile,"
                    " chunk_target_tokens, chunk_overlap_pct, chunk_strategy, retriever_mode,"
                    " retriever_top_k, retriever_min_score, retriever_filters,"
                    " retriever_hybrid_alpha, retriever_neighbor_radius,"
                    " distance_metric, vector_store)"
                    " VALUES (:id, :workspace_id, :name, :description, :embed_profile,"
                    " :chunk_target_tokens, :chunk_overlap_pct, :chunk_strategy, :retriever_mode,"
                    " :retriever_top_k, :retriever_min_score,"
                    " CAST(:retriever_filters AS jsonb),"
                    " :retriever_hybrid_alpha, :retriever_neighbor_radius,"
                    " :distance_metric, :vector_store)"
                ),
                {
                    "id": kb_id,
                    "workspace_id": ctx.workspace_id,
                    "name": body.name,
                    "description": body.description,
                    "embed_profile": body.embed_profile,
                    "chunk_target_tokens": body.chunk_target_tokens,
                    "chunk_overlap_pct": body.chunk_overlap_pct,
                    "chunk_strategy": body.chunk_strategy,
                    "retriever_mode": body.retriever_mode,
                    "retriever_top_k": body.retriever_top_k,
                    "retriever_min_score": body.retriever_min_score,
                    "retriever_filters": json.dumps(body.retriever_filters),
                    "retriever_hybrid_alpha": body.retriever_hybrid_alpha,
                    "retriever_neighbor_radius": body.retriever_neighbor_radius,
                    "distance_metric": body.distance_metric,
                    "vector_store": body.vector_store,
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
    # Two genuinely-nullable fields, where an explicit `null` is a real setting
    # rather than an omission: it clears the score floor, and it returns the
    # hybrid weight to "unweighted" (D-K1 — distinct from parking the slider at
    # 0.5, which is a choice the user made). `exclude_none` drops both, so
    # restore them when the client actually sent them, distinguished from
    # "field omitted" via model_fields_set.
    for nullable in ("retriever_min_score", "retriever_hybrid_alpha"):
        if nullable in body.model_fields_set and getattr(body, nullable) is None:
            fields[nullable] = None
    if "vector_store" in fields:
        _validate_store(deps, fields["vector_store"])
    async with _tx(deps, ctx.workspace_id) as conn:
        existing = (
            await conn.execute(
                text(
                    "SELECT embed_profile, vector_store, distance_metric,"
                    " (SELECT count(*) FROM kb_chunks c WHERE c.kb_id = k.id) AS chunk_count"
                    " FROM knowledge_bases k WHERE id = :id"
                ),
                {"id": kb_id},
            )
        ).first()
        if existing is None:
            raise ApiError(404, "not_found", f"knowledge base {kb_id} not found")
        if "distance_metric" in fields and fields["distance_metric"] != existing.distance_metric:
            _guard_metric_change(deps, str(existing.vector_store), int(existing.chunk_count))
        if fields:
            # Changing the embedding profile invalidates existing vectors — clear
            # embed_dim so the next ingest (or a reindex) re-establishes it (P6.1b).
            if "embed_profile" in fields and fields["embed_profile"] != existing.embed_profile:
                fields["embed_dim"] = 0
                # P3.4: and the recorded model, or the drift guard would
                # refuse the very reingest this change exists to invite.
                fields["embed_model"] = ""
            # Repointing the KB at a different store has the same reindex
            # semantics; also drop the old store's now-orphaned vectors.
            store_changed = (
                "vector_store" in fields and fields["vector_store"] != existing.vector_store
            )
            if store_changed:
                fields["embed_dim"] = 0
                fields["embed_model"] = ""
                await _best_effort_purge(deps, ctx.workspace_id, kb_id, str(existing.vector_store))
            # retriever_filters is jsonb — serialize + cast; every other column
            # binds directly.
            if "retriever_filters" in fields:
                fields["retriever_filters"] = json.dumps(fields["retriever_filters"])

            def _assign(key: str) -> str:
                return (
                    "retriever_filters = CAST(:retriever_filters AS jsonb)"
                    if key == "retriever_filters"
                    else f"{key} = :{key}"
                )

            assignments = ", ".join(_assign(key) for key in fields)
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
        existing = (
            await conn.execute(
                text("SELECT vector_store FROM knowledge_bases WHERE id = :id"), {"id": kb_id}
            )
        ).first()
        if existing is None:
            raise ApiError(404, "not_found", f"knowledge base {kb_id} not found")
        # External stores have no DB cascade — purge their vectors first (pgvector
        # is cascaded by the row delete below, so this is harmless there).
        await _best_effort_purge(deps, ctx.workspace_id, kb_id, str(existing.vector_store))
        await conn.execute(text("DELETE FROM knowledge_bases WHERE id = :id"), {"id": kb_id})
    return Response(status_code=204)


# -- search (P1.2) -------------------------------------------------------------


class KbSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    k: int | None = Field(default=None, ge=MIN_K, le=MAX_K)
    mode: str | None = Field(default=None, pattern="^(hybrid|dense|keyword)$")
    alpha: float | None = Field(default=None, ge=0, le=1)
    filters: dict[str, _FilterScalar] | None = None
    threshold: float | None = None
    neighbor_radius: int | None = Field(default=None, ge=0, le=MAX_NEIGHBOR_RADIUS)
    explain: bool = False


class SearchChunkOut(BaseModel):
    id: str
    document_id: str
    document_title: str
    ord: int
    text: str
    score: float
    metadata: dict[str, object]
    dense_rank: int | None
    keyword_rank: int | None
    #: Surrounding context rather than a match (D-K4). `score` is 0 and
    #: means nothing on these — the UI shows them attached to their hit
    #: rather than as results in their own right.
    is_context: bool = False


class UsedConfigOut(BaseModel):
    mode: str
    k: int
    alpha: float | None
    distance_metric: str
    embed_profile: str
    vector_store: str
    neighbor_radius: int = 0


class KbSearchResponse(BaseModel):
    chunks: list[SearchChunkOut]
    used: UsedConfigOut


@knowledge_router.post("/{kb_id}/search")
async def search_kb(
    kb_id: str, body: KbSearchRequest, ctx: WorkspaceDep, deps: DepsDep
) -> KbSearchResponse:
    """Run a retrieval against a KB and return the ranked chunks (P1.2, D-K10).

    **SEC.** Authz is identical to the sibling KB routes — `require_workspace`
    on the router, and the service scopes every query by `workspace_id`, so a KB
    in another workspace is a 404 rather than a leak (BC3).

    Deliberately **not** wrapped in `<untrusted source="knowledge">` (SEC-F2).
    That wrapping exists to stop retrieved text being read as instructions by a
    model; this response goes to a human in the playground and is rendered as
    data, never fed to a model. Any path that does feed a model — the agent
    tool, the flow node — keeps the wrapping.
    """
    service = _retrieval_service(deps)
    try:
        result = await service.search(
            ctx.workspace_id,
            kb_id,
            body.query,
            k=body.k,
            mode=body.mode,
            alpha=body.alpha,
            filters=dict(body.filters) if body.filters else None,
            threshold=body.threshold,
            neighbor_radius=body.neighbor_radius,
            explain=body.explain,
        )
    except KnowledgeBaseNotFoundError as error:
        raise ApiError(404, "not_found", f"knowledge base {kb_id} not found") from error
    except UnknownVectorStoreError as error:
        raise ApiError(422, "validation_error", str(error)) from error
    return KbSearchResponse(
        chunks=[
            SearchChunkOut(
                id=chunk.id,
                document_id=chunk.document_id,
                document_title=chunk.document_title,
                ord=chunk.ord,
                text=chunk.text,
                score=chunk.score,
                metadata=chunk.metadata,
                dense_rank=chunk.dense_rank,
                keyword_rank=chunk.keyword_rank,
                is_context=chunk.is_context,
            )
            for chunk in result.chunks
        ],
        used=UsedConfigOut(
            mode=result.used.mode,
            k=result.used.k,
            alpha=result.used.alpha,
            distance_metric=result.used.distance_metric,
            embed_profile=result.used.embed_profile,
            vector_store=result.used.vector_store,
        ),
    )


def _retrieval_service(deps: V1Deps) -> KnowledgeRetrievalService:
    """Build the shared retrieval service from request deps.

    The model resolver is constructed per request rather than held on `V1Deps`,
    matching how `memories_api` and `studio` reach one: it is a thin wrapper
    over the same engine, and adding a field to `V1Deps` would make every test
    that composes one care about embeddings.
    """
    from tamtree_server.modelresolver import PostgresModelResolver

    if deps.crypto is None:
        raise ApiError(500, "internal", "credential crypto unavailable")
    return KnowledgeRetrievalService(
        engine=deps.db,
        registry=deps.registry,
        models=PostgresModelResolver(deps.db, deps.crypto),
    )


# -- documents + ingestion -----------------------------------------------------


class DocumentCreate(BaseModel):
    source_kind: Literal["upload", "url"]
    url: str | None = None  # url kind
    text: str | None = None  # upload kind — inline text
    content_base64: str | None = None  # upload kind — binary
    filename: str = ""
    mime_type: str = "text/plain"
    #: P3.3. Left blank, ingest extracts one from the content (first heading,
    #: else filename, else the URI's last segment) — so setting it here is an
    #: override, and an override is never quietly replaced by extraction.
    title: str = Field(default="", max_length=300)
    tags: list[str] = Field(default_factory=list)


class DocumentPatch(BaseModel):
    """Editable document fields (P3.3). Omitted fields are left unchanged;
    an empty `title` is a real value meaning "go back to the extracted
    one on the next ingest", so it is not treated as an omission."""

    title: str | None = Field(default=None, max_length=300)
    tags: list[str] | None = None


class DocumentOut(BaseModel):
    id: str
    kb_id: str
    source_kind: str
    uri: str
    title: str
    tags: list[str]
    mime_type: str
    status: str
    error: str
    chunk_count: int
    #: P3.4 / D-H1: the declarative source-spec version this document's last
    #: ingest resolved. `None` for code-tier and built-in sources, which have
    #: no spec version to record — surfaced beside `embed_model` so "why did
    #: this document change?" has one answer shape.
    source_version: int | None
    created_at: datetime
    updated_at: datetime


class DocumentPage(BaseModel):
    items: list[DocumentOut]


def _document_out(row: object) -> DocumentOut:
    r = row
    return DocumentOut(
        id=str(r.id),  # type: ignore[attr-defined]
        kb_id=str(r.kb_id),  # type: ignore[attr-defined]
        source_kind=str(r.source_kind),  # type: ignore[attr-defined]
        uri=str(r.uri or ""),  # type: ignore[attr-defined]
        title=str(r.title or ""),  # type: ignore[attr-defined]
        tags=_as_tags(r.tags),  # type: ignore[attr-defined]
        source_version=(
            int(r.source_version) if r.source_version is not None else None  # type: ignore[attr-defined]
        ),
        mime_type=str(r.mime_type or ""),  # type: ignore[attr-defined]
        status=str(r.status),  # type: ignore[attr-defined]
        error=str(r.error or ""),  # type: ignore[attr-defined]
        chunk_count=int(r.chunk_count),  # type: ignore[attr-defined]
        created_at=r.created_at,  # type: ignore[attr-defined]
        updated_at=r.updated_at,  # type: ignore[attr-defined]
    )


_DOC_SELECT = (
    "SELECT id, kb_id, source_kind, uri, title, tags, mime_type, status, error,"
    " chunk_count, source_version, created_at, updated_at FROM kb_documents"
)


def _clean_tags(tags: list[str]) -> list[str]:
    """Trim, drop blanks, collapse duplicates, preserve order.

    Done at the edge rather than in the database so the stored value is
    already the value a `@>` filter will be written against: `["billing", ""]`
    and `["billing"]` must not be two different documents to a tag filter.
    """
    seen: list[str] = []
    for tag in tags:
        cleaned = str(tag).strip()
        if cleaned and cleaned not in seen:
            seen.append(cleaned)
    return seen


def _as_tags(value: object) -> list[str]:
    """A `tags` jsonb column as a list of strings (str from asyncpg, or a
    parsed list). A malformed value reads as untagged rather than failing."""
    if isinstance(value, str) and value:
        try:
            value = json.loads(value)
        except ValueError:
            return []
    if isinstance(value, list):
        return [str(tag) for tag in value]
    return []


async def _kb_exists(conn: AsyncConnection, kb_id: str) -> None:
    row = (
        await conn.execute(text("SELECT 1 FROM knowledge_bases WHERE id = :id"), {"id": kb_id})
    ).first()
    if row is None:
        raise ApiError(404, "not_found", f"knowledge base {kb_id} not found")


async def _trigger_ingest(deps: V1Deps, workspace_id: str, document_id: str) -> None:
    """Fire `KbIngestWorkflow` on the tamtree-system namespace (best-effort: a
    dev/test boot without the system client leaves the document `pending`)."""
    if deps.temporal_system is None:
        return
    from tamtree_engine.models import KbIngestInput
    from tamtree_engine.runtime import TQ_HEAVY
    from tamtree_engine.workflows import KbIngestWorkflow

    await deps.temporal_system.start_workflow(
        KbIngestWorkflow.run,
        KbIngestInput(workspace_id=workspace_id, document_id=document_id),
        id=f"kb-ingest-{document_id}-{uuid7()}",
        task_queue=TQ_HEAVY,
    )


@knowledge_router.get("/{kb_id}/documents")
async def list_documents(kb_id: str, ctx: WorkspaceDep, deps: DepsDep) -> DocumentPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        await _kb_exists(conn, kb_id)
        rows = (
            await conn.execute(
                text(f"{_DOC_SELECT} WHERE kb_id = :kb ORDER BY created_at DESC"), {"kb": kb_id}
            )
        ).all()
    return DocumentPage(items=[_document_out(row) for row in rows])


@knowledge_router.post("/{kb_id}/documents", status_code=201)
async def create_document(
    kb_id: str, body: DocumentCreate, ctx: WorkspaceDep, deps: DepsDep
) -> DocumentOut:
    if body.source_kind == "url":
        if not body.url:
            raise ApiError(422, "validation_error", "url is required for a url document")
        source_config: dict[str, object] = {"url": body.url}
        uri = body.url
        mime_type = body.mime_type
    else:  # upload — store the bytes now; ingestion reads them back by content_ref
        data = _upload_bytes(body)
        if deps.object_store is None:
            raise ApiError(500, "internal", "object store unavailable")
        content_ref = f"kb/{ctx.workspace_id}/{kb_id}/{uuid7()}"
        await deps.object_store.put_bytes(content_ref, data)
        source_config = {
            "content_ref": content_ref,
            "mime_type": body.mime_type,
            "filename": body.filename,
        }
        uri = body.filename or content_ref
        mime_type = body.mime_type

    document_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        await _kb_exists(conn, kb_id)
        await conn.execute(
            text(
                "INSERT INTO kb_documents"
                " (id, workspace_id, kb_id, source_kind, source_config, uri, mime_type,"
                "  title, tags)"
                " VALUES (:id, :ws, :kb, :kind, CAST(:config AS jsonb), :uri, :mime,"
                "  :title, CAST(:tags AS jsonb))"
            ),
            {
                "id": document_id,
                "ws": ctx.workspace_id,
                "kb": kb_id,
                "kind": body.source_kind,
                "config": _json(source_config),
                "uri": uri,
                "mime": mime_type,
                "title": body.title,
                "tags": _json(_clean_tags(body.tags)),
            },
        )
        row = (
            await conn.execute(text(f"{_DOC_SELECT} WHERE id = :id"), {"id": document_id})
        ).first()
    if row is None:
        raise ApiError(500, "internal", "document create failed")
    await _trigger_ingest(deps, ctx.workspace_id, document_id)
    return _document_out(row)


@knowledge_router.patch("/{kb_id}/documents/{document_id}")
async def update_document(
    kb_id: str, document_id: str, body: DocumentPatch, ctx: WorkspaceDep, deps: DepsDep
) -> DocumentOut:
    """Edit a document's title and tags (P3.3).

    Neither re-ingests. A title is display-only, and tags reach the chunk
    metadata on the *next* ingest — which is stated in the UI rather than
    papered over by re-embedding a whole document because someone fixed a typo
    in a tag. `reingest` is one click away when that is what was wanted.
    """
    fields: dict[str, object] = {}
    if body.title is not None:
        fields["title"] = body.title.strip()
    if body.tags is not None:
        fields["tags"] = _json(_clean_tags(body.tags))
    async with _tx(deps, ctx.workspace_id) as conn:
        if fields:
            assignments = ", ".join(
                "tags = CAST(:tags AS jsonb)" if key == "tags" else f"{key} = :{key}"
                for key in fields
            )
            result = await conn.execute(
                text(
                    f"UPDATE kb_documents SET {assignments}, updated_at = now()"
                    " WHERE id = :id AND kb_id = :kb RETURNING id"
                ),
                {**fields, "id": document_id, "kb": kb_id},
            )
            if result.first() is None:
                raise ApiError(404, "not_found", f"document {document_id} not found")
        row = (
            await conn.execute(
                text(f"{_DOC_SELECT} WHERE id = :id AND kb_id = :kb"),
                {"id": document_id, "kb": kb_id},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"document {document_id} not found")
    return _document_out(row)


@knowledge_router.post("/{kb_id}/documents/{document_id}/reingest")
async def reingest_document(
    kb_id: str, document_id: str, ctx: WorkspaceDep, deps: DepsDep
) -> DocumentOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(f"{_DOC_SELECT} WHERE id = :id AND kb_id = :kb"),
                {"id": document_id, "kb": kb_id},
            )
        ).first()
        if row is None:
            raise ApiError(404, "not_found", f"document {document_id} not found")
    await _trigger_ingest(deps, ctx.workspace_id, document_id)
    return _document_out(row)


@knowledge_router.delete(
    "/{kb_id}/documents/{document_id}", status_code=204, response_class=Response
)
async def delete_document(
    kb_id: str, document_id: str, ctx: WorkspaceDep, deps: DepsDep
) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM kb_documents WHERE id = :id AND kb_id = :kb RETURNING id"),
            {"id": document_id, "kb": kb_id},
        )
        if result.first() is None:
            raise ApiError(404, "not_found", f"document {document_id} not found")
    return Response(status_code=204)


@knowledge_router.post("/{kb_id}/reindex")
async def reindex_kb(kb_id: str, ctx: WorkspaceDep, deps: DepsDep) -> DocumentPage:
    """Re-ingest every document (e.g. after an embedding-profile change).

    Clears the KB's recorded embedding provenance first (P3.4). Re-index is
    exactly the action the drift guard's message tells a user to take, so it has
    to be the thing that releases the guard — otherwise the guard would refuse
    every document of the re-index it asked for. The first document through
    re-establishes `embed_model`/`embed_dim`, and the rest are then checked
    against it, so a re-index cannot itself mix two models.
    """
    async with _tx(deps, ctx.workspace_id) as conn:
        await _kb_exists(conn, kb_id)
        await conn.execute(
            text(
                "UPDATE knowledge_bases SET embed_model = '', embed_dim = 0,"
                " updated_at = now() WHERE id = :kb"
            ),
            {"kb": kb_id},
        )
        rows = (
            await conn.execute(
                text(f"{_DOC_SELECT} WHERE kb_id = :kb ORDER BY created_at DESC"), {"kb": kb_id}
            )
        ).all()
    for row in rows:
        await _trigger_ingest(deps, ctx.workspace_id, str(row.id))
    return DocumentPage(items=[_document_out(row) for row in rows])


def _upload_bytes(body: DocumentCreate) -> bytes:
    if body.content_base64 is not None:
        try:
            return base64.b64decode(body.content_base64, validate=True)
        except (binascii.Error, ValueError) as error:
            raise ApiError(422, "validation_error", "content_base64 is not valid base64") from error
    if body.text is not None:
        return body.text.encode("utf-8")
    raise ApiError(422, "validation_error", "an upload document needs text or content_base64")


def _json(value: dict[str, object] | list[str]) -> str:
    """Serialize for a `CAST(... AS jsonb)` bind. Takes a list as well as a
    mapping since P3.3 — `tags` is a jsonb array, and a second helper that
    called `json.dumps` differently would be one too many."""
    import json

    return json.dumps(value)
