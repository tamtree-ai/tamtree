"""§17.9/§17.10 portable resource formats — the template manifest and the
K8s-style YAML resource envelope shared by template packages, Git sync (P9.6),
the CLI, and `examples/`.

Both formats are the product's portable API: semver'd via `api_version` and
append-only within a major (§20.3), exactly like the SDK contracts. The
envelope `spec` is always the serialization of the canonical model for its
kind (`FlowDefinition` for Flow, the WS3 agent config for Agent, …) — never a
parallel format.

Normative template rules (§17.9): no secret material anywhere in a package
(scanned at export and import); resources install as drafts only; imported
skills are quarantined until scanned; triggers arrive disabled; workspace
mandatory policies auto-attach.
"""

from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tamtree_sdk.licensing import warn_if_not_spdx

RESOURCE_API_VERSION: Final = "tamtree.dev/v1"

# §17.10 kinds. Widget ships with P8; Trigger stays embedded in flow definitions.
# `ModelProfile` lands with Git sync (P9.6): a whole-workspace sync carries model
# profiles as config (provider/model/params + a `secretRef` credential name),
# where templates instead abstract them into capability slots. Append-only per
# §20.3 — older packages that never emit a ModelProfile parse unchanged.
ResourceKind = Literal[
    "Flow", "Agent", "Skill", "Persona", "Policy", "KnowledgeBase", "ModelProfile"
]


class ResourceMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str  # package-unique slug per kind; import rewrites refs by this name
    display_name: str | None = None


class ResourceEnvelope(BaseModel):
    """One YAML resource file: `apiVersion/kind/metadata/spec`."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    api_version: Literal["tamtree.dev/v1"] = Field(default=RESOURCE_API_VERSION, alias="apiVersion")
    kind: ResourceKind
    metadata: ResourceMeta
    spec: dict[str, Any] = Field(default_factory=dict)


class CredentialSlot(BaseModel):
    """A credential-type slot the importer binds to their own credential."""

    model_config = ConfigDict(extra="forbid")

    type: str  # credential type, e.g. "slack_api" (§7)
    slot: str  # package-unique slot name referenced from node credentials


class ModelSlot(BaseModel):
    """A model-capability slot the importer binds to their own model profile."""

    model_config = ConfigDict(extra="forbid")

    capability: str  # e.g. "chat" | "chat+tools"
    slot: str  # package-unique slot name referenced from agents / node params


class PluginRequirement(BaseModel):
    """Validated against the running plugin registry at import (§17.8)."""

    model_config = ConfigDict(extra="forbid")

    name: str  # plugin distribution name, e.g. "tamtree-nodes"
    contracts: dict[str, str] = Field(default_factory=dict)  # e.g. {"plugin": "^1.0"}


class ToolRequirement(BaseModel):
    """Informational: tools are environment-bound (MCP endpoints, credentials),
    so they never travel in a package — the importer reconnects equivalents."""

    model_config = ConfigDict(extra="forbid")

    name: str
    description: str = ""


class TemplateRequires(BaseModel):
    model_config = ConfigDict(extra="forbid")

    credentials: list[CredentialSlot] = Field(default_factory=list)
    models: list[ModelSlot] = Field(default_factory=list)
    plugins: list[PluginRequirement] = Field(default_factory=list)
    tools: list[ToolRequirement] = Field(default_factory=list)


class TemplateMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    version: str = "1.0.0"
    description: str = ""
    # R10 marketplace lifecycle metadata (append-only, §17.9), mirroring the
    # plugin manifest. Optional so every pre-R10 template.yaml still validates.
    license: str | None = None
    publisher: str | None = None
    homepage: str | None = None
    repository: str | None = None

    @model_validator(mode="after")
    def _warn_non_spdx_license(self) -> "TemplateMeta":
        warn_if_not_spdx(self.license, source=f"template {self.name!r}")
        return self


class TemplateSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requires: TemplateRequires = Field(default_factory=TemplateRequires)
    resources: list[str] = Field(default_factory=list)  # package-relative file paths


class TemplateManifest(BaseModel):
    """`template.yaml` at the package root (§17.9)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    api_version: Literal["tamtree.dev/v1"] = Field(default=RESOURCE_API_VERSION, alias="apiVersion")
    kind: Literal["Template"] = "Template"
    metadata: TemplateMeta
    spec: TemplateSpec = Field(default_factory=TemplateSpec)
