"""§17.2 Node manifest — the declarative description every node ships."""

from collections.abc import Mapping
from typing import Any, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tamtree_plugin_sdk.contract import validate_schema
from tamtree_plugin_sdk.templating import (
    KNOWN_NAMESPACES,
    NAMESPACE_CREDENTIAL,
    placeholders,
    validate_template,
)
from tamtree_plugin_sdk.tiers import ExtensionTier

# Server-enforced ceiling on a declarative operation's page walk. A spec is free
# to ask for fewer; asking for more is refused at parse time (§17.3).
MAX_PAGES_CAP: Final = 50
# A dropdown is not a sync (D-H4): three pages is generous for something a human
# scrolls, and the cap is enforced at parse time where the author can see it.
_LOAD_OPTIONS_MAX_PAGES: Final = 3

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
    # Its own kind rather than a generic `flow_reference` with filters:
    # `agent_reference` set the precedent, and a second reference type costs one
    # line the day something needs it, whereas a config-rich generic type today
    # is speculative surface.
    "crew_reference",
    # The day arrived: the Loop node's body is a published *pipeline* flow, not
    # a crew, so it needs its own picker rather than overloading `crew_reference`
    # (whose `isRunnableCrew` filters on `flow_type === 'crew'`).
    "loop_body_reference",
    "notice",
    "collection",
]


class HttpAuthSpec(BaseModel):
    """Where a credential field is injected into the request (§17.3)."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["header", "query", "basic", "bearer"]
    name: str | None = None  # header/query parameter name; ignored for basic/bearer
    credential_field: str = "api_key"
    # `basic` needs two fields, so it names the second one explicitly.
    password_field: str | None = None

    @model_validator(mode="after")
    def _named_kinds_need_a_name(self) -> "HttpAuthSpec":
        if self.kind in ("header", "query") and not self.name:
            raise ValueError(f"auth kind {self.kind!r} requires `name` (where to put the value)")
        if self.kind != "basic" and self.password_field:
            raise ValueError("`password_field` applies only to auth kind 'basic'")
        return self


class HttpPaginationSpec(BaseModel):
    """How to walk past the first page (§17.3).

    `max_pages` is capped at `MAX_PAGES_CAP` by the schema rather than clamped at
    runtime: a spec asking for more is refused where the author can see it, not
    silently truncated on a server they cannot inspect.
    """

    model_config = ConfigDict(extra="forbid")

    mode: Literal["none", "page", "offset", "cursor"] = "none"
    page_param: str | None = None
    offset_param: str | None = None
    cursor_param: str | None = None
    size_param: str | None = None
    page_size: int = Field(default=100, gt=0, le=1000)
    cursor_path: str | None = None  # dot path to the next cursor in the response
    start_page: int = 1
    max_pages: int = Field(default=10, gt=0, le=MAX_PAGES_CAP)

    @model_validator(mode="after")
    def _mode_needs_its_parameter(self) -> "HttpPaginationSpec":
        required = {
            "page": ("page_param",),
            "offset": ("offset_param",),
            "cursor": ("cursor_param", "cursor_path"),
        }.get(self.mode, ())
        missing = [name for name in required if not getattr(self, name)]
        if missing:
            raise ValueError(f"pagination mode {self.mode!r} requires {', '.join(missing)}")
        return self


class HttpResponseSpec(BaseModel):
    """How to read the body, and where the records live inside it (§17.3)."""

    model_config = ConfigDict(extra="forbid")

    format: Literal["json", "jsonl", "csv", "text", "bytes"] = "json"
    record_path: str | None = None  # dot path, e.g. "data.items"

    @model_validator(mode="after")
    def _record_path_needs_structure(self) -> "HttpResponseSpec":
        if self.record_path and self.format in ("text", "bytes"):
            raise ValueError(f"`record_path` has no meaning for format {self.format!r}")
        return self


class HttpOperationSpec(BaseModel):
    """Declarative connector operation (WS2/OC3, §17.3) — the implementation half
    of a declarative extension, interpreted by a generic core runtime.

    One spec, one runtime, consumed by declarative knowledge sources (G5) and
    declarative nodes (H6): the shape is deliberately family-agnostic, because a
    second near-identical executor per family is exactly the duplication the
    two-tier model exists to prevent.

    Every string field supports `{param.x}` / `{credential.y}` templating
    (`templating.py`), validated here at parse time so a malformed or unsafe spec
    is refused before anything executes.

    **Which namespaces are in scope is the embedding spec's call, not this one's.**
    An operation is family-agnostic, and `{item.x}` is meaningful only where there
    *is* an input item (a declarative node, §6.6 `per_item`). So this validator
    checks the templates are well *formed* against every known namespace, and each
    embedding spec re-walks the same strings with the namespaces it actually
    admits — `DeclarativeNodeSpec` allows `item` in its operation, and
    `KnowledgeSourceSpec` and `LoadOptionsSpec` refuse it. Both checks are parse
    time, so no spec that references an item it will never have can reach storage.
    """

    model_config = ConfigDict(extra="forbid")

    url: str
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)
    query: dict[str, str] = Field(default_factory=dict)
    body: dict[str, Any] | None = None
    auth: HttpAuthSpec | None = None
    pagination: HttpPaginationSpec = Field(default_factory=HttpPaginationSpec)
    response: HttpResponseSpec = Field(default_factory=HttpResponseSpec)
    per_item: bool = False  # §6.6 per-item execution

    @model_validator(mode="after")
    def _templates_are_well_formed_and_safe(self) -> "HttpOperationSpec":
        for text, where in self.templated_strings():
            validate_template(text, where=where, namespaces=KNOWN_NAMESPACES)
        self._refuse_credentials_in_the_url_authority()
        return self

    def templated_strings(self) -> list[tuple[str, str]]:
        """Every `(template, where)` pair in this spec, for validation.

        Public because a spec that *embeds* an operation — a `KnowledgeSource`
        resource — has to check the same strings against its own declared params.
        """
        found: list[tuple[str, str]] = [(self.url, "url")]
        for key, value in self.headers.items():
            found.append((key, f"headers[{key!r}] name"))
            found.append((value, f"headers[{key!r}]"))
        for key, value in self.query.items():
            found.append((key, f"query[{key!r}] name"))
            found.append((value, f"query[{key!r}]"))
        found.extend(_walk_body_strings(self.body, "body"))
        return found

    def _refuse_credentials_in_the_url_authority(self) -> None:
        """A credential in the scheme or host would let a redirected or
        mistyped URL exfiltrate the secret itself, so it is refused outright —
        credentials belong in headers, query, body or `auth`."""
        authority = self.url.split("/", 3)[:3]  # scheme:, '', host[:port]
        for namespace, name in placeholders(
            "/".join(authority), where="url", namespaces=KNOWN_NAMESPACES
        ):
            if namespace == NAMESPACE_CREDENTIAL:
                raise ValueError(
                    f"url: {{credential.{name}}} appears in the scheme or host — refused. "
                    "A credential may only appear in headers, query, body or auth."
                )


def _walk_body_strings(value: Any, path: str) -> list[tuple[str, str]]:
    if isinstance(value, str):
        return [(value, path)]
    if isinstance(value, dict):
        found: list[tuple[str, str]] = []
        for key, item in value.items():
            found.extend(_walk_body_strings(item, f"{path}.{key}"))
        return found
    if isinstance(value, list):
        found = []
        for index, item in enumerate(value):
            found.extend(_walk_body_strings(item, f"{path}[{index}]"))
        return found
    return []


class PortSpec(BaseModel):
    """One port, and — since the schema pipeline — the shape it carries.

    `output_schema` is the **declared** provenance of a step's resolved output
    contract (`tamtree_kernel.contract`): the node author saying what comes out of
    this port, so the editor can offer typed fields downstream *before anything
    has run*, with no credentials and no execution. It is optional and stays
    optional — a node that declares nothing is exactly as valid as it was, and
    its contract is filled in from the last run instead.

    Descriptive, never enforced: nothing checks a step's real output against it
    at run time (P12.2 TR10e's rule for `input_schema`, applied to outputs). A
    declaration that has fallen behind reality surfaces as drift in the editor,
    which is a badge on a panel rather than a failed run at 3am.
    """

    model_config = ConfigDict(extra="forbid")

    name: str = "main"
    type: PortType = "main"
    required: bool = False
    max_connections: int | None = None
    output_schema: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _output_schema_is_in_dialect(self) -> "PortSpec":
        if self.output_schema is not None:
            validate_schema(self.output_schema, where=f"port {self.name!r} output_schema")
        return self


class ParamOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    label: str


class LoadOptionsSpec(BaseModel):
    """A dropdown populated by calling the vendor's own API (D-H4).

    The declarative answer to "pick a Slack channel", "list my projects". Before
    this, dynamic options existed only as `load_options_method` — a *string* naming
    a loader compiled into the frontend bundle — so no third-party extension in
    either tier could ever have one, and the fallback was a text field labelled
    "Channel ID". That is the difference between a connector and a form.

    Both mechanisms stay, and they are for different things: the registry is
    right for first-party lookups against Tamtree's own API, this is right for
    third-party lookups against the vendor's. See `ParamField.load_options`.
    """

    model_config = ConfigDict(extra="forbid")

    # May reference *other* declared params, so one field can depend on an
    # earlier answer: pick a project, then list that project's boards.
    operation: HttpOperationSpec
    value_key: str  # record field → the option's stored value
    label_key: str  # record field → what the user reads

    @model_validator(mode="after")
    def _a_dropdown_does_not_paginate_far(self) -> "LoadOptionsSpec":
        """At most three pages, refused at parse rather than clamped at runtime.

        A dropdown fetching fifty pages is a design smell — the field wants a
        search-as-you-type, not more pages — and refusing it here is the only
        place the author can see it.

        Only when pagination actually walks: `max_pages` keeps its default of 10
        under `mode: none`, where the runtime makes exactly one request and the
        number is inert. Reading it there would refuse every dropdown that simply
        never set pagination, which is most of them.
        """
        if self.operation.pagination.mode == "none":
            return self
        if self.operation.pagination.max_pages > _LOAD_OPTIONS_MAX_PAGES:
            raise ValueError(
                f"load_options: pagination.max_pages is "
                f"{self.operation.pagination.max_pages}, above the "
                f"{_LOAD_OPTIONS_MAX_PAGES}-page limit for a dropdown. A list this long "
                "wants a searchable field, not more pages"
            )
        return self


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
    load_options_method: str | None = None  # dynamic dropdown hook (frontend registry)
    # D-H4. Precedence in the renderer is static `options` → `load_options` →
    # `load_options_method`; the registry is **not** deprecated by this, it is
    # the right tool for a first-party lookup against Tamtree's own API.
    load_options: LoadOptionsSpec | None = None
    # An expression here can never resolve, so the editor does not offer one.
    #
    # The rule is **"no run data is in scope for this value"**, which is not the
    # same as "read early". A webhook's `path` is copied into the webhook
    # registry at activation and a schedule's `cron` goes to Temporal; there is
    # no run, no item, nothing for `$json` to mean. But "Only start when" and a
    # poll's `items_path` are *also* read before any run exists and are genuine
    # expression fields — they have their own data (the incoming payload, the
    # fetched response). So this is declared per param, by the author who knows
    # what the value is measured against, rather than inferred from the node's
    # kind.
    #
    # Declared rather than detected on the editor's side, where the obvious
    # cheap test is "is the insert menu empty?". That test is true on a trigger
    # today and stops being true the moment run-scoped variables land, which
    # would silently switch expressions back on for `path` — a gate with an
    # expiry date is not a cheaper version of a flag, it is a worse one.
    literal_only: bool = False
    # An upper bound for a `number` param, checked when a flow is saved — for a
    # limit that exists whatever the author intends, like the Cloud Function
    # node's 300 s sync ceiling. Only a *stored literal* is checked: an
    # expression has no value until the run, so the node re-checks at run time.
    max_value: float | None = None

    @model_validator(mode="after")
    def _max_value_bounds_a_number(self) -> "ParamField":
        if self.max_value is not None and self.type != "number":
            raise ValueError(f"param {self.name!r}: `max_value` applies to type 'number' only")
        return self

    @model_validator(mode="after")
    def _choice_types_need_options(self) -> "ParamField":
        if (
            self.type in ("options", "multi_options")
            and not self.options
            and not self.load_options_method
            and not self.load_options
        ):
            raise ValueError(
                f"param {self.name!r}: type {self.type!r} requires `options`, "
                "`load_options` or `load_options_method`"
            )
        return self


class CredentialRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str  # e.g. "slack_api"
    required: bool = True
    #: 2.17.0: what the form calls this slot ("Basic auth credential"); the
    #: type's own display name when empty.
    label: str = ""
    #: 2.17.0: when the slot applies, in `ParamField.display_options`' shape
    #: (`{"show": {"auth_mode": ["basic"]}}`). A store with one credential per
    #: auth mode shows, and sends, only the one the chosen mode uses.
    display_options: dict[str, dict[str, list[Any]]] | None = None


class ParamConstraint(BaseModel):
    """A combination of stored param values a node refuses at save (§17.2,
    added for the Cloud Function node, `CONTRACTS_VERSION` 2.1.0).

    `when` maps param names to the values that trigger the refusal; the
    constraint applies when **every** listed param holds one of its values —
    the stored literal, or the param's default when unset. A value that is an
    `{{ }}` expression is not known until run time, so it never matches here;
    the node checks again when it runs. `message` is the author's sentence."""

    model_config = ConfigDict(extra="forbid")

    when: dict[str, list[Any]]
    message: str


class NodeManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str  # unique: "tamtree-nodes.slack"
    display_name: str
    description: str
    category: str
    icon: str | None = None
    version: int = 1
    abstract: bool = False  # True = base manifest only; not registered in the palette
    # H6/G9: provenance for the palette, never behaviour. A workspace's
    # declarative node and an installed code node are dispatched, validated and
    # pinned identically; the badge exists so someone reading the palette knows
    # which of the two they are looking at, which is exactly G9's rule for the
    # inventory. Defaulted, so every code manifest ever written is unchanged.
    tier: ExtensionTier = "code"
    kind: Literal["action", "trigger", "ai_root", "ai_sub"]
    inputs: list[PortSpec]
    outputs: list[PortSpec]
    params: list[ParamField]
    credentials: list[CredentialRequirement] = []
    http: HttpOperationSpec | None = None  # declarative connectors (WS2)
    # Cross-field refusals checked at save (`ParamConstraint`). Defaulted, so
    # every manifest ever written is unchanged.
    constraints: list[ParamConstraint] = []
    # 2.9.0 (Step Workbench D8/D9): what the step touches outside Tamtree.
    # `side_effecting` steps send, charge, write or post; in a test (an eval
    # case run, or an editor run in dry-run mode) one that is neither mocked
    # nor allowed live runs as a dry run when it `supports_dry_run` — it builds
    # its real request, reports it with `ctx.report_sent`, and skips the call —
    # and otherwise fails before executing. `safe_when` narrows the flag by
    # param: the step is *not* side-effecting when every named param's stored
    # value is one of the listed values (HTTP Request: `{"method": ["GET",
    # "HEAD"]}`). An expression value never matches, so it stays guarded.
    side_effecting: bool = False
    supports_dry_run: bool = False
    safe_when: dict[str, list[Any]] = {}

    def is_side_effecting(self, params: Mapping[str, Any]) -> bool:
        """Whether a step with these stored params touches the outside world."""
        if not self.side_effecting:
            return False
        if not self.safe_when:
            return True
        safe = True
        for name, values in self.safe_when.items():
            spec = next((p for p in self.params if p.name == name), None)
            value = params.get(name, spec.default if spec is not None else None)
            if isinstance(value, str):
                value = value.strip()
                if "{{" in value:
                    return True
                value_upper = value.upper()
                if not any(isinstance(v, str) and v.upper() == value_upper for v in values):
                    safe = False
            elif value not in values:
                safe = False
        return not safe

    @model_validator(mode="after")
    def _names_unique(self) -> "NodeManifest":
        for label, specs in (("input port", self.inputs), ("output port", self.outputs)):
            names = [p.name for p in specs]
            if len(names) != len(set(names)):
                raise ValueError(f"manifest {self.name!r}: duplicate {label} names in {names}")
        param_names = [p.name for p in self.params]
        if len(param_names) != len(set(param_names)):
            raise ValueError(f"manifest {self.name!r}: duplicate param names in {param_names}")
        unknown_safe = sorted(set(self.safe_when) - set(param_names))
        if unknown_safe:
            raise ValueError(
                f"manifest {self.name!r}: safe_when names unknown params {unknown_safe}"
            )
        for constraint in self.constraints:
            unknown = sorted(set(constraint.when) - set(param_names))
            if unknown or not constraint.when:
                raise ValueError(
                    f"manifest {self.name!r}: a constraint names unknown params {unknown}"
                    if unknown
                    else f"manifest {self.name!r}: a constraint must name at least one param"
                )
        return self
