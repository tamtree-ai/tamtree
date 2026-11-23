# tamtree-vectorstore-qdrant

The [Qdrant](https://qdrant.tech) `VectorStoreAdapter` for Tamtree, and the
**code tier's worked reference** — the thing to read and copy when writing a
plugin of your own. `https://docs.tamtree.io/developer-guide/package/plugins/` walks through it end to end.

## Install

```sh
pip install "tamtree-server[qdrant]"
```

Not in the default install. A stock Tamtree boots with pgvector only, which is
what keeps the microkernel claim (D10) literally true rather than aspirational.

## Configure

```sh
TAMTREE_QDRANT_URL=https://qdrant.internal:6333
TAMTREE_QDRANT_API_KEY=…          # optional
```

Both are read through `registry.host.setting()` at boot, not from module globals
— a plugin outside `packages/server` cannot be handed configuration by boot code,
so it asks the host. Restart after changing them: discovery is boot-time.

Then set a KB's `vector_store` to `qdrant`. If the adapter is not installed,
the KB API refuses with a message naming the extra rather than a bare
"unknown vector store".

## What it does, and what it does not

| | |
|---|---|
| Dense search | native, cosine |
| Keyword search | **filter-grade, not BM25** — token-OR candidates from a full-text payload index, ranked in Python by token occurrence |
| Hybrid | the SDK base class's RRF (k=60) over dense + keyword, in-process |
| Tenant isolation | one collection per (workspace, kb): `tt-{workspace_id}-{kb_id}` |

Tenant isolation deserves the note. Postgres RLS does not reach an external
store, so the collection namespace carries it: a caller scoped to workspace B
who forges workspace A's `kb_id` addresses `tt-{B}-{kb_A}`, which was never
created — every read returns `[]`, every write is a no-op. Same guarantee as
pgvector's RLS, expressed as a naming invariant. `test_tenant_leakage_impossible`
in the shared conformance suite is what holds it.

If you need production lexical scoring, stay on pgvector's tsvector path.

## Develop

```sh
uv run pytest plugins/tamtree-vectorstore-qdrant/tests   # the unit tests here
uv run pytest packages/server/tests/test_vectorstore_conformance.py  # the real suite
```

The conformance suite runs against a real Qdrant in a testcontainer and is the
acceptance criterion for this adapter — it is the *same* suite pgvector passes,
parametrized, with no Qdrant-specific assertions.
