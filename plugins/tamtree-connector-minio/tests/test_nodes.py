"""The two workflow nodes.

The SDK's `NodeContract` subclasses come first — they assert the things every
node must be true of (a valid manifest, declared output ports, a context that
carries run variables) so the focused tests below only have to pin what is
specific to this connector.
"""

from __future__ import annotations

import pytest
from tamtree_plugin_sdk import Item, Node
from tamtree_plugin_sdk.testing import FakeExecutionContext, NodeContract
from tamtree_sdk import NodeConfigurationError

from tamtree_connector_minio import MinioListObjectsNode, MinioReadObjectNode
from tests.conftest import CREDENTIAL, FakeS3


def _ctx(**params: object) -> FakeExecutionContext:
    return FakeExecutionContext(
        inputs={"main": [Item()]},
        params=params,
        credentials={"minio": dict(CREDENTIAL)},
    )


# -- SDK conformance -----------------------------------------------------------


class TestListObjectsContract(NodeContract):
    def make_node(self) -> Node:
        return MinioListObjectsNode()

    def make_context(self) -> FakeExecutionContext:
        return _ctx(bucket="docs")


class TestReadObjectContract(NodeContract):
    def make_node(self) -> Node:
        return MinioReadObjectNode()

    def make_context(self) -> FakeExecutionContext:
        return _ctx(bucket="docs", key="docs/notes.txt")


@pytest.fixture(autouse=True)
def _always_stub(patched_client: FakeS3) -> FakeS3:
    """Every test in this module talks to the fake store, contract suites included."""
    return patched_client


# -- listing -------------------------------------------------------------------


async def test_it_emits_one_item_per_object() -> None:
    outputs = await MinioListObjectsNode().execute(_ctx(bucket="docs", prefix="docs/"))
    keys = [item.json_["key"] for item in outputs["main"]]
    assert keys == [
        "docs/handbook.md",
        "docs/logo.png",
        "docs/notes.txt",
        "docs/page.html",
    ]
    assert "other/ignored.md" not in keys


async def test_each_item_carries_what_a_read_node_needs() -> None:
    outputs = await MinioListObjectsNode().execute(_ctx(bucket="docs", prefix="docs/handbook"))
    payload = outputs["main"][0].json_
    assert payload["bucket"] == "docs"
    assert payload["uri"] == "s3://docs/docs/handbook.md"
    assert payload["mime_type"] == "text/markdown"
    assert payload["size_bytes"] == len(b"# Handbook\n\nOnboarding lives here.")
    assert payload["last_modified"] == "2026-08-08T12:00:00+00:00"
    # Unquoted: S3 wraps the ETag in literal double quotes and a downstream
    # comparison against a stored hint would never match if we passed them on.
    assert not payload["etag"].startswith('"')


async def test_it_pages_through_more_than_one_page(patched_client: FakeS3) -> None:
    """The defect that makes the built-in S3 list node unusable for indexing.

    A single `list_objects_v2` returns at most one page. With a page size of 2
    and five objects, a non-paginating implementation returns 2 and reports
    success — so this asserts the count, not merely that it ran.
    """
    patched_client.objects = {f"docs/{i:03}.md": b"x" for i in range(5)}
    patched_client.page_size = 2

    outputs = await MinioListObjectsNode().execute(_ctx(bucket="docs", prefix="docs/"))

    assert len(outputs["main"]) == 5


async def test_max_objects_stops_the_walk(patched_client: FakeS3) -> None:
    patched_client.objects = {f"docs/{i:03}.md": b"x" for i in range(50)}
    patched_client.page_size = 10

    outputs = await MinioListObjectsNode().execute(
        _ctx(bucket="docs", prefix="docs/", max_objects=12)
    )

    assert len(outputs["main"]) == 12


async def test_the_extension_filter_is_applied_to_the_basename() -> None:
    outputs = await MinioListObjectsNode().execute(
        _ctx(bucket="docs", prefix="docs/", extensions="md, html")
    )
    assert [item.json_["key"] for item in outputs["main"]] == [
        "docs/handbook.md",
        "docs/page.html",
    ]


async def test_a_directory_placeholder_is_not_a_document(patched_client: FakeS3) -> None:
    patched_client.objects = {"docs/": b"", "docs/real.md": b"content"}
    outputs = await MinioListObjectsNode().execute(_ctx(bucket="docs", prefix="docs/"))
    assert [item.json_["key"] for item in outputs["main"]] == ["docs/real.md"]


async def test_a_blank_bucket_fails_non_retryably() -> None:
    with pytest.raises(NodeConfigurationError, match="'bucket'"):
        await MinioListObjectsNode().execute(_ctx(bucket=""))


# -- reading -------------------------------------------------------------------


async def test_it_emits_text_and_a_binary_attachment() -> None:
    outputs = await MinioReadObjectNode().execute(_ctx(bucket="docs", key="docs/handbook.md"))
    item = outputs["main"][0]

    # `text` is the field `tamtree.knowledge_chunk` reads — the join that does
    # not exist between the built-in S3 and RAG nodes.
    assert item.json_["text"] == "# Handbook\n\nOnboarding lives here."
    assert item.json_["mime_type"] == "text/markdown"
    assert item.json_["size_bytes"] == len(b"# Handbook\n\nOnboarding lives here.")
    assert item.binary is not None
    assert item.binary["data"].mime_type == "text/markdown"
    # Named for a human, not for the key path.
    assert item.binary["data"].file_name == "handbook.md"


async def test_html_is_extracted_without_script_content() -> None:
    outputs = await MinioReadObjectNode().execute(_ctx(bucket="docs", key="docs/page.html"))
    text = outputs["main"][0].json_["text"]
    assert "Title" in text and "Body." in text
    assert "x=1" not in text


async def test_an_image_yields_no_text_but_still_yields_bytes() -> None:
    outputs = await MinioReadObjectNode().execute(_ctx(bucket="docs", key="docs/logo.png"))
    item = outputs["main"][0]
    # Empty rather than mojibake: the chunk node skips blank text, so an image
    # in the bucket costs nothing downstream instead of poisoning the index.
    assert item.json_["text"] == ""
    assert item.binary is not None
    assert item.json_["mime_type"] == "image/png"


async def test_extraction_can_be_turned_off() -> None:
    outputs = await MinioReadObjectNode().execute(
        _ctx(bucket="docs", key="docs/handbook.md", extract_text=False)
    )
    item = outputs["main"][0]
    assert item.json_["text"] == ""
    assert item.binary is not None


async def test_an_oversized_object_fails_non_retryably_before_the_body_is_read(
    patched_client: FakeS3,
) -> None:
    with pytest.raises(NodeConfigurationError, match="over the"):
        await MinioReadObjectNode().execute(
            _ctx(bucket="docs", key="docs/handbook.md", max_bytes=10)
        )


async def test_an_untyped_object_falls_back_to_the_extension(patched_client: FakeS3) -> None:
    """Many uploaders never set ContentType; the extension beats "opaque"."""
    patched_client.content_types["docs/handbook.md"] = "application/octet-stream"
    outputs = await MinioReadObjectNode().execute(_ctx(bucket="docs", key="docs/handbook.md"))
    assert outputs["main"][0].json_["mime_type"] == "text/markdown"
    assert outputs["main"][0].json_["text"].startswith("# Handbook")


async def test_the_stores_own_content_type_wins_when_it_has_one(patched_client: FakeS3) -> None:
    patched_client.content_types["docs/notes.txt"] = "text/html"
    outputs = await MinioReadObjectNode().execute(_ctx(bucket="docs", key="docs/notes.txt"))
    assert outputs["main"][0].json_["mime_type"] == "text/html"


# -- the list -> read composition ----------------------------------------------


class _PerItemContext(FakeExecutionContext):
    """A context that resolves `{{ $json.<field> }}` against the current item.

    `FakeExecutionContext.param` ignores its `item` argument and returns the raw
    param, so an expression stays a literal string. The engine's resolver does
    the substitution, and standing in for it here is what makes the next test
    meaningful: a node that forgot to pass `item=item` gets `None` for the item
    and cannot resolve anything, which is exactly the defect worth catching.
    """

    def param(self, name: str, item: Item | None = None) -> object:
        raw = super().param(name)
        if not (isinstance(raw, str) and raw.startswith("{{ $json.")):
            return raw
        if item is None:
            raise AssertionError(f"param {name!r} is per-item but was resolved without an item")
        return item.json_.get(raw.removeprefix("{{ $json.").removesuffix(" }}").strip())


async def test_list_output_feeds_read_through_a_per_item_expression() -> None:
    """The whole point: one node's items are the next node's per-item params.

    This is the `list → read` composition with no loop construct at all — the
    engine is item-based, so the fan-out is the default.
    """
    listed = await MinioListObjectsNode().execute(
        _ctx(bucket="docs", prefix="docs/", extensions="md,txt")
    )

    read_ctx = _PerItemContext(
        inputs={"main": listed["main"]},
        params={"bucket": "docs", "key": "{{ $json.key }}"},
        credentials={"minio": dict(CREDENTIAL)},
    )
    outputs = await MinioReadObjectNode().execute(read_ctx)

    assert [item.json_["key"] for item in outputs["main"]] == [
        "docs/handbook.md",
        "docs/notes.txt",
    ]
    assert outputs["main"][0].json_["text"].startswith("# Handbook")
    assert outputs["main"][1].json_["text"] == "plain text notes"


# -- egress --------------------------------------------------------------------


async def test_a_custom_endpoint_is_checked_against_egress_policy() -> None:
    """The only SSRF control on the node path.

    boto3 does not go through `SafeHttpClient`, so without this an attacker with
    permission to create a credential could point `endpoint_url` at the instance
    metadata service. With `block_private` on, a link-local endpoint must be
    refused before any request is made.
    """
    ctx = FakeExecutionContext(
        inputs={"main": [Item()]},
        params={"bucket": "docs"},
        credentials={
            "minio": {**CREDENTIAL, "endpoint_url": "http://169.254.169.254:9000"},
        },
        egress_block_private=True,
    )
    with pytest.raises(Exception, match="169.254.169.254|private|blocked"):
        await MinioListObjectsNode().execute(ctx)


async def test_an_aws_native_credential_needs_no_endpoint(patched_client: FakeS3) -> None:
    """A blank endpoint is AWS proper, not a misconfiguration."""
    ctx = FakeExecutionContext(
        inputs={"main": [Item()]},
        params={"bucket": "docs", "prefix": "docs/"},
        credentials={"minio": {**CREDENTIAL, "endpoint_url": ""}},
        egress_block_private=True,
    )
    outputs = await MinioListObjectsNode().execute(ctx)
    assert outputs["main"]
    assert patched_client.last_endpoint is None  # type: ignore[attr-defined]
