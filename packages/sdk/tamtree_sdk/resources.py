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

import re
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


# Closed vocabularies (catalog metadata spec §2.1-§2.3). Additive-only: a new
# value ships in both the app and the public catalog before any package uses it.
TemplateCategory = Literal[
    "customer-support",
    "sales",
    "marketing",
    "finance",
    "operations",
    "engineering",
    "data",
    "hr",
    "research",
    "content",
    "personal",
    "uncategorised",
]

TemplateIntegration = Literal[
    "slack",
    "gmail",
    "smtp",
    "google-sheets",
    "github",
    "postgres",
    "s3",
    "telegram",
    "notion",
    "http",
    "webhook",
    "stripe",
    "zendesk",
    "hubspot",
    "salesforce",
    "jira",
    "linear",
    "discord",
    "airtable",
    "openai",
    "anthropic",
    "bedrock",
    "ollama",
]

TemplatePrimitive = Literal[
    "pipeline", "crew", "agent", "skill", "knowledge", "widget", "persona", "policy"
]

_TAG_RE = re.compile(r"^[a-z0-9-]{1,24}$")


class TemplateAuthor(BaseModel):
    """Author attribution as declared in the manifest — display-only (TP-D8);
    never a trust signal. Trust derives from the signature and publisher record."""

    model_config = ConfigDict(extra="forbid")

    name: str
    url: str | None = None  # https:// only — rendered as text + link, never fetched

    @model_validator(mode="after")
    def _validate_url(self) -> "TemplateAuthor":
        if self.url is not None and not self.url.startswith("https://"):
            raise ValueError(f"author.url {self.url!r} must start with https://")
        return self


class TemplateCatalog(BaseModel):
    """Catalog display metadata (`metadata.catalog`, catalog spec §1). Entirely
    optional: a manifest with no `catalog` block must still render a good card
    from derived values (`derive_catalog`). Every field here is display-only —
    `metadata.publisher` (R10, one level up) is what TP-D8 governs for trust."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None  # default: derived from `name`
    category: TemplateCategory | None = None  # default: "uncategorised"
    integrations: list[TemplateIntegration] = Field(default_factory=list)
    primitives: list[TemplatePrimitive] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)  # display-only, never a filter (TP-D7)
    summary: str | None = None  # 2-3 sentences for the detail-page hero
    author: TemplateAuthor | None = None
    license: str | None = None  # SPDX id, checked the same way as TemplateMeta.license
    homepage: str | None = None  # https:// only
    setup_minutes: int | None = None  # honest estimate 1..120; default: derived
    # RESERVED — must be empty in v1 (TP-D2). Field exists so a later revisit of
    # the "no raster assets" rule has somewhere to land without a new apiVersion.
    screenshots: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate(self) -> "TemplateCatalog":
        if self.title is not None and len(self.title) > 60:
            raise ValueError(f"catalog.title is {len(self.title)} chars, must be <= 60")
        if self.summary is not None and len(self.summary) > 400:
            raise ValueError(f"catalog.summary is {len(self.summary)} chars, must be <= 400")
        if len(self.tags) > 8:
            raise ValueError(f"catalog.tags has {len(self.tags)} entries, must be <= 8")
        for tag in self.tags:
            if not _TAG_RE.match(tag):
                raise ValueError(f"catalog.tags entry {tag!r} must be <= 24 chars of [a-z0-9-]")
        if self.homepage is not None and not self.homepage.startswith("https://"):
            raise ValueError(f"catalog.homepage {self.homepage!r} must start with https://")
        if self.setup_minutes is not None and not (1 <= self.setup_minutes <= 120):
            raise ValueError(f"catalog.setup_minutes must be 1..120, got {self.setup_minutes}")
        if self.screenshots:
            raise ValueError("catalog.screenshots is reserved and must be empty in v1")
        warn_if_not_spdx(self.license, source="template catalog block")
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
    # Catalog display metadata (catalog spec §1, NEW). Entirely optional and
    # additive per §20.3. `publisher` above is R10 lifecycle metadata and stays
    # display-only under TP-D8 — it must never feed the trust tier or the sort;
    # `catalog` carries only what R10 does not (category/integrations/etc).
    catalog: TemplateCatalog | None = None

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
