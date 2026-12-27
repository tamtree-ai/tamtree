"""`facebook.upload_reel`, `instagram.upload_reel`, `instagram.publish_reel` and the
`meta_system_user` credential type.

HTTP is in-process (canned responses, plus `_Scripted` for a dropped connection).
Every step starts with the Page lookup that swaps the System User token for the
Page token, so most scripts open with `_page()`.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, quote

import httpx
import pytest
from tamtree_plugin_sdk import (
    BinaryRef,
    EnvelopeBinary,
    Item,
    Node,
    NodeConfigurationError,
    StepExecutionError,
    StepSuspended,
    UrlSource,
)
from tamtree_plugin_sdk.testing import FakeExecutionContext, NodeContract, NodeTestKit
from tamtree_plugin_sdk.testing.node_test_kit import FakeContext

import tamtree_social_publish._meta as meta
import tamtree_social_publish.instagram as instagram
from tamtree_social_publish import (
    META_CREDENTIAL_TYPE,
    FacebookUploadReelNode,
    InstagramPublishReelNode,
    InstagramUploadReelNode,
)

GRAPH = "https://graph.facebook.com/v25.0"
VIDEO = b"0123456789"
CREDENTIAL = {"meta_system_user": {"token": "SYSTEM", "page_id": "P1"}}


def _ref(key: str = "b1") -> BinaryRef:
    return BinaryRef(
        id=key,
        file_name="clip.mp4",
        mime_type="video/mp4",
        size_bytes=len(VIDEO),
        storage_key=f"ws/ws_test/binary/{key}",
    )


def _item(key: str = "b1") -> Item:
    return Item.model_validate({"json": {}, "binary": {"media": _ref(key)}})


def _seed(ctx: FakeExecutionContext, items: list[Item]) -> FakeExecutionContext:
    for item in items:
        for ref in (item.binary or {}).values():
            ctx._binaries[ref.storage_key] = VIDEO
    return ctx


def _page(ig: str | None = "IG1") -> httpx.Response:
    body: dict[str, Any] = {"id": "P1", "access_token": "PAGE"}
    if ig:
        body["instagram_business_account"] = {"id": ig}
    return httpx.Response(200, json=body)


def _ok(**body: Any) -> httpx.Response:
    return httpx.Response(200, json=body or {"success": True})


def _meta_error(status: int, code: int, message: str = "nope") -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": message}})


def _form(request: httpx.Request) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(request.content.decode()).items()}


class _SeededKit(NodeTestKit):
    """A kit whose every context carries the input videos' bytes."""

    def __init__(self, node: Node, items: list[Item]) -> None:
        super().__init__(node)
        self._items = items
        self.inputs("main", items).credentials(CREDENTIAL)

    def context(self) -> FakeContext:
        ctx = super().context()
        _seed(ctx, self._items)
        return ctx


def _kit(
    node: Node, responses: list[httpx.Response], *, items: list[Item] | None = None, **params: Any
) -> _SeededKit:
    kit = _SeededKit(node, items or [_item()])
    kit.params(**params).responses(responses)
    return kit


async def _suspend(kit: NodeTestKit) -> StepSuspended:
    return await kit.run_until_suspended()


@pytest.fixture(autouse=True)
def _no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(meta, "_UPLOAD_RETRY_DELAYS_S", (0.0, 0.0))
    monkeypatch.setattr(instagram, "_REUPLOAD_DELAYS_S", (0.0,))


def test_credential_type_is_a_bearer_token_with_a_page() -> None:
    fields = {f.name: f for f in META_CREDENTIAL_TYPE.fields}
    assert META_CREDENTIAL_TYPE.type == "meta_system_user"
    assert META_CREDENTIAL_TYPE.auth_kind == "bearer"
    assert fields["token"].secret is True  # the core's Test button sends `token`
    assert fields["page_id"].required is True
    assert fields["ig_user_id"].required is False


# -- SDK conformance -----------------------------------------------------------

_FB_ALL = [
    _page(),
    _ok(video_id="v1"),
    _ok(),
    _ok(),  # execute: page, start, bytes, finish
    _page(),
    _ok(status={"video_status": "ready"}),  # poll
]
_IG_UPLOAD_ALL = [
    _page(),
    _ok(id="c1"),
    _ok(),  # execute: page, container, bytes
    _page(),
    _ok(status_code="FINISHED"),  # poll
]


class TestFacebookContract(NodeContract):
    def make_node(self) -> Node:
        return FacebookUploadReelNode()

    def make_context(self) -> FakeExecutionContext:
        return _kit(FacebookUploadReelNode(), list(_FB_ALL)).context()

    def make_suspending_kit(self, kind: Any) -> NodeTestKit | None:
        return _kit(FacebookUploadReelNode(), list(_FB_ALL)) if kind == "poll" else None

    async def test_execute_returns_declared_ports(self) -> None:
        pytest.skip("execute always suspends; the poll path is covered by the suspension test")


class TestInstagramUploadContract(NodeContract):
    def make_node(self) -> Node:
        return InstagramUploadReelNode()

    def make_context(self) -> FakeExecutionContext:
        return _kit(InstagramUploadReelNode(), list(_IG_UPLOAD_ALL)).context()

    def make_suspending_kit(self, kind: Any) -> NodeTestKit | None:
        return _kit(InstagramUploadReelNode(), list(_IG_UPLOAD_ALL)) if kind == "poll" else None

    async def test_execute_returns_declared_ports(self) -> None:
        pytest.skip("execute always suspends; the poll path is covered by the suspension test")


class TestInstagramPublishContract(NodeContract):
    def make_node(self) -> Node:
        return InstagramPublishReelNode()

    def make_context(self) -> FakeExecutionContext:
        responses = [_page(), _ok(data=[]), _ok(id="m1"), _ok(permalink="https://ig/p")]
        return _kit(InstagramPublishReelNode(), responses, container_id="c1").context()


# -- Facebook ------------------------------------------------------------------


async def test_facebook_uploads_finishes_as_draft_and_waits_for_processing() -> None:
    kit = _kit(FacebookUploadReelNode(), list(_FB_ALL), description="Pasta #quick", title="T")
    suspended = await _suspend(kit)

    page = kit.assert_request(
        0, method="GET", url=f"{GRAPH}/P1", headers={"Authorization": "OAuth SYSTEM"}
    )
    assert page.url.params["fields"] == "access_token,instagram_business_account"
    start = kit.assert_request(
        1, method="POST", url=f"{GRAPH}/P1/video_reels", headers={"Authorization": "OAuth PAGE"}
    )
    assert _form(start) == {"upload_phase": "start"}
    upload = kit.assert_request(
        2,
        method="POST",
        url="https://rupload.facebook.com/video-upload/v25.0/v1",
        headers={"Authorization": "OAuth PAGE", "offset": "0", "file_size": str(len(VIDEO))},
    )
    assert upload.content == VIDEO
    assert _form(kit.requests[3]) == {
        "upload_phase": "finish",
        "video_id": "v1",
        "video_state": "DRAFT",
        "description": "Pasta #quick",
        "title": "T",
    }
    assert "PAGE" not in str(suspended.state)  # no token in persisted state

    outcome = await kit.state(suspended.state).poll()
    assert outcome.done and outcome.output is not None
    out = outcome.output["main"][0].json_
    assert out["platform"] == "facebook"
    assert out["remote_id"] == "v1"
    assert out["status"] == "draft"
    assert "Business Suite" in out["finish_hint"]


async def test_facebook_poll_waits_while_processing_and_fails_on_error() -> None:
    state = {
        "page_id": "P1",
        "videos": [
            {"video_id": "v1", "state": "draft", "title": "", "caption": "", "size_bytes": 10}
        ],
    }
    waiting = _kit(
        FacebookUploadReelNode(),
        [
            _page(),
            _ok(
                status={"video_status": "processing", "processing_phase": {"status": "in_progress"}}
            ),
        ],
    ).state(state)
    assert (await waiting.poll()).done is False

    failed = _kit(
        FacebookUploadReelNode(),
        [
            _page(),
            _ok(
                status={
                    "video_status": "error",
                    "processing_phase": {"status": "error", "error": {"message": "too long"}},
                }
            ),
        ],
    ).state(state)
    with pytest.raises(NodeConfigurationError, match="too long"):
        await failed.poll()


async def test_facebook_schedules_in_unix_seconds() -> None:
    kit = _kit(
        FacebookUploadReelNode(),
        list(_FB_ALL),
        video_state="SCHEDULED",
        scheduled_publish_time="2026-10-10T00:00:00Z",
    )
    suspended = await _suspend(kit)
    assert _form(kit.requests[3])["scheduled_publish_time"] == "1791590400"
    assert suspended.state["videos"][0]["state"] == "scheduled"


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({"video_state": "SCHEDULED"}, "needs 'scheduled_publish_time'"),
        ({"scheduled_publish_time": "2026-10-10T00:00:00Z"}, "only applies"),
        (
            {"video_state": "SCHEDULED", "scheduled_publish_time": "2026-10-10T00:00"},
            "no time zone",
        ),
        ({"video_state": "LIVE"}, "DRAFT, PUBLISHED or SCHEDULED"),
    ],
)
async def test_facebook_refuses_bad_settings(params: dict[str, Any], message: str) -> None:
    kit = _kit(FacebookUploadReelNode(), [_page()], **params)
    with pytest.raises(NodeConfigurationError, match=message):
        await kit.run()


async def test_a_rejected_token_says_to_regenerate_it() -> None:
    kit = _kit(FacebookUploadReelNode(), [_meta_error(400, 190, "Session expired")])
    with pytest.raises(NodeConfigurationError, match="new System User token"):
        await kit.run()


async def test_a_missing_permission_is_named() -> None:
    kit = _kit(FacebookUploadReelNode(), [_page(), _meta_error(403, 200, "pages_manage_posts")])
    with pytest.raises(NodeConfigurationError, match="lacks a permission"):
        await kit.run()


async def test_facebook_upload_is_resent_then_reported_as_nothing_published() -> None:
    kit = _kit(
        FacebookUploadReelNode(),
        [
            _page(),
            _ok(video_id="v1"),
            httpx.Response(503),
            httpx.Response(503),
            httpx.Response(503),
        ],
    )
    with pytest.raises(StepExecutionError, match="Nothing was published"):
        await kit.run()
    assert len(kit.requests) == 5  # three upload attempts, no finish


async def test_facebook_finish_is_never_retryable() -> None:
    kit = _kit(
        FacebookUploadReelNode(),
        [
            _page(),
            _ok(video_id="v1"),
            _ok(),
            _meta_error(500, 2, "unknown"),
        ],
    )
    with pytest.raises(NodeConfigurationError, match="may already have taken effect"):
        await kit.run()


async def test_a_later_failure_after_a_finished_video_is_not_retryable() -> None:
    items = [_item("b1"), _item("b2")]
    kit = _kit(
        FacebookUploadReelNode(),
        [
            _page(),
            _ok(video_id="v1"),
            _ok(),
            _ok(),  # first video finished
            _meta_error(503, 2, "down"),  # second video's start fails
        ],
        items=items,
    )
    with pytest.raises(NodeConfigurationError, match="1 earlier video"):
        await kit.run()


# -- Instagram upload ----------------------------------------------------------


async def test_instagram_upload_sends_bytes_and_waits_until_finished() -> None:
    kit = _kit(InstagramUploadReelNode(), list(_IG_UPLOAD_ALL), caption="Hi #reels")
    suspended = await _suspend(kit)

    container = kit.assert_request(
        1, method="POST", url=f"{GRAPH}/IG1/media", headers={"Authorization": "OAuth PAGE"}
    )
    assert _form(container) == {
        "media_type": "REELS",
        "upload_type": "resumable",
        "share_to_feed": "true",
        "caption": "Hi #reels",
    }
    upload = kit.assert_request(
        2,
        method="POST",
        url="https://rupload.facebook.com/ig-api-upload/v25.0/c1",
        headers={"offset": "0", "file_size": str(len(VIDEO))},
    )
    assert upload.content == VIDEO

    outcome = await kit.state(suspended.state).poll()
    assert outcome.done and outcome.output is not None
    out = outcome.output["main"][0].json_
    assert (out["platform"], out["remote_id"], out["status"]) == ("instagram", "c1", "ready")


@pytest.mark.parametrize(("code", "done"), [("IN_PROGRESS", False), ("FINISHED", True)])
async def test_instagram_poll_waits_for_finished(code: str, done: bool) -> None:
    kit = _kit(InstagramUploadReelNode(), [_page(), _ok(status_code=code)])
    kit.state({"containers": [{"container_id": "c1", "caption": "", "size_bytes": 10}]})
    assert (await kit.poll()).done is done


async def test_instagram_poll_reports_a_rejected_video() -> None:
    kit = _kit(InstagramUploadReelNode(), [_page(), _ok(status_code="ERROR", status="bad codec")])
    kit.state({"containers": [{"container_id": "c1", "caption": "", "size_bytes": 10}]})
    with pytest.raises(NodeConfigurationError, match="bad codec"):
        await kit.poll()


def _not_processed() -> httpx.Response:
    info = {
        "retriable": False,
        "type": "ProcessingFailedError",
        "message": "Request processing failed",
    }
    return httpx.Response(400, json={"debug_info": info})


async def test_instagram_hands_meta_a_link_when_it_gives_up_on_the_bytes() -> None:
    kit = _kit(
        InstagramUploadReelNode(),
        [_page(), _ok(id="c1"), _not_processed(), _ok(id="c2")],
        caption="Hi",
    )
    suspended = await _suspend(kit)
    assert _form(kit.requests[3]) == {
        "media_type": "REELS",
        "share_to_feed": "true",
        "caption": "Hi",
        "video_url": "https://binaries.test/ws/ws_test/binary/b1?expires=3600",
    }
    assert [c["container_id"] for c in suspended.state["containers"]] == ["c2"]


@pytest.mark.parametrize("link", [None, "http://minio:9000/clip"])
async def test_instagram_resends_to_a_new_container_without_a_public_link(
    monkeypatch: pytest.MonkeyPatch, link: str | None
) -> None:
    async def binary_url(self: Any, ref: BinaryRef, *, expires_s: int = 900) -> EnvelopeBinary:
        if link is None:
            raise NodeConfigurationError("files are on local disk")
        return EnvelopeBinary(url=link)

    monkeypatch.setattr(FakeExecutionContext, "binary_url", binary_url)
    kit = _kit(
        InstagramUploadReelNode(),
        [_page(), _ok(id="c1"), _not_processed(), _ok(id="c2"), _ok()],
    )
    suspended = await _suspend(kit)
    assert kit.requests[4].url.path.endswith("/c2")
    assert [c["container_id"] for c in suspended.state["containers"]] == ["c2"]

    refused = [r for n in range(2) for r in (_ok(id=f"c{n}"), _not_processed())]
    kit = _kit(InstagramUploadReelNode(), [_page(), *refused])
    with pytest.raises(StepExecutionError, match="nothing was published"):
        await kit.run()


async def test_instagram_never_passes_on_another_services_link() -> None:
    ref = _ref().model_copy(
        update={"source": UrlSource(kind="url", url="https://files.example/v?token=t")}
    )
    kit = _kit(
        InstagramUploadReelNode(),
        [_page(), _ok(id="c1"), _not_processed(), _ok(id="c2"), _ok()],
        items=[Item.model_validate({"json": {}, "binary": {"media": ref}})],
    )
    await _suspend(kit)
    assert _form(kit.requests[3])["upload_type"] == "resumable"
    assert all(b"files.example" not in r.content for r in kit.requests)


_SIGNED = "https://bucket.s3.amazonaws.com/ws/v.bin?X-Amz-Credential=AK&X-Amz-Signature=SECRET"


@pytest.mark.parametrize(
    "quoted",
    [
        _SIGNED,
        _SIGNED.replace("/", "\\/"),
        quote(_SIGNED, safe=""),
        _SIGNED.removeprefix("https://"),
    ],
)
async def test_a_signed_link_never_reaches_the_error(quoted: str) -> None:
    kit = _kit(
        InstagramUploadReelNode(),
        [_page(), _ok(id="c1"), _not_processed(), _meta_error(400, 100, f"Cannot fetch {quoted}")],
    )
    with pytest.raises(NodeConfigurationError, match="Cannot fetch") as refused:
        await kit.run()
    assert "SECRET" not in str(refused.value)

    kit = _kit(
        InstagramUploadReelNode(), [_page(), _ok(status_code="ERROR", status=f"Failed: {quoted}")]
    )
    kit.state({"containers": [{"container_id": "c1", "caption": "", "size_bytes": 10}]})
    with pytest.raises(NodeConfigurationError, match="Failed") as failed:
        await kit.poll()
    assert "SECRET" not in str(failed.value)


async def test_instagram_needs_a_linked_account() -> None:
    kit = _kit(InstagramUploadReelNode(), [_page(ig=None)])
    with pytest.raises(NodeConfigurationError, match="No Instagram Professional account"):
        await kit.run()


async def test_instagram_account_on_the_credential_wins() -> None:
    kit = _kit(InstagramUploadReelNode(), list(_IG_UPLOAD_ALL))
    kit.credentials({"meta_system_user": {**CREDENTIAL["meta_system_user"], "ig_user_id": "IG9"}})
    await _suspend(kit)
    kit.assert_request(1, url=f"{GRAPH}/IG9/media")


async def test_instagram_refuses_an_overlong_caption() -> None:
    kit = _kit(InstagramUploadReelNode(), [_page()], caption="x" * 2201)
    with pytest.raises(NodeConfigurationError, match="2200"):
        await kit.run()


# -- Instagram publish ---------------------------------------------------------


async def test_instagram_publish_checks_quota_publishes_and_links() -> None:
    kit = _kit(
        InstagramPublishReelNode(),
        [
            _page(),
            _ok(data=[{"quota_usage": 3, "config": {"quota_total": 100}}]),
            _ok(id="m1"),
            _ok(permalink="https://www.instagram.com/reel/abc/"),
        ],
        container_id="c1",
    )
    out = (await kit.run())["main"][0].json_

    assert _form(kit.assert_request(2, method="POST", url=f"{GRAPH}/IG1/media_publish")) == {
        "creation_id": "c1"
    }
    assert out["remote_id"] == "m1"
    assert out["status"] == "published"
    assert out["url"] == "https://www.instagram.com/reel/abc/"


async def test_instagram_publish_refuses_before_posting_when_quota_is_short() -> None:
    kit = _kit(
        InstagramPublishReelNode(),
        [
            _page(),
            _ok(data=[{"quota_usage": 100, "config": {"quota_total": 100}}]),
        ],
        container_id="c1",
    )
    with pytest.raises(NodeConfigurationError, match="posting limit"):
        await kit.run()
    assert len(kit.requests) == 2  # nothing published


async def test_instagram_publish_goes_ahead_when_the_quota_lookup_fails() -> None:
    kit = _kit(
        InstagramPublishReelNode(),
        [
            _page(),
            httpx.Response(500),
            _ok(id="m1"),
            httpx.Response(500),
        ],
        container_id="c1",
    )
    out = (await kit.run())["main"][0].json_
    assert (out["remote_id"], out["url"]) == ("m1", "")


async def test_instagram_publish_failure_is_never_retryable() -> None:
    kit = _kit(
        InstagramPublishReelNode(), [_page(), _ok(data=[]), httpx.Response(502)], container_id="c1"
    )
    with pytest.raises(NodeConfigurationError, match="may already have taken effect"):
        await kit.run()


async def test_instagram_publish_lost_reply_is_never_retryable() -> None:
    script: list[httpx.Response | Exception] = [_page(), _ok(data=[]), httpx.ReadTimeout("lost")]

    def handle(request: httpx.Request) -> httpx.Response:
        step = script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    ctx = FakeExecutionContext(
        inputs={"main": [Item()]}, params={"container_id": "c1"}, credentials=CREDENTIAL
    )
    ctx.http = lambda: httpx.AsyncClient(transport=httpx.MockTransport(handle))  # type: ignore[method-assign]
    with pytest.raises(NodeConfigurationError, match="connection to Meta dropped"):
        await InstagramPublishReelNode().execute(ctx)


async def test_instagram_publish_needs_a_container() -> None:
    kit = _kit(InstagramPublishReelNode(), [_page()], container_id="")
    with pytest.raises(NodeConfigurationError, match="container id"):
        await kit.run()
