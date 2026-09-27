"""P6.4 memory-store resolution (§17.8, §20.2).

Long-term / per-end-user memory is read and written through the workspace's
`MemoryStore` (§17.8). Every seam that touches memory — the post-conversation
extraction step, block ⑤ recall, the managed `memory.*` tools (P6.5), and the
GDPR erase (P6.8) — resolves the store by name against the plugin registry
through the one helper here rather than importing a concrete store. Resolution
is a registry lookup only (§20.2 rule 4), so swapping the pgvector default for
an external store is a registration change, not a code change here.

v1 ships a single workspace-wide default (`DEFAULT_MEMORY_STORE`); a per-agent
or per-workspace store choice can be layered on later without touching callers.
"""

from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.extensions import MemoryStore

__all__ = ["DEFAULT_MEMORY_STORE", "UnknownMemoryStoreError", "resolve_store"]

# The zero-extra-service default: pgvector-backed `agent_memories`.
DEFAULT_MEMORY_STORE = "pgvector"


class UnknownMemoryStoreError(LookupError):
    """The named memory store has no registered implementation.

    Callers turn this into the right shape for their surface: a 500-class boot
    error, a tool-level failure for `memory.*`, an extraction/erase error
    otherwise.
    """

    def __init__(self, name: str, registered: list[str]) -> None:
        self.name = name
        self.registered = registered
        listed = ", ".join(registered) or "(none)"
        super().__init__(f"unknown memory store {name!r}; registered stores: {listed}")


def resolve_store(registry: PluginRegistry, name: str = DEFAULT_MEMORY_STORE) -> MemoryStore:
    """Return the registered `MemoryStore` named `name` (default: pgvector).

    Raises `UnknownMemoryStoreError` (naming the store and listing what *is*
    registered) when no implementation matches.
    """
    stores = registry.memory_stores()
    store = stores.get(name)
    if store is None:
        raise UnknownMemoryStoreError(name, sorted(stores))
    return store
