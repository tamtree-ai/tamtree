"""Embedding helper shared by the Embed node (P4.2) and KB ingestion (P6.1).

`embed_texts` is the single place that turns text into vectors via a resolved
`model_profiles` row — the fake profile (§13) stays deterministic and offline,
real profiles go through the LiteLLM Router. KB ingestion calls it behind the
engine's `Ingestor` seam so the engine never imports the AI stack (§20.2).
"""

import hashlib
import struct
from typing import Any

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


async def embed_texts(profile_data: dict[str, Any], texts: list[str]) -> EmbeddingBatch:
    """Embed `texts` with a resolved `model_profiles` row (the dict shape the
    engine's `ModelResolver.resolve_profile` returns, credential decrypted)."""
    profile = ModelProfile.model_validate(profile_data)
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
