"""§17.8 / D-G8 — `IngestContext` v2, the contract that makes real sources buildable.

v1 was `{workspace_id, kb_id, put_object}`. Every source that needed a credential,
a policed HTTP client, progress reporting or child documents had to be written
inside `packages/server` and reach past the contract. These tests pin what v2
promises a source, and — deliberately — that a v1-shaped context no longer
satisfies it, so "additive" is a claim about server defaults and not a quietly
weakened Protocol.
"""

from typing import Any

import pytest
from tamtree_plugin_sdk import IngestContext, SourceDocument
from tamtree_plugin_sdk.http_client import SafeHttpClient
from tamtree_plugin_sdk.testing import FakeIngestContext


class _V1Context:
    """Exactly what v1 asked of a context, and nothing more."""

    def __init__(self) -> None:
        self.workspace_id = "ws_a"
        self.kb_id = "kb_1"

    async def put_object(self, data: bytes, mime_type: str) -> str:
        return "obj-1"


def test_a_v1_shaped_context_no_longer_satisfies_the_protocol() -> None:
    """The honest reading of "additive": additive for the *source* side — a source
    written against v1 calls none of the new methods — but a context that provides
    only `put_object` is not a v2 context, and pretending otherwise would let a
    source call `credential()` on something that has none."""
    assert not isinstance(_V1Context(), IngestContext)


def test_the_fake_satisfies_v2() -> None:
    assert isinstance(FakeIngestContext(), IngestContext)


# -- what each method promises -------------------------------------------------


async def test_credential_takes_no_workspace_id() -> None:
    """BC-D: the context is already workspace-scoped, and taking a `workspace_id`
    would invite a source to pass someone else's."""
    ctx = FakeIngestContext(credentials={"cred-1": {"token": "s3cret"}})
    assert await ctx.credential("cred-1") == {"token": "s3cret"}


async def test_an_unknown_credential_raises_key_error() -> None:
    """Same contract `CredentialProvider.get` has, so a cross-workspace id is
    indistinguishable from a missing one."""
    ctx = FakeIngestContext()
    with pytest.raises(KeyError):
        await ctx.credential("cred-nope")


def test_http_is_the_policed_client() -> None:
    assert isinstance(FakeIngestContext().http(), SafeHttpClient)


async def test_report_stage_records_progress() -> None:
    ctx = FakeIngestContext()
    await ctx.report_stage("listing objects")
    await ctx.report_stage("downloading 12/40")
    assert ctx.stages == ["listing objects", "downloading 12/40"]


async def test_emit_child_is_idempotent_on_uri() -> None:
    """The discovery pattern re-runs; a rediscovered remote object must update its
    child rather than add a second one."""
    ctx = FakeIngestContext()
    doc = SourceDocument(uri="s3://bucket/a.pdf", mime_type="application/pdf", content_ref="o1")
    first = await ctx.emit_child(doc)
    again = await ctx.emit_child(
        SourceDocument(uri="s3://bucket/a.pdf", mime_type="application/pdf", content_ref="o2")
    )
    other = await ctx.emit_child(
        SourceDocument(uri="s3://bucket/b.pdf", mime_type="application/pdf", content_ref="o3")
    )
    assert first == again != other
    assert [c.uri for c in ctx.children] == ["s3://bucket/a.pdf", "s3://bucket/b.pdf"]
    assert ctx.children[0].content_ref == "o2"


# -- a source written against v1 is unaffected ---------------------------------


async def test_a_v1_source_still_works_against_a_v2_context() -> None:
    """BC-A: `upload` and `url` were written before any of this existed."""

    class V1Source:
        kind = "upload"

        async def fetch(self, config: dict[str, Any], ctx: IngestContext) -> Any:
            ref = await ctx.put_object(b"# Handbook\n", "text/markdown")

            async def generate() -> Any:
                yield SourceDocument(
                    uri="upload://handbook.md", mime_type="text/markdown", content_ref=ref
                )

            return generate()

    ctx = FakeIngestContext()
    documents = [doc async for doc in await V1Source().fetch({}, ctx)]
    assert [d.uri for d in documents] == ["upload://handbook.md"]
    assert ctx.stages == [] and ctx.children == []


# -- I1: the discovered shape ----------------------------------------------------


def test_a_source_document_may_be_discovered_rather_than_fetched() -> None:
    """`content_ref` is optional now, so enumeration without download is
    expressible at all — the whole point of I1."""
    doc = SourceDocument(uri="s3://bucket/a.pdf", mime_type="application/pdf")
    assert doc.content_ref is None
    assert doc.source_kind is None
    assert doc.source_config == {}


def test_the_fetched_shape_is_unchanged() -> None:
    """Pre-I1 construction still means exactly what it meant."""
    doc = SourceDocument(uri="s3://a", mime_type="text/plain", content_ref="obj-1")
    assert doc.content_ref == "obj-1"
    assert doc.source_kind is None


async def test_the_fake_refuses_a_discovered_child_with_no_kind() -> None:
    """The fake enforces what the server enforces. If it did not, a source's tests
    would pass and its real ingest would strand documents at `pending` — the fake
    being laxer than production is worse than having no fake."""
    ctx = FakeIngestContext()
    with pytest.raises(ValueError, match="no source_kind"):
        await ctx.emit_child(SourceDocument(uri="https://example.invalid/a", mime_type="text/html"))


async def test_the_fake_records_a_discovered_child() -> None:
    ctx = FakeIngestContext()
    await ctx.emit_child(
        SourceDocument(
            uri="https://example.invalid/a",
            mime_type="text/html",
            source_kind="url",
            source_config={"content_selector": "main"},
        )
    )
    assert [c.uri for c in ctx.children] == ["https://example.invalid/a"]
    assert ctx.children[0].source_config == {"content_selector": "main"}


async def test_the_fake_checks_known_kinds_when_asked() -> None:
    """Opt-in: most source tests care about what was emitted, not about the
    instance's plugin inventory, so an unseeded fake accepts any kind."""
    strict = FakeIngestContext(known_kinds=["url"])
    await strict.emit_child(
        SourceDocument(uri="https://example.invalid/a", mime_type="text/html", source_kind="url")
    )
    with pytest.raises(ValueError, match="'s3'"):
        await strict.emit_child(
            SourceDocument(uri="s3://bucket/a", mime_type="text/plain", source_kind="s3")
        )

    lax = FakeIngestContext()
    await lax.emit_child(
        SourceDocument(uri="s3://bucket/a", mime_type="text/plain", source_kind="s3")
    )
