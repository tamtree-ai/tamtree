"""Ingest and query stages as extension families (2.12.0; knowledge-plugins ADR D2).

A knowledge base's ingest pipeline is data — `parse → chunk → enrich → embed →
write` — and each stage but the last two is filled by a plugin or a built-in:

| Group | Protocol | Stage |
|---|---|---|
| `tamtree.document_parsers` | `DocumentParser` | bytes → `Block`s, keeping page, box and kind |
| `tamtree.chunkers` | `Chunker` | `Block`s → `ChunkDraft`s |
| `tamtree.chunk_enrichers` | `ChunkEnricher` | `ChunkDraft`s → `ChunkDraft`s (an ordered list per KB) |
| `tamtree.query_transforms` | `QueryTransform` | a question → `QueryVariant`s (used at query time) |

**The engine owns the order.** Plugins fill stages and never reorder them; an
enricher cannot run before the chunker, and a transform cannot skip retrieval.

**What an enricher may change.** A chunk's `text` is what is stored and shown,
cited, and judged for groundedness. `embed_text`, when set, is what is *embedded*
instead — so contextual retrieval can prefix "This chunk is from the 2025 travel
policy, section 3" for the vector without the reader ever seeing it. An enricher
may also add metadata, or add synthetic chunks (`is_synthetic`: a RAPTOR summary,
a generated question) that are retrievable but were never in the document.

**Reaching the platform.** Only through `PipelineContext`: the host's egress-
policed HTTP and credentials, the usage ledger (an LLM-backed enricher costs
money per chunk, and that must show up), stage reporting, advisory warnings, and
one LLM call by model-profile name. A stage never imports the server.

All methods are async: a parser may call a layout service, an enricher a model.
The built-ins are CPU-bound and run themselves off the event loop.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Protocol, runtime_checkable

if TYPE_CHECKING:
    from tamtree_plugin_sdk.host import HostServices, UsageEntry

__all__ = [
    "Block",
    "BlockKind",
    "ChunkDraft",
    "ChunkEnricher",
    "Chunker",
    "ChunkerConfig",
    "ConversationTurn",
    "DocumentInfo",
    "DocumentParser",
    "PipelineContext",
    "QueryTransform",
    "QueryVariant",
]

BlockKind = Literal["text", "heading", "paragraph", "table", "figure", "code"]


@dataclass(frozen=True)
class Block:
    """One structural piece of a parsed document.

    `headings_path` is the trail of headings above it, outermost first; `page`
    and `bbox` say where it sat, for citations that open the right place. A
    parser that knows nothing about layout returns one `text` block.
    """

    text: str
    kind: BlockKind = "text"
    headings_path: list[str] = field(default_factory=list)
    page: int | None = None
    #: `[x0, y0, x1, y1]` in the page's own coordinates, top-left origin.
    bbox: tuple[float, float, float, float] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChunkDraft:
    """A chunk before it is embedded and written.

    `text` is stored, shown and cited. `embed_text` replaces it *for embedding
    only*. `embedding`, when a stage computed one already (late chunking), is
    written as-is — the writer skips embedding it but still applies the
    knowledge base's model drift guard.
    """

    text: str
    embed_text: str | None = None
    embedding: list[float] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    #: Not in the document: a summary, a generated question. Retrievable, and
    #: marked so a reader can tell it from the source text.
    is_synthetic: bool = False


@dataclass(frozen=True)
class ChunkerConfig:
    """What a KB asks of its chunker. `params` are the chunker's own (declared
    in its manifest); the rest are the platform's, for every chunker."""

    target_tokens: int = 800
    overlap_pct: int = 15
    mime_type: str = "text/plain"
    params: dict[str, Any] = field(default_factory=dict)
    #: The document's raw bytes, for a chunker that reads structure the parser
    #: does not (rows of a CSV, records of a JSON array). Usually unused.
    source: bytes | None = None


@dataclass(frozen=True)
class DocumentInfo:
    """The document an enricher is working on, for context: what it is called,
    where it came from, and the document-level metadata every chunk carries."""

    document_id: str
    title: str = ""
    uri: str = ""
    mime_type: str = "text/plain"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ConversationTurn:
    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True)
class QueryVariant:
    """One query to run. `original` is the user's own question, which a
    transform should keep unless it has a reason not to."""

    text: str
    kind: Literal["original", "rewrite", "sub_question", "hypothetical"] = "rewrite"
    #: Relative weight in fusion; 1.0 for an ordinary variant.
    weight: float = 1.0


@runtime_checkable
class PipelineContext(Protocol):
    """The platform as an ingest or query stage sees it."""

    workspace_id: str
    kb_id: str

    @property
    def host(self) -> HostServices | None:
        """Egress-policed HTTP, credentials, settings. `None` in a test."""
        ...

    async def report_stage(self, stage: str) -> None: ...

    def warn(self, message: str) -> None:
        """An advisory note about this document, shown on its row
        (`kb_documents.warning`). Not an error: the document still indexes."""
        ...

    async def ledger(self, entry: UsageEntry) -> None:
        """Record spend (tokens, cost) this stage caused. Best-effort."""
        ...

    async def complete(self, prompt: str, *, profile: str = "", system: str = "") -> str:
        """One chat completion through a model profile by name (`""` for the
        workspace default), ledgered by the platform."""
        ...


@runtime_checkable
class DocumentParser(Protocol):
    """Bytes in, blocks out. Registered under `tamtree.document_parsers`."""

    name: ClassVar[str]
    #: The mime types it reads; `"*/*"` for a parser that takes anything.
    mime_types: ClassVar[tuple[str, ...]]

    async def parse(
        self, data: bytes, mime_type: str, filename: str, ctx: PipelineContext
    ) -> list[Block]: ...


@runtime_checkable
class Chunker(Protocol):
    """Blocks in, chunk drafts out. Registered under `tamtree.chunkers`."""

    name: ClassVar[str]

    async def chunk(self, blocks: list[Block], config: ChunkerConfig) -> list[ChunkDraft]: ...


@runtime_checkable
class ChunkEnricher(Protocol):
    """Chunk drafts in, chunk drafts out. Registered under
    `tamtree.chunk_enrichers`; a KB runs an ordered list of them.

    Contract (enforced by `ChunkEnricherContract`): every chunk that came in
    comes out, in order, possibly changed; synthetic chunks may be added; the
    input list is not mutated.
    """

    name: ClassVar[str]

    async def enrich(
        self,
        doc: DocumentInfo,
        chunks: list[ChunkDraft],
        ctx: PipelineContext,
        params: dict[str, Any],
    ) -> list[ChunkDraft]: ...


@runtime_checkable
class QueryTransform(Protocol):
    """A question in, the queries to run out. Registered under
    `tamtree.query_transforms`; used by the retrieval engine (Batch D)."""

    name: ClassVar[str]

    async def transform(
        self,
        query: str,
        history: list[ConversationTurn],
        ctx: PipelineContext,
        params: dict[str, Any],
    ) -> list[QueryVariant]: ...
