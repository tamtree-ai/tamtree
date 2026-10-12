"""What every platform node here shares: picking the video, the output shape,
and the timeout an upload is allowed.

Kept to what more than one platform needs. A platform's own protocol — YouTube's
resumable session, Meta's upload phases, TikTok's chunk plan — lives in that
platform's module, not here.
"""

from __future__ import annotations

from typing import Any, Final, Literal

import httpx
from tamtree_plugin_sdk import BinaryRef, ExecutionContext, Item, NodeConfigurationError

__all__ = [
    "OUTPUT_SCHEMA",
    "UPLOAD_TIMEOUT",
    "UploadStatus",
    "bearer_headers",
    "flag",
    "output_item",
    "read_video",
    "text",
]

#: `ready` is uploaded and processed but not yet live — an Instagram container
#: waiting for its publish step.
UploadStatus = Literal[
    "private", "unlisted", "public", "draft", "inbox", "ready", "published", "scheduled"
]

#: Per request, passed as the `timeout` request extension. `SafeHttpClient`
#: builds each request itself, so a client-level timeout never reaches it and
#: this extension is the one setting both it and a plain `httpx.AsyncClient`
#: honour. Generous on write and read because a request body is a whole video;
#: the step's own `timeout_s` is the outer bound.
UPLOAD_TIMEOUT: Final[dict[str, float | None]] = httpx.Timeout(
    connect=30.0, read=300.0, write=300.0, pool=30.0
).as_dict()

#: What every upload node emits on `main` (§17.12 declared provenance), so the
#: editor offers these fields downstream before anything has run.
OUTPUT_SCHEMA: Final[dict[str, Any]] = {
    "type": "object",
    "properties": {
        "platform": {"type": "string", "examples": ["youtube"]},
        "remote_id": {"type": "string"},
        "status": {"type": "string", "examples": ["private"]},
        "url": {"type": "string"},
        "finish_url": {"type": "string"},
        "finish_hint": {"type": "string"},
        "title": {"type": "string"},
        "caption": {"type": "string"},
        "size_bytes": {"type": "integer"},
    },
}


def text(value: object) -> str:
    """A param as stripped text; `None` and blanks become `""`."""
    return "" if value is None else str(value).strip()


def flag(value: object, *, default: bool = False) -> bool:
    """A boolean param that may arrive as a bool or, from an expression, a string."""
    if isinstance(value, bool):
        return value
    raw = text(value).lower()
    if not raw:
        return default
    return raw in ("true", "1", "yes", "on")


def _pick_attachment(item: Item, binary_property: str) -> tuple[str, BinaryRef]:
    """The named attachment, or — when none is named — the item's only video.

    Upstream nodes disagree on the key (`tamtree.media` emits `media`,
    `tamtree.load_asset` emits `data`), so a blank property finds the video by
    MIME type rather than making every author look the key up. More than one
    video is ambiguous and refused rather than guessed.
    """
    attachments = item.binary or {}
    if binary_property:
        ref = attachments.get(binary_property)
        if ref is None:
            names = ", ".join(sorted(attachments)) or "none"
            raise NodeConfigurationError(
                f"The input item has no attachment named {binary_property!r} (it has: {names})."
            )
        return binary_property, ref
    videos = [
        (name, ref)
        for name, ref in attachments.items()
        if (ref.mime_type or "").lower().startswith("video/")
    ]
    if not videos:
        raise NodeConfigurationError(
            "The input item carries no video attachment. Connect a node that "
            "outputs a video file (Media, Load asset), or name the attachment."
        )
    if len(videos) > 1:
        names = ", ".join(sorted(name for name, _ in videos))
        raise NodeConfigurationError(
            f"The input item carries several videos ({names}); name the one to upload."
        )
    return videos[0]


async def read_video(
    ctx: ExecutionContext, item: Item, binary_property: str
) -> tuple[BinaryRef, bytes]:
    """The video attachment's ref and bytes, refused early if it is not a video.

    The whole file is held in memory — `get_binary` has no streaming read — which
    is the right trade for shorts and reels and a known ceiling for long-form.
    """
    name, ref = _pick_attachment(item, binary_property)
    mime = (ref.mime_type or "").lower()
    if not mime.startswith("video/"):
        raise NodeConfigurationError(
            f"Attachment {name!r} is {ref.mime_type or 'of unknown type'}, not a video."
        )
    data = await ctx.get_binary(ref)
    if not data:
        raise NodeConfigurationError(f"Attachment {name!r} is empty.")
    return ref, data


def bearer_headers(credential: dict[str, str], *, platform: str) -> dict[str, str]:
    """`Authorization: Bearer …` from an OAuth credential, or a clear refusal.

    An OAuth credential that was saved but never connected has no access token;
    sending the request bare would come back as a 401 that reads like a revoked
    token rather than a skipped step.
    """
    token = credential.get("access_token", "").strip()
    if not token:
        raise NodeConfigurationError(
            f"The {platform} credential is not connected yet. Open it in Credentials "
            "and click Connect."
        )
    return {"Authorization": f"Bearer {token}"}


def output_item(
    *,
    platform: str,
    remote_id: str,
    status: UploadStatus,
    url: str,
    finish_url: str,
    finish_hint: str,
    **extra: Any,
) -> Item:
    """One upload's result, in the shape `OUTPUT_SCHEMA` declares."""
    return Item.model_validate(
        {
            "json": {
                "platform": platform,
                "remote_id": remote_id,
                "status": status,
                "url": url,
                "finish_url": finish_url,
                "finish_hint": finish_hint,
                **extra,
            }
        }
    )
