"""P6.1 embed_texts: deterministic fake vectors, dim reporting, empty batch.

Plus the D-G7 seam: a registered `tamtree.embedding_providers` implementation
takes the batch in-process, and everything else keeps the router path.
"""

from collections.abc import Sequence
from typing import Any, ClassVar

from tamtree_ai.embeddings import FAKE_EMBED_DIMS, embed_texts, fake_embedding
from tamtree_sdk import PluginRegistry
from tamtree_sdk.groups import GROUP_EMBEDDING_PROVIDERS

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


# -- D-G7: the in-process provider seam ----------------------------------------


class _LocalEmbedder:
    """Stands in for a bundled ONNX model — no endpoint for LiteLLM to call."""

    name: ClassVar[str] = "localonnx"
    dim: ClassVar[int] = 3
    calls: ClassVar[list[list[str]]] = []

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        _LocalEmbedder.calls.append(list(texts))
        return [[float(len(text)), 0.5, -0.5] for text in texts]


def _registry_with_local() -> PluginRegistry:
    registry = PluginRegistry()
    registry.register(GROUP_EMBEDDING_PROVIDERS, "localonnx", _LocalEmbedder(), plugin="p")
    return registry


async def test_a_registered_provider_takes_the_batch_in_process() -> None:
    _LocalEmbedder.calls.clear()
    profile = {**_FAKE_PROFILE, "provider": "localonnx", "model": "bge-small"}
    batch = await embed_texts(profile, ["alpha", "be"], registry=_registry_with_local())
    assert _LocalEmbedder.calls == [["alpha", "be"]]
    assert batch.dim == 3
    assert batch.vectors == [[5.0, 0.5, -0.5], [2.0, 0.5, -0.5]]
    assert batch.provider == "localonnx"
    assert batch.tokens == 0


async def test_a_profile_naming_no_registered_provider_keeps_the_existing_path() -> None:
    """BC-B: the 8-dim `fake` provider behaves identically with a registry in hand."""
    batch = await embed_texts(_FAKE_PROFILE, ["hello world"], registry=_registry_with_local())
    assert batch.dim == FAKE_EMBED_DIMS
    assert batch.vectors[0] == fake_embedding("hello world")


async def test_a_registered_provider_is_not_reached_without_a_registry() -> None:
    """Every existing caller passes no registry and must keep its v1 behaviour."""
    _LocalEmbedder.calls.clear()
    batch = await embed_texts(_FAKE_PROFILE, ["hello world"])
    assert _LocalEmbedder.calls == []
    assert batch.dim == FAKE_EMBED_DIMS


async def test_a_registered_provider_gets_an_empty_batch_right() -> None:
    _LocalEmbedder.calls.clear()
    profile = {**_FAKE_PROFILE, "provider": "localonnx", "model": "bge-small"}
    batch = await embed_texts(profile, [], registry=_registry_with_local())
    assert batch.vectors == []
    assert _LocalEmbedder.calls == []
