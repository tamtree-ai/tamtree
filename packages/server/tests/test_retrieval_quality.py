"""P6.7 retrieval-quality gate (§17.5): on a labeled corpus, reciprocal-rank
fusion (hybrid) must recall at least as well as dense-only and keyword-only.

The corpus is built so each modality alone has a blind spot: for every query one
relevant chunk is a *lexical* match with a far embedding (only keyword finds it)
and another is a *semantic* match with no shared terms (only dense finds it).
RRF, seeing both ranked lists, recovers both — so recall@k(hybrid) exceeds each
single modality. Deterministic (fixed 4-d embeddings), so the inequality is a
hard assertion, not a flaky benchmark.

knowledge-plugins A6: runs on the in-memory reference store, which scores
dense by cosine and keyword by term frequency like a full-text rank — the
property under test is the fusion, which lives in `VectorStoreAdapterBase`.
"""

import uuid

from tamtree_plugin_sdk.vectorstore import Chunk
from tamtree_testkit.vectorstore import InMemoryVectorStore

# Chunk id -> (text, embedding). Dim 4 (outside the HNSW set -> exact scan).
# dim-2 is the "earnings/finance" axis, dim-4 the "annual/summary" axis.
_CORPUS: dict[str, tuple[str, list[float]]] = {
    "A": ("widget pricing table", [1.0, 0.0, 0.0, 0.0]),
    "B": ("quarterly earnings brief", [0.0, 1.0, 0.0, 0.0]),
    "C": ("gadget catalog listing", [0.0, 0.0, 1.0, 0.0]),
    "D": ("annual revenue summary", [0.0, 0.0, 0.0, 1.0]),
    "E": ("market overview memo", [0.2, 0.6, 0.2, 0.2]),
    "F": ("product roadmap notes", [0.3, 0.5, 0.3, 0.3]),
}

# (query_text, query_embedding, relevant chunk labels). Q1: "widget" is lexical
# for A but A's vector is far from the query, whose vector points at B; Q2 is the
# mirror image on the C/D axis.
_QUERIES: list[tuple[str, list[float], set[str]]] = [
    ("widget", [0.1, 1.0, 0.1, 0.1], {"A", "B"}),
    ("gadget", [0.1, 0.1, 0.1, 1.0], {"C", "D"}),
]

_K = 2


def _recall(hits: list[str], relevant: set[str]) -> float:
    return len(set(hits) & relevant) / len(relevant)


async def test_hybrid_recall_beats_dense_and_keyword_only() -> None:
    adapter = InMemoryVectorStore()
    ws, kb, doc = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    ids = {label: str(uuid.uuid4()) for label in _CORPUS}
    await adapter.ensure_collection(ws, kb, 4)
    await adapter.upsert(
        ws,
        kb,
        [
            Chunk(id=ids[label], document_id=doc, ord=i, text=txt, embedding=emb)
            for i, (label, (txt, emb)) in enumerate(_CORPUS.items())
        ],
    )
    label_of = {cid: label for label, cid in ids.items()}

    async def recall_for(mode: str, query: str, emb: list[float], relevant: set[str]) -> float:
        if mode == "dense":
            scored = await adapter.dense_search(ws, kb, emb, _K)
        elif mode == "keyword":
            scored = await adapter.keyword_search(ws, kb, query, _K)
        else:
            scored = await adapter.hybrid_search(ws, kb, query, emb, _K)
        return _recall([label_of[s.chunk.id] for s in scored], relevant)

    totals = {"dense": 0.0, "keyword": 0.0, "hybrid": 0.0}
    for query, emb, relevant in _QUERIES:
        for mode in totals:
            totals[mode] += await recall_for(mode, query, emb, relevant)
    means = {mode: total / len(_QUERIES) for mode, total in totals.items()}

    # The P6.7 accept line: RRF >= dense-only and >= FTS-only on recall@k …
    assert means["hybrid"] >= means["dense"], means
    assert means["hybrid"] >= means["keyword"], means
    # … and, on this corpus, strictly better than either single modality — proof
    # the fusion is actually recovering each modality's blind spot.
    assert means["hybrid"] > means["dense"], means
    assert means["hybrid"] > means["keyword"], means
