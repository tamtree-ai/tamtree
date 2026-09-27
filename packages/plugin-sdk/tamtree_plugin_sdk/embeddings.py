"""§17.8 `EmbeddingProvider` — the code tier for turning text into vectors (D-G7).

The declarative tier for this family already exists and stays primary: a
`ModelProfile` over LiteLLM covers every embedding API that is reachable over
HTTP, which is nearly all of them. This Protocol exists for the one case
configuration cannot express — **in-process execution**. A bundled ONNX model
(fastembed) or a local runtime embeds inside the worker process; there is no
endpoint for LiteLLM to call, so there has to be a seam for code.

That, and only that, is why this family is not `tamtree.model_providers`, which
stays RESERVED (D9): a chat model is *always* an endpoint, so config is its whole
extension surface. Read `docs/architecture.md` §17.8 before proposing to widen
either answer.
"""

from collections.abc import Sequence
from typing import ClassVar, Protocol, runtime_checkable

__all__ = ["EmbeddingProvider"]


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Embeds text in-process. Registered under `tamtree.embedding_providers`.

    `dim` is a `ClassVar` rather than something discovered from the first call
    because the pgvector partial HNSW indexes are **per-width** (8/384/512/768/
    1024/1536/3072, `halfvec` above 2000). A provider whose width is not knowable
    before it runs would silently fall off the index and turn every search into an
    exact scan. A provider with a runtime-configurable width must expose its
    *configured* width here — one registered instance per width — or document that
    it accepts exact scan.

    An `ExtensionManifest` is declared as a plain class attribute and read
    reflectively (`extension_manifest_of`); it is deliberately not a member of
    this Protocol, because `runtime_checkable` would then make it mandatory.
    """

    name: ClassVar[str]
    dim: ClassVar[int]

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector per input, in input order. Empty input returns empty."""
        ...
