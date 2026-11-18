"""§17.6 Tool runtime — the only path through which tools execute.

Idempotency (TD2/A2): side-effecting tools require a key; the runtime
deduplicates via the `IdempotencyStore` (§17.8; v1 default: Postgres) and
returns the stored result with `deduplicated=True` on replay. The runtime
refuses `side_effecting=True` without a key (contract-tested).
"""

from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from tamtree_plugin_sdk.items import BinaryRef

#: D-CN8 egress model. A CSP-style level rather than a boolean, because
#: "network on/off" cannot express the common safe case — this step may reach
#: exactly these hosts. `full` is only usable where the workspace egress policy
#: permits it. Listening is never possible at any level (ST-13).
NetworkLevel = Literal["off", "allowlist", "full"]


class ToolLimits(BaseModel):
    timeout_s: int = 60
    memory_mb: int = 512
    network: NetworkLevel = "off"
    #: Hosts reachable at `network="allowlist"`; ignored at the other levels.
    egress_allowlist: list[str] = []

    @property
    def allow_network(self) -> bool:
        """Whether any egress is permitted. Kept as a read-only view so callers
        that only care "can this reach out at all" don't have to know the
        levels; the level itself is what runtimes enforce."""
        return self.network != "off"


class ToolSpec(BaseModel):
    id: str
    kind: Literal["native", "mcp_external", "community", "code", "curated", "app"]
    # app (D16): a published, versioned App executed in the workspace's own
    # runtime pod through `GrpcWorkspaceRuntime`. The App node names the App in
    # its config (`app@version#entrypoint`); the *runtime* is what `kind`
    # selects, so this is the same shape of widening `"curated"` was — and the
    # same reason it is safe: existing plugins never emit it.
    # curated (P14 T7b): a first-party curated-CLI tool — a fixed, non-arbitrary
    # binary invocation (ffmpeg Media node, later image generation, …) run behind
    # `CuratedCliToolRuntime`. The specific tool is named by `entrypoint` (the
    # backend id, e.g. "ffmpeg"); the *runtime* is what `kind` selects, so a new
    # curated tool adds a backend, never another kind (§20 extensibility).
    side_effecting: bool = False
    # SEC-F3 (§6.8): per-attachment opt-out of the untrusted-channel HiL
    # approval gate — explicit and per tool, never global.
    allow_autonomous: bool = False
    # Contracts 2.12.0 (crew-essentials CE5): this tool's output is content
    # from outside the workspace (a fetched page, a search result). Once a
    # segment has read such output, its later side-effecting calls park on
    # approval even on a trusted channel, unless `allow_autonomous` (OWASP
    # ASI01). Defaults off, so every existing tool behaves as before.
    untrusted_source: bool = False
    # Contracts 2.15.0 (security sweep SEC6): this tool's arguments leave the
    # workspace (a fetch, a search query, a third-party API). Not the same as
    # `side_effecting`: a read-only tool can still carry data out. After an
    # untrusted read (or on an untrusted channel) an egress call parks on
    # approval unless its URL was seen verbatim in content the model did not
    # write, unless `allow_autonomous`. `mcp_external` tools count as egress
    # whatever this says (`sends_data_out`).
    egress: bool = False
    # Contracts 2.13.0 (crew step mode S3, O14): whether a call that failed may
    # simply be made again. `idempotent` (a read, a lookup): the `run_tool`
    # activity retries it with backoff. `side_effect` (the default): one
    # attempt, and a failure goes back to the model as the tool's result —
    # a third-party tool is never repeated unless it says it is safe to.
    # Independent of `side_effecting`, which is about approval, not retries.
    retry: Literal["idempotent", "side_effect"] = "side_effect"
    endpoint: str | None = None  # mcp_external
    entrypoint: str | None = None  # native/community/code
    # mcp_external: the registered server this tool belongs to, so the runtime
    # can resolve the server's stored credential (auth headers) at call time
    # without the secret ever entering the ToolSpec / graph state.
    mcp_server_id: str | None = None
    # P2.3 (D-K10, contracts 1.15.0): per-attachment configuration the runtime
    # reads, as distinct from the per-call `input` the model supplies. The
    # difference is who decides: `input` is the model's argument, `config` is
    # the binding — which makes it the right home for anything the model must
    # not be able to talk its way past. `knowledge.search` reads `kb_ids` from
    # here as the allowlist of bases one attachment may search.
    #
    # Never a place for secrets: a ToolSpec travels in graph state, which is the
    # same reason `mcp_server_id` names a server rather than carrying its
    # credential.
    config: dict[str, Any] = Field(default_factory=dict)

    # Contracts 1.33.0: what the *model* is told about this tool. Synced from
    # the server's `tools/list` for `mcp_external` (`mcp_sync`) and authored for
    # the rest; both default empty, which reproduces the pre-1.33 advertisement
    # exactly. Distinct from `config` above: `config` is the binding the model
    # must not see, this is the part it must.
    #
    # Carried on the spec rather than fetched at advertise time because the
    # advertisement happens inside a Temporal activity, where a live call to the
    # MCP server would be both nondeterministic and a per-turn round trip.
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)

    def sends_data_out(self) -> bool:
        """SEC6: whether a call's arguments leave the workspace. An MCP server
        is someone else's endpoint, so its tools count whatever they declare."""
        return self.egress or self.kind == "mcp_external"

    def advertised_description(self) -> str:
        """What the model reads as this tool's description.

        The catalog description when there is one, else the generic fallback
        that was the only behavior before 1.33.0 — an agent with a tool whose
        server published no description is no worse off than it was."""
        return self.description.strip() or f"Execute the {self.id} tool."

    def advertised_input_schema(self) -> dict[str, Any]:
        """The JSON Schema for this tool's `input` argument.

        The catalog schema when it declares properties, else an open object.
        The fallback is not cosmetic: a `native` tool has no declared schema
        anywhere, so claiming one would describe a contract the runtime does not
        have — the concern `_advertise` was written around. What changed in
        1.33.0 is that an `mcp_external` tool *does* have one, synced and
        stored, and withholding it is what left the model guessing field names.

        `$schema`/`$id` are dropped: the schema is embedded as a subschema of
        the tool's parameters, where a dialect declaration is not valid, and
        some providers reject the payload outright over it."""
        schema = self.input_schema
        if not isinstance(schema, dict) or not schema.get("properties"):
            return {"type": "object", "additionalProperties": True}
        return {key: value for key, value in schema.items() if key not in ("$schema", "$id")}


class ToolResult(BaseModel):
    ok: bool
    output: dict[str, Any] | None
    error: str | None
    duration_ms: int
    deduplicated: bool = False
    # P14 T6 (§17.6/§6.2, CONTRACTS_VERSION 1.2.0): refs only, never inline
    # bytes — a tool that produced binary output (e.g. a generation call)
    # writes it via the `binary_store` handle passed to `execute()` and
    # returns the resulting refs here, keyed by the caller's own name.
    binary: dict[str, BinaryRef] = Field(default_factory=dict)


@runtime_checkable
class BinaryPutter(Protocol):
    """Minimal workspace-bound binary-write handle for tool runtimes (P14
    T6) — deliberately narrower than `ExecutionContext`: a `ToolRuntime`
    gets write access to this run's binary storage, nothing else."""

    async def put_binary(
        self, data: bytes, mime_type: str, file_name: str | None = None
    ) -> BinaryRef: ...


@runtime_checkable
class BinaryStore(BinaryPutter, Protocol):
    """Bidirectional workspace-bound binary handle (P14 T7, CONTRACTS_VERSION
    1.3.0). Extends `BinaryPutter` with `get_binary` so a runtime that
    *materializes* input binaries to disk (the Code node's
    `materialize_binaries` path) can read this run's refs, not only write them.

    A `BinaryStore` is-a `BinaryPutter`, so anywhere the T6 put-only handle is
    accepted a `BinaryStore` also satisfies it; the reverse is not true (the
    crew `binary_store` remains put-only). `ExecutionContext` satisfies this
    protocol structurally, which is how a node hands one to its runtime without
    any worker-boot wiring."""

    async def get_binary(self, ref: BinaryRef) -> bytes: ...


@runtime_checkable
class ToolRuntime(Protocol):
    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult: ...
