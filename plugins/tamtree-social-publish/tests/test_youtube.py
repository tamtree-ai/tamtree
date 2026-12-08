"""`youtube.upload_video` and the `youtube_oauth` credential type.

HTTP is in-process: `NodeTestKit` replays canned responses for the plain paths,
and `_Scripted` below adds what the kit cannot — a dropped connection — for the
resume paths. Nothing here reaches Google.
"""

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

import tamtree_social_publish.youtube as youtube
from tamtree_social_publish import NODES, YOUTUBE_CREDENTIAL_TYPE, YouTubeUploadVideoNode

SESSION = "https://www.googleapis.com/upload/youtube/v3/videos?upload_id=abc"
VIDEO = b"0123456789"  # ten bytes stand in for an MP4
CREDENTIAL = {"youtube_oauth": {"access_token": "ya29.token", "client_id": "cid"}}


def _ref(name: str = "clip.mp4", mime: str = "video/mp4", key: str = "b1") -> BinaryRef:
    return BinaryRef(
        id=key,
        file_name=name,
        mime_type=mime,
        size_bytes=len(VIDEO),
        storage_key=f"ws/ws_test/binary/{key}",
    )


def _item(**attachments: BinaryRef) -> Item:
    return Item.model_validate({"json": {}, "binary": attachments or {"media": _ref()}})


def _seed(ctx: FakeExecutionContext, item: Item) -> FakeExecutionContext:
    for ref in (item.binary or {}).values():
        ctx._binaries[ref.storage_key] = VIDEO
    return ctx


def _session_opened() -> httpx.Response:
    return httpx.Response(200, headers={"Location": SESSION})


def _video(privacy: str = "private") -> httpx.Response:
    return httpx.Response(200, json={"id": "vid123", "status": {"privacyStatus": privacy}})


def _kit(responses: list[httpx.Response], item: Item | None = None, **params: Any) -> NodeTestKit:
    return (
        NodeTestKit(YouTubeUploadVideoNode())
        .inputs("main", [item or _item()])
        .params(**({"title": "My short"} | params))
        .credentials(CREDENTIAL)
        .responses(responses)
    )


async def _run(kit: NodeTestKit, item: Item | None = None) -> tuple[FakeExecutionContext, Item]:
    ctx = _seed(kit.context(), item or _item())
    out = await YouTubeUploadVideoNode().execute(ctx)
    return ctx, out["main"][0]


class _Scripted(FakeExecutionContext):
    """A context whose HTTP replies follow a script of responses *or* errors."""

    def __init__(self, script: list[httpx.Response | Exception], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.script = list(script)
        self.requests_sent: list[httpx.Request] = []

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests_sent.append(request)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    def http(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self._handle))


def _scripted(script: list[httpx.Response | Exception]) -> _Scripted:
    item = _item()
    ctx = _Scripted(
        script,
        inputs={"main": [item]},
        params={"title": "My short"},
        credentials=CREDENTIAL,
    )
    _seed(ctx, item)
    return ctx


@pytest.fixture(autouse=True)
def _no_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(youtube, "_RESUME_DELAYS_S", (0.0, 0.0, 0.0))


# -- SDK conformance -----------------------------------------------------------


class TestYouTubeUploadContract(NodeContract):
    def make_node(self) -> Node:
        return YouTubeUploadVideoNode()

    def make_context(self) -> FakeExecutionContext:
        return _seed(_kit([_session_opened(), _video()]).context(), _item())


def test_registered_and_named() -> None:
    assert YouTubeUploadVideoNode in [type(n) for n in NODES]
    assert YouTubeUploadVideoNode.manifest.name == "youtube.upload_video"
    assert [c.type for c in YouTubeUploadVideoNode.manifest.credentials] == ["youtube_oauth"]


def test_credential_type_defaults_ask_google_for_a_refresh_token() -> None:
    defaults = {f.name: f.default for f in YOUTUBE_CREDENTIAL_TYPE.fields}
    assert YOUTUBE_CREDENTIAL_TYPE.type == "youtube_oauth"
    assert YOUTUBE_CREDENTIAL_TYPE.auth_kind == "oauth2"
    assert "access_type=offline" in str(defaults["authorize_url"])
    assert "prompt=consent" in str(defaults["authorize_url"])
    assert defaults["token_url"] == "https://oauth2.googleapis.com/token"
    assert "youtube.upload" in str(defaults["scopes"])
    assert YOUTUBE_CREDENTIAL_TYPE.test_url_field == "test_url"


# -- happy path ----------------------------------------------------------------


async def test_uploads_through_a_resumable_session() -> None:
    kit = _kit(
        [_session_opened(), _video()],
        description="Five-minute pasta",
        tags="cooking, #quick recipes",
        category_id="26",
        contains_synthetic_media=True,
    )
    _, out = await _run(kit)

    start = kit.assert_request(
        0,
        method="POST",
        url="https://www.googleapis.com/upload/youtube/v3/videos",
        headers={
            "Authorization": "Bearer ya29.token",
            "X-Upload-Content-Length": str(len(VIDEO)),
            "X-Upload-Content-Type": "video/mp4",
        },
        json_body={
            "snippet": {
                "title": "My short",
                "categoryId": "26",
                "description": "Five-minute pasta",
                "tags": ["cooking", "quick recipes"],
            },
            "status": {
                "privacyStatus": "private",
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": True,
            },
        },
    )
    assert start.url.params["uploadType"] == "resumable"
    assert start.url.params["part"] == "snippet,status"
    assert start.url.params["notifySubscribers"] == "false"

    upload = kit.assert_request(1, method="PUT", headers={"Content-Type": "video/mp4"})
    assert str(upload.url) == SESSION
    assert upload.content == VIDEO
    assert "Content-Range" not in upload.headers

    assert out.json_ == {
        "platform": "youtube",
        "remote_id": "vid123",
        "status": "private",
        "url": "https://youtu.be/vid123",
        "finish_url": "https://studio.youtube.com/video/vid123/edit",
        "finish_hint": youtube._finish_hint("private", None),
        "title": "My short",
        "size_bytes": len(VIDEO),
    }


async def test_schedules_in_utc_and_reports_scheduled() -> None:
    kit = _kit([_session_opened(), _video()], publish_at="2026-10-10T09:00:00+05:30")
    _, out = await _run(kit)
    body = json.loads(kit.requests[0].content)
    assert body["status"]["publishAt"] == "2026-10-10T03:30:00Z"
    assert out.json_["status"] == "scheduled"


async def test_finds_the_only_video_among_other_attachments() -> None:
    item = _item(cover=_ref("cover.png", "image/png", "b2"), data=_ref(key="b3"))
    kit = _kit([_session_opened(), _video()], item=item)
    await _run(kit, item)
    assert kit.requests[1].content == VIDEO


# -- refusals before anything is sent -----------------------------------------


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({"title": ""}, "non-empty"),
        ({"title": "x" * 101}, "at most 100"),
        ({"title": "a <b>"}, "'<' or '>'"),
        ({"tags": ",".join(["longtag" * 7] * 11)}, "budget"),
        ({"privacy_status": "public", "publish_at": "2026-10-10T09:00:00Z"}, "only works"),
        ({"publish_at": "2026-10-10T09:00:00"}, "no time zone"),
        ({"publish_at": "next tuesday"}, "ISO 8601"),
        ({"privacy_status": "friends"}, "private, unlisted or public"),
        ({"binary_property": "missing"}, "no attachment named"),
    ],
)
async def test_refuses_bad_input_without_calling_youtube(
    params: dict[str, Any], message: str
) -> None:
    kit = _kit([], **params)
    with pytest.raises(NodeConfigurationError, match=message):
        await _run(kit)
    assert kit.requests == []


async def test_refuses_several_videos_rather_than_guessing() -> None:
    item = _item(a=_ref(key="b1"), b=_ref(key="b2"))
    with pytest.raises(NodeConfigurationError, match="several videos"):
        await _run(_kit([], item=item), item)


async def test_refuses_a_non_video_attachment() -> None:
    item = _item(media=_ref("cover.png", "image/png"))
    with pytest.raises(NodeConfigurationError, match="not a video"):
        await _run(_kit([], item=item, binary_property="media"), item)


async def test_refuses_an_unconnected_credential() -> None:
    kit = _kit([]).credentials({"youtube_oauth": {"client_id": "cid"}})
    with pytest.raises(NodeConfigurationError, match="not connected"):
        await _run(kit)


# -- Google's refusals ---------------------------------------------------------


def _google_error(status: int, reason: str) -> httpx.Response:
    return httpx.Response(
        status,
        json={"error": {"code": status, "message": "nope", "errors": [{"reason": reason}]}},
    )


@pytest.mark.parametrize(
    ("response", "error", "message"),
    [
        (_google_error(403, "quotaExceeded"), NodeConfigurationError, "daily upload limit"),
        (_google_error(400, "uploadLimitExceeded"), NodeConfigurationError, "daily upload limit"),
        (_google_error(401, "authError"), NodeConfigurationError, "Reconnect"),
        (_google_error(403, "youtubeSignupRequired"), NodeConfigurationError, "no YouTube channel"),
        (_google_error(400, "invalidTitle"), NodeConfigurationError, "invalidTitle"),
        (_google_error(503, "backendError"), StepExecutionError, "503"),
    ],
)
async def test_maps_session_refusals_by_whose_problem_they_are(
    response: httpx.Response, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        await _run(_kit([response]))


async def test_a_refused_token_is_refreshed_and_the_session_retried() -> None:
    kit = _kit([_google_error(401, "authError"), _session_opened(), _video()])
    kit.refreshed_credentials({"youtube_oauth": {"access_token": "ya29.fresh"}})
    ctx, out = await _run(kit)

    assert ctx.credential_refreshes == ["youtube_oauth"]
    kit.assert_request(0, headers={"Authorization": "Bearer ya29.token"})
    kit.assert_request(1, headers={"Authorization": "Bearer ya29.fresh"})
    assert out.json_["remote_id"] == "vid123"


async def test_a_token_refused_even_fresh_asks_for_a_reconnect() -> None:
    kit = _kit([_google_error(401, "authError"), _google_error(401, "authError")])
    kit.refreshed_credentials({"youtube_oauth": {"access_token": "ya29.fresh"}})
    with pytest.raises(NodeConfigurationError, match="Reconnect"):
        await _run(kit)


async def test_a_forbidden_upload_is_not_refreshed() -> None:
    kit = _kit([_google_error(403, "quotaExceeded")])
    kit.refreshed_credentials({"youtube_oauth": {"access_token": "ya29.fresh"}})
    ctx = _seed(kit.context(), _item())
    with pytest.raises(NodeConfigurationError, match="daily upload limit"):
        await YouTubeUploadVideoNode().execute(ctx)
    assert ctx.credential_refreshes == []


async def test_a_session_without_a_location_is_retryable() -> None:
    with pytest.raises(StepExecutionError, match="no upload session"):
        await _run(_kit([httpx.Response(200)]))


# -- resume --------------------------------------------------------------------


async def test_resumes_from_googles_offset_after_a_server_error() -> None:
    kit = _kit(
        [
            _session_opened(),
            httpx.Response(503),
            httpx.Response(308, headers={"Range": "bytes=0-3"}),
            _video(),
        ]
    )
    _, out = await _run(kit)

    probe = kit.assert_request(2, method="PUT", headers={"Content-Range": f"bytes */{len(VIDEO)}"})
    assert probe.content == b""
    rest = kit.assert_request(
        3, method="PUT", headers={"Content-Range": f"bytes 4-{len(VIDEO) - 1}/{len(VIDEO)}"}
    )
    assert rest.content == VIDEO[4:]
    assert out.json_["remote_id"] == "vid123"


async def test_a_lost_reply_after_the_last_byte_is_found_not_reuploaded() -> None:
    ctx = _scripted([_session_opened(), httpx.ReadTimeout("lost"), _video()])
    out = await YouTubeUploadVideoNode().execute(ctx)
    assert out["main"][0].json_["remote_id"] == "vid123"
    assert len(ctx.requests_sent) == 3  # start, upload, progress probe — no second upload
    assert ctx.requests_sent[2].headers["Content-Range"] == f"bytes */{len(VIDEO)}"


async def test_resumes_from_zero_when_google_holds_nothing() -> None:
    ctx = _scripted([_session_opened(), httpx.ConnectError("reset"), httpx.Response(308), _video()])
    await YouTubeUploadVideoNode().execute(ctx)
    assert ctx.requests_sent[3].content == VIDEO
    assert "Content-Range" not in ctx.requests_sent[3].headers


async def test_gives_up_without_a_retryable_error_once_bytes_were_sent() -> None:
    attempts = len(youtube._RESUME_DELAYS_S) + 1
    script: list[httpx.Response | Exception] = [_session_opened()]
    script += [httpx.ConnectError("down")] * (attempts * 2)
    with pytest.raises(NodeConfigurationError, match="Check YouTube Studio"):
        await YouTubeUploadVideoNode().execute(_scripted(script))


async def test_an_expired_session_says_nothing_was_published() -> None:
    kit = _kit([_session_opened(), httpx.Response(503), httpx.Response(404)])
    with pytest.raises(StepExecutionError, match="Nothing was published"):
        await _run(kit)


async def test_a_refusal_mid_upload_is_not_resumed() -> None:
    kit = _kit([_session_opened(), _google_error(400, "invalidVideo")])
    with pytest.raises(NodeConfigurationError, match="invalidVideo"):
        await _run(kit)
    assert len(kit.requests) == 2
