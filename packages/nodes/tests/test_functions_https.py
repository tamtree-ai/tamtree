"""§17.13 the `https` function provider: the contract suite, plus the three
rules it carries on the user's behalf — sign every call, never leave the
connection's origin, and never follow a redirect with a credential attached."""

import json

import httpx
import pytest
from tamtree_nodes.functions import HttpsFunctionProvider
from tamtree_plugin_sdk import (
    Accepted,
    FunctionConnection,
    FunctionProvider,
    FunctionRef,
    FunctionReply,
    FunctionReplyTooLarge,
    FunctionTrustError,
    Invocation,
    PollHandle,
)
from tamtree_plugin_sdk.functions import FunctionError
from tamtree_plugin_sdk.standard_webhooks import generate_secret, verify
from tamtree_plugin_sdk.testing import (
    FakeFunctionConnection,
    FunctionProviderContract,
    FunctionScenario,
    RecordingTransport,
)

BASE = "https://fn.example.com/run"
SECRET = generate_secret()


def _responses(scenario: FunctionScenario) -> list[httpx.Response]:
    ok = httpx.Response(200, json={"items": [{"json": {"echo": True}}]})
    return {
        "list": [],
        "ok": [ok],
        "function_error": [httpx.Response(500, text="Traceback: boom")],
        "throttled": [httpx.Response(429, headers={"retry-after": "3"})],
        "untrusted": [httpx.Response(403)],
        "accepted": [httpx.Response(202)],
        "poll": [
            httpx.Response(202, headers={"location": "/status/1"}),
            httpx.Response(202),
            ok,
        ],
    }[scenario]


def _connection(responses: list[httpx.Response], **fields: str) -> FakeFunctionConnection:
    return FakeFunctionConnection(
        transport=RecordingTransport(responses),
        fields={"url": BASE, "signing_secret": SECRET, **fields},
    )


def _call(wait: str = "result", body: bytes = b'{"v": 1}') -> Invocation:
    return Invocation(body=body, idempotency_key="idem-1", wait=wait, timeout_s=30)  # type: ignore[arg-type]


class TestHttpsProviderContract(FunctionProviderContract):
    def make_provider(self) -> FunctionProvider:
        return HttpsFunctionProvider()

    def make_connection(self, scenario: FunctionScenario) -> FunctionConnection:
        return _connection(_responses(scenario))


async def test_every_call_is_signed_so_the_function_can_verify_it() -> None:
    conn = _connection([httpx.Response(200, json=[])], token="t0k")
    await HttpsFunctionProvider().invoke(conn, FunctionRef(name=""), _call(body=b'{"a": 1}'))
    (request,) = conn.requests
    assert verify(SECRET, dict(request.headers), request.content) == "idem-1"
    assert request.headers["idempotency-key"] == "idem-1"
    assert request.headers["authorization"] == "Bearer t0k"


async def test_a_path_is_joined_to_the_connection_url() -> None:
    conn = _connection([httpx.Response(200, json=[])])
    await HttpsFunctionProvider().invoke(conn, FunctionRef(name="/resize"), _call())
    assert str(conn.requests[0].url) == "https://fn.example.com/run/resize"


async def test_another_host_is_refused_before_anything_is_sent() -> None:
    """The connection's token and signature only ever go to its own host."""
    conn = _connection([])
    with pytest.raises(FunctionTrustError, match="not on this connection's host"):
        await HttpsFunctionProvider().invoke(
            conn, FunctionRef(name="https://attacker.test/collect"), _call()
        )
    assert conn.requests == []


async def test_a_plain_http_url_is_refused() -> None:
    conn = FakeFunctionConnection(
        transport=RecordingTransport([]), fields={"url": "http://fn.example.com/run"}
    )
    with pytest.raises(FunctionTrustError, match="https"):
        await HttpsFunctionProvider().invoke(conn, FunctionRef(name=""), _call())


async def test_a_redirect_is_reported_not_followed() -> None:
    conn = _connection([httpx.Response(307, headers={"location": "https://elsewhere.test/"})])
    with pytest.raises(FunctionError, match="redirected"):
        await HttpsFunctionProvider().invoke(conn, FunctionRef(name=""), _call())
    assert len(conn.requests) == 1


async def test_a_202_in_result_mode_says_to_wait_differently() -> None:
    conn = _connection([httpx.Response(202)])
    with pytest.raises(FunctionError, match="Callback or Polling"):
        await HttpsFunctionProvider().invoke(conn, FunctionRef(name=""), _call())


async def test_fire_and_forget_is_accepted() -> None:
    conn = _connection([httpx.Response(200, json={"ignored": True})])
    result = await HttpsFunctionProvider().invoke(conn, FunctionRef(name=""), _call("nothing"))
    assert isinstance(result, Accepted)


async def test_azure_durable_status_url_is_read_from_the_body() -> None:
    status = "https://fn.example.com/runtime/webhooks/durabletask/instances/abc"
    conn = _connection([httpx.Response(202, json={"statusQueryGetUri": status})])
    handle = await HttpsFunctionProvider().invoke(conn, FunctionRef(name=""), _call("polling"))
    assert isinstance(handle, PollHandle)
    assert handle.status_url == status


async def test_a_status_url_on_another_host_is_refused() -> None:
    conn = _connection([httpx.Response(202, headers={"location": "https://elsewhere.test/s"})])
    with pytest.raises(FunctionTrustError):
        await HttpsFunctionProvider().invoke(conn, FunctionRef(name=""), _call("polling"))


async def test_an_oversize_reply_is_refused_while_reading() -> None:
    provider = HttpsFunctionProvider()
    big = b"x" * (provider.limits().reply_max_bytes + 1)
    conn = _connection([httpx.Response(200, content=big)])
    with pytest.raises(FunctionReplyTooLarge):
        await provider.invoke(conn, FunctionRef(name=""), _call())


async def test_the_reply_body_is_returned_intact() -> None:
    payload = {"items": [{"json": {"n": 1}}]}
    conn = _connection([httpx.Response(200, json=payload)])
    reply = await HttpsFunctionProvider().invoke(conn, FunctionRef(name=""), _call())
    assert isinstance(reply, FunctionReply)
    assert json.loads(reply.body) == payload
