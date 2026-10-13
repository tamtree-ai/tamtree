"""What the Facebook and Instagram nodes share: one token, one Graph client,
one byte-upload host.

**Which token.** The credential holds a System User token. Reels publishing
asks for a *Page* access token, and a System User assigned to the Page can read
one off the Page itself — so every step makes one lookup first,
`GET /{page-id}?fields=access_token,instagram_business_account`, which also
finds the Instagram Professional account linked to the Page. The Page token is
used for that step only and never written into suspended state: state is stored
in the database, and a token there would be a secret at rest outside the
credential store.

**Tokens travel in the `Authorization` header** (`OAuth <token>`, the form the
upload host documents), never in a query string, so they stay out of URLs.

**Byte uploads go to `rupload.facebook.com` and are safe to retry.** Nothing is
visible until a separate finish (Facebook) or publish (Instagram) call, so a
failed upload is sent again from the start. The finish and publish calls are
the ones that must never repeat — see the node modules.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Final

import httpx
from tamtree_plugin_sdk import ExecutionContext, NodeConfigurationError, StepExecutionError

from tamtree_social_publish._common import UPLOAD_TIMEOUT
from tamtree_social_publish.credentials import GRAPH_VERSION

__all__ = [
    "CREDENTIAL_TYPE",
    "GRAPH",
    "RUPLOAD",
    "MetaAccess",
    "auth_headers",
    "graph_get",
    "graph_post",
    "refusal",
    "resolve_access",
    "upload_bytes",
]

CREDENTIAL_TYPE: Final = "meta_system_user"
GRAPH: Final = f"https://graph.facebook.com/{GRAPH_VERSION}"
RUPLOAD: Final = "https://rupload.facebook.com"

#: Waits before each re-send of a failed byte upload.
_UPLOAD_RETRY_DELAYS_S: tuple[float, ...] = (2.0, 5.0)

#: Graph error codes for "too many calls" — the app, the user or the Page.
_RATE_LIMIT_CODES: Final = frozenset({4, 17, 32, 613})


@dataclass(frozen=True)
class MetaAccess:
    """What one step talks to Meta with."""

    token: str  # the Page token when Meta hands one out, else the System User token
    page_id: str
    ig_user_id: str


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"OAuth {token}"}


def _meta_error(response: httpx.Response) -> tuple[int, str]:
    """`(code, message)` from a Graph error body, tolerant of any shape."""
    try:
        body: Any = response.json()
    except ValueError:
        return 0, response.text[:300]
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return 0, response.text[:300]
    try:
        code = int(error.get("code") or 0)
    except (TypeError, ValueError):
        code = 0
    message = str(error.get("error_user_msg") or error.get("message") or "")
    return code, message


def refusal(response: httpx.Response, *, stage: str, retryable: bool = True) -> Exception:
    """The exception for a non-success Graph reply.

    A problem the author must fix — the token, a permission, a bad parameter —
    is never retryable. A transient one (5xx, rate limit) is, unless the caller
    says the request may already have taken effect (`retryable=False`), when a
    retry could post twice.
    """
    code, message = _meta_error(response)
    status = response.status_code
    if code == 190 or status == 401:
        return NodeConfigurationError(
            "Meta rejected the token. Generate a new System User token (expiry: Never) "
            "in Business settings and update the Meta credential."
        )
    if code == 10 or 200 <= code < 300:
        return NodeConfigurationError(
            f"The Meta token lacks a permission needed for {stage}: {message}. Regenerate "
            "it with every permission the setup guide lists, and check the System User "
            "has the Page and Instagram account assigned."
        )
    transient = status >= 500 or code in _RATE_LIMIT_CODES or status == 429
    if not transient:
        return NodeConfigurationError(f"Meta refused {stage}: {message or f'HTTP {status}'}")
    if retryable:
        return StepExecutionError(f"Meta returned {status} while {stage}: {message}")
    return NodeConfigurationError(
        f"Meta returned {status} while {stage} ({message}), and the request may already "
        "have taken effect. Check the Page or account before running again."
    )


async def graph_get(
    http: httpx.AsyncClient, path: str, token: str, *, stage: str, **params: str
) -> dict[str, Any]:
    try:
        response = await http.get(
            f"{GRAPH}/{path}",
            params=params,
            headers=auth_headers(token),
            follow_redirects=False,
            extensions={"timeout": UPLOAD_TIMEOUT},
        )
    except httpx.TransportError as error:
        raise StepExecutionError(f"Could not reach Meta while {stage}: {error}") from error
    if response.status_code != 200:
        raise refusal(response, stage=stage)
    body: dict[str, Any] = response.json()
    return body


async def graph_post(
    http: httpx.AsyncClient,
    path: str,
    token: str,
    *,
    stage: str,
    data: dict[str, str],
    retryable: bool = True,
) -> dict[str, Any]:
    """One Graph `POST`. With `retryable=False` every failure is final, because
    the call may have taken effect even when its reply was lost."""
    try:
        response = await http.post(
            f"{GRAPH}/{path}",
            data=data,
            headers=auth_headers(token),
            follow_redirects=False,
            extensions={"timeout": UPLOAD_TIMEOUT},
        )
    except httpx.TransportError as error:
        if retryable:
            raise StepExecutionError(f"Could not reach Meta while {stage}: {error}") from error
        raise NodeConfigurationError(
            f"The connection to Meta dropped while {stage} ({error}), and the request may "
            "already have taken effect. Check the Page or account before running again."
        ) from error
    if response.status_code != 200:
        raise refusal(response, stage=stage, retryable=retryable)
    body: dict[str, Any] = response.json()
    return body


async def resolve_access(
    ctx: ExecutionContext, http: httpx.AsyncClient, *, need_instagram: bool
) -> MetaAccess:
    """The step's token, Page and Instagram account, from one Page lookup."""
    credential = await ctx.credential(CREDENTIAL_TYPE)
    system_token = credential.get("token", "").strip()
    page_id = credential.get("page_id", "").strip()
    if not system_token:
        raise NodeConfigurationError("The Meta credential has no System User token.")
    if not page_id:
        raise NodeConfigurationError("The Meta credential has no Facebook Page ID.")
    page = await graph_get(
        http,
        page_id,
        system_token,
        stage="looking up the Facebook Page",
        fields="access_token,instagram_business_account",
    )
    linked = page.get("instagram_business_account") or {}
    ig_user_id = credential.get("ig_user_id", "").strip() or str(linked.get("id") or "")
    if need_instagram and not ig_user_id:
        raise NodeConfigurationError(
            f"No Instagram Professional account is linked to Facebook Page {page_id}. "
            "Link one in the Page's settings (or set the Instagram account ID on the "
            "credential)."
        )
    return MetaAccess(
        token=str(page.get("access_token") or system_token),
        page_id=page_id,
        ig_user_id=ig_user_id,
    )


async def upload_bytes(http: httpx.AsyncClient, url: str, token: str, data: bytes) -> None:
    """Send a whole video to an upload session on `rupload.facebook.com`.

    Re-sent from the start after a dropped connection or a 5xx: the session is
    not visible to anyone until a later finish/publish call, so a repeat upload
    cannot post twice.
    """
    headers = {
        **auth_headers(token),
        "offset": "0",
        "file_size": str(len(data)),
        "Content-Type": "application/octet-stream",
    }
    last_error = ""
    for attempt, delay in enumerate((0.0, *_UPLOAD_RETRY_DELAYS_S)):
        if attempt:
            await asyncio.sleep(delay)
        try:
            response = await http.post(
                url,
                content=data,
                headers=headers,
                follow_redirects=False,
                extensions={"timeout": UPLOAD_TIMEOUT},
            )
        except httpx.TransportError as error:
            last_error = str(error)
            continue
        if response.status_code == 200:
            return
        if response.status_code >= 500:
            last_error = f"HTTP {response.status_code}"
            continue
        raise refusal(response, stage="uploading the video")
    raise StepExecutionError(
        f"Could not upload the video to Meta after {len(_UPLOAD_RETRY_DELAYS_S) + 1} "
        f"attempts ({last_error}). Nothing was published; run the step again."
    )
