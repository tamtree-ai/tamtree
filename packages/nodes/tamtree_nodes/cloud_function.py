"""§17.13 Cloud Function node — run heavy or custom code in the user's own cloud.

`tamtree.cloud_function` calls a function the user runs in *their* account (a
Lambda, a Cloud Run service, an Azure Function, any HTTPS endpoint) and turns
its reply into items. The provider owns the isolation boundary and the user
owns the bill, so this is an ordinary activity step: no `ToolRuntime`, no
sandbox. What the node owns is predictability — one envelope every function
sees, one set of ceilings checked before anything is sent, and one sentence per
failure that names the function and what to change.

**Envelope mode** sends the same `items` / `inputs` / `variables` a Code step
and an App receive (`EnvelopeRequest`, v1) and reads an `EnvelopeResponse`
back, leniently: a bare JSON array is the items, and an item without a `json`
key is wrapped in one. **Raw mode** sends the mapped body as-is, so a function
written for something else works unchanged.

**Every refusal is classified** through the two SDK seams. A configuration the
author must edit — no connection, a missing permission, a request too large —
is a `NodeConfigurationError` and is never retried. A call that ran into
trouble — the function failed, the platform throttled, the network dropped —
is a `StepExecutionError`, and the step's own retry setting decides.

**Long jobs suspend the step** (§17.13 step suspension). With *Wait for: A
callback*, the envelope carries a single-use `callback.url`; the function (or
whatever it hands the job to) POSTs its result there, and the step finishes in
`resume`. With *Wait for: Polling*, the provider's 202 + status URL is parked,
and `poll` checks it on a growing schedule. Either way the step holds no worker
while it waits, up to *Give up after*. One suspension belongs to one step, so a
long job is always one call with all the items.
"""

import asyncio
import hashlib
import json
from collections.abc import Mapping
from typing import Any, ClassVar

import httpx
from pydantic import ValidationError
from tamtree_plugin_sdk import (
    SYNC_CEILING_S,
    Accepted,
    AwsCredentials,
    CallbackWait,
    EnvelopeCallback,
    EnvelopeItem,
    EnvelopeRequest,
    EnvelopeResponse,
    EnvelopeRun,
    ExecutionContext,
    FunctionNotFound,
    FunctionProvider,
    FunctionRef,
    FunctionReply,
    FunctionReplyTooLarge,
    FunctionRequestTooLarge,
    FunctionTrustError,
    IdentityUnavailable,
    Invocation,
    Item,
    NodeConfigurationError,
    NodeManifest,
    PollHandle,
    PollOutcome,
    PollWait,
    ResumeEvent,
    StepExecutionError,
)
from tamtree_plugin_sdk.functions import FunctionError, FunctionMisconfigured

from tamtree_nodes.code import build_inputs
from tamtree_nodes.functions.aws_identity import aws_credentials_for
from tamtree_nodes.functions.aws_lambda import LAMBDA_REGIONS
from tamtree_nodes.utility import _manifest

__all__ = ["CloudFunctionNode", "parse_reply"]

#: What a step may wait for (§1.1). A provider may offer fewer (`limits()`).
_WAIT_MODES = ("result", "callback", "polling", "nothing")
_LONG_JOB = ("callback", "polling")
_MAX_WAIT_DEFAULT_S = 3600.0
_MAX_WAIT_CAP_S = 7 * 24 * 3600
_MAX_CONCURRENCY = 32
_EXCERPT = 300


class CloudFunctionNode:
    """Registered as `tamtree.cloud_function`."""

    name: ClassVar[str] = "tamtree.cloud_function"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.cloud_function",
        display_name="Cloud Function",
        description=(
            "Calls a function in your own cloud account — AWS Lambda or any HTTPS "
            "endpoint today, Google Cloud Run and Azure Functions next — and turns its "
            "reply into items. The function sees `items`, `inputs` and `variables`, "
            "the same shape a Code step sees."
        ),
        category="Flow",
        # One slot per connection type a provider accepts; the step binds the
        # one its provider needs, and `_StepConnection.bind` picks it up.
        credentials=[
            {"type": "https_function", "required": False},
            {"type": "aws_role", "required": False},
            {"type": "aws_sigv4", "required": False},
        ],
        params=[
            {
                "name": "provider",
                "label": "Where it runs",
                "type": "options",
                "default": "https",
                "options": [
                    {"value": "https", "label": "HTTPS endpoint"},
                    {"value": "aws_lambda", "label": "AWS Lambda"},
                ],
            },
            {
                # A list, not a text box (spec §1.1): the regions botocore knows
                # Lambda in are the only ones the provider accepts anyway
                # (`AwsLambdaProvider._region`). The panel keeps its fx toggle
                # for a region that comes from data.
                "name": "region",
                "label": "Region",
                "type": "options",
                "default": "",
                "options": [
                    {"value": "", "label": "Connection's default"},
                    *({"value": region, "label": region} for region in LAMBDA_REGIONS),
                ],
                "display_options": {"show": {"provider": ["aws_lambda"]}},
            },
            {
                "name": "function",
                "label": "Function",
                "type": "string",
                "default": "",
                "description": (
                    "On AWS Lambda, the function's name: pick one the connection can "
                    "see, or type one it can call. On an HTTPS endpoint, leave blank to "
                    "call the connection's URL, or add a path such as /resize. Calls "
                    "only ever go to the connection's own host."
                ),
            },
            {
                "name": "mode",
                "label": "Send",
                "type": "options",
                "default": "envelope",
                "options": [
                    {"value": "envelope", "label": "Items, inputs and variables"},
                    {"value": "raw", "label": "A body I build"},
                ],
                "description": (
                    "Items, inputs and variables is the shape a Code step sees. "
                    "Choose a body you build for a function written for something else."
                ),
            },
            {
                # Labelled and described as the Code and App nodes' are: the
                # same binding, resolved by the same engine at the same moment.
                "name": "input_data",
                "label": "Inputs",
                "type": "collection",
                "default": [],
                "display_options": {"show": {"mode": ["envelope"]}},
                "description": (
                    "Tamtree works these out before the call, then sends them. The "
                    "function just reads the value."
                ),
            },
            {
                "name": "body",
                "label": "Body",
                "type": "json",
                "default": {},
                "display_options": {"show": {"mode": ["raw"]}},
            },
            {
                "name": "wait_for",
                "label": "Wait for",
                "type": "options",
                "default": "result",
                "options": [
                    {"value": "result", "label": "The result"},
                    {"value": "callback", "label": "A callback when it finishes"},
                    {"value": "polling", "label": "Polling until it finishes"},
                    {"value": "nothing", "label": "Nothing (start it and move on)"},
                ],
            },
            {
                "name": "timeout_s",
                "label": "Timeout (seconds)",
                "type": "number",
                "default": 60,
                # 300 s, whatever the cloud allows: a sync call is idle for as
                # long as the function runs, and common network paths drop an
                # idle connection at 350 s (`SYNC_CEILING_S`).
                "max_value": SYNC_CEILING_S,
                "display_options": {"show": {"wait_for": ["result"]}},
                "description": (
                    "Up to 300 seconds (5 minutes). For a longer job, wait for a callback "
                    "or poll instead."
                ),
            },
            {
                "name": "max_wait_s",
                "label": "Give up after (seconds)",
                "type": "number",
                "default": _MAX_WAIT_DEFAULT_S,
                "max_value": _MAX_WAIT_CAP_S,
                "display_options": {"show": {"wait_for": list(_LONG_JOB)}},
                "description": (
                    "How long the step waits for the job to finish. Nothing runs on "
                    "Tamtree while it waits."
                ),
            },
            {
                "name": "batch",
                "label": "Calls",
                "type": "options",
                "default": "per_run",
                "options": [
                    {"value": "per_run", "label": "One call with all items"},
                    {"value": "per_item", "label": "One call per item"},
                ],
            },
            {
                "name": "max_concurrency",
                "label": "Calls at once",
                "type": "number",
                "default": 4,
                "max_value": _MAX_CONCURRENCY,
                "display_options": {"show": {"batch": ["per_item"]}},
            },
            {
                "name": "max_invocations",
                "label": "Most calls per run",
                "type": "number",
                "default": 100,
                "description": (
                    "A guard for your bill: the step refuses to start more calls than "
                    "this in one run."
                ),
            },
        ],
        # §1.2 (review R7): refused at save, and again when the step runs.
        constraints=[
            {
                "when": {"batch": ["per_item"], "wait_for": list(_LONG_JOB)},
                "message": (
                    "A step that waits for a callback or polls makes one call with all "
                    "its items. Set Calls to 'One call with all items'."
                ),
            },
            {
                "when": {"mode": ["raw"], "wait_for": ["callback"]},
                "message": (
                    "A body you build has no envelope to carry the callback URL. Wait for "
                    "nothing here, and add a Wait step set to 'Until a webhook is called' "
                    "with {{ $execution.resume_url }} in this body."
                ),
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        provider_name = str(ctx.param("provider") or "https")
        provider = ctx.function_provider(provider_name)
        if provider is None:
            raise NodeConfigurationError(
                f"Cloud Function: the {provider_name!r} provider is not installed on this Tamtree."
            )
        conn = await _StepConnection.bind(ctx, provider)
        limits = provider.limits()

        wait = str(ctx.param("wait_for") or "result")
        if wait not in _WAIT_MODES or wait not in limits.wait_modes:
            raise NodeConfigurationError(
                f"Cloud Function: waiting for {wait!r} is not available here; choose "
                "the result, or nothing."
            )
        timeout_s = _number(ctx, "timeout_s", default=60)
        if not 0 < timeout_s <= limits.sync_max_s:
            raise NodeConfigurationError(
                f"Cloud Function: the timeout is {timeout_s:g} s; this provider waits "
                f"at most {limits.sync_max_s} s for a result."
            )

        items = ctx.input_items() or [Item()]
        per_item = str(ctx.param("batch") or "per_run") == "per_item"
        mode = str(ctx.param("mode") or "envelope")
        if wait in _LONG_JOB:
            if per_item:
                raise NodeConfigurationError(
                    "Cloud Function: a step that waits for a callback or polls makes one "
                    "call with all its items. Set Calls to 'One call with all items'."
                )
            if mode == "raw" and wait == "callback":
                raise NodeConfigurationError(
                    "Cloud Function: a body you build has no envelope to carry the callback "
                    "URL. Wait for nothing, and add a Wait step set to 'Until a webhook is "
                    "called'."
                )
        batches = [[item] for item in items] if per_item else [items]
        cap = int(_number(ctx, "max_invocations", default=100))
        if len(batches) > cap:
            raise NodeConfigurationError(
                f"Cloud Function: this step would make {len(batches)} calls, and its "
                f"limit is {cap}. Raise 'Most calls per run', or send one call with "
                "all items."
            )

        ref = FunctionRef(
            name=str(ctx.param("function") or "").strip(),
            region=str(ctx.param("region") or "").strip() or None,
        )
        if wait in _LONG_JOB:
            return await _start_long_job(
                ctx, provider_name, provider, conn, ref, items, mode, wait, timeout_s
            )
        concurrency = max(1, min(int(_number(ctx, "max_concurrency", default=4)), _MAX_CONCURRENCY))
        gate = asyncio.Semaphore(concurrency if per_item else 1)

        async def one(index: int, batch: list[Item]) -> list[Item]:
            if mode == "raw":
                body = _raw_body(ctx, batch)
                key = _idempotency_key(ctx, index, body)
            else:
                key = _idempotency_key(ctx, index, _items_content(batch))
                body = _envelope_body(ctx, batch, key)
            call = Invocation(
                body=body,
                idempotency_key=key,
                wait="nothing" if wait == "nothing" else "result",
                timeout_s=timeout_s,
                # Raw mode has no envelope to carry `run.mode`; this is the
                # provider's copy of the same fact.
                test=ctx.run_mode() == "test",
            )
            async with gate:
                result = await _invoke(provider, conn, ref, call)
            if isinstance(result, Accepted | PollHandle):
                return batch  # started, not awaited: the items move on unchanged
            return _items_from(ctx, result, mode, ref)

        results = await asyncio.gather(*(one(i, batch) for i, batch in enumerate(batches)))
        return {"main": [item for chunk in results for item in chunk]}

    async def resume(self, ctx: ExecutionContext, event: ResumeEvent) -> dict[str, list[Item]]:
        """§17.13: the function called back. Its body is read exactly as a
        sync reply is — an `EnvelopeResponse`, leniently — so a function can
        answer the same way whichever mode it was called in."""
        state = ctx.state()
        items, logs, error = parse_reply(
            event.body, event.content_type, mode=str(state.get("mode") or "envelope")
        )
        warnings = [f"Warning: {warning}" for warning in state.get("warnings") or []]
        if warnings or logs:
            ctx.report_logs([*warnings, *logs])
        if error is not None:
            raise StepExecutionError(f"Cloud Function: the function reported an error: {error}")
        return {"main": items}

    async def poll(self, ctx: ExecutionContext) -> PollOutcome:
        """§17.13: one look at the job's status URL."""
        state = ctx.state()
        provider_name = str(state.get("provider") or "")
        provider = ctx.function_provider(provider_name)
        if provider is None:
            raise NodeConfigurationError(
                f"Cloud Function: the {provider_name!r} provider is no longer installed."
            )
        conn = await _StepConnection.bind(ctx, provider)
        handle = PollHandle.model_validate(state.get("handle") or {})
        try:
            status = await provider.poll(conn, handle)
        except FunctionError as error:
            raise StepExecutionError(
                f"Cloud Function: checking on the job failed: {error}"
            ) from error
        if not status.done:
            return PollOutcome(done=False, retry_after_s=status.retry_after_s)
        if status.reply is None:
            raise StepExecutionError("Cloud Function: the job finished without a result.")
        ref = FunctionRef(name=str(state.get("function") or ""), region=state.get("region"))
        items = _items_from(ctx, status.reply, str(state.get("mode") or "envelope"), ref)
        return PollOutcome(done=True, output={"main": items})


async def _start_long_job(
    ctx: ExecutionContext,
    provider_name: str,
    provider: FunctionProvider,
    conn: "_StepConnection",
    ref: FunctionRef,
    items: list[Item],
    mode: str,
    wait: str,
    timeout_s: float,
) -> dict[str, list[Item]]:
    """§17.13: start a long job with one call, then suspend the step. A
    function that answers at once anyway (a 200 with a body) simply finishes
    the step; the platform revokes the resume URL nobody will use."""
    max_wait_s = _number(ctx, "max_wait_s", default=_MAX_WAIT_DEFAULT_S)
    if not 0 < max_wait_s <= _MAX_WAIT_CAP_S:
        raise NodeConfigurationError(
            f"Cloud Function: 'Give up after' is {max_wait_s:g} s; it must be between 1 s "
            f"and {_MAX_WAIT_CAP_S} s (7 days)."
        )
    handle = None
    if wait == "callback":
        # Only a connection with a signing secret can vouch for a callback;
        # naming another would make the resume route decrypt it for nothing.
        signing = conn.credential_type if conn.fields.get("signing_secret") else None
        handle = await ctx.prepare_resume(max_wait_s=max_wait_s, signing_connection=signing)
    if mode == "raw":
        body = _raw_body(ctx, items)
        key = _idempotency_key(ctx, 0, body)
    else:
        key = _idempotency_key(ctx, 0, _items_content(items))
        callback = (
            None
            if handle is None
            else EnvelopeCallback(url=handle.url, expires_at=handle.expires_at)
        )
        body = _envelope_body(ctx, items, key, callback=callback)
    call = Invocation(
        body=body,
        idempotency_key=key,
        wait="callback" if wait == "callback" else "polling",
        timeout_s=timeout_s,
        test=ctx.run_mode() == "test",
    )
    result = await _invoke(provider, conn, ref, call)
    if isinstance(result, FunctionReply):
        return {"main": _items_from(ctx, result, mode, ref)}
    state: dict[str, Any] = {
        "provider": provider_name,
        "mode": mode,
        "function": ref.name,
        "region": ref.region,
    }
    if wait == "callback" and isinstance(result, Accepted) and handle is not None:
        # Logs reported now would be dropped with the suspended half, so the
        # provider's advice waits in the state and `resume` reports it.
        if result.warnings:
            state["warnings"] = result.warnings
        ctx.suspend(CallbackWait(handle=handle), state=state)
    if wait == "polling" and isinstance(result, PollHandle):
        ctx.suspend(
            PollWait(first_after_s=max(1.0, result.retry_after_s or 5.0), max_wait_s=max_wait_s),
            state={**state, "handle": result.model_dump(mode="json")},
        )
    raise StepExecutionError(
        f"Cloud Function: {ref.name} did not start a job the step can wait on "
        f"({type(result).__name__}); check Wait for."
    )


# -- the connection a provider is handed ---------------------------------------


class _StepConnection:
    """`FunctionConnection` over one step's context: the bound credential, the
    context's egress-checked client, and nothing a provider could widen."""

    def __init__(
        self, ctx: ExecutionContext, credential_type: str, fields: Mapping[str, str]
    ) -> None:
        self._ctx = ctx
        self.credential_type = credential_type
        self.workspace_id = ctx.workspace_id
        # The step, not the stored credential's id: a node never sees that id,
        # and nothing a provider does may depend on it.
        self.connection_id = f"{ctx.node_id}:{credential_type}"
        self._fields = dict(fields)

    @classmethod
    async def bind(cls, ctx: ExecutionContext, provider: FunctionProvider) -> "_StepConnection":
        for credential_type in provider.credential_types:
            try:
                fields = await ctx.credential(credential_type)
            except KeyError:
                continue
            return cls(ctx, credential_type, fields)
        wanted = " or ".join(provider.credential_types)
        raise NodeConfigurationError(
            f"Cloud Function: choose a connection for this step ({wanted})."
        )

    @property
    def fields(self) -> Mapping[str, str]:
        return self._fields

    def http(self) -> httpx.AsyncClient:
        return self._ctx.http()

    async def validate_egress(self, host: str, port: int = 443) -> None:
        await self._ctx.validate_egress(host, port)

    async def identity_token(self, audience: str) -> str:
        raise IdentityUnavailable("keyless identity is not available yet")

    async def aws_credentials(self, region: str) -> AwsCredentials:
        """Keys for one region: an assumed role (no keys stored) on an
        `aws_role` connection, or the stored keys on an `aws_sigv4` one."""
        return await aws_credentials_for(
            self.credential_type,
            self._fields,
            region=region,
            session_name=f"tamtree-{self._ctx.run_id}",
        )


# -- one call ------------------------------------------------------------------


async def _invoke(
    provider: FunctionProvider, conn: _StepConnection, ref: FunctionRef, call: Invocation
) -> FunctionReply | Accepted | PollHandle:
    """The provider's refusals, each through the seam that says who must act."""
    try:
        return await provider.invoke(conn, ref, call)
    except (
        FunctionTrustError,
        FunctionNotFound,
        FunctionRequestTooLarge,
        FunctionReplyTooLarge,
        FunctionMisconfigured,
    ) as error:
        raise NodeConfigurationError(f"Cloud Function: {error}") from error
    except IdentityUnavailable as error:
        raise NodeConfigurationError(
            f"Cloud Function: the connection cannot be used here: {error}."
        ) from error
    except FunctionError as error:
        # Throttled, unreachable, timed out, or an answer the step could not
        # use: the call may well succeed on another attempt.
        raise StepExecutionError(f"Cloud Function: {error}") from error


def _raw_body(ctx: ExecutionContext, batch: list[Item]) -> bytes:
    body = ctx.param("body", item=batch[0] if len(batch) == 1 else None)
    return json.dumps(body, default=str).encode()


def _items_content(batch: list[Item]) -> bytes:
    return json.dumps([item.json_ for item in batch], sort_keys=True, default=str).encode()


def _envelope_body(
    ctx: ExecutionContext,
    batch: list[Item],
    key: str,
    *,
    callback: EnvelopeCallback | None = None,
) -> bytes:
    if any(item.binary for item in batch):
        raise NodeConfigurationError(
            "Cloud Function: these items carry file attachments, which Cloud Function "
            "steps do not send yet. Remove them first, or pass a link instead."
        )
    try:
        inputs = build_inputs(ctx.param("input_data"))
    except ValueError as error:
        raise NodeConfigurationError(f"Cloud Function: {error}") from error
    request = EnvelopeRequest(
        items=[EnvelopeItem.model_validate({"json": item.json_}) for item in batch],
        inputs=inputs,
        variables=ctx.variables(),
        run=EnvelopeRun(
            run_id=ctx.run_id,
            step_id=ctx.node_id,
            attempt=1,
            mode=ctx.run_mode(),
            workspace_id=ctx.workspace_id,
        ),
        idempotency_key=key,
        callback=callback,
    )
    return request.model_dump_json(by_alias=True, exclude_none=True).encode()


def _idempotency_key(ctx: ExecutionContext, index: int, content: bytes) -> str:
    """Stable across every retry of the same call, and different whenever its
    content is. Derived from the content rather than from a step path because a
    node cannot see which loop pass it is in — a key of run and step alone would
    hand pass three the result a deduplicating function cached for pass one."""
    digest = hashlib.sha256()
    for part in (ctx.workspace_id, ctx.run_id, ctx.node_id, str(index)):
        digest.update(part.encode() + b"\0")
    digest.update(content)
    return digest.hexdigest()


# -- the reply -----------------------------------------------------------------


def _items_from(
    ctx: ExecutionContext, reply: FunctionReply, mode: str, ref: FunctionRef
) -> list[Item]:
    if reply.status == "function_error":
        if reply.logs:
            ctx.report_logs(reply.logs)
        detail = (reply.function_error or "").strip()[:_EXCERPT]
        raise StepExecutionError(
            f"Cloud Function: the function failed{': ' + detail if detail else '.'}"
        )
    items, logs, error = parse_reply(reply.body, reply.content_type, mode=mode)
    if logs or reply.logs:
        ctx.report_logs([*reply.logs, *logs])
    if reply.billed_ms is not None:
        ctx.logger.info("cloud function %s billed %d ms", ref.name, reply.billed_ms)
    if error is not None:
        raise StepExecutionError(f"Cloud Function: the function reported an error: {error}")
    return items


def parse_reply(
    body: bytes, content_type: str | None, *, mode: str
) -> tuple[list[Item], list[str], str | None]:
    """A function's reply as `(items, logs, error)`.

    Envelope mode reads an `EnvelopeResponse`, leniently: a bare JSON array is
    the items, and an item without a `json` key is wrapped in one. Raw mode
    turns whatever came back into items without asking it to follow a shape.
    A reply is untrusted input, so a malformed one is a sentence quoting its
    start, never a traceback.
    """
    text: str | None
    try:
        text = body.decode()
    except UnicodeDecodeError:
        text = None
    parsed: Any = None
    is_json = False
    if text is not None and text.strip():
        try:
            parsed = json.loads(text)
            is_json = True
        except ValueError:
            is_json = False

    if mode == "raw":
        if not is_json:
            if text is None:
                raise StepExecutionError(
                    "Cloud Function: the function replied with binary data, which a "
                    "raw call cannot turn into items."
                )
            return ([Item.model_validate({"json": {"body": text}})] if text else []), [], None
        if isinstance(parsed, list):
            return [_raw_item(value) for value in parsed], [], None
        return [_raw_item(parsed)], [], None

    if text is not None and not text.strip():
        return [], [], None
    if not is_json:
        raise StepExecutionError(
            f"Cloud Function: the reply is not JSON. It starts: {(text or repr(body[:60]))[:120]!r}"
        )
    if isinstance(parsed, list):
        parsed = {"items": parsed}
    if not isinstance(parsed, dict):
        raise StepExecutionError(
            "Cloud Function: the reply must be an object with `items`, or a list of items."
        )
    raw_items = parsed.get("items", [])
    if isinstance(raw_items, list):
        parsed["items"] = [
            value if isinstance(value, dict) and "json" in value else {"json": value}
            for value in raw_items
        ]
    try:
        response = EnvelopeResponse.model_validate(parsed)
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first.get("loc", ()))
        raise StepExecutionError(
            f"Cloud Function: the reply's {where or 'shape'} is not valid: {first.get('msg')}"
        ) from error
    items = [_envelope_item(item) for item in response.items]
    return items, response.logs, response.error.message if response.error else None


def _envelope_item(item: EnvelopeItem) -> Item:
    # Reply attachments arrive as URLs; fetching them into storage lands with
    # binary support. Until then the URLs stay visible on the item's JSON.
    json_ = dict(item.json_)
    if item.binary:
        json_.setdefault("_files", {name: ref.url for name, ref in item.binary.items()})
    return Item.model_validate({"json": json_})


def _raw_item(value: Any) -> Item:
    return Item.model_validate({"json": value if isinstance(value, dict) else {"result": value}})


def _number(ctx: ExecutionContext, name: str, *, default: float) -> float:
    value = ctx.param(name)
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError) as error:
        raise NodeConfigurationError(f"Cloud Function: {name} must be a number") from error
