"""§17.8 / D-G7 — the two families that exist for in-process execution alone.

The §20 "proven to fire" standard applies to the contract bases: each is run
against a conforming dummy *and* against a deliberately broken one, so a base
that silently asserts nothing cannot pass this file.
"""

from collections.abc import Sequence
from typing import Any, ClassVar

import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk import Chunk, EmbeddingProvider, ExtensionManifest, Reranker, ScoredChunk
from tamtree_plugin_sdk.groups import (
    ENTRY_POINT_GROUPS,
    GROUP_EMBEDDING_PROVIDERS,
    GROUP_MODEL_PROVIDERS,
    GROUP_RERANKERS,
    RESERVED_ENTRY_POINT_GROUPS,
)
from tamtree_plugin_sdk.plugin_manifest import KIND_BY_GROUP
from tamtree_plugin_sdk.testing import EmbeddingProviderContract, RerankerContract
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS

# -- dummies -------------------------------------------------------------------


class DummyEmbedder:
    """Deterministic, in-process, fixed width — the shape the family exists for."""

    name: ClassVar[str] = "dummy"
    dim: ClassVar[int] = 4

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[float(len(text)), 1.0, 0.0, -1.0] for text in texts]


class WrongWidthEmbedder(DummyEmbedder):
    """Satisfies the Protocol but lies about `dim` — the failure the per-width
    pgvector index cannot survive, and the reason `dim` is contract-tested."""

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[0.0, 1.0] for _ in texts]


class DummyReranker:
    name: ClassVar[str] = "dummy"

    async def rerank(
        self,
        workspace_id: str,
        query: str,
        candidates: list[ScoredChunk],
        *,
        top_n: int,
        profile: dict[str, Any] | None,
    ) -> list[ScoredChunk]:
        ranked = sorted(candidates, key=lambda c: c.score, reverse=True)
        return ranked[:top_n]


class OverflowingReranker(DummyReranker):
    """Ignores `top_n` — overflows the caller's context window."""

    async def rerank(
        self,
        workspace_id: str,
        query: str,
        candidates: list[ScoredChunk],
        *,
        top_n: int,
        profile: dict[str, Any] | None,
    ) -> list[ScoredChunk]:
        return sorted(candidates, key=lambda c: c.score, reverse=True)


class InventingReranker(DummyReranker):
    """Returns a chunk nobody retrieved — an answer grounded in nothing."""

    async def rerank(
        self,
        workspace_id: str,
        query: str,
        candidates: list[ScoredChunk],
        *,
        top_n: int,
        profile: dict[str, Any] | None,
    ) -> list[ScoredChunk]:
        invented = ScoredChunk(
            chunk=Chunk(id="ghost", document_id="doc9", ord=0, text="", embedding=None),
            score=9.0,
        )
        return [invented, *candidates][:top_n]


# -- the groups ----------------------------------------------------------------


def test_both_groups_are_standardized_kinded_and_tiered() -> None:
    for group, kind in (
        (GROUP_EMBEDDING_PROVIDERS, "embedding_provider"),
        (GROUP_RERANKERS, "reranker"),
    ):
        assert group in ENTRY_POINT_GROUPS
        assert KIND_BY_GROUP[group] == kind
        assert SUPPORTED_TIERS[group] == frozenset({"declarative", "code"})


def test_model_providers_is_still_reserved_and_refused() -> None:
    """D-G7 does not soften D9. Embedding and rerank got a code tier because
    they are sometimes in-process; a chat model is always an endpoint."""
    assert GROUP_MODEL_PROVIDERS in RESERVED_ENTRY_POINT_GROUPS
    assert GROUP_MODEL_PROVIDERS not in SUPPORTED_TIERS


# -- registration --------------------------------------------------------------


def test_an_embedding_provider_registers_and_is_looked_up() -> None:
    registry = PluginRegistry()
    registry.register(GROUP_EMBEDDING_PROVIDERS, "dummy", DummyEmbedder(), plugin="p")
    assert registry.embedding_providers()["dummy"].dim == 4


def test_a_reranker_registers_and_is_looked_up() -> None:
    registry = PluginRegistry()
    registry.register(GROUP_RERANKERS, "dummy", DummyReranker(), plugin="p")
    assert "dummy" in registry.rerankers()


def test_an_embedding_provider_without_embed_is_refused_at_boot() -> None:
    class NotAnEmbedder:
        name: ClassVar[str] = "broken"
        dim: ClassVar[int] = 4

    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="EmbeddingProvider"):
        registry.register(GROUP_EMBEDDING_PROVIDERS, "broken", NotAnEmbedder(), plugin="p")


def test_an_embedding_provider_without_dim_is_refused_at_boot() -> None:
    """`dim` is a Protocol member because a width discovered at call time would
    silently fall off the per-width HNSW index."""

    class NoDim:
        name: ClassVar[str] = "broken"

        async def embed(self, texts: Sequence[str]) -> list[list[float]]:
            return []

    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="EmbeddingProvider"):
        registry.register(GROUP_EMBEDDING_PROVIDERS, "broken", NoDim(), plugin="p")


def test_a_reranker_without_rerank_is_refused_at_boot() -> None:
    class NotAReranker:
        name: ClassVar[str] = "broken"

    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="Reranker"):
        registry.register(GROUP_RERANKERS, "broken", NotAReranker(), plugin="p")


def test_a_declared_manifest_is_validated_like_every_other_family() -> None:
    class Declared(DummyEmbedder):
        manifest: ClassVar[ExtensionManifest] = ExtensionManifest(name="typo", display_name="Dummy")

    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="declares name 'typo'"):
        registry.register(GROUP_EMBEDDING_PROVIDERS, "dummy", Declared(), plugin="p")


def test_the_manifest_is_not_a_protocol_member() -> None:
    """Same reason as every other family (G2): a `ClassVar` on the Protocol would
    enter `__protocol_attrs__` and make declaring one mandatory."""
    assert isinstance(DummyEmbedder(), EmbeddingProvider)
    assert isinstance(DummyReranker(), Reranker)


# -- the contract bases, proven to fire ----------------------------------------


class TestDummyEmbedderContract(EmbeddingProviderContract):
    def make_provider(self) -> EmbeddingProvider:
        return DummyEmbedder()


class TestDummyRerankerContract(RerankerContract):
    def make_reranker(self) -> Reranker:
        return DummyReranker()


async def test_embedding_contract_catches_a_width_lie() -> None:
    class Broken(EmbeddingProviderContract):
        def make_provider(self) -> EmbeddingProvider:
            return WrongWidthEmbedder()

    with pytest.raises(AssertionError):
        await Broken().test_every_vector_has_the_declared_width()


async def test_rerank_contract_catches_an_ignored_top_n() -> None:
    class Broken(RerankerContract):
        def make_reranker(self) -> Reranker:
            return OverflowingReranker()

    with pytest.raises(AssertionError):
        await Broken().test_result_is_capped_at_top_n()


async def test_rerank_contract_catches_an_invented_candidate() -> None:
    class Broken(RerankerContract):
        def make_reranker(self) -> Reranker:
            return InventingReranker()

    with pytest.raises(AssertionError):
        await Broken().test_invents_no_candidate()
