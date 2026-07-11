"""§17.10 `FlowDefinition` — the canonical model the editor writes
(`flows.draft_definition`), publish snapshots (`flow_versions.definition`),
`load_execution_plan` parses, and golden files assert against.

Semver'd via `api_version`, append-only within a major (§20.3). The YAML
resource envelope (Git sync, templates, `examples/`) serializes exactly these
models — never a parallel format.
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from tamtree_sdk.items import Item


class NodeSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retry_on_fail: bool = False
    max_retries: int = Field(default=3, ge=0, le=5)  # hard cap 5 (§6.6)
    on_error: Literal["stop", "continue", "error_output"] = "stop"
    timeout_s: int | None = None  # None -> activity default (§6.5)


class FlowSettings(BaseModel):
    """Flow-level settings (WS7). `error_flow_id` names the pipeline flow to
    invoke with the error payload when a top-level run of this flow fails
    (P9.2 error workflows); the payload arrives at that flow's Error Trigger
    node. An error run never dispatches a further error run (no cascades)."""

    model_config = ConfigDict(extra="forbid")

    error_flow_id: str | None = None


class NodeInstance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str  # unique within the flow; stable across edits
    type: str  # NodeManifest.name, e.g. "tamtree-nodes.slack"
    type_version: int = 1  # NodeManifest.version authored against
    params: dict[str, Any] = Field(default_factory=dict)  # raw {{ }} strings preserved (§6.7)
    position: tuple[float, float]  # canvas x, y
    settings: NodeSettings = Field(default_factory=NodeSettings)
    credentials: dict[str, str] = Field(default_factory=dict)  # type -> credential_id / secretRef


class Connection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_node: str
    from_port: str = "main"
    to_node: str
    to_port: str = "main"  # port names per NodeManifest PortSpecs (§17.2)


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
