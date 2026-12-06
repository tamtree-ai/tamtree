"""§17.5 knowledge-base config vocabularies — the words a KB's settings may use.

These are contract, not implementation: the API validates against them, the
migrations' CHECKs mirror them, and `tamtree_nodes` implements them. They live
here for the same reason `DISTANCE_METRICS` lives in `vectorstore.py` — the
server has to name them to build its DTOs, and the server may not import a
plugin package at module import time (§20.1: `make kernel-smoke` boots the API
with zero plugins installed, and a module-level `from tamtree_nodes import ...`
anywhere on the `create_app` path fails that boot outright).

So: one definition here, imported by both sides. `tamtree_nodes` re-exports
them under its own names, which is why adding a strategy or a prep mode is
still one edit rather than three.
"""

from dataclasses import dataclass

__all__ = [
    "CHUNK_STRATEGIES",
    "DEFAULT_CRAWL_PAGES",
    "MAX_CRAWL_PAGES",
    "MAX_DOCUMENT_BYTES",
    "PREP_MODES",
    "SUPPORTED_DOCUMENT_TYPES",
    "DocumentType",
    "sniff_document_type",
]

#: The per-KB `chunk_strategy` vocabulary, mirrored by migration 0074's CHECK.
CHUNK_STRATEGIES: tuple[str, ...] = ("auto", "heading", "fixed", "whole")

#: What a document's text may be put through before chunking (P7.3). `none` is
#: the default and the pre-P7.3 behaviour exactly. No CHECK backs this one —
#: see migration 0079 — so an unknown value falls back to `none`.
PREP_MODES: tuple[str, ...] = ("none", "summarize", "code")

#: P6.2 (D-K7) crawl bounds. The default is small on purpose — a first crawl
#: should finish while the user is still watching it — and the cap is what stops
#: a typo'd seed from enumerating a whole CDN. Both are per crawl document, and
#: a site needing more is better modelled as several seeded crawls.
DEFAULT_CRAWL_PAGES = 25
MAX_CRAWL_PAGES = 100


#: The largest single document Tamtree takes: an upload, a fetched page, a file
#: in a server folder. `tamtree_nodes.knowledge` re-exports it (knowledge
#: indexing 1.6 moved it here, so the API can refuse an upload without the
#: plugin package and Studio can be told the same number).
MAX_DOCUMENT_BYTES = 25 * 1024 * 1024


@dataclass(frozen=True)
class DocumentType:
    """One kind of file the built-in pipeline can read (knowledge indexing 1.6).

    `parser` names the `parse_blocks` / record path that reads it, so a row
    here is a promise the pipeline keeps. `binary` types are recognised by
    their bytes, never by a name alone: a `.pdf` that is not a PDF would
    otherwise be indexed as replacement characters."""

    label: str
    mime: str
    extensions: tuple[str, ...]
    parser: str
    binary: bool = False


#: Every file type an upload, a server folder and Studio's dropzone accept. One
#: table, served at `GET /api/knowledge-bases/document-types`, so the three can
#: no longer disagree — the dropzone used to leave out Word, which the parser has
#: read since P3.1.
SUPPORTED_DOCUMENT_TYPES: tuple[DocumentType, ...] = (
    DocumentType("PDF", "application/pdf", (".pdf",), "pdf", binary=True),
    DocumentType(
        "Word",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        (".docx",),
        "docx",
        binary=True,
    ),
    DocumentType("Markdown", "text/markdown", (".md", ".markdown"), "markdown"),
    DocumentType("HTML", "text/html", (".html", ".htm"), "html"),
    DocumentType("Text", "text/plain", (".txt",), "text"),
    DocumentType("CSV", "text/csv", (".csv",), "records"),
    DocumentType("JSON", "application/json", (".json",), "records"),
    DocumentType("JSON Lines", "application/x-ndjson", (".jsonl", ".ndjson"), "records"),
)

_PDF_MAGIC = b"%PDF"
_ZIP_MAGIC = b"PK\x03\x04"
#: How much of a file is looked at to decide it is text.
_SNIFF_BYTES = 8192


def _looks_like_text(data: bytes) -> bool:
    head = data[:_SNIFF_BYTES]
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as error:
        # A multi-byte character cut at the window's edge is still text.
        return error.start >= len(head) - 3
    return True


def sniff_document_type(data: bytes, filename: str = "", mime: str = "") -> DocumentType | None:
    """What this file is, by its bytes first and its name second, or `None`
    when the pipeline cannot read it (an image, an archive, an executable, a
    spreadsheet). Knowledge indexing 1.6: until this, anything was decoded as
    UTF-8 and indexed as replacement characters.

    - `%PDF` is a PDF and a Word zip is Word, whatever they are called.
    - A file *named* as a binary type whose bytes disagree is refused.
    - Otherwise text-like bytes take the type their extension, then their mime
      type, names, and plain text when neither names one."""
    by_mime = {kind.mime: kind for kind in SUPPORTED_DOCUMENT_TYPES}
    lowered = filename.lower()
    by_extension = next(
        (kind for kind in SUPPORTED_DOCUMENT_TYPES if lowered.endswith(kind.extensions)), None
    )
    if data.startswith(_PDF_MAGIC):
        return by_mime["application/pdf"]
    if data.startswith(_ZIP_MAGIC):
        word = SUPPORTED_DOCUMENT_TYPES[1]
        return word if by_extension is word or mime == word.mime else None
    if (by_extension is not None and by_extension.binary) or not _looks_like_text(data):
        return None
    if by_extension is not None:
        return by_extension
    named = by_mime.get(mime.split(";", 1)[0].strip().lower())
    if named is not None and not named.binary:
        return named
    return by_mime["text/plain"]
