"""knowledge-plugins C1 (ADR D2): the ingest and query stage families.

The four contract kits run against small conforming implementations here and
against deliberately broken ones, so a kit that asserted nothing could not pass.
The built-ins are held to the same kits where they are registered (C2).
"""

from typing import Any, ClassVar

import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk import (
    Block,
    ChunkDraft,
    ChunkEnricher,
    Chunker,
    ChunkerConfig,
    ConversationTurn,
    DocumentInfo,
    DocumentParser,
    PipelineContext,
    QueryTransform,
    QueryVariant,
)
from tamtree_plugin_sdk.groups import (
    ENTRY_POINT_GROUPS,
    GROUP_CHUNK_ENRICHERS,
    GROUP_CHUNKERS,
    GROUP_DOCUMENT_PARSERS,
    GROUP_QUERY_TRANSFORMS,
)
from tamtree_plugin_sdk.plugin_manifest import KIND_BY_GROUP
from tamtree_plugin_sdk.testing import (
    ChunkEnricherContract,
    ChunkerContract,
    DocumentParserContract,
    QueryTransformContract,
)
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS


class Paragraphs:
    name: ClassVar[str] = "paragraphs"
    mime_types: ClassVar[tuple[str, ...]] = ("text/plain",)

    async def parse(
        self, data: bytes, mime_type: str, filename: str, ctx: PipelineContext
    ) -> list[Block]:
        text = data.decode()
        return [Block(text=part, kind="paragraph") for part in text.split("\n\n") if part.strip()]


class Words:
    name: ClassVar[str] = "words"

    async def chunk(self, blocks: list[Block], config: ChunkerConfig) -> list[ChunkDraft]:
        words = " ".join(block.text for block in blocks).split()
        size = config.target_tokens
        return [ChunkDraft(text=" ".join(words[i : i + size])) for i in range(0, len(words), size)]


class Prefix:
    name: ClassVar[str] = "prefix"

    async def enrich(
        self,
        doc: DocumentInfo,
        chunks: list[ChunkDraft],
        ctx: PipelineContext,
        params: dict[str, Any],
    ) -> list[ChunkDraft]:
        return [
            ChunkDraft(text=c.text, embed_text=f"{doc.title}: {c.text}", metadata=dict(c.metadata))
            for c in chunks
        ]


class Echo:
    name: ClassVar[str] = "echo"

    async def transform(
        self,
        query: str,
        history: list[ConversationTurn],
        ctx: PipelineContext,
        params: dict[str, Any],
    ) -> list[QueryVariant]:
        return [QueryVariant(text=query, kind="original")]


class TestParagraphs(DocumentParserContract):
    def make_parser(self) -> DocumentParser:
        return Paragraphs()


class TestWords(ChunkerContract):
    def make_chunker(self) -> Chunker:
        return Words()


class TestPrefix(ChunkEnricherContract):
    def make_enricher(self) -> ChunkEnricher:
        return Prefix()


class TestEcho(QueryTransformContract):
    def make_transform(self) -> QueryTransform:
        return Echo()


# -- broken implementations the kits must catch -------------------------------------


class DropsChunks(Prefix):
    async def enrich(
        self,
        doc: DocumentInfo,
        chunks: list[ChunkDraft],
        ctx: PipelineContext,
        params: dict[str, Any],
    ) -> list[ChunkDraft]:
        return (await super().enrich(doc, chunks, ctx, params))[:1]


class LosesTheTail(Words):
    async def chunk(self, blocks: list[Block], config: ChunkerConfig) -> list[ChunkDraft]:
        return (await super().chunk(blocks, config))[:1]


class ReturnsNothing(Echo):
    async def transform(
        self,
        query: str,
        history: list[ConversationTurn],
        ctx: PipelineContext,
        params: dict[str, Any],
    ) -> list[QueryVariant]:
        return []


class ParsesEmptyToJunk(Paragraphs):
    async def parse(
        self, data: bytes, mime_type: str, filename: str, ctx: PipelineContext
    ) -> list[Block]:
        return await super().parse(data, mime_type, filename, ctx) or [Block(text="")]


@pytest.mark.parametrize(
    ("contract", "factory", "broken", "test"),
    [
        (
            ChunkEnricherContract,
            "make_enricher",
            DropsChunks,
            "test_every_chunk_that_came_in_comes_out_in_order",
        ),
        (
            ChunkerContract,
            "make_chunker",
            LosesTheTail,
            "test_chunks_blocks_into_drafts_that_cover_the_text",
        ),
        (
            QueryTransformContract,
            "make_transform",
            ReturnsNothing,
            "test_returns_at_least_one_query_to_run",
        ),
        (
            DocumentParserContract,
            "make_parser",
            ParsesEmptyToJunk,
            "test_an_empty_document_is_no_blocks_not_an_error",
        ),
    ],
)
async def test_the_kits_catch_a_broken_stage(
    contract: type, factory: str, broken: type, test: str
) -> None:
    suite = type("Suite", (contract,), {factory: lambda self: broken()})()
    with pytest.raises((AssertionError, pytest.fail.Exception)):
        await getattr(suite, test)()


# -- wired like their siblings ---------------------------------------------------------


@pytest.mark.parametrize(
    ("group", "kind", "implementation", "accessor"),
    [
        (GROUP_DOCUMENT_PARSERS, "document_parser", Paragraphs(), "document_parsers"),
        (GROUP_CHUNKERS, "chunker", Words(), "chunkers"),
        (GROUP_CHUNK_ENRICHERS, "chunk_enricher", Prefix(), "chunk_enrichers"),
        (GROUP_QUERY_TRANSFORMS, "query_transform", Echo(), "query_transforms"),
    ],
)
def test_each_family_is_a_code_only_group_the_registry_resolves(
    group: str, kind: str, implementation: object, accessor: str
) -> None:
    assert group in ENTRY_POINT_GROUPS
    assert KIND_BY_GROUP[group] == kind
    assert SUPPORTED_TIERS[group] == frozenset({"code"})
    registry = PluginRegistry()
    registry.register(group, "impl", implementation, plugin="p")
    assert getattr(registry, accessor)() == {"impl": implementation}

    class NotAStage:
        name: ClassVar[str] = "nope"

    with pytest.raises(PluginRefusedError):
        PluginRegistry().register(group, "nope", NotAStage(), plugin="p")
