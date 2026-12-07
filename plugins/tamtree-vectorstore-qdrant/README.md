# tamtree-vectorstore-qdrant

The [Qdrant](https://qdrant.tech) `VectorStoreAdapter` for Tamtree, and the
**code tier's worked reference** — the thing to read and copy when writing a
plugin of your own. `https://docs.tamtree.io/developer-guide/package/plugins/` walks through it end to end.

## Install

The Tamtree image ships it, with the OpenSearch adapter. Elsewhere:

```sh
pip install "tamtree-server[qdrant]"
```

Shipping it does not make Qdrant a default store. Knowledge lives only in a
store you bring, and a knowledge base names the connection it uses.

## Configure

Per workspace, not per process: add a vector-store connection in Studio (or
`POST /api/vector-store-connections`) with provider `qdrant`, the store's `url`
(for example `http://qdrant:6333`, or a Qdrant Cloud cluster URL), and an API
key credential if the store needs one. Then choose that connection as a
knowledge base's storage.

Where private ranges are blocked (`TAMTREE_EGRESS_BLOCK_PRIVATE`, on in prod),
a connection to a private address is refused unless the operator names the host
in `TAMTREE_VECTOR_STORE_PRIVATE_HOSTS`. Compose sets it to its bundled `qdrant`.

## What it does, and what it does not

| | |
|---|---|
| Dense search | native, cosine |
| Keyword search | approximate BM25 over a full-text payload index: stop words dropped, candidates fetched rarest term first, ranked in Python. Exact scoring needs sparse vectors (plan task 3.5b) |
| Hybrid | the SDK base class's RRF (k=60) over dense + keyword, in-process |
| Width changes | a populated collection of another width is refused (`CollectionWidthError`), never dropped; re-index empties it first |
| Re-index | upserts first and prunes after (`DocumentPrunable`), so a document stays searchable while it is rewritten |
| Tenant isolation | one collection per (workspace, kb): `tt-{workspace_id}-{kb_id}` |

Tenant isolation deserves the note. Postgres RLS does not reach an external
store, so the collection namespace carries it: a caller scoped to workspace B
who forges workspace A's `kb_id` addresses `tt-{B}-{kb_A}`, which was never
created — every read returns `[]`, every write is a no-op.
`test_tenant_leakage_impossible` in the shared conformance suite is what holds it.

## Develop

```sh
uv run pytest plugins/tamtree-vectorstore-qdrant/tests   # the unit tests here
uv run pytest packages/server/tests/test_vectorstore_conformance.py  # the real suite
```

The conformance suite runs against a real Qdrant in a testcontainer and is the
acceptance criterion for this adapter: the same suite the in-memory reference
store passes, parametrized, with no Qdrant-specific assertions.
