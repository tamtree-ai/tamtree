"""§17.2 Node manifest — the declarative description every node ships."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

PortType = Literal[
    "main",
    "error",
    "ai_model",
    "ai_tool",
    "ai_memory",
    "ai_knowledge",
    "ai_persona",
    "ai_skill",
    "ai_guardrail",
]

ParamType = Literal[
    "string",
    "number",
    "boolean",
    "options",
    "multi_options",
    "json",
    "code",
    "credential",
    "agent_reference",
    "notice",
    "collection",
]


class HttpOperationSpec(BaseModel):
    """Declarative connector operation spec (WS2). The full schema lands at P5.1;
    until then the field exists so `NodeManifest` never changes shape."""

    model_config = ConfigDict(extra="allow")


class PortSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = "main"
    type: PortType = "main"
    required: bool = False
    max_connections: int | None = None


class ParamOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    label: str


class ParamField(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    label: str
    type: ParamType
    default: Any = None
    required: bool = False
    description: str | None = None
    options: list[ParamOption] | None = None  # for options/multi_options
    display_options: dict[str, dict[str, list[Any]]] | None = None  # {"show": {"resource": [...]}}
    load_options_method: str | None = None  # dynamic dropdown hook

    @model_validator(mode="after")
    def _choice_types_need_options(self) -> "ParamField":
        if (
            self.type in ("options", "multi_options")
            and not self.options
            and not self.load_options_method
        ):
            raise ValueError(
                f"param {self.name!r}: type {self.type!r} requires `options` "
                "or `load_options_method`"
            )
        return self


class CredentialRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str  # e.g. "slack_api"
    required: bool = True


class NodeManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str  # unique: "tamtree-nodes.slack"
    display_name: str
    description: str
    category: str
    icon: str | None = None
    version: int = 1
    abstract: bool = False  # True = base manifest only; not registered in the palette
    kind: Literal["action", "trigger", "ai_root", "ai_sub"]
    inputs: list[PortSpec]
    outputs: list[PortSpec]
    params: list[ParamField]
    credentials: list[CredentialRequirement] = []
    http: HttpOperationSpec | None = None  # declarative connectors (WS2)

    @model_validator(mode="after")
    def _names_unique(self) -> "NodeManifest":
        for label, specs in (("input port", self.inputs), ("output port", self.outputs)):
            names = [p.name for p in specs]
            if len(names) != len(set(names)):
                raise ValueError(f"manifest {self.name!r}: duplicate {label} names in {names}")
        param_names = [p.name for p in self.params]
        if len(param_names) != len(set(param_names)):
            raise ValueError(f"manifest {self.name!r}: duplicate param names in {param_names}")
        return self
