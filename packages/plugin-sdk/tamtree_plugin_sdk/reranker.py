"""§17.8 `Reranker` — reordering retrieved chunks before they reach the model (D-G7).

Same tier split as `EmbeddingProvider`: a `ModelProfile` with `modality: rerank`
is the declarative answer and covers every hosted rerank API, and this Protocol is
the escape hatch for a cross-encoder that runs in-process.

A reranker carries one argument the embedder does not: its **position in the
pipeline** — over-fetch, rerank, then cut to `k` — is platform behaviour, so the
platform needs something to invoke rather than a config string it hands to a
gateway.
"""

from typing import Any, ClassVar, Protocol, runtime_checkable

from tamtree_plugin_sdk.vectorstore import ScoredChunk

__all__ = ["Reranker"]


@runtime_checkable
class Reranker(Protocol):
    """Reorders candidates for a query. Registered under `tamtree.rerankers`.

    Contract (enforced by `RerankerContract`): the result is a subset of
    `candidates` capped at `top_n`, ordered by non-increasing score. A reranker
    may drop candidates; it may never invent one, and it may never return more
    than it was asked for — the caller sizes its context window on `top_n`.

    `profile` is the resolved `model_profiles` row when the workspace configured
    one, or `None`. `workspace_id` is passed for attribution and tenant-scoped
    resources; a reranker that ignores it is fine, one that crosses it is not.

    An `ExtensionManifest` is declared as a plain class attribute and read
    reflectively (`extension_manifest_of`), not as a member of this Protocol.
    """

    name: ClassVar[str]

    async def rerank(
        self,
        workspace_id: str,
        query: str,
        candidates: list[ScoredChunk],
        *,
        top_n: int,
        profile: dict[str, Any] | None,
    ) -> list[ScoredChunk]: ...
