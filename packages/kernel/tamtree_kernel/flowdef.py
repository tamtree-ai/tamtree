"""§17.10 `FlowDefinition` — the canonical model the editor writes
(`flows.draft_definition`), publish snapshots (`flow_versions.definition`),
`load_execution_plan` parses, and golden files assert against.

Semver'd via `api_version`, append-only within a major (§20.3). The YAML
resource envelope (Git sync, templates, `examples/`) serializes exactly these
models — never a parallel format.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from tamtree_plugin_sdk.items import Item


class NodeSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retry_on_fail: bool = False
    max_retries: int = Field(default=3, ge=0, le=5)  # hard cap 5 (§6.6)
    on_error: Literal["stop", "continue", "error_output"] = "stop"
    timeout_s: int | None = None  # None -> activity default (§6.5)


class TestDataSource(BaseModel):
    """Where a trigger's test fixture came from, so the editor can say so.

    The fixture itself is `pinned_data[triggerId]` — items and nothing else, by
    the §17.1 item contract. Provenance is *about* the fixture rather than part
    of it, so it is recorded beside it here rather than by widening the item
    shape, which the engine, the API and every pinned step would then carry.

    Draft-only, exactly like the fixture: both are emptied at publish and at
    git-sync, and the two must be emptied together or a published definition
    would claim a source for a fixture that is no longer there.
    """

    model_config = ConfigDict(extra="forbid")

    kind: Literal["manual", "previous_run", "captured", "last_delivery"]
    # The run the payload was taken from (`previous_run`), so the chip can name
    # it and the picker can show it as already chosen.
    run_id: str | None = None
    # When it was recorded, ISO-8601. "2h ago" is the useful half of a source,
    # and it cannot be derived from a payload.
    at: str | None = None


class FlowSettings(BaseModel):
    """Flow-level settings (WS7). `error_flow_id` names the pipeline flow to
    invoke with the error payload when a top-level run of this flow fails
    (P9.2 error workflows); the payload arrives at that flow's Error Trigger
    node. An error run never dispatches a further error run (no cascades)."""

    model_config = ConfigDict(extra="forbid")

    error_flow_id: str | None = None
    # Appended in-major per §20.3. Keyed by node id, like `pinned_data`, and
    # meaningful only for the entries that have one — a fixture with no entry
    # predates this field and says `Entered by hand`, which is what every
    # fixture was before there was anywhere else to get one from.
    test_data_sources: dict[str, TestDataSource] = Field(default_factory=dict)


class NodeInstance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str  # unique within the flow; stable across edits
    type: str  # NodeManifest.name, e.g. "tamtree-nodes.slack"
    type_version: int = 1  # NodeManifest.version authored against
    params: dict[str, Any] = Field(default_factory=dict)  # raw {{ }} strings preserved (§6.7)
    position: tuple[float, float]  # canvas x, y
    settings: NodeSettings = Field(default_factory=NodeSettings)
    credentials: dict[str, str] = Field(default_factory=dict)  # type -> credential_id / secretRef
    # Appended in-major per §20.3: absent in stored definitions ⇒ None.
    # Presentation only — the engine must never read this (same contract as
    # `position`); it exists so an author can leave a short note ("why this
    # branch exists") for the next person, surfaced on the canvas tile and
    # edited in the inspector, never as execution input.
    note: str | None = None


class Connection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_node: str
    from_port: str = "main"
    to_node: str
    to_port: str = "main"  # port names per NodeManifest PortSpecs (§17.2)


class VariableSpec(BaseModel):
    """One run-scoped variable a flow declares (§6.7 `$vars`).

    Declared here rather than sprung into being by whoever writes first, so a
    typo fails in the editor instead of resolving to `None` at 3am, and so the
    editor can offer the names before any of them has ever been written.

    The type vocabulary is `ParamType`'s, deliberately — a flow author already
    knows those four words from every node's config, and `json` is the escape
    hatch for a list or an object."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    type: Literal["string", "number", "boolean", "json"]
    default: Any = None
    description: str | None = None


class FlowDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_version: Literal["tamtree.dev/v1"] = "tamtree.dev/v1"
    flow_type: Literal["pipeline", "crew"]
    nodes: list[NodeInstance]
    connections: list[Connection]
    # Explicit stored execution order (§6.3) — computed at save-time by
    # topological sort, NEVER derived at run time.
    nodes_in_order: list[str]
    pinned_data: dict[str, list[Item]] = Field(default_factory=dict)  # draft only
    # Appended in-major per §20.3: absent in stored definitions ⇒ defaults.
    settings: FlowSettings = Field(default_factory=FlowSettings)
    # Run-scoped state (§6.7 `$vars`): the run seeds these from their defaults
    # and `Set Variable` updates them as it goes. One run's lifetime — a child
    # sub-workflow or crew gets its own scope from its own declarations (D-V6).
    variables: list[VariableSpec] = Field(default_factory=list)
