"""`MinioKnowledgeSource` — discovery, fetch, pruning and the probe.

The behaviour worth pinning here is mostly about what the source **does not**
do: discovery must not download, and an unchanged ETag must not re-fetch. Both
are silent when broken — a bucket still indexes, just at enormous cost — so the
assertions are on `store.get_calls` rather than on the output.
"""

from __future__ import annotations

import pytest
from tamtree_plugin_sdk import KnowledgeSource, SourceDocument
from tamtree_plugin_sdk.testing import FakeIngestContext

from tamtree_connector_minio import MinioKnowledgeSource
from tests.conftest import CREDENTIAL, FakeS3

CREDENTIAL_ID = "cred_minio_1"


def _ctx(**kwargs: object) -> FakeIngestContext:
    return FakeIngestContext(
        credentials={CREDENTIAL_ID: dict(CREDENTIAL)},
        known_kinds=("minio",),
        **kwargs,  # type: ignore[arg-type]
    )


async def _drain(source: MinioKnowledgeSource, config: dict[str, object], ctx: FakeIngestContext):
    return [doc async for doc in await source.fetch(config, ctx)]


@pytest.fixture(autouse=True)
def _always_stub(patched_client: FakeS3) -> FakeS3:
    return patched_client


# -- shape ---------------------------------------------------------------------


def test_it_satisfies_the_knowledge_source_contract() -> None:
    assert isinstance(MinioKnowledgeSource(), KnowledgeSource)
    assert MinioKnowledgeSource.kind == "minio"


def test_the_manifest_is_the_add_source_form() -> None:
    manifest = MinioKnowledgeSource.manifest
    # Must equal the registered name or the registry refuses the boot.
    assert manifest.name == MinioKnowledgeSource.kind
    assert [param.name for param in manifest.params] == [
        "bucket",
        "prefix",
        "mime_allowlist",
        "key",
    ]
    assert [cred.type for cred in manifest.credentials] == ["minio"]
    # `supports_probe` without a callable `probe` is a boot refusal.
    assert manifest.supports_probe is True
    assert callable(MinioKnowledgeSource.probe)


# -- discovery -----------------------------------------------------------------


async def test_discovery_emits_one_child_per_object_and_downloads_nothing(
    patched_client: FakeS3,
) -> None:
    ctx = _ctx()
    documents = await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "prefix": "docs/", "credential_id": CREDENTIAL_ID},
        ctx,
    )

    # The pass itself yields nothing: the children are the result.
    assert documents == []
    assert [child.uri for child in ctx.children] == [
        "s3://docs/docs/handbook.md",
        "s3://docs/docs/notes.txt",
        "s3://docs/docs/page.html",
    ]
    # The whole point of the discovered shape. A source that downloaded here
    # would still index correctly and would still pass every other assertion.
    assert patched_client.get_calls == []
    assert ctx.stages == ["discovering"]


async def test_a_discovered_child_carries_what_its_own_ingest_will_need() -> None:
    ctx = _ctx()
    await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "prefix": "docs/handbook", "credential_id": CREDENTIAL_ID},
        ctx,
    )
    child = ctx.children[0]

    assert child.content_ref is None  # discovered, not fetched
    assert child.source_kind == "minio"  # or the row is unroutable
    assert child.source_config["bucket"] == "docs"
    assert child.source_config["key"] == "docs/handbook.md"
    # Without this the per-child fetch has nothing to authenticate with and
    # fails on a row nobody configured.
    assert child.source_config["credential_id"] == CREDENTIAL_ID
    assert child.source_config["etag"]
    assert child.mime_type == "text/markdown"


async def test_the_allowlist_filters_and_says_so() -> None:
    ctx = _ctx()
    await _drain(
        MinioKnowledgeSource(),
        {
            "bucket": "docs",
            "prefix": "docs/",
            "mime_allowlist": "text/markdown",
            "credential_id": CREDENTIAL_ID,
        },
        ctx,
    )

    assert [child.uri for child in ctx.children] == ["s3://docs/docs/handbook.md"]
    # A silently smaller knowledge base is the failure worth warning about:
    # the documents that did land are `ready` and searchable, so nothing else
    # tells the user the rest were skipped.
    assert ctx.warnings and "skipped" in ctx.warnings[0]


async def test_a_blank_allowlist_still_skips_what_cannot_be_read() -> None:
    """Blank means "everything readable", not "everything".

    A discovered PNG becomes a child that ingests to an empty document — a
    `ready`, searchable-looking row with nothing in it. Not indexing it is the
    better failure, and the honest one.
    """
    ctx = _ctx()
    await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "prefix": "docs/", "credential_id": CREDENTIAL_ID},
        ctx,
    )

    uris = [child.uri for child in ctx.children]
    assert "s3://docs/docs/logo.png" not in uris
    assert uris == [
        "s3://docs/docs/handbook.md",
        "s3://docs/docs/notes.txt",
        "s3://docs/docs/page.html",
    ]


async def test_discovery_emits_in_a_stable_order(patched_client: FakeS3) -> None:
    """The parent's content hash folds these URIs.

    An ordering that depends on how the store happened to return keys would
    move the hash and re-ingest a bucket nothing had changed in.
    """
    patched_client.objects = {
        "docs/z.md": b"z",
        "docs/a.md": b"a",
        "docs/m.md": b"m",
    }
    ctx = _ctx()
    await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "prefix": "docs/", "credential_id": CREDENTIAL_ID},
        ctx,
    )
    assert [child.uri for child in ctx.children] == [
        "s3://docs/docs/a.md",
        "s3://docs/docs/m.md",
        "s3://docs/docs/z.md",
    ]


async def test_re_discovery_is_idempotent() -> None:
    """Same keys, same URIs — `emit_child` dedupes on `uri` within the parent,
    so a second pass updates rather than duplicating. Pruning is the platform's
    job and works off exactly this set: emit every live key, every pass."""
    source = MinioKnowledgeSource()
    config = {"bucket": "docs", "prefix": "docs/", "credential_id": CREDENTIAL_ID}
    ctx = _ctx()

    await _drain(source, config, ctx)
    first = [child.uri for child in ctx.children]
    await _drain(source, config, ctx)

    assert [child.uri for child in ctx.children] == first


async def test_a_vanished_object_is_absent_from_the_next_pass(patched_client: FakeS3) -> None:
    source = MinioKnowledgeSource()
    config = {"bucket": "docs", "prefix": "docs/", "credential_id": CREDENTIAL_ID}

    before = _ctx()
    await _drain(source, config, before)
    assert "s3://docs/docs/notes.txt" in [child.uri for child in before.children]

    del patched_client.objects["docs/notes.txt"]
    after = _ctx()
    await _drain(source, config, after)

    # The platform prunes children this pass did not emit, so absence is the
    # whole signal — the source tracks no deletions of its own.
    assert "s3://docs/docs/notes.txt" not in [child.uri for child in after.children]


# -- fetch ---------------------------------------------------------------------


async def test_a_child_config_fetches_exactly_that_object(patched_client: FakeS3) -> None:
    ctx = _ctx()
    documents = await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "key": "docs/handbook.md", "credential_id": CREDENTIAL_ID},
        ctx,
    )

    assert len(documents) == 1
    doc = documents[0]
    assert isinstance(doc, SourceDocument)
    assert doc.uri == "s3://docs/docs/handbook.md"
    assert doc.mime_type == "text/markdown"
    # Fetched shape: the bytes are in the object store and the ref points at them.
    assert doc.content_ref is not None
    assert ctx.objects[doc.content_ref] == b"# Handbook\n\nOnboarding lives here."
    assert patched_client.get_calls == ["docs/handbook.md"]
    assert ctx.stages == ["fetching"]


async def test_the_fetched_document_carries_the_etag_as_metadata() -> None:
    ctx = _ctx()
    documents = await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "key": "docs/notes.txt", "credential_id": CREDENTIAL_ID},
        ctx,
    )
    assert documents[0].metadata["etag"]
    assert documents[0].metadata["size_bytes"] == len(b"plain text notes")


async def test_a_multipart_etag_is_passed_through_unchanged(patched_client: FakeS3) -> None:
    """`<md5-of-parts>-<n>` is not the MD5 of the content.

    We neither reject it nor try to repair it: it remains a usable *change hint*
    and must never be treated as a content identity. Recording that it survives
    verbatim is what stops a later reader assuming it is a hash.
    """
    patched_client.etags["docs/notes.txt"] = "d41d8cd98f00b204e9800998ecf8427e-3"
    ctx = _ctx()

    documents = await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "key": "docs/notes.txt", "credential_id": CREDENTIAL_ID},
        ctx,
    )

    assert documents[0].metadata["etag"] == "d41d8cd98f00b204e9800998ecf8427e-3"


async def test_an_untyped_object_falls_back_to_the_extension(patched_client: FakeS3) -> None:
    patched_client.content_types["docs/handbook.md"] = "application/octet-stream"
    ctx = _ctx()
    documents = await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "key": "docs/handbook.md", "credential_id": CREDENTIAL_ID},
        ctx,
    )
    assert documents[0].mime_type == "text/markdown"


# -- credentials and validation ------------------------------------------------


async def test_the_credential_is_resolved_through_the_ingest_context() -> None:
    ctx = _ctx()
    await _drain(
        MinioKnowledgeSource(),
        {"bucket": "docs", "key": "docs/notes.txt", "credential_id": CREDENTIAL_ID},
        ctx,
    )
    # Resolved by id from the workspace-scoped context, never passed in.
    assert ctx.credentials[CREDENTIAL_ID]["endpoint_url"] == CREDENTIAL["endpoint_url"]


async def test_an_unbound_credential_says_what_to_do() -> None:
    with pytest.raises(ValueError, match="credential_id"):
        await _drain(MinioKnowledgeSource(), {"bucket": "docs"}, _ctx())


async def test_an_unknown_credential_id_raises_key_error() -> None:
    """A credential in another workspace is indistinguishable from a missing one."""
    with pytest.raises(KeyError):
        await _drain(
            MinioKnowledgeSource(),
            {"bucket": "docs", "credential_id": "cred_from_another_workspace"},
            _ctx(),
        )


def test_validate_config_refuses_at_create_time() -> None:
    """The refusal lands on the form rather than inside a sweep half an hour later."""
    source = MinioKnowledgeSource()

    with pytest.raises(ValueError, match="bucket"):
        source.validate_config({"credential_id": CREDENTIAL_ID})
    with pytest.raises(ValueError, match="credential"):
        source.validate_config({"bucket": "docs"})

    source.validate_config({"bucket": "docs", "credential_id": CREDENTIAL_ID})


# -- probe ---------------------------------------------------------------------


async def test_the_probe_reads_no_objects(patched_client: FakeS3) -> None:
    result = await MinioKnowledgeSource().probe({"bucket": "docs"}, credential=dict(CREDENTIAL))

    assert result["ok"] is True
    assert patched_client.head_calls == ["docs"]
    # Probing a 10 TB archive costs one request.
    assert patched_client.get_calls == []


async def test_an_unreadable_bucket_probes_unhealthy(patched_client: FakeS3) -> None:
    patched_client.missing_bucket = True
    result = await MinioKnowledgeSource().probe({"bucket": "gone"}, credential=dict(CREDENTIAL))
    assert result["ok"] is False
    assert "gone" in result["detail"]
