"""P6.1 knowledge sources + parse/chunk tests."""

import io
from typing import Any

import httpx
import pypdf
from tamtree_nodes.knowledge import (
    UploadKnowledgeSource,
    UrlKnowledgeSource,
    chunk_text,
    parse_document,
)
from tamtree_sdk import PluginRegistry
from tamtree_sdk.extension_manifest import extension_manifest_of
from tamtree_sdk.testing import FakeIngestContext as SdkFakeIngestContext


class FakeIngestContext(SdkFakeIngestContext):
    """The SDK's v2 fake, plus the `(data, mime_type)` log these tests assert on.

    Subclassed rather than re-implemented now that `IngestContext` is v2 (G8): a
    hand-rolled v1-shaped context no longer satisfies the Protocol, and a second
    copy of the four new methods here would drift from the real one."""

    def __init__(self) -> None:
        super().__init__(workspace_id="ws-1", kb_id="kb-1")
        self.stored: list[tuple[bytes, str]] = []

    async def put_object(self, data: bytes, mime_type: str) -> str:
        self.stored.append((data, mime_type))
        return f"obj-{len(self.stored)}"


class FakeHttpClient:
    def __init__(self, response: httpx.Response) -> None:
        self._response = response

    async def get(self, url: str) -> httpx.Response:
        return self._response


def test_chunk_windows_and_overlap() -> None:
    words = " ".join(f"w{i}" for i in range(100))
    chunks = chunk_text(words, target_tokens=40, overlap_pct=25)
    # step = 40 - 10 = 30 → windows start at 0, 30, 60 (60+40 covers the tail).
    assert len(chunks) == 3
    assert chunks[0].split()[0] == "w0"
    assert chunks[1].split()[0] == "w30"  # 25% overlap re-reads w30..w39
    assert chunks[0].split()[-1] == "w39"
    assert chunks[-1].split()[-1] == "w99"


def test_chunk_empty_and_single() -> None:
    assert chunk_text("") == []
    assert chunk_text("   ") == []
    assert chunk_text("only a few words", target_tokens=800) == ["only a few words"]


def test_parse_text_and_markdown() -> None:
    assert parse_document(b"# Title\n\nbody text", "text/markdown") == "# Title\n\nbody text"
    assert parse_document("café".encode(), "text/plain") == "café"


def test_parse_pdf_routes_through_pypdf() -> None:
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    parsed = parse_document(buffer.getvalue(), "application/pdf")
    assert isinstance(parsed, str)  # blank page → "", but the pypdf path ran


async def test_upload_source_points_at_existing_ref() -> None:
    source = UploadKnowledgeSource()
    ctx = FakeIngestContext()
    iterator = await source.fetch(
        {"content_ref": "obj-42", "filename": "handbook.md", "mime_type": "text/markdown"},
        ctx,
    )
    docs = [doc async for doc in iterator]
    assert len(docs) == 1
    assert docs[0].content_ref == "obj-42"
    assert docs[0].mime_type == "text/markdown"
    assert ctx.stored == []  # upload never re-writes the object store


async def test_url_source_fetches_and_stores() -> None:
    response = httpx.Response(200, content=b"hello world", headers={"content-type": "text/plain"})
    source = UrlKnowledgeSource(client=FakeHttpClient(response))  # type: ignore[arg-type]
    ctx = FakeIngestContext()
    iterator = await source.fetch({"url": "https://example.com/doc.txt"}, ctx)
    docs = [doc async for doc in iterator]
    assert len(docs) == 1
    assert docs[0].uri == "https://example.com/doc.txt"
    assert docs[0].mime_type == "text/plain"
    assert ctx.stored == [(b"hello world", "text/plain")]
    assert docs[0].content_ref == "obj-1"


def test_registry_discovers_both_kinds() -> None:
    registry = PluginRegistry()
    registry.discover()
    sources: dict[str, Any] = registry.knowledge_sources()
    assert "upload" in sources
    assert "url" in sources


def test_both_kinds_declare_an_extension_manifest() -> None:
    """§17.8: the manifest is what the source picker renders from."""
    registry = PluginRegistry()
    registry.discover()
    for kind in ("upload", "url"):
        manifest = extension_manifest_of(registry.knowledge_sources()[kind])
        assert manifest is not None, f"{kind} declares no ExtensionManifest"
        # register() would have refused a mismatch; assert it anyway so the
        # relationship is stated where a reader of the backfill will see it.
        assert manifest.name == kind
        assert manifest.tier == "code"
        assert manifest.display_name


def test_url_declares_the_field_it_actually_reads() -> None:
    manifest = extension_manifest_of(UrlKnowledgeSource())
    assert manifest is not None
    assert [param.name for param in manifest.params] == ["url"]
    assert manifest.params[0].required is True


def test_upload_declares_no_user_facing_params() -> None:
    """`content_ref`/`mime_type` come from the document-create API, not a form."""
    manifest = extension_manifest_of(UploadKnowledgeSource())
    assert manifest is not None
    assert manifest.params == []
