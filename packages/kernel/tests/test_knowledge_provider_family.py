"""knowledge-plugins A1 — `tamtree.knowledge_providers`, a KB whose storage a provider owns.

The §20 "proven to fire" standard applies to the contract base: it runs against
the conforming `InMemoryKnowledgeProvider` *and* against deliberately broken
providers, so a base that silently asserts nothing cannot pass this file.
"""

from dataclasses import replace
from typing import ClassVar

import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk import (
    Citation,
    KnowledgeProvider,
    ProviderCapabilities,
    RetrievalPayload,
    RetrievalRequest,
    RetrievalUsed,
    RetrievedChunk,
    StageTrace,
    StoreUnavailableError,
)
from tamtree_plugin_sdk.groups import ENTRY_POINT_GROUPS, GROUP_KNOWLEDGE_PROVIDERS
from tamtree_plugin_sdk.plugin_manifest import KIND_BY_GROUP
from tamtree_plugin_sdk.testing import InMemoryKnowledgeProvider, KnowledgeProviderContract
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS

# -- the reference provider passes its own contract -------------------------------


class TestInMemoryKnowledgeProvider(KnowledgeProviderContract):
    def make_provider(self) -> KnowledgeProvider:
        return InMemoryKnowledgeProvider()


# -- broken providers the contract must catch -------------------------------------


class _IgnoresWorkspace(InMemoryKnowledgeProvider):
    async def search(self, request: RetrievalRequest) -> RetrievalPayload:
        return await super().search(request.model_copy(update={"workspace_id": "ws_a"}))


class _IgnoresK(InMemoryKnowledgeProvider):
    async def search(self, request: RetrievalRequest) -> RetrievalPayload:
        return await super().search(request.model_copy(update={"k": 50}))


class _StaleChunkIds(InMemoryKnowledgeProvider):
    async def search(self, request: RetrievalRequest) -> RetrievalPayload:
        payload = await super().search(request)
        return replace(payload, chunk_ids=list(reversed(payload.chunk_ids)) + ["ghost"])


class _ClaimsSync(InMemoryKnowledgeProvider):
    def __init__(self) -> None:
        super().__init__()
        self.capabilities = ProviderCapabilities(ingest=True, sync=True)


@pytest.mark.parametrize(
    ("broken", "test"),
    [
        (_IgnoresWorkspace, "test_tenant_isolation_is_unbypassable"),
        (_IgnoresK, "test_search_returns_at_most_k"),
        (_StaleChunkIds, "test_chunk_ids_are_the_chunks_in_order"),
        (_ClaimsSync, "test_declared_capabilities_match_the_implemented_protocols"),
    ],
)
async def test_the_contract_catches_a_broken_provider(
    broken: type[InMemoryKnowledgeProvider], test: str
) -> None:
    class Suite(KnowledgeProviderContract):
        def make_provider(self) -> KnowledgeProvider:
            return broken()

    with pytest.raises((AssertionError, pytest.fail.Exception)):
        await getattr(Suite(), test)()


# -- the family is wired like its siblings ------------------------------------------


def test_the_group_is_a_code_only_family() -> None:
    assert GROUP_KNOWLEDGE_PROVIDERS in ENTRY_POINT_GROUPS
    assert KIND_BY_GROUP[GROUP_KNOWLEDGE_PROVIDERS] == "knowledge_provider"
    assert SUPPORTED_TIERS[GROUP_KNOWLEDGE_PROVIDERS] == frozenset({"code"})


def test_the_registry_resolves_a_provider_by_name() -> None:
    registry = PluginRegistry()
    provider = InMemoryKnowledgeProvider()
    registry.register(GROUP_KNOWLEDGE_PROVIDERS, "memory", provider, plugin="p")
    assert registry.knowledge_providers() == {"memory": provider}


def test_a_non_conforming_provider_is_refused() -> None:
    class NotAProvider:
        name: ClassVar[str] = "broken"

    with pytest.raises(PluginRefusedError, match="KnowledgeProvider"):
        PluginRegistry().register(GROUP_KNOWLEDGE_PROVIDERS, "broken", NotAProvider(), plugin="p")


# -- the retrieval payload grew additively --------------------------------------------


def test_payload_types_construct_exactly_as_they_did_before_2_12() -> None:
    """A plugin written against 2.11 builds these without the new fields."""
    chunk = RetrievedChunk(
        id="c", document_id="d", document_title="t", ord=0, text="x", score=1.0
    )
    used = RetrievalUsed(
        mode="hybrid", k=5, alpha=None, distance_metric="cosine", embed_profile="", vector_store="q"
    )
    assert chunk.citation is None
    assert used.stages == [] and used.degraded == []


def test_a_provider_reports_used_without_vector_store_fields() -> None:
    used = RetrievalUsed(
        mode="provider", k=3, alpha=None, stages=[StageTrace(name="retrieve", output_count=3)]
    )
    assert (used.distance_metric, used.embed_profile, used.vector_store) == ("", "", "")
    cited = RetrievedChunk(
        id="c",
        document_id="d",
        document_title="t",
        ord=0,
        text="x",
        score=1.0,
        citation=Citation(uri="s3://b/k.pdf", page=4, bbox=(0.0, 0.0, 1.0, 1.0)),
    )
    assert cited.citation is not None and cited.citation.page == 4


def test_store_unavailable_names_its_target_and_is_retryable() -> None:
    error = StoreUnavailableError("conn_qdrant", "connection refused")
    assert error.retryable is True
    assert "conn_qdrant" in str(error) and "connection refused" in str(error)
