"""P5.6 launch connector contract tests."""

import base64
import datetime
import io
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from tamtree_nodes.connectors.launch import (
    MAX_LIST_OBJECTS,
    GitHubCreateIssueNode,
    GmailSendNode,
    GoogleSheetsAppendNode,
    NotionCreatePageNode,
    PostgresQueryNode,
    S3GetObjectNode,
    S3ListObjectsNode,
    S3PutObjectNode,
    SlackPostMessageNode,
    TelegramSendMessageNode,
)
from tamtree_plugin_sdk import BinaryRef, Item, StepExecutionError
from tamtree_plugin_sdk.http_client import EgressPolicyError
from tamtree_plugin_sdk.testing import NodeTestKit

from ._contract import assert_matches_declaration


async def test_slack_post_message() -> None:
    kit = (
        NodeTestKit(SlackPostMessageNode())
        .params(channel="#general", text="Hello")
        .credentials({"slack_api": {"token": "xoxb-test"}})
        .responses([httpx.Response(200, json={"ok": True, "ts": "1.0"})])
    )
    outputs = await kit.run()
    kit.assert_request(
        0,
        method="POST",
        url="https://slack.com/api/chat.postMessage",
        json_body={"channel": "#general", "text": "Hello"},
    )
    assert outputs["main"][0].json_["body"]["ok"] is True
    assert_matches_declaration(SlackPostMessageNode, outputs)


async def test_github_create_issue() -> None:
    kit = (
        NodeTestKit(GitHubCreateIssueNode())
        .params(owner="acme", repo="app", title="Bug", body="Details")
        .credentials({"github_api": {"token": "ghp_test"}})
        .responses([httpx.Response(201, json={"number": 42})])
    )
    outputs = await kit.run()
    kit.assert_request(0, method="POST", url="https://api.github.com/repos/acme/app/issues")
    assert outputs["main"][0].json_["body"]["number"] == 42
    assert_matches_declaration(GitHubCreateIssueNode, outputs)


async def test_telegram_send_message() -> None:
    kit = (
        NodeTestKit(TelegramSendMessageNode())
        .params(chat_id="123", text="Hi")
        .credentials({"telegram_bot": {"token": "123:abc"}})
        .responses([httpx.Response(200, json={"ok": True})])
    )
    await kit.run()
    assert str(kit.requests[0].url).endswith("/sendMessage")


async def test_notion_create_page() -> None:
    kit = (
        NodeTestKit(NotionCreatePageNode())
        .params(database_id="db-1", title="Task")
        .credentials({"notion_api": {"token": "secret_test"}})
        .responses([httpx.Response(200, json={"id": "page-1"})])
    )
    outputs = await kit.run()
    assert outputs["main"][0].json_["body"]["id"] == "page-1"


async def test_google_sheets_append() -> None:
    kit = (
        NodeTestKit(GoogleSheetsAppendNode())
        .params(spreadsheet_id="sheet-1", range="Sheet1!A1", values=["a", "b"])
        .credentials({"google_api": {"access_token": "ya29.test"}})
        .responses([httpx.Response(200, json={"updates": {"updatedRows": 1}})])
    )
    outputs = await kit.run()
    assert outputs["main"][0].json_["body"]["updates"]["updatedRows"] == 1


# -- Gmail (Gmail API over ctx.http()) -----------------------------------


async def test_gmail_send_builds_message() -> None:
    kit = (
        NodeTestKit(GmailSendNode())
        .params(to="alice@example.com", subject="Hi", body="Hello there")
        .credentials({"google_api": {"access_token": "ya29.test"}})
        .responses([httpx.Response(200, json={"id": "msg-1"})])
    )
    outputs = await kit.run()
    request = kit.assert_request(
        0,
        method="POST",
        url="https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        headers={"Authorization": "Bearer ya29.test"},
    )
    decoded = base64.urlsafe_b64decode(json.loads(request.content)["raw"]).decode()
    assert "To: alice@example.com" in decoded
    assert "Subject: Hi" in decoded
    assert "Hello there" in decoded
    assert outputs["main"][0].json_["body"]["id"] == "msg-1"


async def test_gmail_send_surfaces_api_error() -> None:
    kit = (
        NodeTestKit(GmailSendNode())
        .params(to="a@b.com", subject="s", body="b")
        .credentials({"google_api": {"access_token": "ya29.test"}})
        .responses([httpx.Response(403, json={"error": {"message": "insufficientPermissions"}})])
    )
    outputs = await kit.run()
    item = outputs["main"][0].json_
    assert item["status"] == 403
    assert item["body"]["error"]["message"] == "insufficientPermissions"


async def test_gmail_send_requires_token() -> None:
    kit = (
        NodeTestKit(GmailSendNode())
        .params(to="a@b.com", subject="s", body="b")
        .credentials({"google_api": {}})
        .responses([httpx.Response(200, json={})])
    )
    with pytest.raises(ValueError, match="missing"):
        await kit.run()


# -- S3 (boto3, stubbed) --------------------------------------------------


class _FakeS3Client:
    def __init__(self) -> None:
        self.put_calls: list[dict[str, object]] = []

    def put_object(self, **kwargs: object) -> dict[str, str]:
        self.put_calls.append(kwargs)
        return {"ETag": "etag-1"}


async def test_s3_put_object_uploads(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeS3Client()
    created: dict[str, object] = {}

    def fake_client(service: str, **kwargs: object) -> _FakeS3Client:
        created["service"] = service
        created["kwargs"] = kwargs
        return fake

    monkeypatch.setattr("tamtree_nodes.connectors.launch.boto3.client", fake_client)
    kit = (
        NodeTestKit(S3PutObjectNode())
        .params(bucket="my-bucket", key="path/to/obj", body="hello")
        .credentials(
            {"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK", "region": "eu-west-1"}}
        )
    )
    outputs = await kit.run()

    assert created["service"] == "s3"
    kwargs = created["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["aws_access_key_id"] == "AK"
    assert kwargs["region_name"] == "eu-west-1"
    assert kwargs["endpoint_url"] is None
    assert fake.put_calls == [{"Bucket": "my-bucket", "Key": "path/to/obj", "Body": b"hello"}]
    assert outputs["main"][0].json_ == {"bucket": "my-bucket", "key": "path/to/obj", "ok": True}
    assert_matches_declaration(S3PutObjectNode, outputs)


async def test_s3_put_object_propagates_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Raising(_FakeS3Client):
        def put_object(self, **kwargs: object) -> dict[str, str]:
            raise RuntimeError("AccessDenied")

    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client", lambda service, **kwargs: _Raising()
    )
    kit = (
        NodeTestKit(S3PutObjectNode())
        .params(bucket="b", key="k", body="x")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    with pytest.raises(RuntimeError, match="AccessDenied"):
        await kit.run()


# -- S3 Gap D: binary put / get / list (boto3, stubbed) -------------------


async def test_s3_put_object_uploads_binary_attachment(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeS3Client()
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client", lambda service, **kwargs: fake
    )
    ref = BinaryRef(
        id="b1",
        file_name="clip.png",
        mime_type="image/png",
        size_bytes=6,
        storage_key="ws/w1/binary/b1",
    )
    item = Item.model_validate({"json": {}, "binary": {"file": ref}})
    kit = (
        NodeTestKit(S3PutObjectNode())
        .inputs("main", [item])
        .params(bucket="b", key="k.png", binary_property="file")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    ctx = kit.context()
    ctx._binaries[ref.storage_key] = b"PNGpix"  # seed the attachment the node uploads
    await S3PutObjectNode().execute(ctx)

    # Binary path sends the raw bytes and the ref's MIME as ContentType.
    assert fake.put_calls == [
        {"Bucket": "b", "Key": "k.png", "Body": b"PNGpix", "ContentType": "image/png"}
    ]


async def test_s3_put_object_requires_body_or_binary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client",
        lambda service, **kwargs: _FakeS3Client(),
    )
    kit = (
        NodeTestKit(S3PutObjectNode())
        .params(bucket="b", key="k")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    with pytest.raises(ValueError, match="provide 'body' or 'binary_property'"):
        await kit.run()


async def test_s3_put_object_after_a_dry_run_says_why_the_file_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A dry-run HTTP Request upstream emits `status: "dry_run"` and no bytes;
    # the put must fail as the flow's own step error, not `platform.unexpected`.
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client",
        lambda service, **kwargs: _FakeS3Client(),
    )
    item = Item.model_validate({"json": {"status": "dry_run", "headers": {}, "body": None}})
    kit = (
        NodeTestKit(S3PutObjectNode())
        .inputs("main", [item])
        .params(bucket="b", key="k.mp3", binary_property="audio")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    with pytest.raises(StepExecutionError, match="ran as a dry run") as raised:
        await kit.run()
    assert raised.value.retryable is False


class _FakeS3Downloader:
    def __init__(self, data: bytes, content_type: str | None) -> None:
        self.data = data
        self.content_type = content_type
        self.get_calls: list[dict[str, object]] = []

    def get_object(self, **kwargs: object) -> dict[str, object]:
        self.get_calls.append(kwargs)
        body: dict[str, object] = {"Body": io.BytesIO(self.data)}
        if self.content_type is not None:
            body["ContentType"] = self.content_type
        return body


async def test_s3_get_object_downloads_as_binary_ref(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeS3Downloader(b"JPEGbytes", "image/jpeg")
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client", lambda service, **kwargs: fake
    )
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="photos/x.jpg", output_binary_property="photo")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    ctx = kit.context()
    outputs = await S3GetObjectNode().execute(ctx)

    assert fake.get_calls == [{"Bucket": "b", "Key": "photos/x.jpg"}]
    item = outputs["main"][0]
    assert item.json_ == {"bucket": "b", "key": "photos/x.jpg", "size_bytes": 9}
    assert_matches_declaration(S3GetObjectNode, outputs)
    ref = (item.binary or {})["photo"]
    assert isinstance(ref, BinaryRef)
    assert ref.mime_type == "image/jpeg"
    assert ref.storage_key.startswith("ws/")
    assert await ctx.get_binary(ref) == b"JPEGbytes"


# -- A2: S3 through an AWS role connection --------------------------------------

_ROLE = {
    "role_arn": "arn:aws:iam::123456789012:role/tamtree-storage-abc",
    "external_id": "tamtree-abc",
    "region": "ap-southeast-2",
}


def _assumed(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    """Stub the role exchange; returns what each call asked for."""
    from tamtree_plugin_sdk import AwsCredentials

    asked: list[dict[str, object]] = []

    async def credentials_for(
        credential_type: str, fields: dict[str, str], **kwargs: object
    ) -> AwsCredentials:
        asked.append({"type": credential_type, **kwargs})
        return AwsCredentials(access_key_id="ASIA", secret_access_key="s", session_token="t")

    monkeypatch.setattr("tamtree_nodes.connectors.launch.aws_credentials_for", credentials_for)
    return asked


def _capture_client(monkeypatch: pytest.MonkeyPatch, fake: object) -> dict[str, object]:
    created: dict[str, object] = {}

    def fake_client(service: str, **kwargs: object) -> object:
        created.update(kwargs)
        return fake

    monkeypatch.setattr("tamtree_nodes.connectors.launch.boto3.client", fake_client)
    return created


async def test_s3_get_object_on_a_role_signs_with_assumed_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = _assumed(monkeypatch)
    created = _capture_client(monkeypatch, _FakeS3Downloader(b"mp4", "video/mp4"))
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="renders", key="jobs/1/out.mp4")
        .credentials({"aws_role": dict(_ROLE)})
    )
    outputs = await kit.run()

    assert asked == [
        {
            "type": "aws_role",
            "region": "ap-southeast-2",
            "session_name": asked[0]["session_name"],
            "purpose": "storage",
            "duration_s": None,  # a read uses the cached session
        }
    ]
    assert created["aws_access_key_id"] == "ASIA"
    assert created["aws_session_token"] == "t"
    assert created["region_name"] == "ap-southeast-2"
    assert created["endpoint_url"] is None
    assert outputs["main"][0].json_["size_bytes"] == 3


async def test_the_region_param_wins_over_the_connections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = _assumed(monkeypatch)
    created = _capture_client(monkeypatch, _FakeS3Downloader(b"x", None))
    await (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="k", region="eu-west-1")
        .credentials({"aws_role": dict(_ROLE)})
        .run()
    )
    assert created["region_name"] == "eu-west-1"
    assert asked[0]["region"] == "eu-west-1"


async def test_a_region_that_is_not_aws_never_becomes_a_hostname(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _assumed(monkeypatch)
    created = _capture_client(monkeypatch, _FakeS3Downloader(b"x", None))
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="k", region="attacker.example/")
        .credentials({"aws_role": dict(_ROLE)})
    )
    with pytest.raises(ValueError, match="not an AWS region"):
        await kit.run()
    assert created == {}


async def test_a_role_connection_with_a_custom_endpoint_is_refused_before_any_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_plugin_sdk import NodeConfigurationError

    asked = _assumed(monkeypatch)
    created = _capture_client(monkeypatch, _FakeS3Downloader(b"x", None))
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="k")
        .credentials({"aws_role": {**_ROLE, "endpoint_url": "https://minio.internal"}})
    )
    with pytest.raises(NodeConfigurationError, match="custom S3 endpoint"):
        await kit.run()
    assert asked == [] and created == {}


@pytest.mark.parametrize(
    ("credentials", "match"),
    [
        ({}, "choose a connection"),
        (
            {"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}, "aws_role": _ROLE},
            "keep one of them",
        ),
        ({"aws_s3": {"access_key_id": "", "secret_access_key": ""}}, "no access keys"),
    ],
)
async def test_an_s3_step_needs_exactly_one_usable_connection(
    monkeypatch: pytest.MonkeyPatch, credentials: dict[str, dict[str, str]], match: str
) -> None:
    from tamtree_plugin_sdk import NodeConfigurationError

    _assumed(monkeypatch)
    created = _capture_client(monkeypatch, _FakeS3Downloader(b"x", None))
    kit = NodeTestKit(S3ListObjectsNode()).params(bucket="b").credentials(credentials)
    with pytest.raises(NodeConfigurationError, match=match):
        await kit.run()
    assert created == {}


async def test_an_s3_refusal_is_a_step_error_naming_the_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from botocore.exceptions import ClientError  # type: ignore[import-untyped]
    from tamtree_plugin_sdk import StepExecutionError

    class _Refusing(_FakeS3Downloader):
        def get_object(self, **kwargs: object) -> dict[str, object]:
            raise ClientError(
                {"Error": {"Code": "AccessDenied", "Message": "Access Denied"}}, "GetObject"
            )

    _assumed(monkeypatch)
    _capture_client(monkeypatch, _Refusing(b"", None))
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="renders", key="private/secret.txt")
        .credentials({"aws_role": dict(_ROLE)})
    )
    with pytest.raises(StepExecutionError) as caught:
        await kit.run()
    assert str(caught.value) == (
        "S3 refused GetObject on s3://renders/private/secret.txt: AccessDenied (Access Denied)"
    )


class _SizedBody(io.BytesIO):
    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.reads: list[int | None] = []

    def read(self, size: int | None = -1) -> bytes:
        self.reads.append(size)
        return super().read(size)


class _SizedDownloader:
    def __init__(self, data: bytes, *, stated: int | None) -> None:
        self.body = _SizedBody(data)
        self.stated = stated

    def get_object(self, **kwargs: object) -> dict[str, object]:
        response: dict[str, object] = {"Body": self.body}
        if self.stated is not None:
            response["ContentLength"] = self.stated
        return response


async def test_an_object_over_the_cap_fails_before_its_body_is_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_plugin_sdk import NodeConfigurationError

    monkeypatch.setenv("TAMTREE_S3_GET_MAX_BYTES", "10")
    fake = _SizedDownloader(b"x" * 11, stated=11)
    _capture_client(monkeypatch, fake)
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="big.mp4")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    ctx = kit.context()
    with pytest.raises(NodeConfigurationError) as caught:
        await S3GetObjectNode().execute(ctx)
    assert "s3://b/big.mp4 is 11 bytes" in str(caught.value)
    assert "TAMTREE_S3_GET_MAX_BYTES" in str(caught.value)
    assert fake.body.reads == []
    assert ctx._binaries == {}


async def test_an_object_with_no_stated_size_is_bounded_while_reading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_plugin_sdk import NodeConfigurationError

    monkeypatch.setenv("TAMTREE_S3_GET_MAX_BYTES", "10")
    fake = _SizedDownloader(b"x" * 50, stated=None)
    _capture_client(monkeypatch, fake)
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="k")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    with pytest.raises(NodeConfigurationError, match="over the S3 Get limit"):
        await kit.run()
    assert fake.body.reads == [11]


async def test_an_object_at_the_cap_downloads(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_S3_GET_MAX_BYTES", "10")
    _capture_client(monkeypatch, _SizedDownloader(b"x" * 10, stated=10))
    outputs = await (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="k")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
        .run()
    )
    assert outputs["main"][0].json_["size_bytes"] == 10


@pytest.mark.parametrize("raw", ["", "lots", "0", "-5"])
def test_an_unusable_cap_setting_keeps_the_default(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    from tamtree_nodes.connectors.launch import s3_get_max_bytes

    monkeypatch.setenv("TAMTREE_S3_GET_MAX_BYTES", raw)
    assert s3_get_max_bytes() == 512 * 1024 * 1024


def test_the_s3_nodes_take_either_connection() -> None:
    for node in (S3GetObjectNode, S3PutObjectNode, S3ListObjectsNode):
        declared = {(c.type, c.required) for c in node.manifest.credentials}
        assert declared == {("aws_s3", False), ("aws_role", False)}
        assert "region" in {param.name for param in node.manifest.params}


async def test_s3_get_object_defaults_octet_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeS3Downloader(b"raw", None)  # no ContentType from S3
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client", lambda service, **kwargs: fake
    )
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="k")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    outputs = await kit.run()
    ref = (outputs["main"][0].binary or {})["data"]
    assert ref.mime_type == "application/octet-stream"


class _FakeS3Lister:
    """A lister that pages, because the node under test follows continuation tokens.

    `page_size` splits `contents` the way `list_objects_v2` splits a real bucket
    at 1000 keys, so a test can put the boundary anywhere it likes.
    """

    def __init__(self, contents: list[dict[str, object]], *, page_size: int = 1000) -> None:
        self.contents = contents
        self.page_size = page_size
        self.list_calls: list[dict[str, object]] = []
        self.pages_served = 0

    def get_paginator(self, operation: str) -> "_FakeS3Paginator":
        assert operation == "list_objects_v2"
        return _FakeS3Paginator(self)


class _FakeS3Paginator:
    def __init__(self, lister: _FakeS3Lister) -> None:
        self._lister = lister

    def paginate(self, **kwargs: object) -> Iterator[dict[str, object]]:
        self._lister.list_calls.append(kwargs)
        contents = self._lister.contents
        size = self._lister.page_size
        for start in range(0, max(len(contents), 1), size):
            self._lister.pages_served += 1
            yield {"Contents": contents[start : start + size]}


async def test_s3_list_objects_emits_one_item_per_object(monkeypatch: pytest.MonkeyPatch) -> None:
    modified = datetime.datetime(2026, 7, 19, 12, 0, tzinfo=datetime.UTC)
    fake = _FakeS3Lister(
        [
            {"Key": "p/a.txt", "Size": 3, "ETag": '"e1"', "LastModified": modified},
            {"Key": "p/b.txt", "Size": 5, "ETag": '"e2"', "LastModified": modified},
        ]
    )
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client", lambda service, **kwargs: fake
    )
    kit = (
        NodeTestKit(S3ListObjectsNode())
        .params(bucket="b", prefix="p/", max_keys=10)
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    outputs = await kit.run()

    assert fake.list_calls == [
        {"Bucket": "b", "Prefix": "p/", "PaginationConfig": {"PageSize": 1000}}
    ]
    items = outputs["main"]
    assert [i.json_["key"] for i in items] == ["p/a.txt", "p/b.txt"]
    assert items[0].json_ == {
        "bucket": "b",
        "key": "p/a.txt",
        "size_bytes": 3,
        "etag": '"e1"',
        "last_modified": modified.isoformat(),
    }
    assert_matches_declaration(S3ListObjectsNode, outputs)


def _objects(count: int) -> list[dict[str, object]]:
    modified = datetime.datetime(2026, 7, 19, 12, 0, tzinfo=datetime.UTC)
    return [
        {"Key": f"p/{i:05}.txt", "Size": 1, "ETag": f'"e{i}"', "LastModified": modified}
        for i in range(count)
    ]


async def test_s3_list_objects_pages_past_the_single_page_ceiling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The defect this node shipped with: one `list_objects_v2`, 1000 keys, no word.

    A bucket of 1205 objects listed 1000 of them and reported success, which is
    indistinguishable from a bucket that holds 1000. The count is the assertion —
    that it *ran* proves nothing.
    """
    fake = _FakeS3Lister(_objects(1205), page_size=1000)
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client", lambda service, **kwargs: fake
    )
    kit = (
        NodeTestKit(S3ListObjectsNode())
        .params(bucket="b", prefix="p/", max_keys=5000)
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    outputs = await kit.run()

    assert len(outputs["main"]) == 1205
    assert fake.pages_served == 2


async def test_s3_list_objects_stops_at_max_keys_mid_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`max_keys` is a total across pages now, not a page size — and it stops the
    walk rather than merely trimming the result, so a mistyped prefix over a data
    lake costs one page, not the lake."""
    fake = _FakeS3Lister(_objects(1000), page_size=10)
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client", lambda service, **kwargs: fake
    )
    kit = (
        NodeTestKit(S3ListObjectsNode())
        .params(bucket="b", max_keys=25)
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    outputs = await kit.run()

    assert len(outputs["main"]) == 25
    assert fake.pages_served == 3  # stopped inside the third page, not after the hundredth


async def test_s3_list_objects_clamps_max_keys_to_the_hard_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeS3Lister(_objects(20_000), page_size=1000)
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.boto3.client", lambda service, **kwargs: fake
    )
    kit = (
        NodeTestKit(S3ListObjectsNode())
        .params(bucket="b", max_keys=10_000_000)
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
    )
    outputs = await kit.run()
    assert len(outputs["main"]) == MAX_LIST_OBJECTS


async def test_s3_get_object_rejects_internal_endpoint() -> None:
    kit = (
        NodeTestKit(S3GetObjectNode())
        .params(bucket="b", key="k")
        .credentials(
            {
                "aws_s3": {
                    "access_key_id": "AK",
                    "secret_access_key": "SK",
                    "endpoint_url": "http://169.254.169.254:9000",
                }
            }
        )
        .egress(block_private=True)
    )
    with pytest.raises(EgressPolicyError, match="blocked"):
        await kit.run()


# -- Postgres (psycopg, stubbed) ------------------------------------------


class _FakeColumn:
    def __init__(self, name: str) -> None:
        self.name = name


class _FakeCursor:
    def __init__(self, rows: list[tuple[object, ...]], description: list[_FakeColumn]) -> None:
        self._rows = rows
        self.description = description
        self.executed: list[str] = []

    def __enter__(self) -> "_FakeCursor":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def execute(self, sql: str) -> None:
        self.executed.append(sql)

    def fetchall(self) -> list[tuple[object, ...]]:
        return self._rows


class _FakeConn:
    def __init__(self, cursor: _FakeCursor) -> None:
        self._cursor = cursor
        self.read_only: bool | None = None

    def __enter__(self) -> "_FakeConn":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def cursor(self) -> _FakeCursor:
        return self._cursor


async def test_postgres_query_reads_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    cursor = _FakeCursor(
        rows=[(1, "alice"), (2, "bob")],
        description=[_FakeColumn("id"), _FakeColumn("name")],
    )
    conn = _FakeConn(cursor)
    captured: dict[str, str] = {}

    def fake_connect(conninfo: str) -> _FakeConn:
        captured["conninfo"] = conninfo
        return conn

    monkeypatch.setattr("tamtree_nodes.connectors.launch.psycopg.connect", fake_connect)
    kit = (
        NodeTestKit(PostgresQueryNode())
        .params(query="SELECT id, name FROM users")
        .credentials(
            {
                "postgres": {
                    "host": "127.0.0.1",
                    "port": "5432",
                    "database": "app",
                    "username": "u",
                    "password": "p",
                }
            }
        )
    )
    outputs = await kit.run()

    assert conn.read_only is True  # Fix 1: server-enforced read-only transaction
    assert cursor.executed == ["SELECT id, name FROM users"]
    assert "host=127.0.0.1" in captured["conninfo"]
    assert outputs["main"][0].json_["rows"] == [
        {"id": 1, "name": "alice"},
        {"id": 2, "name": "bob"},
    ]
    assert_matches_declaration(PostgresQueryNode, outputs)


async def test_postgres_query_propagates_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class _RaisingCursor(_FakeCursor):
        def execute(self, sql: str) -> None:
            raise RuntimeError("syntax error at or near")

    cursor = _RaisingCursor(rows=[], description=[])
    monkeypatch.setattr(
        "tamtree_nodes.connectors.launch.psycopg.connect",
        lambda conninfo: _FakeConn(cursor),
    )
    kit = (
        NodeTestKit(PostgresQueryNode())
        .params(query="SELECT bad")
        .credentials({"postgres": {"host": "127.0.0.1", "port": "5432"}})
    )
    with pytest.raises(RuntimeError, match="syntax error"):
        await kit.run()


# -- egress policy for non-HTTP connectors (SEC-C1/C2) --------------------


async def test_postgres_query_rejects_internal_host() -> None:
    kit = (
        NodeTestKit(PostgresQueryNode())
        .params(query="SELECT 1")
        .credentials(
            {
                "postgres": {
                    "host": "169.254.169.254",
                    "port": "5432",
                    "database": "db",
                    "username": "u",
                    "password": "p",
                }
            }
        )
        .egress(block_private=True)
    )
    with pytest.raises(EgressPolicyError, match="blocked"):
        await kit.run()


async def test_s3_put_object_rejects_internal_endpoint() -> None:
    kit = (
        NodeTestKit(S3PutObjectNode())
        .params(bucket="b", key="k", body="x")
        .credentials(
            {
                "aws_s3": {
                    "access_key_id": "a",
                    "secret_access_key": "s",
                    "endpoint_url": "http://169.254.169.254:9000",
                }
            }
        )
        .egress(block_private=True)
    )
    with pytest.raises(EgressPolicyError, match="blocked"):
        await kit.run()


# -- C2: the engine's S3 source reader -----------------------------------------


def _s3_source(**overrides: object) -> Any:
    from tamtree_plugin_sdk import S3Source

    return S3Source.model_validate(
        {
            "kind": "s3",
            "bucket": "renders",
            "key": "jobs/1/out.mp4",
            "region": "ap-southeast-2",
            "credential_id": "cred-1",
            "credential_type": "aws_role",
            **overrides,
        }
    )


async def test_the_s3_source_reader_reads_the_version_with_assumed_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_nodes.connectors.launch import read_s3_source

    asked = _assumed(monkeypatch)
    fake = _FakeS3Downloader(b"mp4", "video/mp4")
    created = _capture_client(monkeypatch, fake)
    data = await read_s3_source(
        _s3_source(version_id="v2"), dict(_ROLE), max_bytes=100, session_name="tamtree-run-1"
    )
    assert data == b"mp4"
    assert fake.get_calls == [{"Bucket": "renders", "Key": "jobs/1/out.mp4", "VersionId": "v2"}]
    assert created["region_name"] == "ap-southeast-2"
    assert asked[0]["purpose"] == "storage" and asked[0]["session_name"] == "tamtree-run-1"


async def test_the_s3_source_reader_refuses_a_custom_endpoint_and_a_bad_region(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_nodes.connectors.launch import read_s3_source
    from tamtree_plugin_sdk import NodeConfigurationError

    _assumed(monkeypatch)
    created = _capture_client(monkeypatch, _FakeS3Downloader(b"x", None))
    with pytest.raises(NodeConfigurationError, match="custom S3 endpoint"):
        await read_s3_source(
            _s3_source(credential_type="aws_s3"),
            {"access_key_id": "AK", "secret_access_key": "SK", "endpoint_url": "https://m"},
            max_bytes=100,
            session_name="s",
        )
    with pytest.raises(NodeConfigurationError, match="not an AWS region"):
        await read_s3_source(
            _s3_source(region="attacker.example/"), dict(_ROLE), max_bytes=100, session_name="s"
        )
    assert created == {}


async def test_the_s3_source_reader_names_its_own_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    from tamtree_nodes.connectors.launch import read_s3_source
    from tamtree_plugin_sdk import NodeConfigurationError

    _assumed(monkeypatch)
    fake = _SizedDownloader(b"x" * 11, stated=11)
    _capture_client(monkeypatch, fake)
    with pytest.raises(NodeConfigurationError, match="TAMTREE_EXTERNAL_BINARY_MAX_BYTES"):
        await read_s3_source(_s3_source(), dict(_ROLE), max_bytes=10, session_name="s")
    assert fake.body.reads == []


# -- C4: signing a link for an S3 source ---------------------------------------


class _FakeSigner:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def generate_presigned_url(self, operation: str, **kwargs: object) -> str:
        self.calls.append({"operation": operation, **kwargs})
        return "https://renders.s3.amazonaws.com/jobs/1/out.mp4?X-Amz-Signature=x"


async def test_a_role_link_is_signed_from_a_fresh_session_as_long_as_the_link(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_nodes.connectors.launch import sign_s3_source

    asked = _assumed(monkeypatch)
    fake = _FakeSigner()
    _capture_client(monkeypatch, fake)
    url = await sign_s3_source(_s3_source(), dict(_ROLE), expires_s=1800, session_name="s")
    assert url.endswith("X-Amz-Signature=x")
    assert asked[0]["duration_s"] == 1800
    assert fake.calls == [
        {
            "operation": "get_object",
            "Params": {"Bucket": "renders", "Key": "jobs/1/out.mp4"},
            "ExpiresIn": 1800,
        }
    ]


async def test_a_role_link_longer_than_an_hour_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from tamtree_nodes.connectors.launch import sign_s3_source
    from tamtree_plugin_sdk import NodeConfigurationError

    asked = _assumed(monkeypatch)
    with pytest.raises(NodeConfigurationError, match="at most 60 minutes"):
        await sign_s3_source(_s3_source(), dict(_ROLE), expires_s=3601, session_name="s")
    assert asked == []


async def test_a_keys_link_may_last_a_week_and_uses_no_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_nodes.connectors.launch import sign_s3_source

    asked = _assumed(monkeypatch)
    fake = _FakeSigner()
    created = _capture_client(monkeypatch, fake)
    await sign_s3_source(
        _s3_source(credential_type=None, region=None),
        {"access_key_id": "AK", "secret_access_key": "SK", "region": "eu-west-1"},
        expires_s=7 * 24 * 3600,
        session_name="s",
    )
    assert asked == []
    assert created["region_name"] == "eu-west-1"


# -- B1/B2: S3 — Create signed URL ----------------------------------------------


async def test_a_download_link_is_signed_with_a_fresh_role_session(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from tamtree_nodes.connectors.launch import S3CreateSignedUrlNode

    asked = _assumed(monkeypatch)
    fake = _FakeSigner()
    _capture_client(monkeypatch, fake)
    outputs = await (
        NodeTestKit(S3CreateSignedUrlNode())
        .params(bucket="renders", key="jobs/1/out.mp4", valid_for=14)
        .credentials({"aws_role": dict(_ROLE)})
        .run()
    )
    out = outputs["main"][0].json_
    assert out["method"] == "GET" and out["bucket"] == "renders"
    assert out["url"].endswith("X-Amz-Signature=x")
    # 14 minutes of link from a 14-minute session, never the cached one.
    assert asked[0]["duration_s"] == 14 * 60
    assert fake.calls[0]["ExpiresIn"] == 14 * 60
    assert_matches_declaration(S3CreateSignedUrlNode, outputs)
    # B2: a link is a capability; it never reaches a log.
    assert "X-Amz-Signature" not in caplog.text


async def test_an_upload_link_signs_put_with_the_content_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_nodes.connectors.launch import S3CreateSignedUrlNode

    _assumed(monkeypatch)
    fake = _FakeSigner()
    _capture_client(monkeypatch, fake)
    outputs = await (
        NodeTestKit(S3CreateSignedUrlNode())
        .params(bucket="b", key="in/x.mp4", allow="upload", content_type="video/mp4")
        .credentials({"aws_s3": {"access_key_id": "AK", "secret_access_key": "SK"}})
        .run()
    )
    assert outputs["main"][0].json_["method"] == "PUT"
    assert fake.calls[0]["operation"] == "put_object"
    assert fake.calls[0]["Params"] == {"Bucket": "b", "Key": "in/x.mp4", "ContentType": "video/mp4"}


async def test_a_role_refuses_a_link_longer_than_an_hour(monkeypatch: pytest.MonkeyPatch) -> None:
    from tamtree_nodes.connectors.launch import S3CreateSignedUrlNode
    from tamtree_plugin_sdk import NodeConfigurationError

    asked = _assumed(monkeypatch)
    kit = (
        NodeTestKit(S3CreateSignedUrlNode())
        .params(bucket="b", key="k", valid_for=61)
        .credentials({"aws_role": dict(_ROLE)})
    )
    with pytest.raises(NodeConfigurationError, match="at most 60 minutes"):
        await kit.run()
    assert asked == []


async def test_an_s3_attachment_is_signed_from_its_own_connection() -> None:
    from tamtree_nodes.connectors.launch import S3CreateSignedUrlNode

    ref = BinaryRef(
        id="b1",
        file_name="out.mp4",
        mime_type="video/mp4",
        size_bytes=1,
        storage_key="ws/ws_test/runs/r/binary/b1",
        source=_s3_source(),
        source_sig="sig",
    )
    item = Item.model_validate({"json": {}, "binary": {"mp4": ref}})
    outputs = await (
        NodeTestKit(S3CreateSignedUrlNode())
        .inputs("main", [item])
        .params(binary_property="mp4", valid_for=10)
        .run()
    )
    out = outputs["main"][0].json_
    assert out["url"] == "https://renders.s3.test/jobs/1/out.mp4?expires=600"
    assert (out["bucket"], out["key"]) == ("renders", "jobs/1/out.mp4")


# -- Step Workbench 1.4/1.5: Sent records and dry runs --------------------------


async def test_slack_reports_what_it_sent() -> None:
    kit = (
        NodeTestKit(SlackPostMessageNode())
        .params(channel="#general", text="Hello")
        .credentials({"slack_api": {"token": "xoxb-test"}})
        .responses([httpx.Response(200, json={"ok": True})])
    )
    await kit.run()
    assert kit.sent is not None
    assert kit.sent["kind"] == "http"
    assert kit.sent["url"] == "https://slack.com/api/chat.postMessage"
    assert kit.sent["body"] == {"channel": "#general", "text": "Hello"}
    # The node reports what it sent unedited; the engine redacts it.
    assert kit.sent["headers"]["authorization"] == "Bearer xoxb-test"


async def test_slack_dry_run_sends_nothing() -> None:
    kit = (
        NodeTestKit(SlackPostMessageNode())
        .params(channel="#general", text="Hello")
        .credentials({"slack_api": {"token": "xoxb-test"}})
        .responses([])
        .dry_run()
    )
    outputs = await kit.run()
    assert kit.requests == []
    assert outputs["main"][0].json_ == {"status": "dry_run", "headers": {}, "body": None}
    assert kit.sent is not None and kit.sent["body"]["text"] == "Hello"


async def test_gmail_dry_run_reports_the_email_and_sends_nothing() -> None:
    kit = (
        NodeTestKit(GmailSendNode())
        .params(to="alice@example.com", subject="Hi", body="Hello there")
        .credentials({"google_api": {"access_token": "ya29.test"}})
        .responses([])
        .dry_run()
    )
    outputs = await kit.run()
    assert kit.requests == []
    assert outputs["main"][0].json_["status"] == "dry_run"
    assert kit.sent == {
        "kind": "email",
        "to": "alice@example.com",
        "subject": "Hi",
        "body": "Hello there\n",
    }


def test_send_connectors_declare_their_side_effects() -> None:
    for node in (SlackPostMessageNode, GmailSendNode):
        assert node.manifest.side_effecting and node.manifest.supports_dry_run
