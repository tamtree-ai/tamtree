"""`tiktok.upload_to_inbox` and the `tiktok_oauth` credential type. HTTP is in-process."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from tamtree_plugin_sdk import (
    BinaryRef,
    Item,
    Node,
    NodeConfigurationError,
    StepExecutionError,
)
from tamtree_plugin_sdk.testing import FakeExecutionContext, NodeContract, NodeTestKit
from tamtree_plugin_sdk.testing.node_test_kit import FakeContext

import tamtree_social_publish.tiktok as tiktok
from tamtree_social_publish import TIKTOK_CREDENTIAL_TYPE, TikTokUploadToInboxNode
from tamtree_social_publish.tiktok import chunk_plan

API = "https://open.tiktokapis.com/v2"
UPLOAD_URL = "https://open-upload.tiktokapis.com/video/?upload_id=1"
VIDEO = b"0123456789"
CREDENTIAL = {"tiktok_oauth": {"access_token": "act.token", "client_id": "key"}}
MB = 1024 * 1024


def _item(key: str = "b1", mime: str = "video/mp4") -> Item:
    ref = BinaryRef(
        id=key,
        file_name="clip.mp4",
        mime_type=mime,
        size_bytes=len(VIDEO),
        storage_key=f"ws/ws_test/binary/{key}",
    )
    return Item.model_validate({"json": {}, "binary": {"media": ref}})


def _ok(**data: Any) -> httpx.Response:
    return httpx.Response(200, json={"data": data, "error": {"code": "ok", "message": ""}})


def _err(status: int, code: str) -> httpx.Response:
    return httpx.Response(status, json={"data": {}, "error": {"code": code, "message": code}})


def _init() -> httpx.Response:
    return _ok(publish_id="p1", upload_url=UPLOAD_URL)


class _SeededKit(NodeTestKit):
    def __init__(self, items: list[Item]) -> None:
        super().__init__(TikTokUploadToInboxNode())
        self._items = items
        self.inputs("main", items).credentials(CREDENTIAL)

    def context(self) -> FakeContext:
        ctx = super().context()
        for item in self._items:
            for ref in (item.binary or {}).values():
                ctx._binaries[ref.storage_key] = VIDEO
        return ctx


def _kit(responses: list[httpx.Response], items: list[Item] | None = None) -> _SeededKit:
    kit = _SeededKit(items or [_item()])
    kit.responses(responses)
    return kit


_ALL = [_init(), httpx.Response(201), _ok(status="SEND_TO_USER_INBOX")]


@pytest.fixture(autouse=True)
def _no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tiktok, "_CHUNK_RETRY_DELAYS_S", (0.0, 0.0, 0.0))


# -- credential type -----------------------------------------------------------


def test_credential_type_sends_client_key_with_comma_scopes() -> None:
    fields = {f.name: f for f in TIKTOK_CREDENTIAL_TYPE.fields}
    assert TIKTOK_CREDENTIAL_TYPE.auth_kind == "oauth2"
    assert TIKTOK_CREDENTIAL_TYPE.client_id_param == "client_key"
    assert fields["scopes"].default == "user.info.basic,video.upload"
    assert fields["client_secret"].secret is True
    for name in ("authorize_url", "token_url", "scopes"):
        assert fields[name].required is False  # blanks fall through to the default


# -- chunk plan ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("size", "plan"),
    [
        (1, (1, 1)),
        (5 * MB - 1, (5 * MB - 1, 1)),  # under 5 MB: one chunk, as TikTok requires
        (64 * MB, (64 * MB, 1)),
        (64 * MB + 1, (10 * MB, 6)),  # last chunk 14 MB + 1 byte
        (4 * 1024 * MB, (10 * MB, 409)),
    ],
)
def test_chunk_plan_follows_tiktoks_rules(size: int, plan: tuple[int, int]) -> None:
    assert chunk_plan(size) == plan
    chunk, count = plan
    ranges = tiktok._ranges(size, chunk, count)
    assert ranges[0][0] == 0 and ranges[-1][1] == size - 1
    assert ranges[-1][1] - ranges[-1][0] + 1 <= 128 * MB
    assert count <= 1000


@pytest.mark.parametrize(("size", "message"), [(0, "empty"), (4 * 1024 * MB + 1, "4 GB")])
def test_chunk_plan_refuses_what_tiktok_will_not_take(size: int, message: str) -> None:
    with pytest.raises(NodeConfigurationError, match=message):
        chunk_plan(size)


# -- SDK conformance -----------------------------------------------------------


class TestTikTokContract(NodeContract):
    def make_node(self) -> Node:
        return TikTokUploadToInboxNode()

    def make_context(self) -> FakeExecutionContext:
        return _kit(list(_ALL)).context()

    def make_suspending_kit(self, kind: Any) -> NodeTestKit | None:
        return _kit(list(_ALL)) if kind == "poll" else None

    async def test_execute_returns_declared_ports(self) -> None:
        pytest.skip("execute always suspends; the poll path is covered by the suspension test")


# -- upload --------------------------------------------------------------------


async def test_uploads_in_one_chunk_and_waits_for_the_inbox() -> None:
    kit = _kit(list(_ALL))
    suspended = await kit.run_until_suspended()

    init = kit.assert_request(
        0,
        method="POST",
        url=f"{API}/post/publish/inbox/video/init/",
        headers={"Authorization": "Bearer act.token"},
    )
    assert json.loads(init.content) == {
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": len(VIDEO),
            "chunk_size": len(VIDEO),
            "total_chunk_count": 1,
        }
    }
    put = kit.assert_request(
        1,
        method="PUT",
        headers={"Content-Type": "video/mp4", "Content-Range": f"bytes 0-9/{len(VIDEO)}"},
    )
    assert str(put.url) == UPLOAD_URL
    assert put.content == VIDEO
    assert "act.token" not in json.dumps(suspended.state)

    outcome = await kit.state(suspended.state).poll()
    assert outcome.done and outcome.output is not None
    out = outcome.output["main"][0].json_
    assert (out["platform"], out["remote_id"], out["status"]) == ("tiktok", "p1", "inbox")
    status = kit.assert_request(2, method="POST", url=f"{API}/post/publish/status/fetch/")
    assert json.loads(status.content) == {"publish_id": "p1"}


async def test_uploads_in_several_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tiktok, "_SINGLE_CHUNK_MAX", 4)
    monkeypatch.setattr(tiktok, "_CHUNK", 4)
    kit = _kit([_init(), httpx.Response(206), httpx.Response(201)])
    await kit.run_until_suspended()

    assert json.loads(kit.requests[0].content)["source_info"]["total_chunk_count"] == 2
    first = kit.assert_request(1, headers={"Content-Range": "bytes 0-3/10"})
    last = kit.assert_request(2, headers={"Content-Range": "bytes 4-9/10"})
    assert first.content + last.content == VIDEO


async def test_a_failed_chunk_is_resent() -> None:
    kit = _kit([_init(), httpx.Response(503), httpx.Response(201)])
    await kit.run_until_suspended()
    assert kit.requests[1].content == kit.requests[2].content == VIDEO


async def test_a_chunk_that_never_lands_is_retryable_when_nothing_else_was_sent() -> None:
    kit = _kit([_init(), *[httpx.Response(503)] * 4])
    with pytest.raises(StepExecutionError, match="did not accept bytes"):
        await kit.run()


async def test_a_later_failure_after_a_delivered_video_is_not_retryable() -> None:
    kit = _kit(
        [_init(), httpx.Response(201), _err(429, "rate_limit_exceeded")],
        items=[_item("b1"), _item("b2")],
    )
    with pytest.raises(NodeConfigurationError, match="1 earlier video"):
        await kit.run()


@pytest.mark.parametrize(
    ("response", "error", "message"),
    [
        (_err(403, "spam_risk_too_many_pending_share"), NodeConfigurationError, "5 videos"),
        (_err(401, "access_token_invalid"), NodeConfigurationError, "Reconnect"),
        (_err(401, "scope_not_authorized"), NodeConfigurationError, "video.upload"),
        (_err(403, "spam_risk_user_banned_from_posting"), NodeConfigurationError, "restricted"),
        (_err(400, "invalid_param"), NodeConfigurationError, "invalid_param"),
        (_err(429, "rate_limit_exceeded"), StepExecutionError, "429"),
        (httpx.Response(502), StepExecutionError, "502"),
    ],
)
async def test_maps_init_refusals_by_whose_problem_they_are(
    response: httpx.Response, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        await _kit([response]).run()


async def test_a_refused_token_is_refreshed_and_the_init_retried() -> None:
    kit = _kit([_err(401, "access_token_invalid"), _init(), httpx.Response(201)])
    kit.refreshed_credentials({"tiktok_oauth": {"access_token": "act.fresh"}})
    await kit.run_until_suspended()

    kit.assert_request(0, headers={"Authorization": "Bearer act.token"})
    kit.assert_request(1, headers={"Authorization": "Bearer act.fresh"})


async def test_a_missing_scope_is_not_refreshed() -> None:
    # One response only: a refresh-and-retry would ask for a second.
    kit = _kit([_err(401, "scope_not_authorized")])
    kit.refreshed_credentials({"tiktok_oauth": {"access_token": "act.fresh"}})
    with pytest.raises(NodeConfigurationError, match="video.upload"):
        await kit.run()


async def test_refuses_an_unconnected_credential() -> None:
    kit = _kit([])
    kit.credentials({"tiktok_oauth": {"client_id": "key"}})
    with pytest.raises(NodeConfigurationError, match="not connected"):
        await kit.run()


async def test_refuses_a_format_tiktok_does_not_take() -> None:
    kit = _kit([], items=[_item(mime="video/x-matroska")])
    with pytest.raises(NodeConfigurationError, match="MP4, MOV or WebM"):
        await kit.run()
    assert kit.requests == []


# -- poll ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "done"),
    [("PROCESSING_UPLOAD", False), ("SEND_TO_USER_INBOX", True), ("PUBLISH_COMPLETE", True)],
)
async def test_poll_waits_for_the_inbox(status: str, done: bool) -> None:
    kit = _kit([_ok(status=status)])
    kit.state({"uploads": [{"publish_id": "p1", "size_bytes": 10}]})
    assert (await kit.poll()).done is done


async def test_poll_reports_why_tiktok_failed_it() -> None:
    kit = _kit([_ok(status="FAILED", fail_reason="frame_rate_check_failed")])
    kit.state({"uploads": [{"publish_id": "p1", "size_bytes": 10}]})
    with pytest.raises(NodeConfigurationError, match="frame_rate_check_failed"):
        await kit.poll()
