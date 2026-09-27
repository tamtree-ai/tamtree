"""§17.8 `HostServices` — the seam, from the SDK side (D-G1).

The server's implementation is tested in `packages/server/tests`; what matters
here is that the contract is reachable, optional, and structural.
"""

from typing import Any

from tamtree_kernel import PluginRegistry
from tamtree_plugin_sdk.host import HostServices, ObjectStoreHandle, UsageEntry
from tamtree_plugin_sdk.http_client import SafeHttpClient


class FakeHost:
    """A structural implementation — no inheritance, no SDK import beyond types."""

    def __init__(self) -> None:
        self.ledgered: list[UsageEntry] = []

    async def credential(self, workspace_id: str, credential_id: str) -> dict[str, str]:
        return {"api_key": f"{workspace_id}:{credential_id}"}

    def http(self) -> SafeHttpClient:
        return SafeHttpClient()

    def object_store(self) -> ObjectStoreHandle:
        raise NotImplementedError

    async def ledger(self, entry: UsageEntry) -> None:
        self.ledgered.append(entry)

    def setting(self, key: str) -> str | None:
        return "value" if key == "TAMTREE_QDRANT_URL" else None

    def db(self) -> Any:
        raise NotImplementedError


def test_a_structural_implementation_satisfies_the_protocol() -> None:
    assert isinstance(FakeHost(), HostServices)


def test_an_incomplete_implementation_does_not() -> None:
    class Partial:
        def setting(self, key: str) -> str | None:
            return None

    assert not isinstance(Partial(), HostServices)


def test_host_is_none_by_default() -> None:
    """Ephemeral registries — seed, template, local run, engine.local — have no
    service behind them, so every consumer must tolerate absence."""
    assert PluginRegistry().host is None


def test_host_is_exposed_when_given() -> None:
    host = FakeHost()
    assert PluginRegistry(host=host).host is host


def test_host_is_read_only() -> None:
    registry = PluginRegistry(host=FakeHost())
    try:
        registry.host = FakeHost()  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("registry.host should not be assignable")


def test_existing_construction_sites_keep_working() -> None:
    """BC-A: `host` is keyword-only with a default, so every existing
    `PluginRegistry(...)` call is unaffected."""
    registry = PluginRegistry(
        contracts_version="1.5.0", allowed_plugins=frozenset({"tamtree-kernel"})
    )
    assert registry.host is None


def test_usage_entry_requires_an_attributable_step() -> None:
    entry = UsageEntry(workspace_id="ws", run_id="run", node_id="n1", cost_usd=1.5)
    assert entry.tokens_in == 0
    assert entry.provider == ""
    assert UsageEntry.model_validate(entry.model_dump()) == entry


def test_plugin_for_module_is_empty_before_discovery() -> None:
    assert PluginRegistry().plugin_for_module("anything") is None
