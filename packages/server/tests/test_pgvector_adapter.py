"""P6.2 pgvector adapter: dense cosine, tsvector keyword, RRF-in-SQL hybrid,
delete, ensure_collection, and — the load-bearing property (§7.1) — tenant
leakage is impossible: workspace B can never retrieve workspace A's chunks,
even given A's kb_id, because FORCE RLS on kb_chunks denies the rows."""

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_plugin_sdk.vectorstore import Chunk
from tamtree_server.pgvector_adapter import (
    _HNSW_DIMS,
    UPSERT_BATCH_ROWS,
    PgVectorAdapter,
    _dense_order_expr,
    _dense_score_expr,
    _dense_sql,
    _vector_literal,
)


async def _seed_kb_and_doc(admin: AsyncEngine, name: str) -> tuple[str, str, str]:
    """Superuser seed (bypasses RLS): a workspace + KB + document to satisfy
    kb_chunks foreign keys. Returns (workspace_id, kb_id, document_id)."""
    ws, kb, doc = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    async with admin.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
            {"id": ws, "s": f"ws-{ws[:8]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO knowledge_bases (id, workspace_id, name, embed_profile)"
                " VALUES (:id, :ws, :name, 'fake')"
            ),
            {"id": kb, "ws": ws, "name": name},
        )
        await conn.execute(
            text(
                "INSERT INTO kb_documents (id, workspace_id, kb_id, source_kind, status)"
                " VALUES (:id, :ws, :kb, 'upload', 'ready')"
            ),
            {"id": doc, "ws": ws, "kb": kb},
        )
    return ws, kb, doc


def _chunk(doc: str, ordinal: int, txt: str, embedding: list[float]) -> Chunk:
    return Chunk(
        id=str(uuid.uuid4()),
        document_id=doc,
        ord=ordinal,
        text=txt,
        embedding=embedding,
        metadata={"ord": ordinal},
    )


@pytest.fixture
async def adapter(engine_role_engine: AsyncEngine) -> AsyncIterator[PgVectorAdapter]:
    yield PgVectorAdapter(engine_role_engine)


async def test_upsert_dense_keyword_hybrid(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Dense KB")
    await adapter.ensure_collection(ws, kb, dim=4)
    chunks = [
        _chunk(doc, 0, "the cat sat on the warm mat", [1.0, 0.0, 0.0, 0.0]),
        _chunk(doc, 1, "a dog barked at the moon", [0.0, 1.0, 0.0, 0.0]),
        _chunk(doc, 2, "quarterly revenue exceeded forecasts", [0.0, 0.0, 1.0, 0.0]),
    ]
    await adapter.upsert(ws, kb, chunks)

    # ensure_collection recorded the dimension on the KB row.
    async with admin_engine.connect() as conn:
        dim = (
            await conn.execute(
                text("SELECT embed_dim FROM knowledge_bases WHERE id = :id"), {"id": kb}
            )
        ).scalar_one()
    assert dim == 4

    dense = await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0], k=2)
    assert dense[0].chunk.text == "the cat sat on the warm mat"
    assert dense[0].score > dense[1].score

    keyword = await adapter.keyword_search(ws, kb, "revenue forecast", k=5)
    assert [s.chunk.ord for s in keyword] == [2]

    hybrid = await adapter.hybrid_search(ws, kb, "cat", [1.0, 0.0, 0.0, 0.0], k=3)
    assert hybrid[0].chunk.ord == 0  # dense + keyword agree on the cat chunk
    assert len(hybrid) >= 1


async def test_upsert_spans_multiple_row_batches(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    """W3: the per-chunk loop becomes multi-row inserts, and crossing a batch
    boundary must not lose, duplicate or misorder a chunk.

    Sized just past `UPSERT_BATCH_ROWS` so the last batch is a short remainder —
    the case an off-by-one in the slicing would drop.
    """
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Batched KB")
    await adapter.ensure_collection(ws, kb, dim=2)
    total = UPSERT_BATCH_ROWS + 3
    chunks = [_chunk(doc, index, f"chunk number {index}", [1.0, 0.0]) for index in range(total)]

    beats = 0

    def beat() -> None:
        nonlocal beats
        beats += 1

    await adapter.upsert(ws, kb, chunks, heartbeat=beat)

    async with admin_engine.connect() as conn:
        stored = (
            await conn.execute(
                text("SELECT count(*), count(DISTINCT ord) FROM kb_chunks WHERE document_id = :d"),
                {"d": doc},
            )
        ).one()
    assert stored[0] == total, "every chunk stored exactly once across batches"
    assert stored[1] == total, "and each kept its own ordinal"
    assert beats == 2, "one beat per batch: a full one and the remainder"


async def test_upsert_replaces_on_conflict_across_batches(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    """`ON CONFLICT (id) DO UPDATE` still holds now that rows arrive in groups —
    a re-upsert of the same ids updates in place rather than accumulating."""
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Conflict KB")
    await adapter.ensure_collection(ws, kb, dim=2)
    chunks = [
        _chunk(doc, index, f"first {index}", [1.0, 0.0]) for index in range(UPSERT_BATCH_ROWS + 2)
    ]
    await adapter.upsert(ws, kb, chunks)

    rewritten = [
        Chunk(
            id=chunk.id,
            document_id=chunk.document_id,
            ord=chunk.ord,
            text=f"second {chunk.ord}",
            embedding=[0.0, 1.0],
            metadata=chunk.metadata,
        )
        for chunk in chunks
    ]
    await adapter.upsert(ws, kb, rewritten)

    async with admin_engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT count(*) FILTER (WHERE text LIKE 'second %') AS updated,"
                    " count(*) AS total FROM kb_chunks WHERE document_id = :d"
                ),
                {"d": doc},
            )
        ).one()
    assert rows.total == len(chunks), "replaced in place, not appended"
    assert rows.updated == len(chunks)


async def test_delete_by_document(adapter: PgVectorAdapter, admin_engine: AsyncEngine) -> None:
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Delete KB")
    await adapter.upsert(ws, kb, [_chunk(doc, 0, "temporary content", [1.0, 0.0])])
    assert len(await adapter.dense_search(ws, kb, [1.0, 0.0], k=5)) == 1
    await adapter.delete(ws, kb, document_id=doc)
    assert await adapter.dense_search(ws, kb, [1.0, 0.0], k=5) == []


async def test_tenant_leakage_impossible(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    ws_a, kb_a, doc_a = await _seed_kb_and_doc(admin_engine, "Alice KB")
    ws_b, _, _ = await _seed_kb_and_doc(admin_engine, "Bob KB")
    await adapter.upsert(
        ws_a, kb_a, [_chunk(doc_a, 0, "alice confidential secret", [1.0, 0.0, 0.0, 0.0])]
    )
    # Alice retrieves her own chunk.
    assert len(await adapter.dense_search(ws_a, kb_a, [1.0, 0.0, 0.0, 0.0], k=5)) == 1
    # Bob, even armed with Alice's kb_id, gets nothing — RLS denies the rows.
    assert await adapter.dense_search(ws_b, kb_a, [1.0, 0.0, 0.0, 0.0], k=5) == []
    assert await adapter.keyword_search(ws_b, kb_a, "confidential secret", k=5) == []
    assert await adapter.hybrid_search(ws_b, kb_a, "secret", [1.0, 0.0, 0.0, 0.0], k=5) == []


# -- P6.3 HNSW ANN indexing ---------------------------------------------------

_DIM8 = 8


def _basis8(pos: int) -> list[float]:
    """A dim-8 one-hot unit vector at `pos` (0-7)."""
    return [1.0 if i == pos else 0.0 for i in range(_DIM8)]


async def _seed_dim8_corpus(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine, count: int = 30
) -> tuple[str, str, str]:
    """A dim-8 corpus (a supported HNSW width) with one unambiguous nearest
    neighbour: chunk 0 is e0; every other chunk is orthogonal to it."""
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "HNSW KB")
    await adapter.ensure_collection(ws, kb, dim=_DIM8)
    chunks = [_chunk(doc, 0, "target chunk zero", _basis8(0))]
    chunks += [_chunk(doc, i, f"filler {i}", _basis8((i % 7) + 1)) for i in range(1, count)]
    await adapter.upsert(ws, kb, chunks)
    return ws, kb, chunks[0].id


async def _dense_ids(
    engine: AsyncEngine, ws: str, kb: str, embedding: list[float], k: int, *, path: str
) -> list[str]:
    """Run the adapter's dense SQL forcing either the HNSW index or the exact
    seqscan, so the two paths can be compared on identical SQL."""
    async with engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws})
        if path == "hnsw":
            # Leave only the ordered HNSW index able to satisfy ORDER BY ... LIMIT
            # (no seqscan/bitmap paths, no sort-based plan) — otherwise a tiny
            # table is cheaper to scan + sort than to walk the ANN graph.
            await conn.execute(text("SET LOCAL enable_seqscan = off"))
            await conn.execute(text("SET LOCAL enable_bitmapscan = off"))
            await conn.execute(text("SET LOCAL enable_sort = off"))
        else:  # exact
            await conn.execute(text("SET LOCAL enable_indexscan = off"))
            await conn.execute(text("SET LOCAL enable_bitmapscan = off"))
        rows = (
            await conn.execute(
                text(_dense_sql(len(embedding))),
                {"q": _vector_literal(embedding), "kb": kb, "ws": ws, "k": k},
            )
        ).all()
    return [str(row.id) for row in rows]


async def test_supported_dim_uses_hnsw_index(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    assert _DIM8 in _HNSW_DIMS
    ws, kb, _target = await _seed_dim8_corpus(adapter, admin_engine)
    # With seqscan disabled the planner must reach for the dim-8 partial HNSW
    # index — which it can only do because the dense SQL's ORDER BY expression
    # and predicate match the index exactly.
    async with engine_role_engine.begin() as conn:
        await conn.execute(text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": ws})
        await conn.execute(text("SET LOCAL enable_seqscan = off"))
        await conn.execute(text("SET LOCAL enable_bitmapscan = off"))
        await conn.execute(text("SET LOCAL enable_sort = off"))
        plan = (
            await conn.execute(
                text("EXPLAIN " + _dense_sql(_DIM8)),
                {"q": _vector_literal(_basis8(0)), "kb": kb, "ws": ws, "k": 5},
            )
        ).all()
    plan_text = "\n".join(str(row[0]) for row in plan)
    assert "kb_chunks_hnsw_d8" in plan_text, plan_text


async def test_hnsw_and_exact_agree_on_top1(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws, kb, target = await _seed_dim8_corpus(adapter, admin_engine)
    query = _basis8(0)
    hnsw = await _dense_ids(engine_role_engine, ws, kb, query, 5, path="hnsw")
    exact = await _dense_ids(engine_role_engine, ws, kb, query, 5, path="exact")
    assert hnsw and exact
    assert hnsw[0] == exact[0] == target  # ANN path returns the true nearest


async def test_unsupported_dim_falls_back_to_exact_scan(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    # Dim 5 has no HNSW index; the adapter keeps the exact-scan SQL and returns
    # correct results.
    assert 5 not in _HNSW_DIMS
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Exact KB")
    await adapter.ensure_collection(ws, kb, dim=5)
    await adapter.upsert(
        ws,
        kb,
        [
            _chunk(doc, 0, "nearest", [1.0, 0.0, 0.0, 0.0, 0.0]),
            _chunk(doc, 1, "farther", [0.0, 1.0, 0.0, 0.0, 0.0]),
        ],
    )
    results = await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0, 0.0], k=2)
    assert results[0].chunk.text == "nearest"


# -- P1.1 / D-K2: distance metrics ---------------------------------------------


def test_metric_selects_the_pgvector_operator() -> None:
    """Each metric compiles to its own operator, and only cosine takes the
    indexed projection — 0017's partial indexes carry the cosine opclass, so a
    `<#>` or `<->` ordering cannot be answered from them."""
    assert _DIM8 in _HNSW_DIMS
    cosine, cosine_predicate = _dense_order_expr(_DIM8, "cosine")
    assert "<=>" in cosine
    assert f"vector({_DIM8})" in cosine and cosine_predicate  # HNSW-matching form

    for metric, operator in (("dot", "<#>"), ("l2", "<->")):
        expr, predicate = _dense_order_expr(_DIM8, metric)
        assert expr == f"embedding {operator} CAST(:q AS vector)"
        assert predicate == ""  # exact scan: no width restriction to add

    # An unrecognized metric degrades to the default rather than emitting broken
    # SQL — the API validates the vocabulary, so reaching here means a bug, and
    # answering with cosine beats failing the search.
    assert _dense_order_expr(_DIM8, "nonsense") == _dense_order_expr(_DIM8, "cosine")


def test_every_metric_scores_higher_is_better() -> None:
    """Callers threshold uniformly on the score, so no metric may return a
    "lower is better" value — `<#>` is negated and `<->` is inverted."""
    assert _dense_score_expr("D", "cosine") == "1 - (D)"
    assert _dense_score_expr("D", "dot") == "-(D)"
    assert _dense_score_expr("D", "l2") == "1 / (1 + (D))"


@pytest.mark.parametrize("metric", ["cosine", "dot", "l2"])
async def test_each_metric_finds_the_nearest_chunk(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine, metric: str
) -> None:
    """The metric reaches real SQL and every one of them ranks the identical
    vector first. Unit vectors are used so all three metrics agree on the
    answer — what varies is the score scale, asserted separately below."""
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, f"Metric KB {metric}")
    await adapter.ensure_collection(ws, kb, dim=5)
    await adapter.upsert(
        ws,
        kb,
        [
            _chunk(doc, 0, "nearest", [1.0, 0.0, 0.0, 0.0, 0.0]),
            _chunk(doc, 1, "orthogonal", [0.0, 1.0, 0.0, 0.0, 0.0]),
            _chunk(doc, 2, "opposite", [-1.0, 0.0, 0.0, 0.0, 0.0]),
        ],
    )
    results = await adapter.dense_search(ws, kb, [1.0, 0.0, 0.0, 0.0, 0.0], k=3, metric=metric)
    assert [r.chunk.text for r in results] == ["nearest", "orthogonal", "opposite"]
    # Descending, whatever the metric's scale.
    assert [r.score for r in results] == sorted((r.score for r in results), reverse=True)


async def test_metric_score_scales_are_as_documented(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    """The exact values matter because `retriever_min_score` is compared against
    them — a floor tuned on cosine means something different under dot."""
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Metric scale KB")
    await adapter.ensure_collection(ws, kb, dim=5)
    await adapter.upsert(ws, kb, [_chunk(doc, 0, "identical", [1.0, 0.0, 0.0, 0.0, 0.0])])
    probe = [1.0, 0.0, 0.0, 0.0, 0.0]

    for metric, expected in (("cosine", 1.0), ("dot", 1.0), ("l2", 1.0)):
        hit = (await adapter.dense_search(ws, kb, probe, k=1, metric=metric))[0]
        assert hit.score == pytest.approx(expected), metric

    # A vector twice as long: cosine is unmoved (direction is identical), while
    # dot doubles — the magnitude sensitivity that makes dot a different scale.
    await adapter.upsert(ws, kb, [_chunk(doc, 1, "double", [2.0, 0.0, 0.0, 0.0, 0.0])])
    by_metric = {
        metric: {
            r.chunk.text: r.score
            for r in await adapter.dense_search(ws, kb, probe, k=2, metric=metric)
        }
        for metric in ("cosine", "dot")
    }
    assert by_metric["cosine"]["double"] == pytest.approx(1.0)
    assert by_metric["dot"]["double"] == pytest.approx(2.0)


async def test_hybrid_alpha_and_explain_in_sql(
    adapter: PgVectorAdapter, admin_engine: AsyncEngine
) -> None:
    """pgvector fuses natively, so alpha and explain are SQL binds rather than
    the base class's Python path — they need proving separately from the shared
    conformance suite."""
    ws, kb, doc = await _seed_kb_and_doc(admin_engine, "Alpha KB")
    await adapter.ensure_collection(ws, kb, dim=5)
    dense_only = _chunk(doc, 0, "unrelated wording entirely", [1.0, 0.0, 0.0, 0.0, 0.0])
    keyword_only = _chunk(doc, 1, "quarterly revenue forecast", [0.0, 0.0, 0.0, 0.0, 1.0])
    await adapter.upsert(ws, kb, [dense_only, keyword_only])
    probe, query = [1.0, 0.0, 0.0, 0.0, 0.0], "quarterly revenue"

    dense_end = await adapter.hybrid_search(ws, kb, query, probe, 2, alpha=1.0)
    assert dense_end[0].chunk.id == dense_only.id
    keyword_end = await adapter.hybrid_search(ws, kb, query, probe, 2, alpha=0.0)
    assert keyword_end[0].chunk.id == keyword_only.id

    explained = {
        s.chunk.id: s.debug
        for s in await adapter.hybrid_search(ws, kb, query, probe, 2, explain=True)
    }
    # `keyword_only` is in both candidate lists (dense returns everything with an
    # embedding), so both ranks are populated; the ranks themselves come straight
    # out of the fusion CTE.
    assert explained[dense_only.id] == {"dense_rank": 1, "keyword_rank": None}
    assert explained[keyword_only.id] == {"dense_rank": 2, "keyword_rank": 1}
