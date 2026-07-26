"""Embedding helper shared by the Embed node (P4.2) and KB ingestion (P6.1).

`embed_texts` is the single place that turns text into vectors via a resolved
`model_profiles` row — the fake profile (§13) stays deterministic and offline,
a registered `tamtree.embedding_providers` implementation runs in-process (D-G7),
and everything else goes through the LiteLLM Router. KB ingestion calls it behind
the engine's `Ingestor` seam so the engine never imports the AI stack (§20.2).
"""

import hashlib
import struct
from typing import Any

from tamtree_sdk import PluginRegistry

from tamtree_ai.models import FAKE_PROVIDER, ModelProfile, build_router

__all__ = ["FAKE_EMBED_DIMS", "EmbeddingBatch", "embed_texts", "fake_embedding"]

FAKE_EMBED_DIMS = 8


def fake_embedding(text: str) -> list[float]:
    """§13 determinism: a stable pseudo-embedding from the text alone, so
    fake-profile runs are reproducible with zero network."""
    digest = hashlib.sha256(text.encode()).digest()
    ints = struct.unpack(f">{FAKE_EMBED_DIMS}I", digest)
    return [round(value / 0xFFFFFFFF * 2 - 1, 6) for value in ints]


class EmbeddingBatch:
    """Result of embedding a batch: the vectors plus the usage attribution the
    caller ledgers (P4.9)."""

    __slots__ = ("dim", "model", "provider", "tokens", "vectors")

    def __init__(
        self,
        vectors: list[list[float]],
        *,
        provider: str,
        model: str,
        tokens: int,
    ) -> None:
        self.vectors = vectors
        self.dim = len(vectors[0]) if vectors else 0
        self.provider = provider
        self.model = model
        self.tokens = tokens


async def embed_texts(
    profile_data: dict[str, Any],
    texts: list[str],
    *,
    registry: PluginRegistry | None = None,
) -> EmbeddingBatch:
    """Embed `texts` with a resolved `model_profiles` row (the dict shape the
    engine's `ModelResolver.resolve_profile` returns, credential decrypted).

    `registry` is the D-G7 seam: when the profile's `provider` names a registered
    `tamtree.embedding_providers` implementation, the batch is embedded
    **in-process** by that provider — the one case a LiteLLM route cannot express
    (a bundled ONNX model, a local runtime). Everything else takes the router path
    unchanged, and a caller with no registry to hand keeps the v1 behaviour
    exactly (BC-A). Reached as a parameter rather than an import: `packages/ai`
    resolves extension families only through the registry (Rule 4).
    """
    profile = ModelProfile.model_validate(profile_data)
    provider = None if registry is None else registry.embedding_providers().get(profile.provider)
    if provider is not None:
        vectors = [] if not texts else [list(vector) for vector in await provider.embed(texts)]
        return EmbeddingBatch(
            vectors,
            provider=profile.provider,
            model=profile.model,
            # In-process embedding buys no tokens from anyone; a fabricated count
            # would put a cost against a call that never left the worker.
            tokens=0,
        )
    if not texts:
        return EmbeddingBatch([], provider=profile.provider, model=profile.model, tokens=0)
    if profile.provider == FAKE_PROVIDER:
        return EmbeddingBatch(
            [fake_embedding(text) for text in texts],
            provider=profile.provider,
            model=profile.model,
            tokens=0,
        )
    router = build_router([profile])
    response = await router.aembedding(model=profile.name, input=texts)
    vectors = [[float(value) for value in row["embedding"]] for row in response.data]
    usage = getattr(response, "usage", None)
    tokens = int(getattr(usage, "prompt_tokens", 0) or 0) if usage is not None else 0
    return EmbeddingBatch(vectors, provider=profile.provider, model=profile.model, tokens=tokens)
