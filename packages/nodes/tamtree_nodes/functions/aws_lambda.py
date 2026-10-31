"""§17.13 `aws_lambda` — the Cloud Function provider for AWS Lambda.

Calls a Lambda function in the customer's own account with keys the host
exchanged for it (`conn.aws_credentials`): an assumed role with a generated
ExternalId on an `aws_role` connection, or access keys on an `aws_sigv4` one.

Four decisions worth knowing before changing this file:

- **Buffered `Invoke`, not `InvokeWithResponseStream`.** Response streaming is
  native only to Node.js and custom runtimes, and heavy Python is the reason
  this provider exists. The reply is capped at Lambda's own 6 MB; a bigger
  result belongs in storage, returned as a link.
- **botocore never retries an invoke.** A retried invoke is a second run of
  the customer's code on the customer's bill; the step's retry policy decides,
  visibly, instead. Listing and describing keep botocore's standard retries.
- **The read timeout is the step's timeout plus a margin**, not botocore's
  60 s default, and TCP keepalive is on. Sync mode's 300 s ceiling keeps a
  call under the 350 s idle drop of NAT gateways and NLBs regardless.
- **A region is checked against botocore's own region list** and never
  becomes part of a hostname by itself; the endpoint is botocore's resolution
  for that region. AWS-native regional endpoints are trusted, as the S3
  connector already treats them.
"""

import asyncio
import base64
import json
import re
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, ClassVar

from tamtree_plugin_sdk import (
    Accepted,
    AwsCredentials,
    ExtensionManifest,
    FunctionConnection,
    FunctionNotFound,
    FunctionPage,
    FunctionRef,
    FunctionReply,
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
)
from tamtree_plugin_sdk.functions import FunctionError, FunctionMisconfigured

from tamtree_nodes.aws_regions import available_regions

if TYPE_CHECKING:
    from botocore.exceptions import ClientError  # type: ignore[import-untyped]

__all__ = ["LAMBDA_REGIONS", "AwsLambdaProvider", "LambdaClientFactory"]

_MB = 1024 * 1024
#: Lambda's own caps: 6 MB each way for a synchronous call, 1 MB for an
#: asynchronous (Event) one.
_SYNC_PAYLOAD = 6 * _MB
_ASYNC_PAYLOAD = 1 * _MB
_READ_MARGIN_S = 10.0
#: What Lambda retries a failed asynchronous run when nobody configured it.
_LAMBDA_DEFAULT_RETRIES = 2
_PAGE_SIZE = 50
_BILLED = re.compile(r"Billed Duration:\s*(\d+)\s*ms")
_THROTTLES = frozenset(
    {
        "TooManyRequestsException",
        "ThrottlingException",
        "EC2ThrottledException",
        "ResourceConflictException",
    }
)
_DENIED = frozenset({"AccessDeniedException", "AccessDenied", "UnrecognizedClientException"})

#: The commercial regions botocore knows Lambda in — data shipped with botocore,
#: never a user string. Read once, without importing boto3 (MO6): the node's
#: manifest lists these, so every role builds it, and only a call needs boto3.
LAMBDA_REGIONS: tuple[str, ...] = tuple(sorted(available_regions("lambda")))

#: `(credentials, region, read_timeout_s, invoke) -> a boto3 Lambda client`.
LambdaClientFactory = Callable[[AwsCredentials, str, float, bool], Any]


def _boto_client(
    credentials: AwsCredentials, region: str, read_timeout_s: float, invoke: bool
) -> Any:
    import boto3  # type: ignore[import-untyped]
    from botocore.config import Config  # type: ignore[import-untyped]

    config = Config(
        region_name=region,
        read_timeout=read_timeout_s,
        connect_timeout=10,
        tcp_keepalive=True,
        retries={"max_attempts": 1, "mode": "standard"} if invoke else {"mode": "standard"},
    )
    return boto3.client(
        "lambda",
        aws_access_key_id=credentials.access_key_id,
        aws_secret_access_key=credentials.secret_access_key,
        aws_session_token=credentials.session_token,
        config=config,
    )


class AwsLambdaProvider:
    """Calls Lambda functions. Registered as `aws_lambda`."""

    name: ClassVar[str] = "aws_lambda"
    credential_types: ClassVar[tuple[str, ...]] = ("aws_role", "aws_sigv4")

    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="aws_lambda",
        display_name="AWS Lambda",
        description="Functions in your own AWS account, called with a role Tamtree assumes.",
    )

    def __init__(self, client_factory: LambdaClientFactory | None = None) -> None:
        self._client_factory = client_factory or _boto_client
        # (region, name, qualifier) whose async retry setting was looked at.
        self._retries_checked: set[tuple[str, str, str | None]] = set()

    def limits(self) -> ProviderLimits:
        return ProviderLimits(
            sync_max_s=300,
            request_max_bytes=_SYNC_PAYLOAD,
            reply_max_bytes=_SYNC_PAYLOAD,
            async_request_max_bytes=_ASYNC_PAYLOAD,
            wait_modes=frozenset({"result", "callback", "nothing"}),
            regions=LAMBDA_REGIONS,
        )

    # -- listing ---------------------------------------------------------------

    async def list_functions(
        self, conn: FunctionConnection, *, region: str | None, cursor: str | None
    ) -> FunctionPage:
        where = self._region(conn, region)
        client = await self._client(conn, where, read_timeout_s=30.0, invoke=False)
        kwargs: dict[str, Any] = {"MaxItems": _PAGE_SIZE}
        if cursor:
            kwargs["Marker"] = cursor
        page = await self._call(client.list_functions, where, "the function list", **kwargs)
        return FunctionPage(
            functions=[_summary(entry, where) for entry in page.get("Functions", [])],
            next_cursor=page.get("NextMarker") or None,
        )

    async def describe(self, conn: FunctionConnection, ref: FunctionRef) -> FunctionSummary:
        where = self._region(conn, ref.region)
        client = await self._client(conn, where, read_timeout_s=30.0, invoke=False)
        kwargs: dict[str, Any] = {"FunctionName": self._name(ref)}
        if ref.qualifier:
            kwargs["Qualifier"] = ref.qualifier
        entry = await self._call(client.get_function_configuration, where, ref.name, **kwargs)
        return _summary(entry, where)

    # -- calling ---------------------------------------------------------------

    async def invoke(
        self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
    ) -> FunctionReply | Accepted | PollHandle:
        asynchronous = call.wait in ("callback", "nothing")
        limit = _ASYNC_PAYLOAD if asynchronous else _SYNC_PAYLOAD
        if len(call.body) > limit:
            kind = "an asynchronous" if asynchronous else "a"
            raise FunctionRequestTooLarge(
                f"The request to {ref.name} is {len(call.body):,} bytes; Lambda accepts "
                f"up to {limit:,} for {kind} call. Send one call per item, or pass large "
                "data as a file.",
                limit=limit,
            )
        where = self._region(conn, ref.region)
        client = await self._client(
            conn, where, read_timeout_s=call.timeout_s + _READ_MARGIN_S, invoke=True
        )
        kwargs: dict[str, Any] = {
            "FunctionName": self._name(ref),
            "InvocationType": "Event" if asynchronous else "RequestResponse",
            "Payload": call.body,
            "ClientContext": _client_context(call.idempotency_key),
        }
        if not asynchronous:
            kwargs["LogType"] = "Tail"
        if ref.qualifier:
            kwargs["Qualifier"] = ref.qualifier
        response = await self._call(client.invoke, where, ref.name, **kwargs)
        if asynchronous:
            warning = (
                await self._retry_warning(conn, ref, where) if call.wait == "callback" else None
            )
            return Accepted(
                request_id=response.get("ResponseMetadata", {}).get("RequestId"),
                warnings=[warning] if warning else [],
            )
        payload = response.get("Payload")
        body = await asyncio.to_thread(payload.read) if payload is not None else b""
        logs, billed = _tail(response.get("LogResult"))
        if response.get("FunctionError"):
            return FunctionReply(
                status="function_error",
                body=body,
                logs=logs,
                billed_ms=billed,
                function_error=_error_excerpt(body, response["FunctionError"]),
            )
        return FunctionReply(
            status="ok",
            body=body,
            content_type="application/json",
            logs=logs,
            billed_ms=billed,
        )

    async def poll(self, conn: FunctionConnection, handle: PollHandle) -> PollStatus:
        raise FunctionMisconfigured(
            "Lambda has no status URL to poll. Long jobs call back when they finish."
        )

    # -- helpers ---------------------------------------------------------------

    async def _retry_warning(
        self, conn: FunctionConnection, ref: FunctionRef, region: str
    ) -> str | None:
        """§3.4: Lambda retries a failed asynchronous run twice by default, so
        one callback step can run the customer's function — and bill them —
        three times. Looked at once per function per worker, after the call
        has gone: it is advice, so a failed look (keys without
        `lambda:GetFunctionEventInvokeConfig`, a blip) says nothing."""
        from botocore.exceptions import ClientError  # type: ignore[import-untyped]

        key = (region, self._name(ref), ref.qualifier)
        if key in self._retries_checked:
            return None
        self._retries_checked.add(key)
        kwargs: dict[str, Any] = {"FunctionName": key[1]}
        if ref.qualifier:
            kwargs["Qualifier"] = ref.qualifier
        try:
            client = await self._client(conn, region, read_timeout_s=30.0, invoke=False)
            config = await asyncio.to_thread(client.get_function_event_invoke_config, **kwargs)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") != "ResourceNotFoundException":
                return None
            config = {}  # never configured: Lambda's defaults apply
        except Exception:  # advice only; the call already went
            return None
        retries = config.get("MaximumRetryAttempts", _LAMBDA_DEFAULT_RETRIES)
        if retries == 0:
            return None
        times = "time" if retries == 1 else "times"
        return (
            f"{ref.name} is set to retry a failed asynchronous run {retries} more {times}, so "
            "one step can run it, and be billed for it, more than once. Set its asynchronous "
            "retry attempts to 0 in Lambda; this step's own retries then decide."
        )

    def _region(self, conn: FunctionConnection, region: str | None) -> str:
        # `region` on an `aws_role` connection, `aws_region_name` on access keys
        # (the field name Bedrock's `aws_sigv4` payload already uses).
        default = conn.fields.get("region") or conn.fields.get("aws_region_name")
        chosen = (region or default or "").strip()
        if not chosen:
            raise FunctionMisconfigured("Choose the AWS region this function runs in.")
        if chosen not in LAMBDA_REGIONS:
            raise FunctionMisconfigured(f"{chosen!r} is not an AWS region that runs Lambda.")
        return chosen

    def _name(self, ref: FunctionRef) -> str:
        if not ref.name.strip():
            raise FunctionMisconfigured("Choose the Lambda function this step calls.")
        return ref.name.strip()

    async def _client(
        self, conn: FunctionConnection, region: str, *, read_timeout_s: float, invoke: bool
    ) -> Any:
        credentials = await conn.aws_credentials(region)
        return self._client_factory(credentials, region, read_timeout_s, invoke)

    async def _call(self, method: Callable[..., Any], region: str, what: str, **kwargs: Any) -> Any:
        from botocore.exceptions import (  # type: ignore[import-untyped]
            BotoCoreError,
            ClientError,
            ConnectTimeoutError,
            EndpointConnectionError,
            ReadTimeoutError,
        )

        try:
            return await asyncio.to_thread(method, **kwargs)
        except ClientError as error:
            raise _classify(error, what, region) from error
        except ReadTimeoutError as error:
            raise FunctionTimedOut(f"{what} did not answer in time.") from error
        except (EndpointConnectionError, ConnectTimeoutError) as error:
            raise FunctionUnreachable(f"Could not reach Lambda in {region}.") from error
        except BotoCoreError as error:
            raise FunctionUnreachable(f"Calling {what} failed: {type(error).__name__}.") from error


def _classify(error: "ClientError", what: str, region: str) -> FunctionError:
    details = error.response.get("Error", {})
    code = details.get("Code", "")
    message = details.get("Message", "")
    if code in _THROTTLES:
        return FunctionThrottled(f"Lambda is throttling calls to {what} ({code}).")
    if code in _DENIED:
        return FunctionTrustError(
            f"AWS refused the call to {what}: {message or code}",
            missing=f"lambda:InvokeFunction and lambda:ListFunctions for {what} in {region}",
        )
    if code == "ResourceNotFoundException":
        return FunctionNotFound(f"{what} was not found in {region}.")
    if code == "RequestTooLargeException":
        return FunctionRequestTooLarge(
            f"{what}: {message or 'the request is too large'}", limit=_SYNC_PAYLOAD
        )
    return FunctionError(f"Lambda refused {what}: {code or 'error'} {message}".strip())


def _client_context(idempotency_key: str) -> str:
    """Lambda's ClientContext: base64 JSON, where `custom` reaches the handler
    as `context.client_context.custom` — the idempotency key's second route."""
    return base64.b64encode(
        json.dumps({"custom": {"idempotency_key": idempotency_key}}).encode()
    ).decode()


def _tail(log_result: str | None) -> tuple[list[str], int | None]:
    """The last 4 KB of the function's log (LogType=Tail): the user's lines,
    and the billed duration from the REPORT line."""
    if not log_result:
        return [], None
    text = base64.b64decode(log_result).decode(errors="replace")
    billed_match = _BILLED.search(text)
    lines = [
        line
        for line in text.splitlines()
        if line.strip()
        and not line.startswith(("START RequestId", "END RequestId", "REPORT RequestId"))
    ]
    return lines, int(billed_match.group(1)) if billed_match else None


def _error_excerpt(body: bytes, kind: str) -> str:
    """Lambda's error payload is `{"errorType", "errorMessage", ...}`."""
    try:
        parsed = json.loads(body or b"{}")
    except ValueError:
        return f"{kind}: {body[:300].decode(errors='replace')}"
    if isinstance(parsed, dict) and parsed.get("errorMessage"):
        return f"{parsed.get('errorType', kind)}: {parsed['errorMessage']}"
    return kind


def _summary(entry: dict[str, Any], region: str) -> FunctionSummary:
    name = str(entry.get("FunctionName", ""))
    return FunctionSummary(
        ref=FunctionRef(name=name, region=region),
        label=name,
        description=str(entry.get("Description") or ""),
        runtime=entry.get("Runtime"),
        timeout_s=entry.get("Timeout"),
        memory_mb=entry.get("MemorySize"),
    )
