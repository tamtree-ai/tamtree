"""P6.3 per-KB vector store resolution (§17.5, §20.2).

A KB names its backing store in `knowledge_bases.vector_store`; every seam that
touches vectors (the managed `knowledge.search` tool, the ingest pipeline, and
the KB CRUD API) resolves that name against the plugin registry through the one
helper here rather than hardcoding `"pgvector"`. Resolution is a registry
lookup only — no concrete adapter is imported outside `packages/server`, so
swapping in Qdrant (next batch) or an external store is a registration change,
not a code change here.
"""

from tamtree_sdk import PluginRegistry
from tamtree_sdk.vectorstore import VectorStoreAdapter

__all__ = ["UnknownVectorStoreError", "resolve_adapter"]


class UnknownVectorStoreError(LookupError):
    """The KB names a vector store that no registered adapter provides.

    Callers turn this into the right shape for their surface: a 422 on the KB
    API, a tool-level failure for `knowledge.search`, an ingest error otherwise.
    """

    def __init__(self, name: str, registered: list[str]) -> None:
        self.name = name
        self.registered = registered
        listed = ", ".join(registered) or "(none)"
        super().__init__(f"unknown vector store {name!r}; registered stores: {listed}")


def resolve_adapter(registry: PluginRegistry, name: str) -> VectorStoreAdapter:
    """Return the registered `VectorStoreAdapter` named `name`.

    Raises `UnknownVectorStoreError` (naming the store and listing what *is*
    registered) when no adapter matches.
    """
    stores = registry.vector_stores()
    adapter = stores.get(name)
    if adapter is None:
        raise UnknownVectorStoreError(name, sorted(stores))
    return adapter
