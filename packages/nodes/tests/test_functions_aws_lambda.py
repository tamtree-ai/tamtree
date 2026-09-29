"""§17.13 the `aws_lambda` function provider, over a fake boto3 client: the
contract suite, plus what Lambda specifically needs — no botocore retry of an
invoke, the idempotency key in ClientContext, the log tail and billed duration,
and a region that is checked, never trusted."""

import base64
import io
import json
from typing import Any

import pytest
from botocore.exceptions import ClientError  # type: ignore[import-untyped]
from tamtree_nodes.functions import AwsLambdaProvider
from tamtree_plugin_sdk import (
    Accepted,
    AwsCredentials,
    FunctionConnection,
    FunctionMisconfigured,
    FunctionProvider,
    FunctionRef,
    FunctionReply,
    FunctionRequestTooLarge,
    Invocation,
)
from tamtree_plugin_sdk.testing import (
    FakeFunctionConnection,
    FunctionProviderContract,
    FunctionScenario,
)

KEYS = AwsCredentials(access_key_id="AKIA", secret_access_key="s", session_token="t")
LOG = (
    "START RequestId: 1\nresized 3 images\nEND RequestId: 1\n"
    "REPORT RequestId: 1\tBilled Duration: 1234 ms\n"
)


def _error(code: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": code}}, "Invoke")


class FakeLambda:
    """Answers each call from a queue; records what it was asked."""

    def __init__(self, answers: list[Any]) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def _next(self, method: str, kwargs: dict[str, Any]) -> Any:
        self.calls.append((method, kwargs))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def list_functions(self, **kwargs: Any) -> Any:
        return self._next("list_functions", kwargs)

    def get_function_configuration(self, **kwargs: Any) -> Any:
        return self._next("get_function_configuration", kwargs)

    def invoke(self, **kwargs: Any) -> Any:
        return self._next("invoke", kwargs)

    def get_function_event_invoke_config(self, **kwargs: Any) -> Any:
        return self._next("get_function_event_invoke_config", kwargs)


def _ok(payload: Any, log: str = LOG) -> dict[str, Any]:
    return {
        "StatusCode": 200,
        "Payload": io.BytesIO(json.dumps(payload).encode()),
        "LogResult": base64.b64encode(log.encode()).decode(),
    }


def _answers(scenario: FunctionScenario) -> list[Any]:
    answers: dict[str, list[Any]] = {
        "list": [
            {"Functions": [{"FunctionName": "tamtree-a"}], "NextMarker": "m2"},
            {"Functions": [{"FunctionName": "tamtree-b", "Timeout": 900}]},
        ],
        "ok": [_ok({"items": []})],
        "function_error": [
            {
                "StatusCode": 200,
                "FunctionError": "Unhandled",
                "Payload": io.BytesIO(
                    json.dumps({"errorType": "KeyError", "errorMessage": "'order_id'"}).encode()
                ),
            }
        ],
        "throttled": [_error("TooManyRequestsException")],
        "untrusted": [_error("AccessDeniedException")],
        "accepted": [{"StatusCode": 202, "ResponseMetadata": {"RequestId": "req-1"}}],
        "poll": [],
    }
    return answers[scenario]


class _Factory:
    def __init__(self, client: FakeLambda) -> None:
        self.client = client
        self.made: list[tuple[str, float, bool]] = []

    def __call__(self, creds: AwsCredentials, region: str, timeout: float, invoke: bool) -> Any:
        assert creds == KEYS
        self.made.append((region, timeout, invoke))
        return self.client


def _setup(answers: list[Any]) -> tuple[AwsLambdaProvider, FakeFunctionConnection, _Factory]:
    factory = _Factory(FakeLambda(answers))
    conn = FakeFunctionConnection(
        credential_type="aws_role", fields={"region": "us-east-1"}, aws=KEYS
    )
    return AwsLambdaProvider(client_factory=factory), conn, factory


def _call(wait: str = "result", body: bytes = b'{"v": 1}') -> Invocation:
    return Invocation(body=body, idempotency_key="idem-1", wait=wait, timeout_s=60)  # type: ignore[arg-type]


class TestAwsLambdaContract(FunctionProviderContract):
    def setup_method(self) -> None:
        self._fakes: dict[int, FakeLambda] = {}

    def make_provider(self) -> FunctionProvider:
        return AwsLambdaProvider(client_factory=lambda creds, region, t, invoke: self._client)

    def make_connection(self, scenario: FunctionScenario) -> FunctionConnection:
        self._client = FakeLambda(_answers(scenario))
        conn = FakeFunctionConnection(
            credential_type="aws_role", fields={"region": "us-east-1"}, aws=KEYS
        )
        self._fakes[id(conn)] = self._client
        return conn

    def function_ref(self) -> FunctionRef:
        return FunctionRef(name="tamtree-echo")

    def network_calls(self, conn: FunctionConnection) -> int:
        return len(self._fakes[id(conn)].calls)


async def test_an_invoke_carries_the_key_and_is_never_retried_by_botocore() -> None:
    provider, conn, factory = _setup([_ok({"items": []})])
    await provider.invoke(conn, FunctionRef(name="tamtree-echo", qualifier="live"), _call())
    ((method, kwargs),) = factory.client.calls
    assert method == "invoke"
    assert kwargs["InvocationType"] == "RequestResponse"
    assert kwargs["LogType"] == "Tail"
    assert kwargs["Qualifier"] == "live"
    context = json.loads(base64.b64decode(kwargs["ClientContext"]))
    assert context == {"custom": {"idempotency_key": "idem-1"}}
    # (region, read timeout, invoke): the invoke client is built with retries off.
    assert factory.made == [("us-east-1", 70.0, True)]


async def test_the_reply_carries_the_log_tail_and_billed_duration() -> None:
    provider, conn, _ = _setup([_ok({"items": [{"json": {"n": 1}}]})])
    reply = await provider.invoke(conn, FunctionRef(name="tamtree-echo"), _call())
    assert isinstance(reply, FunctionReply)
    assert reply.logs == ["resized 3 images"]
    assert reply.billed_ms == 1234
    assert json.loads(reply.body) == {"items": [{"json": {"n": 1}}]}


async def test_a_function_error_quotes_the_error_type_and_message() -> None:
    provider, conn, _ = _setup(_answers("function_error"))
    reply = await provider.invoke(conn, FunctionRef(name="tamtree-echo"), _call())
    assert isinstance(reply, FunctionReply)
    assert reply.function_error == "KeyError: 'order_id'"


async def test_an_async_call_is_an_event_with_a_one_megabyte_cap() -> None:
    provider, conn, factory = _setup(_answers("accepted"))
    result = await provider.invoke(conn, FunctionRef(name="tamtree-echo"), _call("nothing"))
    assert isinstance(result, Accepted) and result.request_id == "req-1"
    assert factory.client.calls[0][1]["InvocationType"] == "Event"
    with pytest.raises(FunctionRequestTooLarge, match="asynchronous"):
        await provider.invoke(
            conn, FunctionRef(name="tamtree-echo"), _call("nothing", body=b"x" * (1024 * 1024 + 1))
        )


_ACCEPTED = {"StatusCode": 202, "ResponseMetadata": {"RequestId": "req-1"}}


async def test_a_callback_warns_once_when_lambda_would_retry_the_function() -> None:
    # Never configured: Lambda's default of two retries applies.
    provider, conn, factory = _setup([_ACCEPTED, _error("ResourceNotFoundException"), _ACCEPTED])
    ref = FunctionRef(name="tamtree-resize", qualifier="live")
    first = await provider.invoke(conn, ref, _call("callback"))
    assert isinstance(first, Accepted)
    [warning] = first.warnings
    assert "tamtree-resize" in warning and "2 more times" in warning
    assert factory.client.calls[1] == (
        "get_function_event_invoke_config",
        {"FunctionName": "tamtree-resize", "Qualifier": "live"},
    )
    # Looked at after the call went, on the listing client (botocore retries on).
    assert factory.made[1][2] is False

    again = await provider.invoke(conn, ref, _call("callback"))
    assert isinstance(again, Accepted) and again.warnings == []
    assert [method for method, _ in factory.client.calls] == [
        "invoke",
        "get_function_event_invoke_config",
        "invoke",
    ]


@pytest.mark.parametrize(
    "answer",
    [{"MaximumRetryAttempts": 0}, _error("AccessDeniedException"), _error("ThrottlingException")],
)
async def test_no_warning_when_retries_are_off_or_cannot_be_read(answer: Any) -> None:
    provider, conn, _ = _setup([_ACCEPTED, answer])
    result = await provider.invoke(conn, FunctionRef(name="f"), _call("callback"))
    assert isinstance(result, Accepted) and result.warnings == []


async def test_a_one_retry_setting_is_worded_singularly() -> None:
    provider, conn, _ = _setup([_ACCEPTED, {"MaximumRetryAttempts": 1}])
    result = await provider.invoke(conn, FunctionRef(name="f"), _call("callback"))
    assert isinstance(result, Accepted)
    assert "1 more time," in result.warnings[0]


async def test_fire_and_forget_does_not_look_at_retries() -> None:
    provider, conn, factory = _setup([_ACCEPTED])
    result = await provider.invoke(conn, FunctionRef(name="f"), _call("nothing"))
    assert isinstance(result, Accepted) and result.warnings == []
    assert [method for method, _ in factory.client.calls] == ["invoke"]


async def test_the_region_comes_from_the_step_then_the_connection() -> None:
    provider, conn, factory = _setup([_ok([]), _ok([])])
    await provider.invoke(conn, FunctionRef(name="f", region="eu-west-1"), _call())
    await provider.invoke(conn, FunctionRef(name="f"), _call())
    assert [made[0] for made in factory.made] == ["eu-west-1", "us-east-1"]


@pytest.mark.parametrize("region", ["", "moon-1", "us-east-1.evil.test"])
async def test_an_unknown_region_is_refused_before_any_call(region: str) -> None:
    provider, _, factory = _setup([])
    conn = FakeFunctionConnection(credential_type="aws_role", fields={}, aws=KEYS)
    with pytest.raises(FunctionMisconfigured):
        await provider.invoke(conn, FunctionRef(name="f", region=region or None), _call())
    assert factory.made == []


async def test_listing_reports_each_functions_own_timeout() -> None:
    provider, conn, _ = _setup(_answers("list")[1:])
    page = await provider.list_functions(conn, region=None, cursor="m2")
    assert page.functions[0].timeout_s == 900
    assert page.functions[0].ref.region == "us-east-1"
