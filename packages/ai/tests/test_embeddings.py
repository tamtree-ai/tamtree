"""P6.1 embed_texts: deterministic fake vectors, dim reporting, empty batch."""

from typing import Any

from tamtree_ai.embeddings import FAKE_EMBED_DIMS, embed_texts, fake_embedding

_FAKE_PROFILE: dict[str, Any] = {
    "id": "11111111-1111-1111-1111-111111111111",
    "name": "fake default",
    "provider": "fake",
    "model": "fakemodel",
    "params": {},
    "api_key": None,
    "is_default": True,
}


async def test_fake_profile_is_deterministic_and_offline() -> None:
    batch = await embed_texts(_FAKE_PROFILE, ["hello world", "goodbye world"])
    assert batch.dim == FAKE_EMBED_DIMS
    assert batch.vectors[0] == fake_embedding("hello world")
    assert batch.vectors[0] != batch.vectors[1]
    assert batch.provider == "fake"
    assert batch.tokens == 0


async def test_empty_batch() -> None:
    batch = await embed_texts(_FAKE_PROFILE, [])
    assert batch.vectors == []
    assert batch.dim == 0
