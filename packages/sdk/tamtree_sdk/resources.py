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

from tamtree_sdk.credential_types import CredentialTypeSpec
from tamtree_sdk.licensing import warn_if_not_spdx

RESOURCE_API_VERSION: Final = "tamtree.dev/v1"

# §17.10 kinds. Widget ships with P8; Trigger stays embedded in flow definitions.
# `ModelProfile` lands with Git sync (P9.6): a whole-workspace sync carries model
# profiles as config (provider/model/params + a `secretRef` credential name),
# where templates instead abstract them into capability slots. Append-only per
# §20.3 — older packages that never emit a ModelProfile parse unchanged.
# `KnowledgeSource` (DP-G/G5) is the first kind that carries an *extension*
# rather than content: a knowledge source authored as YAML, interpreted by the
# generic §17.3 runtime. It is what makes a YAML-only extension possible at all.
# `Node` (DP-H/H6) is the second, and the one most people mean by "add an
# integration": the same spec shape and the same runtime, landing on the canvas.
ResourceKind = Literal[
    "Flow",
    "Agent",
    "Skill",
    "Persona",
    "Policy",
    "KnowledgeBase",
    "ModelProfile",
    "KnowledgeSource",
    "Node",
]


class ResourceMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str  # package-unique slug per kind; import rewrites refs by this name
    display_name: str | None = None
    # Provenance (DP-B/B4): "code" marks a resource compiled from a code project —
    # the repo is its source of truth (Terraform/IaC discipline). The studio warns
    # and requires an explicit override before hand-edits; a push re-stamps it.
    # Optional + append-only (§20.3): every pre-B4 resource parses unchanged.
    managed_by: Literal["code"] | None = None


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


class McpSlot(BaseModel):
    """An external MCP server the importer binds at install (`requires` v2, DP-D).

    The package declares the dependency and the tools it expects; the importer
    binds a registered MCP server (verified reachable and exposing the listed
    tools). Resources reference the server only by `slot` — never an endpoint."""

    model_config = ConfigDict(extra="forbid")

    slot: str  # package-unique slot name referenced from tools / node params
    description: str = ""
    tools: list[str] = Field(default_factory=list)  # verified present at bind time


class KnowledgeSlot(BaseModel):
    """An external RAG dependency the importer binds at install (`requires` v2, DP-D).

    Binds to an existing KB or a config-only empty one — data never ships in a
    package (§17.9). Resources reference the KB only by `slot`."""

    model_config = ConfigDict(extra="forbid")

    slot: str  # package-unique slot name referenced from agents / node params
    description: str = ""
    embedder: str | None = None  # references a declared model slot, if set


class TemplateRequires(BaseModel):
    model_config = ConfigDict(extra="forbid")

    credentials: list[CredentialSlot] = Field(default_factory=list)
    models: list[ModelSlot] = Field(default_factory=list)
    plugins: list[PluginRequirement] = Field(default_factory=list)
    tools: list[ToolRequirement] = Field(default_factory=list)
    mcp: list[McpSlot] = Field(default_factory=list)  # NEW (§17.9 v2)
    knowledge: list[KnowledgeSlot] = Field(default_factory=list)  # NEW (§17.9 v2)

    @model_validator(mode="after")
    def _validate_slots(self) -> "TemplateRequires":
        # Slot names are unique across every slot-bearing family, so a resource's
        # `slot: X` reference resolves to exactly one requirement.
        seen: dict[str, str] = {}
        for family, items in (
            ("credentials", self.credentials),
            ("models", self.models),
            ("mcp", self.mcp),
            ("knowledge", self.knowledge),
        ):
            for item in items:
                if item.slot in seen:
                    raise ValueError(
                        f"slot {item.slot!r} is declared in both {seen[item.slot]!r} and "
                        f"{family!r} — slot names must be unique across all requirement families"
                    )
                seen[item.slot] = family
        # A knowledge slot's embedder must reference a declared model slot.
        model_slots = {slot.slot for slot in self.models}
        for kb in self.knowledge:
            if kb.embedder is not None and kb.embedder not in model_slots:
                raise ValueError(
                    f"knowledge slot {kb.slot!r} names embedder {kb.embedder!r}, which is not "
                    "a declared model slot — add it under requires.models"
                )
        return self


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
    # The declarative carrier for credential types (D-G6). Deliberately a list on
    # the package rather than an eighth ResourceKind: a credential type is
    # install-time vocabulary, not something a user CRUDs, and giving it a kind
    # would imply a resource surface we do not want.
    credential_types: list[CredentialTypeSpec] = Field(default_factory=list)


class TemplateManifest(BaseModel):
    """`template.yaml` at the package root (§17.9)."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    api_version: Literal["tamtree.dev/v1"] = Field(default=RESOURCE_API_VERSION, alias="apiVersion")
    kind: Literal["Template"] = "Template"
    metadata: TemplateMeta
    spec: TemplateSpec = Field(default_factory=TemplateSpec)
