"""P3.1 (D-K3) chunking v2 — structure-aware splitting.

Until this module, every document met the same fate: `chunk_text`'s sliding
window over whitespace-delimited words, which knows nothing about headings,
pages or even sentences. It splits a table mid-row and a definition mid-clause,
and the resulting chunk retrieves badly for the same reason it reads badly.

Four strategies, chosen per knowledge base:

- `heading` — one piece per heading-bounded section, so a chunk is a thing the
  author actually wrote rather than an arbitrary window. Oversize sections fall
  through to sentence packing rather than being emitted whole.
- `fixed` — sentence-boundary packing to a token target with sentence-level
  overlap. The overlap is what keeps a passage split mid-idea retrievable from
  either side, and doing it in whole sentences means neither side is a fragment.
- `whole` — one piece per document, for the short self-contained things
  (a policy, a FAQ answer) where splitting only destroys context.
- `auto` — `heading` for markdown and HTML, `fixed` for everything else. The
  default, and deliberately the only one most users will ever see.

**Not an extension family, on purpose** (`00-OVERVIEW.md` §7). The format set is
small and closed and mime handling is a platform concern; BC5 asks that vendors
not be hardcoded into core, not that every seam become a plugin. A docx parser
or an OCR step is a core task when someone wants one.

`parse_document` and `chunk_text` in `knowledge.py` are untouched. They remain
the degenerate path — `fixed` falls back to `chunk_text` for text with no
sentence boundaries at all — which is what keeps BC1 provable rather than
argued: the legacy behaviour is still there, still tested, still reachable.
"""

import math
import re
from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "STRATEGIES",
    "Block",
    "ChunkPiece",
    "DocumentTooLargeError",
    "chunk_document",
    "count_tokens",
    "extract_title",
    "parse_blocks",
]

#: The per-KB `chunk_strategy` vocabulary, mirrored by the migration's CHECK.
STRATEGIES = ("auto", "heading", "fixed", "whole")

#: Conservative ceiling for `whole`, in estimated tokens. Below every current
#: embedding model's context window rather than tuned to one of them: the cost
#: of being wrong low is a clear error telling the user to pick another
#: strategy, and the cost of being wrong high is a failed ingest with a
#: provider's error message in it. Per-profile limits can refine this later.
WHOLE_DOCUMENT_TOKEN_CAP = 8000

_MARKDOWN_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
# Sentence-ish: a terminator followed by whitespace. Deliberately naive — it
# splits "e.g. this" too — because the consequence is one slightly early chunk
# boundary, and the alternative is a sentence tokenizer with a model download
# behind it (the same objection that ruled out tiktoken, D-K3).
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")
_PDF_MIME = "application/pdf"
_MARKDOWN_MIMES = ("text/markdown", "text/x-markdown")
_HTML_MIMES = ("text/html", "application/xhtml+xml")


class DocumentTooLargeError(ValueError):
    """`whole` was asked for and the document does not fit one embedding call.

    Its own type rather than a bare `ValueError` because the ingest turns it into
    the document's `error` text verbatim: the user chose a setting that cannot
    work for this document, and the fix is to choose another one."""


@dataclass(frozen=True)
class Block:
    """One structural unit of a parsed document.

    A block is what the *format* gives us — a markdown section, an HTML heading's
    span, a PDF page — not what we will embed. Chunking decides that, from these.
    `headings_path` is the enclosing heading stack outermost-first, so a piece
    can say where in the document it came from without the reader guessing.
    """

    text: str
    headings_path: list[str] = field(default_factory=list)
    page: int | None = None


@dataclass(frozen=True)
class ChunkPiece:
    """One unit that will be embedded, plus what is known about where it came
    from. `metadata` merges into the chunk's own metadata at upsert (P3.3 adds
    the document-level half), which is what makes it filterable."""

    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


def count_tokens(text: str) -> int:
    """Estimated tokens — the single seam every strategy sizes against (D-K3).

    `max(words, chars/4)` rather than a real BPE count: tiktoken fetches its
    encoding files over the network on first use, which breaks the offline
    story (§13), and chunk sizing does not need the precision. Taking the max of
    the two estimates keeps it conservative for both prose (word-dominated) and
    dense or CJK text (character-dominated), where counting words alone would
    badly underestimate.

    One function so that swapping in a real tokenizer later is one edit.
    """
    if not text:
        return 0
    return max(len(text.split()), math.ceil(len(text) / 4))


# -- parse ---------------------------------------------------------------------


def parse_blocks(data: bytes, mime_type: str) -> list[Block]:
    """Parse into structural blocks, keeping what `parse_document` throws away.

    The sibling of `parse_document`, not a replacement: that one answers "what
    does this document say", this one answers "how is it laid out". PDF page
    numbers are the clearest example of the difference — they exist in the file,
    `parse_document` joins them into one string, and a chunk that could have
    said "page 7" cannot.
    """
    if mime_type == _PDF_MIME or mime_type.endswith("/pdf"):
        return _pdf_blocks(data)
    text = data.decode("utf-8", errors="replace")
    if mime_type in _MARKDOWN_MIMES:
        return _markdown_blocks(text)
    if mime_type in _HTML_MIMES:
        return _html_blocks(text)
    return [Block(text=text)] if text.strip() else []


def extract_title(blocks: list[Block], *, uri: str = "", filename: str = "") -> str:
    """A display name for a document, best available source first (P3.3).

    The document's own first heading, then the filename, then the last
    meaningful segment of the URI. Falls back to `""` rather than to the raw
    URI: the UI already shows the URI when there is no title, and storing it as
    a title would turn a fallback into a fact that a later ingest could not tell
    apart from something the author actually wrote.

    Heading first because it is the only candidate the *author* chose. A
    filename is often `export-final-2.md` and a URL path is often a slug, both
    of which describe the file rather than the content.
    """
    for block in blocks:
        if block.headings_path:
            return block.headings_path[0].strip()
    if filename.strip():
        return filename.strip()
    # Trailing slashes and query strings both produce an empty last segment,
    # which would otherwise beat a perfectly good one earlier in the path.
    path = uri.split("?", 1)[0].split("#", 1)[0]
    for segment in reversed(path.rstrip("/").split("/")):
        if segment and "." not in segment[:1]:
            return segment
    return ""


def _markdown_blocks(text: str) -> list[Block]:
    """ATX headings (`# `…`###### `) bound sections; the heading stack is
    maintained so a nested section knows its ancestors.

    Setext headings (`Title\\n=====`) are not recognised. They are rare in
    machine-authored markdown and supporting them means lookahead over every
    line for a payoff of approximately nothing; text under one simply stays in
    the preceding section, which is where it reads anyway.
    """
    blocks: list[Block] = []
    path: list[str] = []
    buffer: list[str] = []

    def flush(at_path: list[str]) -> None:
        body = "\n".join(buffer).strip()
        buffer.clear()
        if body:
            blocks.append(Block(text=body, headings_path=list(at_path)))

    for line in text.splitlines():
        heading = _MARKDOWN_HEADING.match(line)
        if heading is None:
            buffer.append(line)
            continue
        # The preamble (or previous section) belongs to the path as it stood
        # *before* this heading — flush first, then descend.
        flush(path)
        depth = len(heading.group(1))
        title = heading.group(2).strip()
        del path[depth - 1 :]
        path.append(title)
        # The heading line stays in its own section's text: it is usually the
        # best one-line summary of what follows, and dropping it would cost a
        # keyword search the most on-topic words in the section.
        buffer.append(line)
    flush(path)
    return blocks


def _html_blocks(text: str) -> list[Block]:
    """h1-h6 sectioning through the stdlib parser.

    `html.parser` rather than BeautifulSoup because bs4 is not a dependency yet
    — D-K7 adds it in P6.2 for DOM-scoped extraction, and this can move onto it
    then. Until then the job here is narrow enough for the stdlib: find the
    headings, take the text between them, drop script and style content.
    """
    from html.parser import HTMLParser

    class _Sectioner(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.blocks: list[Block] = []
            self.path: list[str] = []
            self._buffer: list[str] = []
            self._heading_depth: int | None = None
            self._heading_text: list[str] = []
            self._skip = 0

        def _flush(self, at_path: list[str]) -> None:
            body = " ".join(" ".join(self._buffer).split())
            self._buffer.clear()
            if body:
                self.blocks.append(Block(text=body, headings_path=list(at_path)))

        def handle_starttag(self, tag: str, attrs: Any) -> None:
            if tag in ("script", "style"):
                self._skip += 1
                return
            if len(tag) == 2 and tag[0] == "h" and tag[1].isdigit() and 1 <= int(tag[1]) <= 6:
                self._flush(self.path)
                self._heading_depth = int(tag[1])
                self._heading_text = []

        def handle_endtag(self, tag: str) -> None:
            if tag in ("script", "style"):
                self._skip = max(0, self._skip - 1)
                return
            if self._heading_depth is not None and tag == f"h{self._heading_depth}":
                title = " ".join(" ".join(self._heading_text).split())
                del self.path[self._heading_depth - 1 :]
                self.path.append(title)
                # Mirrors the markdown reader: the heading text opens its own
                # section rather than being discarded.
                self._buffer.append(title)
                self._heading_depth = None

        def handle_data(self, data: str) -> None:
            if self._skip:
                return
            if self._heading_depth is not None:
                self._heading_text.append(data)
            else:
                self._buffer.append(data)

    parser = _Sectioner()
    parser.feed(text)
    parser.close()
    parser._flush(parser.path)
    return parser.blocks


def _pdf_blocks(data: bytes) -> list[Block]:
    """One block per page, keeping the page number `parse_document` discards.

    pypdf is imported lazily, as it is there — the dependency is only needed
    when a PDF is actually ingested."""
    import io

    import pypdf

    reader = pypdf.PdfReader(io.BytesIO(data))
    blocks = []
    for number, page in enumerate(reader.pages, start=1):
        body = (page.extract_text() or "").strip()
        if body:
            blocks.append(Block(text=body, page=number))
    return blocks


# -- chunk ---------------------------------------------------------------------


def resolve_strategy(strategy: str, mime_type: str) -> str:
    """`auto` → a concrete strategy for this mime type; anything else unchanged.

    Structured formats get `heading` because they *have* headings to respect;
    everything else gets `fixed`, which needs nothing from the format. PDFs are
    deliberately in the second group: their page blocks carry no heading
    structure, so `heading` would degenerate to one piece per page — which is a
    size accident, not a semantic boundary.
    """
    if strategy != "auto":
        return strategy
    if mime_type in _MARKDOWN_MIMES or mime_type in _HTML_MIMES:
        return "heading"
    return "fixed"


def chunk_document(
    blocks: list[Block],
    *,
    strategy: str = "auto",
    target_tokens: int = 800,
    overlap_pct: int = 15,
    mime_type: str = "text/plain",
) -> list[ChunkPiece]:
    """Blocks → the pieces that will be embedded, per strategy.

    An unknown strategy resolves to `fixed` rather than raising. The column has a
    CHECK constraint and the API validates, so an unknown value here means data
    written before this vocabulary existed or by something bypassing both —
    cases where indexing the document adequately beats failing the ingest.
    """
    resolved = resolve_strategy(strategy, mime_type)
    if not blocks:
        return []
    if resolved == "whole":
        return _whole(blocks)
    if resolved == "heading":
        return _by_heading(blocks, target_tokens=target_tokens, overlap_pct=overlap_pct)
    return _fixed(blocks, target_tokens=target_tokens, overlap_pct=overlap_pct)


def _piece(text: str, block: Block) -> ChunkPiece:
    """One piece carrying its block's provenance.

    Empty values are omitted rather than written as `[]`/`None`: chunk metadata
    is queried with jsonb `@>`, so a key that is present-but-empty on every
    chunk of every unstructured document is pure index weight for a filter that
    can never match it.
    """
    metadata: dict[str, Any] = {}
    if block.headings_path:
        metadata["headings_path"] = list(block.headings_path)
    if block.page is not None:
        metadata["page"] = block.page
    return ChunkPiece(text=text, metadata=metadata)


def _whole(blocks: list[Block]) -> list[ChunkPiece]:
    """One piece for the whole document, or a refusal naming the fix.

    The guard is the point of the strategy having one: `whole` is the only
    setting whose failure mode is a provider-side context-length error halfway
    through an ingest, and "Unable to determine bedrock embedding provider" is
    not a message anyone can act on. Estimated tokens are enough to catch it —
    the cap is far enough below every real limit to absorb the estimate's error.
    """
    text = "\n\n".join(block.text for block in blocks if block.text.strip()).strip()
    if not text:
        return []
    tokens = count_tokens(text)
    if tokens > WHOLE_DOCUMENT_TOKEN_CAP:
        raise DocumentTooLargeError(
            f"This document is too large to embed without splitting "
            f"(about {tokens:,} tokens, limit {WHOLE_DOCUMENT_TOKEN_CAP:,}) — "
            "choose another split setting."
        )
    # The merged text spans every block, so no single block's headings or page
    # describe it. Claiming one would be worse than claiming none.
    return [ChunkPiece(text=text)]


def _by_heading(blocks: list[Block], *, target_tokens: int, overlap_pct: int) -> list[ChunkPiece]:
    """One piece per heading-bounded section, splitting only the oversize ones.

    A section that fits is emitted whole even when it is far under target — its
    boundaries are the author's, and packing two sections together to hit a size
    number is exactly the structure-blindness this strategy exists to fix.
    """
    pieces: list[ChunkPiece] = []
    for block in blocks:
        body = block.text.strip()
        if not body:
            continue
        if count_tokens(body) <= target_tokens:
            pieces.append(_piece(body, block))
            continue
        # Oversize: pack it by sentence, but every resulting piece keeps the
        # section's heading path — which is what makes the fallback lossless in
        # the way that matters for filtering.
        pieces.extend(
            _piece(text, block)
            for text in _pack_sentences(body, target_tokens=target_tokens, overlap_pct=overlap_pct)
        )
    return pieces


def _fixed(blocks: list[Block], *, target_tokens: int, overlap_pct: int) -> list[ChunkPiece]:
    """Sentence-boundary packing, per block.

    Per block rather than over the concatenated document so that a PDF's page
    numbers survive: a piece cannot say "page 7" if it was packed across the
    boundary between pages 7 and 8. The cost is a short final piece per block,
    which is the right trade — an accurate small chunk beats an inaccurately
    labelled large one.
    """
    pieces: list[ChunkPiece] = []
    for block in blocks:
        body = block.text.strip()
        if not body:
            continue
        pieces.extend(
            _piece(text, block)
            for text in _pack_sentences(body, target_tokens=target_tokens, overlap_pct=overlap_pct)
        )
    return pieces


def _pack_sentences(text: str, *, target_tokens: int, overlap_pct: int) -> list[str]:
    """Greedy sentence packing to `target_tokens`, with sentence-level overlap.

    Falls back to `chunk_text` when the text has no sentence boundaries at all —
    a CSV dump, a wall of log lines, minified anything. That is the BC1 path:
    the legacy window is still what handles the text it was the only option for.

    Overlap is expressed in whole trailing sentences (at least one whenever
    `overlap_pct` is non-zero), because half a sentence carried into the next
    chunk helps neither retrieval nor a reader.
    """
    target = max(1, target_tokens)
    sentences = [part.strip() for part in _SENTENCE_BOUNDARY.split(text) if part.strip()]
    if len(sentences) <= 1:
        from tamtree_nodes.knowledge import chunk_text

        return chunk_text(text, target_tokens=target, overlap_pct=overlap_pct)

    chunks: list[str] = []
    current: list[str] = []
    current_tokens = 0
    for sentence in sentences:
        tokens = count_tokens(sentence)
        if current and current_tokens + tokens > target:
            chunks.append(" ".join(current))
            current = _overlap_tail(current, target_tokens=target, overlap_pct=overlap_pct)
            current_tokens = sum(count_tokens(part) for part in current)
        current.append(sentence)
        current_tokens += tokens
    if current:
        chunks.append(" ".join(current))
    return chunks


def _overlap_tail(sentences: list[str], *, target_tokens: int, overlap_pct: int) -> list[str]:
    """The trailing sentences to carry into the next chunk.

    Capped at half the chunk, mirroring `chunk_text`'s clamp: an overlap
    approaching the target would make each chunk mostly a repeat of the last,
    and the pack loop would stop making progress.
    """
    budget = min(max(overlap_pct, 0), 50) * target_tokens // 100
    if budget <= 0:
        return []
    tail: list[str] = []
    used = 0
    for sentence in reversed(sentences):
        tokens = count_tokens(sentence)
        if used + tokens > budget:
            break
        tail.insert(0, sentence)
        used += tokens

    if tail:
        return tail
    # Nothing fit — every candidate sentence is longer than the overlap budget.
    # Carry the last one anyway when it is smaller than a whole chunk, so a
    # configured overlap does not silently become no overlap on long-sentence
    # prose. Beyond that, decline: duplicating a sentence bigger than the target
    # would make the next chunk mostly a repeat of this one, which costs an
    # embedding call and buys no recall.
    last = sentences[-1]
    return [last] if count_tokens(last) <= target_tokens else []
