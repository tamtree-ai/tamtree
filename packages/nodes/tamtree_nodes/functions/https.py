"""§17.13 `https` — the Cloud Function provider for any HTTPS endpoint.

The declarative answer for "call my function": one `https_function` connection
(a URL, a Standard Webhooks signing secret, an optional bearer token) reaches
Modal, Vercel, Cloudflare Workers, a customer's API gateway, or a Lambda
function URL, with no plugin.

Three rules this provider carries on the user's behalf:

- **Every request is signed** with Standard Webhooks when the connection has a
  secret, so the function can verify with an off-the-shelf library that the
  call came from this connection and was not replayed.
- **The connection's origin is the only origin.** A function path may be
  appended to the connection URL, and a status URL is polled, only when they
  share the connection's scheme, host and port — otherwise the bearer token and
  the signature would be handed to a host the user never configured. For the
  same reason redirects are not followed: a 3xx is reported, not obeyed.
- **The reply cap is enforced while reading**, so an oversize reply is abandoned
  mid-transfer rather than buffered and then refused.
"""

import json
from typing import ClassVar
from urllib.parse import urljoin, urlsplit

import httpx
from tamtree_plugin_sdk import (
    Accepted,
    ExtensionManifest,
    FunctionConnection,
    FunctionNotFound,
    FunctionPage,
    FunctionRef,
    FunctionReply,
    FunctionReplyTooLarge,
    FunctionRequestTooLarge,
    FunctionSummary,
    FunctionThrottled,
    FunctionTimedOut,
    FunctionTrustError,
    FunctionUnreachable,
    Invocation,
    PollHandle,
    PollStatus,
    ProviderLimits,
    ResponseTooLargeError,
    request_bounded,
)
from tamtree_plugin_sdk.functions import FunctionMisconfigured
from tamtree_plugin_sdk.standard_webhooks import signed_headers

__all__ = ["HttpsFunctionProvider"]

_MIB = 1024 * 1024
#: An accepted-for-later call must answer quickly: the job runs after the reply.
_ACCEPT_TIMEOUT_S = 30.0
#: Beyond the function's own deadline, for the response to arrive and be read.
_READ_MARGIN_S = 10.0
_EXCERPT = 500


def _origin(url: str) -> tuple[str, str, int | None]:
    parts = urlsplit(url)
    return (parts.scheme.lower(), (parts.hostname or "").lower(), parts.port)


class HttpsFunctionProvider:
    """Calls one HTTPS endpoint per connection. Registered as `https`."""

    name: ClassVar[str] = "https"
    credential_types: ClassVar[tuple[str, ...]] = ("https_function",)

    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="https",
        display_name="HTTPS endpoint",
        description=(
            "Any function reachable over HTTPS: Modal, Vercel, Cloudflare Workers, "
            "a Lambda function URL, or your own API."
        ),
    )

    def limits(self) -> ProviderLimits:
        return ProviderLimits(
            sync_max_s=300,
            request_max_bytes=10 * _MIB,
            reply_max_bytes=32 * _MIB,
            wait_modes=frozenset({"result", "callback", "polling", "nothing"}),
        )

    # -- listing ---------------------------------------------------------------

    async def list_functions(
        self, conn: FunctionConnection, *, region: str | None, cursor: str | None
    ) -> FunctionPage:
        """A connection *is* one endpoint, so it lists itself — no request."""
        base = self._base_url(conn)
        return FunctionPage(functions=[self._summary(FunctionRef(name=base))])

    async def describe(self, conn: FunctionConnection, ref: FunctionRef) -> FunctionSummary:
        return self._summary(FunctionRef(name=self._target(conn, ref), qualifier=ref.qualifier))

    # -- calling ---------------------------------------------------------------

    async def invoke(
        self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
    ) -> FunctionReply | Accepted | PollHandle:
        limits = self.limits()
        if len(call.body) > limits.request_max_bytes:
            raise FunctionRequestTooLarge(
                f"The request to {ref.name} is {len(call.body):,} bytes; this endpoint "
                f"accepts up to {limits.request_max_bytes:,}. Send one call per item, or "
                "pass large data as a file.",
                limit=limits.request_max_bytes,
            )
        url = self._target(conn, ref)
        waits_for_reply = call.wait in ("result", "polling")
        timeout = call.timeout_s + _READ_MARGIN_S if waits_for_reply else _ACCEPT_TIMEOUT_S
        response = await self._send(
            conn,
            "POST",
            url,
            content=call.body,
            headers=self._headers(conn, call),
            timeout=timeout,
        )
        self._raise_for_refusal(response, url)
        if call.wait == "polling":
            return self._poll_handle(conn, response, url)
        if call.wait in ("callback", "nothing"):
            if response.is_success:
                return Accepted(request_id=response.headers.get("x-request-id"))
            return self._reply(response)
        if response.status_code == 202:
            raise FunctionMisconfigured(
                f"{url} answered 202 Accepted, so the result will arrive later. Set "
                "Wait for to Callback or Polling."
            )
        return self._reply(response)

    async def poll(self, conn: FunctionConnection, handle: PollHandle) -> PollStatus:
        self._same_origin(conn, handle.status_url, what="status URL")
        response = await self._send(
            conn, "GET", handle.status_url, headers=self._auth_headers(conn), timeout=30.0
        )
        self._raise_for_refusal(response, handle.status_url)
        if response.status_code == 202:
            return PollStatus(done=False, retry_after_s=_retry_after(response))
        return PollStatus(done=True, reply=self._reply(response))

    # -- helpers ---------------------------------------------------------------

    def _base_url(self, conn: FunctionConnection) -> str:
        url = (conn.fields.get("url") or "").strip()
        if not url:
            raise FunctionTrustError(
                "This HTTPS connection has no URL.", missing="the connection's endpoint URL"
            )
        if urlsplit(url).scheme.lower() != "https":
            raise FunctionTrustError(
                f"{url} is not an https:// URL. Function calls carry your data and "
                "a signature, so they are only sent over HTTPS.",
                missing="an https:// endpoint URL",
            )
        return url

    def _target(self, conn: FunctionConnection, ref: FunctionRef) -> str:
        """The connection URL, or a path under it. A full URL is accepted only
        on the connection's own origin."""
        base = self._base_url(conn)
        name = ref.name.strip()
        if not name or name == base:
            return base
        target = name if "://" in name else urljoin(base.rstrip("/") + "/", name.lstrip("/"))
        self._same_origin(conn, target, what="function URL")
        return target

    def _same_origin(self, conn: FunctionConnection, url: str, *, what: str) -> None:
        base = self._base_url(conn)
        if _origin(url) != _origin(base):
            raise FunctionTrustError(
                f"The {what} {url} is not on this connection's host ({base}). The "
                "connection's secret and token are only ever sent to its own host.",
                missing=f"a connection for {urlsplit(url).hostname or url}",
            )

    def _auth_headers(self, conn: FunctionConnection) -> dict[str, str]:
        token = (conn.fields.get("token") or "").strip()
        return {"authorization": f"Bearer {token}"} if token else {}

    def _headers(self, conn: FunctionConnection, call: Invocation) -> dict[str, str]:
        headers = {
            "content-type": call.content_type,
            "idempotency-key": call.idempotency_key,
            **self._auth_headers(conn),
        }
        secret = (conn.fields.get("signing_secret") or "").strip()
        if secret:
            headers.update(signed_headers(secret, msg_id=call.idempotency_key, body=call.body))
        return headers

    async def _send(
        self,
        conn: FunctionConnection,
        method: str,
        url: str,
        *,
        headers: dict[str, str],
        timeout: float,
        content: bytes | None = None,
    ) -> httpx.Response:
        # The timeout rides on the request, not the client: the host's client is
        # shared and carries its own default, and a sync call may legitimately
        # wait up to the 300 s ceiling. httpx reads `extensions["timeout"]` on
        # every transport, the egress-checked one included.
        try:
            return await request_bounded(
                conn.http(),
                method,
                url,
                max_bytes=self.limits().reply_max_bytes,
                follow_redirects=False,
                content=content,
                headers=headers,
                extensions={"timeout": httpx.Timeout(timeout).as_dict()},
            )
        except ResponseTooLargeError as error:
            limit = self.limits().reply_max_bytes
            raise FunctionReplyTooLarge(
                f"{url} replied with more than {limit:,} bytes. Write large results to "
                "storage and return a link instead.",
                limit=limit,
            ) from error
        except httpx.TimeoutException as error:
            raise FunctionTimedOut(f"{url} did not answer in time.") from error
        except httpx.TransportError as error:
            raise FunctionUnreachable(f"Could not reach {url}: {type(error).__name__}.") from error

    def _raise_for_refusal(self, response: httpx.Response, url: str) -> None:
        status = response.status_code
        if status == 429:
            raise FunctionThrottled(
                f"{url} is rate limiting calls.", retry_after_s=_retry_after(response)
            )
        if status in (401, 403):
            raise FunctionTrustError(
                f"{url} refused the call ({status}).",
                missing="a bearer token or signing secret the endpoint accepts",
            )
        if status == 404:
            raise FunctionNotFound(f"{url} was not found (404).")
        if 300 <= status < 400:
            location = response.headers.get("location", "somewhere else")
            raise FunctionMisconfigured(
                f"{url} redirected to {location}. Point the connection at the final URL; "
                "calls are not re-sent to another address."
            )

    def _poll_handle(
        self, conn: FunctionConnection, response: httpx.Response, url: str
    ) -> PollHandle:
        if response.status_code != 202:
            raise FunctionMisconfigured(
                f"{url} answered {response.status_code}, not 202 Accepted with a status "
                "URL. Set Wait for to Result, or return 202 with a Location header."
            )
        status_url = response.headers.get("location") or _status_query_uri(response)
        if not status_url:
            raise FunctionMisconfigured(
                f"{url} answered 202 without a status URL (a Location header, or "
                "statusQueryGetUri in the body)."
            )
        status_url = urljoin(url, status_url)
        self._same_origin(conn, status_url, what="status URL")
        return PollHandle(status_url=status_url, retry_after_s=_retry_after(response))

    def _reply(self, response: httpx.Response) -> FunctionReply:
        content_type = response.headers.get("content-type")
        if response.is_success:
            return FunctionReply(status="ok", body=response.content, content_type=content_type)
        excerpt = response.text[:_EXCERPT].strip()
        return FunctionReply(
            status="function_error",
            body=response.content,
            content_type=content_type,
            function_error=f"{response.status_code}: {excerpt}"
            if excerpt
            else str(response.status_code),
        )

    def _summary(self, ref: FunctionRef) -> FunctionSummary:
        parts = urlsplit(ref.name)
        label = f"{parts.hostname or ref.name}{parts.path if parts.path not in ('', '/') else ''}"
        return FunctionSummary(ref=ref, label=label)


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after")
    try:
        return max(0.0, float(value)) if value is not None else None
    except ValueError:
        return None  # an HTTP-date; the caller's backoff applies instead


def _status_query_uri(response: httpx.Response) -> str | None:
    """Azure Durable Functions put the status URL in the 202's body."""
    try:
        body = json.loads(response.content or b"null")
    except ValueError:
        return None
    value = body.get("statusQueryGetUri") if isinstance(body, dict) else None
    return value if isinstance(value, str) and value else None
