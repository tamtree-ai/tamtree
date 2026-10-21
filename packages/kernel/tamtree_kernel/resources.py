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

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from tamtree_plugin_sdk.credential_types import CredentialTypeSpec
from tamtree_plugin_sdk.licensing import warn_if_not_spdx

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
    # workflow-promote (W3.1/W4.1): what a flow needs to behave in the target
    # workspace the way it did where it was tested — its gate evaluations and
    # the files its Load Asset steps read. Both are opt-in or closure-driven at
    # export, so a package that carries neither parses exactly as before.
    "EvalSuite",
    "Asset",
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


# -- canonical `spec` models (§17.10) ------------------------------------------
#
# The module docstring has always claimed the envelope `spec` is "the
# serialization of the canonical model for its kind" — but for the kinds that
# carry ad-hoc config (Agent, Persona, Policy, Skill, KnowledgeBase) no such
# model existed, so `spec` was an open dict validated by nobody. A misspelled
# key was not an error: `instuctions:` installed an agent with empty
# instructions, 201 OK, no warning, and `tools:` on an Agent installed an agent
# with no tools at all (the importer reconnects them from `spec.requires.mcp`).
#
# These models close that. They are deliberately **strict about keys and loose
# about types**: `extra="forbid"` is the whole point — it turns a typo into a
# parse error naming the field — while the value types stay as permissive as
# the importer's own coercion (`str(...)`, `bool(...)`) so that no package that
# installs correctly today stops parsing. Append-only within a major (§20.3):
# adding a field is safe, removing or renaming one is not.


class AgentSpec(BaseModel):
    """An Agent resource's `spec` — the WS3 agent config, in package form.

    Note what is *absent*: `tools`. Tools are environment-bound (MCP endpoints,
    credentials) so they never travel in a package; a package declares them in
    `spec.requires.mcp` and the importer reconnects equivalents. Before this
    model existed a package could name `tools:` here and be silently ignored."""

    model_config = ConfigDict(extra="forbid")

    instructions: str = ""
    memory_mode: str | None = None  # "long_term" when absent
    model_tier: str | None = None
    allow_general_subagents: bool = False
    model_slot: str | None = None  # bound at install; unbound is an error
    persona: str | None = None  # resource name of a Persona in the same package
    skills: list[str] = Field(default_factory=list)
    knowledge_bases: list[str] = Field(default_factory=list)
    policies: list[str] = Field(default_factory=list)


class PersonaSpec(BaseModel):
    """A Persona resource's `spec`."""

    model_config = ConfigDict(extra="forbid")

    content_md: str = ""


class PolicySpec(BaseModel):
    """A Policy resource's `spec`.

    `enforcement` round-trips through export but the importer ignores it and
    always installs advisory — mandatory enforcement is the importing owner's
    own decision (P7.2), never imported content's."""

    model_config = ConfigDict(extra="forbid")

    content_md: str = ""
    enforcement: str | None = None


class SkillSpec(BaseModel):
    """A Skill resource's `spec` — the frontmatter lives inside `content_md`,
    which is parsed and security-scanned separately at install.

    A template export writes `content_md` alone; Git sync (P9.6) also carries
    `SkillDocument`'s provenance fields, so they are accepted here rather than
    rejected. `schemas/Skill.schema.json` is generated from `SkillDocument` and
    stays that way — this model is the *package* contract, and a superset."""

    model_config = ConfigDict(extra="forbid")

    content_md: str = ""
    name: str | None = None
    source_ref: str | None = None
    source_commit: str | None = None


class KnowledgeBaseSpec(BaseModel):
    """A KnowledgeBase resource's `spec` — config only (§17.9).

    Embedding profiles are environment-specific and documents re-ingest on the
    importer's side, so neither travels in a package."""

    model_config = ConfigDict(extra="forbid")

    description: str | None = None
    chunk_target_tokens: int | None = None
    chunk_overlap_pct: int | None = None
    retriever_mode: str | None = None
    retriever_top_k: int | None = None
    retriever_min_score: float | None = None
    retriever_filters: dict[str, Any] = Field(default_factory=dict)


class EvalCaseSpec(BaseModel):
    """One evaluation case — the `eval_cases` row in package form."""

    model_config = ConfigDict(extra="forbid")

    name: str = ""
    input: dict[str, Any] = Field(default_factory=dict)
    assertions: list[Any] = Field(default_factory=list)
    weight: float = 1.0
    #: Step Workbench 7.1: a workflow case's `FlowFixture` (v1). Its shape is
    #: `tamtree_evals`' to check, which the kernel sits below; the package
    #: parser validates it. `None` for a conversation case.
    fixture: dict[str, Any] | None = None


class EvalGateSpec(BaseModel):
    """A promotion gate (`promotion_gates`) attaching the suite to a flow in the
    same package, by the flow's resource name."""

    model_config = ConfigDict(extra="forbid")

    flow: str
    threshold: float = 0.9


class EvalSuiteSpec(BaseModel):
    """An EvalSuite resource's `spec` (workflow-promote W3.1).

    Carried only when the exporter opts in, because `cases` can hold real
    customer data (D4); the secret scan covers them like any other spec. The
    judge travels as a model slot, never a profile name — the same rule an
    Agent's model follows."""

    model_config = ConfigDict(extra="forbid")

    description: str = ""
    suite_kind: str = "standard"  # `eval_suites.kind`
    judge_model_slot: str | None = None
    gates: list[EvalGateSpec] = Field(default_factory=list)
    cases: list[EvalCaseSpec] = Field(default_factory=list)
    #: Step Workbench 7.1: the Flow resource in this package whose own test
    #: suite this is. Required exactly when `suite_kind` is `flow_tests`.
    flow: str | None = None

    @model_validator(mode="after")
    def _flow_tests_name_their_flow(self) -> "EvalSuiteSpec":
        if self.suite_kind == "flow_tests":
            if not self.flow:
                raise ValueError("a `flow_tests` suite must name its `flow`")
            missing = [
                case.name or f"#{n + 1}"
                for n, case in enumerate(self.cases)
                if case.fixture is None
            ]
            if missing:
                raise ValueError(f"a `flow_tests` case needs a `fixture`: {missing}")
        elif self.flow is not None:
            raise ValueError("only a `flow_tests` suite names a `flow`")
        return self


class AssetSpec(BaseModel):
    """An Asset resource's `spec` (workflow-promote W4.1): an Asset Library file
    a `Load Asset` step reads, carried as a binary member of the package.

    `file` is the package-relative path of the bytes and `sha256` their digest;
    the parser refuses a package whose bytes do not match. The flow names the
    asset by its library `name`, which is what the node resolves at run time."""

    model_config = ConfigDict(extra="forbid")

    file: str
    asset_kind: str
    mime_type: str
    size_bytes: int
    sha256: str


#: The canonical `spec` model per kind, for the kinds that carry ad-hoc config.
#: Kinds absent from this map are validated elsewhere or deliberately open:
#: `Flow` by `FlowDefinition` at install, `KnowledgeSource`/`Node` by their
#: extension runtimes, and `ModelProfile` by nothing at all — the importer
#: currently ignores a ModelProfile resource entirely, which is its own gap.
SPEC_MODELS: Final[dict[str, type[BaseModel]]] = {
    "Agent": AgentSpec,
    "Persona": PersonaSpec,
    "Policy": PolicySpec,
    "Skill": SkillSpec,
    "KnowledgeBase": KnowledgeBaseSpec,
    "EvalSuite": EvalSuiteSpec,
    "Asset": AssetSpec,
}

#: Keys a package author is most likely to reach for that the importer does not
#: accept, mapped to where the thing they want actually goes. Turning "unknown
#: field `tools`" into a sentence naming `spec.requires.mcp` is the difference
#: between a parse error that teaches and one that stonewalls.
_SPEC_KEY_HINTS: Final[dict[tuple[str, str], str]] = {
    ("Agent", "tools"): (
        "tools are environment-bound and never travel in a package — declare them"
        " under the manifest's `spec.requires.mcp` and the importer reconnects"
        " equivalents at install"
    ),
    ("Agent", "model_profile"): "bind a model with `model_slot`, not a profile id",
    ("Agent", "model"): "bind a model with `model_slot`, not a provider model name",
    ("Agent", "knowledge"): "the field is `knowledge_bases`",
    ("Agent", "policy"): "the field is `policies` (a list)",
    ("Agent", "skill"): "the field is `skills` (a list)",
    ("Persona", "content"): "the field is `content_md`",
    ("Policy", "content"): "the field is `content_md`",
    ("Skill", "content"): "the field is `content_md`",
}


def spec_errors(kind: str, spec: dict[str, Any]) -> list[str]:
    """Validate one resource's `spec` against the canonical model for its kind.

    Returns a list of human-readable problems, empty when the spec is good. The
    caller decides whether that is fatal — the package parser treats it as fatal
    (§17.8 is fail-fast), `tamtree template validate` reports and continues.

    Unknown keys are the point: they are how a misspelled `instuctions:` and an
    Agent's silently-discarded `tools:` both become errors instead of an install
    that returns 201 and quietly does nothing."""
    model = SPEC_MODELS.get(kind)
    if model is None:
        return []
    try:
        model.model_validate(spec)
    except ValidationError as error:
        problems = []
        for item in error.errors():
            field = ".".join(str(part) for part in item["loc"]) or "(spec)"
            if item["type"] == "extra_forbidden":
                hint = _SPEC_KEY_HINTS.get((kind, field))
                known = ", ".join(sorted(model.model_fields))
                problems.append(
                    f"unknown field {field!r}"
                    + (f" — {hint}" if hint else f"; known fields are: {known}")
                )
            else:
                problems.append(f"{field}: {item['msg']}")
        return problems
    return []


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


class AppRequirement(BaseModel):
    """A deployed App an `App` step runs (workflow-promote W4.3, D6).

    Apps are code deployments, too large and too environment-bound to carry, so
    a package *requires* one instead: the step names the App by its workspace
    `slug` and the version it pins, and install refuses when the target
    workspace has no such App at that version."""

    model_config = ConfigDict(extra="forbid")

    slug: str
    versions: list[int] = Field(default_factory=list)  # every version a step pins


class TemplateRequires(BaseModel):
    model_config = ConfigDict(extra="forbid")

    credentials: list[CredentialSlot] = Field(default_factory=list)
    models: list[ModelSlot] = Field(default_factory=list)
    plugins: list[PluginRequirement] = Field(default_factory=list)
    tools: list[ToolRequirement] = Field(default_factory=list)
    mcp: list[McpSlot] = Field(default_factory=list)  # NEW (§17.9 v2)
    knowledge: list[KnowledgeSlot] = Field(default_factory=list)  # NEW (§17.9 v2)
    apps: list[AppRequirement] = Field(default_factory=list)  # workflow-promote W4.3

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


class TemplateSource(BaseModel):
    """Where an exported package came from (workflow-promote W1.2, D3).

    Stamped by `export_flow_package`, never by hand. It is what lets a second
    import of the same workflow into the same workspace find the flow the first
    one created and add a draft to it, instead of installing "Support triage
    (2)" (D2). `version` is the published version exported, `None` for a draft;
    `content_sha` is the sha256 of the root flow's exported definition, so two
    packages of the same version can be told apart from a re-export of an
    edited draft."""

    model_config = ConfigDict(extra="forbid")

    instance: str | None = None
    flow_id: str
    version: int | None = None
    content_sha: str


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
    # workflow-promote (W1.2): provenance of an exported flow. Optional and
    # additive (§20.3) — a gallery or hand-authored template has none.
    source: TemplateSource | None = None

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
