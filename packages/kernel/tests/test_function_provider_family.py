"""§17.13 — `tamtree.function_providers`, the family behind the Cloud Function node.

The §20 "proven to fire" standard applies to the contract base: it is run
against a conforming dummy *and* against deliberately broken ones, so a base
that silently asserts nothing cannot pass this file.
"""

from typing import ClassVar

import httpx
import pytest
from tamtree_kernel import PluginRefusedError, PluginRegistry
from tamtree_plugin_sdk import (
    Accepted,
    FunctionConnection,
    FunctionPage,
    FunctionProvider,
    FunctionRef,
    FunctionReply,
    FunctionRequestTooLarge,
    FunctionSummary,
    FunctionThrottled,
    FunctionTrustError,
    Invocation,
    PollHandle,
    PollStatus,
    ProviderLimits,
)
from tamtree_plugin_sdk.groups import ENTRY_POINT_GROUPS, GROUP_FUNCTION_PROVIDERS
from tamtree_plugin_sdk.plugin_manifest import KIND_BY_GROUP
from tamtree_plugin_sdk.testing import (
    FakeFunctionConnection,
    FunctionProviderContract,
    FunctionScenario,
    RecordingTransport,
)
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS

BASE = "https://functions.example.com"

# -- a conforming dummy, and ways to break it ----------------------------------


class DummyProvider:
    name: ClassVar[str] = "dummy"
    credential_types: ClassVar[tuple[str, ...]] = ("https_function",)

    def limits(self) -> ProviderLimits:
        return ProviderLimits(
            sync_max_s=300,
            request_max_bytes=64,
            reply_max_bytes=1024,
            wait_modes=frozenset({"result", "callback", "polling"}),
        )

    async def list_functions(
        self, conn: FunctionConnection, *, region: str | None, cursor: str | None
    ) -> FunctionPage:
        response = await conn.http().get(f"{BASE}/functions", params={"cursor": cursor or ""})
        data = response.json()
        return FunctionPage(
            functions=[
                FunctionSummary(ref=FunctionRef(name=n), label=n) for n in data["functions"]
            ],
            next_cursor=data.get("next_cursor"),
        )

    async def describe(self, conn: FunctionConnection, ref: FunctionRef) -> FunctionSummary:
        return FunctionSummary(ref=ref, label=ref.name)

    async def invoke(
        self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
    ) -> FunctionReply | Accepted | PollHandle:
        if len(call.body) > self.limits().request_max_bytes:
            raise FunctionRequestTooLarge("too large", limit=self.limits().request_max_bytes)
        return await self._send(conn, ref, call)

    async def _send(
        self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
    ) -> FunctionReply | Accepted | PollHandle:
        response = await conn.http().post(f"{BASE}/{ref.name}", content=call.body)
        if response.status_code == 429:
            raise FunctionThrottled("slow down")
        if response.status_code == 403:
            raise FunctionTrustError("refused", missing="lambda:InvokeFunction")
        if response.status_code == 202:
            location = response.headers.get("location")
            return PollHandle(status_url=location) if location else Accepted()
        if response.status_code >= 500:
            return FunctionReply(
                status="function_error", body=response.content, function_error="boom"
            )
        return FunctionReply(status="ok", body=response.content)

    async def poll(self, conn: FunctionConnection, handle: PollHandle) -> PollStatus:
        response = await conn.http().get(handle.status_url)
        if response.status_code == 202:
            return PollStatus(done=False)
        return PollStatus(done=True, reply=FunctionReply(status="ok", body=response.content))


class RaisingOnFunctionError(DummyProvider):
    """Turns a billed, logged function failure into an exception — the user
    loses the only explanation they would have had."""

    async def invoke(
        self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
    ) -> FunctionReply | Accepted | PollHandle:
        result = await super().invoke(conn, ref, call)
        if isinstance(result, FunctionReply) and result.status == "function_error":
            raise RuntimeError("function failed")
        return result


class SizeCheckAfterSending(DummyProvider):
    """Sends first, then notices the size — the request already left."""

    async def invoke(
        self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
    ) -> FunctionReply | Accepted | PollHandle:
        result = await self._send(conn, ref, call)
        if len(call.body) > self.limits().request_max_bytes:
            raise FunctionRequestTooLarge("too large", limit=self.limits().request_max_bytes)
        return result


class OwnClientProvider(DummyProvider):
    """Builds its own client — the SSRF/egress policy no longer applies."""

    async def invoke(
        self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
    ) -> FunctionReply | Accepted | PollHandle:
        async with httpx.AsyncClient() as client:
            response = await client.post(f"{BASE}/{ref.name}", content=call.body)
        return FunctionReply(status="ok", body=response.content)


def _responses(scenario: FunctionScenario) -> list[httpx.Response]:
    ok = httpx.Response(200, json={"items": [{"json": {"echo": True}}]})
    return {
        "list": [
            httpx.Response(200, json={"functions": ["a"], "next_cursor": "p2"}),
            httpx.Response(200, json={"functions": ["b"]}),
        ],
        "ok": [ok],
        "function_error": [httpx.Response(500, text="Traceback: boom")],
        "throttled": [httpx.Response(429)],
        "untrusted": [httpx.Response(403)],
        "accepted": [httpx.Response(202)],
        "poll": [
            httpx.Response(202, headers={"location": f"{BASE}/status/1"}),
            httpx.Response(202),
            ok,
        ],
    }[scenario]


class _Contract(FunctionProviderContract):
    provider_class: type[DummyProvider] = DummyProvider

    def make_provider(self) -> FunctionProvider:
        return self.provider_class()

    def make_connection(self, scenario: FunctionScenario) -> FunctionConnection:
        return FakeFunctionConnection(transport=RecordingTransport(_responses(scenario)))


# -- the group -----------------------------------------------------------------


def test_the_group_is_standardized_kinded_and_code_only() -> None:
    """Code only, on the telemetry exporters' reasoning: "call my endpoint" is
    already declarative, as an `https_function` connection, not an extension."""
    assert GROUP_FUNCTION_PROVIDERS in ENTRY_POINT_GROUPS
    assert KIND_BY_GROUP[GROUP_FUNCTION_PROVIDERS] == "function_provider"
    assert SUPPORTED_TIERS[GROUP_FUNCTION_PROVIDERS] == frozenset({"code"})


# -- registration --------------------------------------------------------------


def test_a_provider_registers_and_is_looked_up() -> None:
    registry = PluginRegistry()
    registry.register(GROUP_FUNCTION_PROVIDERS, "dummy", DummyProvider(), plugin="p")
    assert "dummy" in registry.function_providers()


def test_a_provider_without_invoke_is_refused_at_boot() -> None:
    class NotAProvider:
        name: ClassVar[str] = "broken"
        credential_types: ClassVar[tuple[str, ...]] = ("https_function",)

        def limits(self) -> ProviderLimits:
            return DummyProvider().limits()

    registry = PluginRegistry()
    with pytest.raises(PluginRefusedError, match="FunctionProvider"):
        registry.register(GROUP_FUNCTION_PROVIDERS, "broken", NotAProvider(), plugin="p")


def test_the_manifest_is_not_a_protocol_member() -> None:
    assert isinstance(DummyProvider(), FunctionProvider)


# -- the contract base, proven to fire -----------------------------------------


class TestDummyProviderContract(_Contract):
    pass


async def test_contract_catches_a_function_error_raised_as_an_exception() -> None:
    class Broken(_Contract):
        provider_class = RaisingOnFunctionError

    with pytest.raises(RuntimeError):
        await Broken().test_a_function_error_is_a_reply_not_an_exception()


async def test_contract_catches_a_size_check_after_the_network() -> None:
    class Broken(_Contract):
        provider_class = SizeCheckAfterSending

    with pytest.raises(AssertionError):
        await Broken().test_an_oversize_request_is_refused_before_the_network()


async def test_contract_catches_a_provider_that_builds_its_own_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Broken(_Contract):
        provider_class = OwnClientProvider

    with pytest.raises(AssertionError, match=r"conn\.http"):
        await Broken().test_never_builds_its_own_http_client(monkeypatch)
