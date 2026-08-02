"""P6.1 knowledge sources + parse/chunk (WS3, §17.8).

v1 ships two `KnowledgeSource` kinds — `upload` (bytes already written to the
object store by the document-create API) and `url` (fetched through
`SafeHttpClient`, egress-policy-aware) — plus the parse (txt/md/PDF) and chunk
(~800 tokens, 15% overlap) helpers the `KbIngestWorkflow` runs after fetch.
Community sources register via `tamtree.knowledge_sources`.

Registry keys each source by its ``name`` (== its ``kind``), so
`registry.knowledge_sources()["upload"|"url"]` resolves.
"""

from collections.abc import AsyncIterator
from typing import Any, ClassVar

from tamtree_sdk.extension_manifest import ExtensionManifest
from tamtree_sdk.extensions import IngestContext, SourceDocument
from tamtree_sdk.http_client import SafeHttpClient
from tamtree_sdk.manifest import ParamField

__all__ = [
    "KNOWLEDGE_SOURCES",
    "UploadKnowledgeSource",
    "UrlKnowledgeSource",
    "chunk_text",
    "parse_document",
]

# 25 MB per source document — well under the object-store limits, generous for
# text/markdown/PDF while keeping a single ingest activity bounded.
MAX_DOCUMENT_BYTES = 25 * 1024 * 1024


class UploadKnowledgeSource:
    """Bytes were uploaded to the object store at document create; this source
    just points the ingest at the existing `content_ref` (no re-fetch)."""

    kind: ClassVar[str] = "upload"
    name: ClassVar[str] = "upload"
    # P6.1 (D-K7): the one source the scheduled sweep skips. Its bytes came from
    # the user and sit in the object store, so a "re-fetch" re-reads the same
    # immutable object and could never detect a change — work with no possible
    # outcome. Every other source defaults to re-syncable
    # (`tamtree_server.kb_sync.is_re_syncable`), which is what lets a new source
    # be swept without touching core.
    re_syncable: ClassVar[bool] = False
    # §17.8: the first declared knowledge-source manifests, so the KB source
    # picker renders from the manifest instead of a hardcoded list. `upload`
    # takes no user-typed configuration — `content_ref` and `mime_type` are
    # written by the document-create API — so `params` is empty and the tier is
    # `code` only because the source *is* core Python, not because a REST-shaped
    # source would need to be.
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="upload",
        display_name="File upload",
        description="Documents uploaded through the studio or the API.",
        tier="code",
        group_label="Built-in",
    )

    async def fetch(
        self, config: dict[str, Any], ctx: IngestContext
    ) -> AsyncIterator[SourceDocument]:
        content_ref = str(config["content_ref"])
        filename = str(config.get("filename") or "")
        mime = str(config.get("mime_type") or "text/plain")

        async def generate() -> AsyncIterator[SourceDocument]:
            yield SourceDocument(
                uri=filename or content_ref,
                mime_type=mime,
                content_ref=content_ref,
                metadata={"filename": filename},
            )

        return generate()


class UrlKnowledgeSource:
    """Fetch a public URL through the egress-policy-aware client and store the
    body in the object store. Private-range denial is on by default (SEC-C1);
    the boot factory can relax it for trusted/dev deployments."""

    kind: ClassVar[str] = "url"
    name: ClassVar[str] = "url"
    # Declares only `url` today. The content-extraction params
    # (`content_selector` / `exclude_selectors`) join this list in the commit
    # that implements them, not before — a manifest advertising a field the
    # fetch ignores is worse than no manifest.
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="url",
        display_name="Web page",
        description="Fetch a public URL and index its contents.",
        tier="code",
        group_label="Built-in",
        params=[
            ParamField(
                name="url",
                label="URL",
                type="string",
                required=True,
                description="Must be publicly reachable under the workspace egress policy.",
            ),
        ],
    )

    def __init__(self, *, block_private: bool = True, client: SafeHttpClient | None = None) -> None:
        self._block_private = block_private
        self._client = client

    async def fetch(
        self, config: dict[str, Any], ctx: IngestContext
    ) -> AsyncIterator[SourceDocument]:
        url = str(config["url"])
        client = self._client or SafeHttpClient(
            block_private=self._block_private, max_response_bytes=MAX_DOCUMENT_BYTES
        )
        owns_client = self._client is None
        try:
            response = await client.get(url)
            data = response.content
            mime = (response.headers.get("content-type") or "text/plain").split(";")[0].strip()
        finally:
            if owns_client:
                await client.aclose()
        content_ref = await ctx.put_object(data, mime)

        async def generate() -> AsyncIterator[SourceDocument]:
            yield SourceDocument(
                uri=url, mime_type=mime, content_ref=content_ref, metadata={"url": url}
            )

        return generate()


KNOWLEDGE_SOURCES = [UploadKnowledgeSource, UrlKnowledgeSource]


# -- parse ---------------------------------------------------------------------

_PDF_MIME = "application/pdf"


def parse_document(data: bytes, mime_type: str) -> str:
    """Extract plain text from a source document. txt/markdown/JSON/HTML decode
    directly; PDF goes through pypdf (lazily imported so the dep is only needed
    when a PDF is actually ingested)."""
    if mime_type == _PDF_MIME or mime_type.endswith("/pdf"):
        return _parse_pdf(data)
    return data.decode("utf-8", errors="replace")


def _parse_pdf(data: bytes) -> str:
    import io

    import pypdf

    reader = pypdf.PdfReader(io.BytesIO(data))
    return "\n\n".join((page.extract_text() or "") for page in reader.pages)


# -- chunk ---------------------------------------------------------------------


def chunk_text(text: str, *, target_tokens: int = 800, overlap_pct: int = 15) -> list[str]:
    """Split into ~`target_tokens`-sized windows with `overlap_pct` overlap.

    Tokens are approximated by whitespace-delimited words (v1 deviation: a
    real BPE count is unnecessary for chunk sizing and keeps ingestion
    dependency-free and deterministic). Overlap carries context across chunk
    boundaries so a passage split mid-idea is still retrievable from either side.
    """
    words = text.split()
    if not words:
        return []
    target = max(1, target_tokens)
    overlap = min(max(overlap_pct, 0), 50) * target // 100
    step = max(1, target - overlap)
    chunks: list[str] = []
    start = 0
    while start < len(words):
        window = words[start : start + target]
        chunks.append(" ".join(window))
        if start + target >= len(words):
            break
        start += step
    return chunks
