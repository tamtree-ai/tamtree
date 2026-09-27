"""Engine API E1-E3: outbound callbacks. Tamtree POSTs a flow's run edges
(`run.completed`, `run.awaiting_human`) to a URL the app registered, and signs
each one so the app can tell the POST came from Tamtree.

Three pieces live here:

- **The recipe** (`sign`, `verify`): HMAC-SHA256 over `timestamp + "." + raw
  body`, a 300 s timestamp window, and a constant-time compare. This is the
  shape SEC-E3 specifies for *inbound* webhook verification, so a customer who
  implements one implements both.
- **`HttpOutputDeliverer`**, the worker's `OutputDeliverer` and
  `CallbackDirectory`. It reads the run under RLS, builds the body `/v1` would
  show, and sends it through `SafeHttpClient`: a callback URL is a
  customer-supplied destination, the same SSRF surface as a connector URL
  (SEC-C1/C2).
- **`/v1/flows/{id}/callback`**, where an app sets, reads, rotates and removes
  a flow's callback (`write:flows`).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_engine import DeliveryRequest
from tamtree_plugin_sdk.http_client import (
    EgressPolicyError,
    ResponseTooLargeError,
    SafeHttpClient,
    check_egress_host,
)
from temporalio.exceptions import ApplicationError

from tamtree_server.audit import record_audit
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.settings import Settings
from tamtree_server.v1 import (
    _RUN_SELECT,
    APPROVAL_SELECT,
    ApiError,
    DepsDep,
    V1AuthDep,
    V1Deps,
    _approval_out,
    _audit_ctx,
    _run_out,
    scope,
)

__all__ = [
    "SIGNATURE_TOLERANCE_S",
    "HttpOutputDeliverer",
    "callbacks_v1_router",
    "sign",
    "verify",
]

callbacks_v1_router = APIRouter(prefix="/v1")

#: How far a receiver should let `X-Tamtree-Timestamp` drift from its own
#: clock, the same window SEC-E3 gives inbound webhooks.
SIGNATURE_TOLERANCE_S = 300

# A receiver answering in 30 s leaves the 60 s activity room to record it.
_SEND_TIMEOUT_S = 30.0
# A receiver's reply is read only for its status; there is no reason to
# buffer a large one.
_MAX_REPLY_BYTES = 64 * 1024


# -- the recipe ---------------------------------------------------------------


def sign(secret: str, timestamp: int, body: bytes) -> str:
    """`X-Tamtree-Signature` for `body` sent at `timestamp` (unix seconds)."""
    mac = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256)
    return f"sha256={mac.hexdigest()}"


def verify(
    secret: str,
    *,
    timestamp: str,
    signature: str,
    body: bytes,
    now: float | None = None,
    tolerance_s: int = SIGNATURE_TOLERANCE_S,
) -> bool:
    """What a receiver runs: the headers as received, the raw body before
    any JSON parsing. False on a stale or malformed timestamp, so a captured
    request cannot be replayed later, and on any mismatch."""
    try:
        sent_at = int(timestamp)
    except ValueError:
        return False
    if abs((time.time() if now is None else now) - sent_at) > tolerance_s:
        return False
    return hmac.compare_digest(sign(secret, sent_at, body), signature)


def _aad(workspace_id: str, flow_id: str) -> bytes:
    """Binds a sealed secret to its row, so a ciphertext copied onto another
    flow will not open (the `credential_aad` idea)."""
    return f"flow_callback:{workspace_id}:{flow_id}".encode()


@asynccontextmanager
async def _tenant(db: AsyncEngine, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        yield conn


# -- the deliverer (worker) ---------------------------------------------------


class HttpOutputDeliverer:
    """`OutputDeliverer` + `CallbackDirectory` over `flow_callbacks`.

    Runs on the worker's engine-role connection: it reads callbacks, runs,
    steps, parks and flows, and writes only `callback_deliveries`. It raises
    typed `ApplicationError`s, which the activity boundary passes through as
    they are. A refused destination is final; a receiver that did not answer
    2xx is retried by the delivery workflow."""

    def __init__(
        self,
        db: AsyncEngine,
        crypto: EnvelopeCrypto,
        *,
        block_private: bool,
        client_factory: Callable[[], SafeHttpClient] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._db = db
        self._crypto = crypto
        self._client_factory = client_factory or (
            lambda: SafeHttpClient(
                block_private=block_private,
                timeout=_SEND_TIMEOUT_S,
                max_response_bytes=_MAX_REPLY_BYTES,
            )
        )
        self._clock = clock

    async def has_callback(self, workspace_id: str, flow_id: str) -> bool:
        async with _tenant(self._db, workspace_id) as conn:
            row = (
                await conn.execute(
                    text(
                        "SELECT 1 FROM flow_callbacks"
                        " WHERE flow_id = :flow AND workspace_id = :ws AND enabled"
                    ),
                    {"flow": flow_id, "ws": workspace_id},
                )
            ).first()
        return row is not None

    async def deliver(self, run_id: str, idempotency_key: str, payload: Any) -> None:
        request = DeliveryRequest.model_validate(payload)
        ws = request.workspace_id
        async with _tenant(self._db, ws) as conn:
            sent = (
                await conn.execute(
                    text("SELECT 1 FROM callback_deliveries WHERE delivery_id = :id"),
                    {"id": idempotency_key},
                )
            ).first()
            if sent is not None:
                return  # a retry after the receiver already said yes
            config = (
                await conn.execute(
                    text(
                        "SELECT url, secret_ciphertext FROM flow_callbacks"
                        " WHERE flow_id = :flow AND workspace_id = :ws AND enabled"
                    ),
                    {"flow": request.flow_id, "ws": ws},
                )
            ).first()
            if config is None:
                return  # removed or disabled since the run started
            secret = await self._crypto.decrypt(
                conn, ws, bytes(config.secret_ciphertext), aad=_aad(ws, request.flow_id)
            )
            run = (
                await conn.execute(
                    text(f"{_RUN_SELECT} WHERE runs.id = :id AND runs.workspace_id = :ws"),
                    {"id": run_id, "ws": ws},
                )
            ).first()
            if run is None:
                return  # erased before we got to it
            if request.event == "run.awaiting_human" and run.status != "awaiting_human":
                # A park answered before its delivery got through is not news,
                # and sending it now could land after the run's final callback.
                return
            approval = None
            if request.event == "run.awaiting_human":
                parked = (
                    await conn.execute(
                        text(f"{APPROVAL_SELECT} WHERE runs.id = :id AND runs.workspace_id = :ws"),
                        {"id": run_id, "ws": ws},
                    )
                ).first()
                approval = _approval_out(parked).model_dump(mode="json") if parked else None

        body = json.dumps(
            {
                "event": request.event,
                "run": _run_out(run).model_dump(mode="json"),
                "approval": approval,
            },
            separators=(",", ":"),
        ).encode()
        timestamp = int(self._clock())
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Tamtree-Callbacks/1",
            "X-Tamtree-Event": request.event,
            "X-Tamtree-Delivery": idempotency_key,
            "X-Tamtree-Timestamp": str(timestamp),
            "X-Tamtree-Signature": sign(secret, timestamp, body),
        }
        try:
            async with self._client_factory() as client:
                reply = await client.post(str(config.url), content=body, headers=headers)
        except EgressPolicyError as error:
            raise ApplicationError(
                f"callback destination refused: {error}",
                type="callback.egress_refused",
                non_retryable=True,
            ) from None
        except (httpx.HTTPError, ResponseTooLargeError) as error:
            raise ApplicationError(
                f"callback not delivered: {type(error).__name__}", type="callback.delivery_failed"
            ) from None
        if not 200 <= reply.status_code < 300:
            raise ApplicationError(
                f"callback receiver answered {reply.status_code}", type="callback.delivery_failed"
            )
        async with _tenant(self._db, ws) as conn:
            await conn.execute(
                text(
                    "INSERT INTO callback_deliveries"
                    " (delivery_id, workspace_id, run_id, event, status_code)"
                    " VALUES (:id, :ws, :run, :event, :status) ON CONFLICT DO NOTHING"
                ),
                {
                    "id": idempotency_key,
                    "ws": ws,
                    "run": run_id,
                    "event": request.event,
                    "status": reply.status_code,
                },
            )


# -- /v1/flows/{id}/callback (app) ----------------------------------------------


class CallbackIn(BaseModel):
    url: str = Field(min_length=1, max_length=2048)
    enabled: bool = True


class CallbackOut(BaseModel):
    """A flow's callback. `secret` is filled in only by the call that made
    it (the first `PUT`, or `…/rotate`): it is shown once and is not
    readable afterwards."""

    flow_id: str
    url: str
    enabled: bool
    created_at: datetime
    updated_at: datetime
    secret: str | None = None


def _callback_out(row: Any, secret: str | None = None) -> CallbackOut:
    return CallbackOut(
        flow_id=str(row.flow_id),
        url=row.url,
        enabled=row.enabled,
        created_at=row.created_at,
        updated_at=row.updated_at,
        secret=secret,
    )


def _crypto(deps: V1Deps) -> EnvelopeCrypto:
    if deps.crypto is None:
        raise ApiError(500, "internal", "secret encryption is not configured")
    return deps.crypto


async def _flow_or_404(conn: AsyncConnection, deps: V1Deps, flow_id: str) -> None:
    try:
        uuid.UUID(flow_id)
    except ValueError:
        raise ApiError(404, "not_found", f"flow {flow_id} not found") from None
    row = (
        await conn.execute(
            text("SELECT 1 FROM flows WHERE id = :id AND workspace_id = :ws"),
            {"id": flow_id, "ws": deps.workspace_id},
        )
    ).first()
    if row is None:
        raise ApiError(404, "not_found", f"flow {flow_id} not found")


async def _checked_url(request: Request, url: str) -> str:
    """Refuse a destination the worker would refuse anyway, now rather than
    at the first delivery. The worker checks again on every send, since DNS
    can change after this."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ApiError(422, "validation_error", "url must be an absolute http(s) URL")
    settings = getattr(request.app.state, "settings", None) or Settings()
    try:
        await check_egress_host(
            parsed.hostname,
            parsed.port or (443 if parsed.scheme == "https" else 80),
            block_private=settings.egress_block_private_effective(),
        )
    except EgressPolicyError as error:
        raise ApiError(
            422, "validation_error", f"url is not an allowed destination: {error}"
        ) from None
    return url


def _new_secret() -> str:
    return f"whsec_{secrets.token_urlsafe(32)}"


_CALLBACK_COLUMNS = "flow_id, url, enabled, created_at, updated_at"


@asynccontextmanager
async def _tx(deps: V1Deps) -> AsyncIterator[AsyncConnection]:
    async with _tenant(deps.db, deps.workspace_id) as conn:
        yield conn


@callbacks_v1_router.put("/flows/{flow_id}/callback", dependencies=[scope("write:flows")])
async def put_callback(
    flow_id: str, body: CallbackIn, request: Request, deps: DepsDep, context: V1AuthDep
) -> CallbackOut:
    """Set where this flow's runs report. The first call creates the callback
    and returns its signing `secret`, once. Later calls change `url` or
    `enabled` and keep the secret. Applies to runs started afterwards."""
    url = await _checked_url(request, body.url)
    crypto = _crypto(deps)
    ws = deps.workspace_id
    async with _tx(deps) as conn:
        await _flow_or_404(conn, deps, flow_id)
        secret = _new_secret()
        created = (
            await conn.execute(
                text(
                    "INSERT INTO flow_callbacks"
                    " (flow_id, workspace_id, url, secret_ciphertext, enabled)"
                    " VALUES (:flow, :ws, :url, :secret, :enabled)"
                    f" ON CONFLICT (flow_id) DO NOTHING RETURNING {_CALLBACK_COLUMNS}"
                ),
                {
                    "flow": flow_id,
                    "ws": ws,
                    "url": url,
                    "secret": await crypto.encrypt(conn, ws, secret, aad=_aad(ws, flow_id)),
                    "enabled": body.enabled,
                },
            )
        ).first()
        row = (
            created
            or (
                await conn.execute(
                    text(
                        "UPDATE flow_callbacks"
                        " SET url = :url, enabled = :enabled, updated_at = now()"
                        " WHERE flow_id = :flow AND workspace_id = :ws"
                        f" RETURNING {_CALLBACK_COLUMNS}"
                    ),
                    {"flow": flow_id, "ws": ws, "url": url, "enabled": body.enabled},
                )
            ).one()
        )
        # SEC-H1: where a flow's run data goes is a security decision.
        await record_audit(
            conn,
            _audit_ctx(deps, context),
            action="flow.callback_set",
            target_type="flow",
            target_id=flow_id,
            metadata={"url": url, "enabled": body.enabled, "created": created is not None},
        )
    return _callback_out(row, secret if created is not None else None)


@callbacks_v1_router.get("/flows/{flow_id}/callback", dependencies=[scope("write:flows")])
async def get_callback(flow_id: str, deps: DepsDep) -> CallbackOut:
    async with _tx(deps) as conn:
        await _flow_or_404(conn, deps, flow_id)
        row = (
            await conn.execute(
                text(
                    f"SELECT {_CALLBACK_COLUMNS} FROM flow_callbacks"
                    " WHERE flow_id = :flow AND workspace_id = :ws"
                ),
                {"flow": flow_id, "ws": deps.workspace_id},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"flow {flow_id} has no callback")
    return _callback_out(row)


@callbacks_v1_router.post("/flows/{flow_id}/callback/rotate", dependencies=[scope("write:flows")])
async def rotate_callback_secret(flow_id: str, deps: DepsDep, context: V1AuthDep) -> CallbackOut:
    """A new signing secret, returned once. The old one stops working at
    once, so deploy the new secret to the receiver straight after."""
    crypto = _crypto(deps)
    ws = deps.workspace_id
    async with _tx(deps) as conn:
        await _flow_or_404(conn, deps, flow_id)
        secret = _new_secret()
        row = (
            await conn.execute(
                text(
                    "UPDATE flow_callbacks SET secret_ciphertext = :secret, updated_at = now()"
                    f" WHERE flow_id = :flow AND workspace_id = :ws RETURNING {_CALLBACK_COLUMNS}"
                ),
                {
                    "flow": flow_id,
                    "ws": ws,
                    "secret": await crypto.encrypt(conn, ws, secret, aad=_aad(ws, flow_id)),
                },
            )
        ).first()
        if row is None:
            raise ApiError(404, "not_found", f"flow {flow_id} has no callback")
        await record_audit(
            conn,
            _audit_ctx(deps, context),
            action="flow.callback_secret_rotated",
            target_type="flow",
            target_id=flow_id,
        )
    return _callback_out(row, secret)


@callbacks_v1_router.delete(
    "/flows/{flow_id}/callback", status_code=204, dependencies=[scope("write:flows")]
)
async def delete_callback(flow_id: str, deps: DepsDep, context: V1AuthDep) -> Response:
    async with _tx(deps) as conn:
        await _flow_or_404(conn, deps, flow_id)
        deleted = (
            await conn.execute(
                text(
                    "DELETE FROM flow_callbacks WHERE flow_id = :flow AND workspace_id = :ws"
                    " RETURNING flow_id"
                ),
                {"flow": flow_id, "ws": deps.workspace_id},
            )
        ).first()
        if deleted is None:
            raise ApiError(404, "not_found", f"flow {flow_id} has no callback")
        await record_audit(
            conn,
            _audit_ctx(deps, context),
            action="flow.callback_removed",
            target_type="flow",
            target_id=flow_id,
        )
    return Response(status_code=204)
