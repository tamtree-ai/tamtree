"""§17.8 `HostServices` — the host resources a plugin may reach.

Closes the gap that kept every vendor integration inside `packages/server`: an
adapter needed the DB engine, credential decryption, egress-policed HTTP, the
object store or the usage ledger, and the only way to get one was a module global
set by boot code that could import the adapter directly. An out-of-tree
distribution has no such hook.

Reached as **`registry.host`**, not as a second `register()` parameter:
`register(registry)` is the published entry-point contract that every first-party
module and every third-party plugin written to date implements, so widening it
would break all of them (D-G1). New plugins read `registry.host`; old ones never
look and keep working.

**`registry.host` is `None` on ephemeral registries** — `tamtree seed`, template
validation, local `tamtree run`, `engine.local` — so every consumer must tolerate
its absence. That is the posture `qdrant_adapter.register` already takes when its
URL is unset: return without registering rather than fail the boot.

The SDK imports no other Tamtree package (import-linter Rule 5), so every type
here is stdlib, pydantic or SDK-local. `ObjectStoreHandle` is a deliberate
structural subset of `tamtree_engine.stores.ObjectStore` for that reason: the
engine's store satisfies it without either side importing the other.
"""

from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from tamtree_plugin_sdk.http_client import SafeHttpClient

__all__ = [
    "HostServices",
    "ObjectStoreHandle",
    "UsageEntry",
]


class UsageEntry(BaseModel):
    """One append-only `usage_ledger` row (§10, P4.9).

    `run_id` and `node_id` are required because the ledger is per-step and its
    dedupe key is `(run_id, node_id)` — usage that cannot be attributed to a step
    of a run has nowhere to land and would corrupt the month-to-date rollup the
    budget kill-switch reads.
    """

    model_config = ConfigDict(extra="forbid")

    workspace_id: str
    run_id: str
    node_id: str
    provider: str = ""
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = Field(default=0.0, ge=0.0)


@runtime_checkable
class ObjectStoreHandle(Protocol):
    """The object-store surface a plugin gets — a structural subset of the
    engine's `ObjectStore`, restated here so the SDK stays dependency-free."""

    async def put_bytes(self, key: str, data: bytes) -> None: ...

    async def get_bytes(self, key: str) -> bytes | None: ...  # None when absent

    async def put_json(self, key: str, value: Any) -> None: ...

    async def get_json(self, key: str) -> Any | None: ...  # None when absent


@runtime_checkable
class HostServices(Protocol):
    """Host resources a plugin may reach at registration or call time (§17.8)."""

    async def credential(self, workspace_id: str, credential_id: str) -> dict[str, str]:
        """Decrypt a credential. `workspace_id` is explicit and enforced by the
        provider (BC-D): a plugin cannot resolve a credential outside the
        workspace it was handed. Raises `KeyError` when there is no such
        credential in that workspace — the same contract `CredentialProvider.get`
        has, so a cross-workspace id is indistinguishable from a missing one."""
        ...

    def http(self) -> SafeHttpClient:
        """The egress-policed client (SEC-C1/C2). A plugin that reaches the
        network through a vendor SDK instead bypasses this policy, which is why
        its `tamtree-plugin.toml` should declare an `egress_allowlist`."""
        ...

    def object_store(self) -> ObjectStoreHandle: ...

    async def ledger(self, entry: UsageEntry) -> None:
        """Append a usage row. Best-effort by contract: ledgering must never be
        the reason a step fails."""
        ...

    def setting(self, key: str) -> str | None:
        """An **allowlisted** setting, or `None` for anything not on the list.

        Deliberately not a general settings reader: `Settings` holds the root
        key, the JWT secret and every database URL, and a plugin that could read
        arbitrary keys could read those. The allowlist lives server-side and is
        covered by a test that refuses to let a secret-shaped key onto it.

        Two sources answer (D-H2). A short **core** allowlist of first-party
        keys, and the settings a plugin **declared** in its own manifest under
        `[capabilities] settings`, which resolve from the process environment.
        Declaring is how a third party's deployment config stops needing a
        commit to core. Declared keys must sit under
        `plugin_settings_prefix(name)` and must not be secret-shaped — a secret
        belongs in the credential system, not an env var."""
        ...

    def db(self) -> Any:
        """The SQLAlchemy `AsyncEngine` — **requires the `database` permission**.

        The one host service that can defeat FORCE RLS, since a superuser
        connection ignores it. Refused when the calling plugin's manifest does
        not declare `database` (D-G3). Stated as honestly as SEC-G1 does: this is
        an install-time declaration and an accurate inventory for review, **not a
        runtime jail** — an in-process plugin determined to reach an engine could
        import its way to one. `database` plugins are a self-host /
        R7-verified-image mechanism and never reach an untrusted Cloud tenant.

        **Using it opts your plugin out of every future isolation posture,
        permanently.** Every other service on this Protocol is *remotable* — they
        are, nearly verbatim, the host-callback table an out-of-process
        `NodeRuntime` would need (`docs/notes/hot-loadable-extensions.md` §6.2):
        a credential fetch, an HTTP call, an object-store handle and a ledger
        append all cross a process boundary unchanged. A live `AsyncEngine` does
        not. A plugin holding one cannot run in an R3 pod, cannot be executed
        remotely, and cannot ever reach Cloud — not by policy, but because there
        is nothing to hand it. It exists for adapters that own their own tables
        (the pgvector case) and should be treated as that, not as a general
        convenience: if you want it for a lookup, take the lookup through
        `credential()`, `http()` or a param instead.

        Returns `Any` rather than `AsyncEngine` because the SDK does not depend
        on SQLAlchemy; the caller knows the type it asked for."""
        ...
