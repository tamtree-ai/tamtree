"""§17.10 `Node` resource — a canvas node authored as YAML (H6/D-H5).

The headline row of §17.8's family matrix, finally true. `NodeManifest.http` has
described a declarative connector since WS2 and the generic runtime has executed
one since OC3, but nothing wired a *workspace's* spec onto the palette — so the
declarative tier could serve a knowledge source and not the thing most people
mean by "add an integration". This resource closes that: a row in
`declarative_extensions`, a manifest the existing param panel renders, and an
operation the existing §17.3 runtime executes. No pip, no boot, no tenant code.

**Hard scope fences (D-H5).** They are here rather than in a planning document
because each one is a thing the model *could* express and deliberately does not:

- `kind: "action"` or `"trigger"` — and a trigger only through the `trigger`
  block below (H8), which carries the dedupe key and cursor strategy
  `HttpOperationSpec` deliberately does not. `ai_root`/`ai_sub` need a sub-node
  contract that is not a REST wrapper, and have no planned date.
- One `main` in, one `main` out, plus the standard `error` port. Custom port
  topologies are a graph-semantics change, not a connector one. (A trigger has
  no input port, which is the shape every trigger node already has.)
- One dot level in `{item.*}` (`templating.py`), so a response that needs
  unnesting is unnested in the response spec, not in the template.
- **No new trust surface** (BC-F): the operation executes exactly as a
  declarative knowledge source's does — the run's own `SafeHttpClient` under the
  workspace egress policy, the same parse-time templating rules. A declarative
  node can reach nothing a code node could not, and less.

**Names are namespaced** (`custom.*`). A workspace row that could be called
`tamtree-nodes.slack` would read, in a flow definition, exactly like the shipped
node it is not — and D-G5's "code wins" precedence would then silently change
which one a flow got when a plugin was installed. The prefix makes the two
un-confusable in the one place it matters, the `type` string in stored YAML.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from tamtree_plugin_sdk.extension_manifest import ExtensionManifest
from tamtree_plugin_sdk.manifest import (
    CredentialRequirement,
    HttpOperationSpec,
    NodeManifest,
    ParamField,
    PortSpec,
)
from tamtree_plugin_sdk.templating import (
    DEFAULT_NAMESPACES,
    NAMESPACE_ITEM,
    NAMESPACE_PARAM,
    placeholders,
)

from tamtree_kernel.declarative_spec import DeclarativeExtensionSpec

__all__ = [
    "NODE_TYPE_PREFIX",
    "DeclarativeNodeSpec",
    "DeclarativeTriggerSpec",
    "NodeOutputSpec",
    "TriggerCursorSpec",
]

# The one grammar a workspace-authored node type may use. Checked at parse time,
# so a spec that would collide with a shipped node never reaches storage.
NODE_TYPE_PREFIX = "custom."

# The namespaces a *node's* operation may reference: the two every spec has, plus
# the input item it alone is given (§6.6 `per_item`).
_NODE_NAMESPACES = DEFAULT_NAMESPACES | {NAMESPACE_ITEM}


class NodeOutputSpec(BaseModel):
    """How one fetched record becomes one output `Item` (§17.1)."""

    model_config = ConfigDict(extra="forbid")

    # A record that is not an object — a CSV cell, a line of a text response —
    # has no fields to become an item's `json`, so it is wrapped under this key
    # rather than dropped. Dropping it would make a text-format operation emit
    # nothing and look like an empty page.
    scalar_key: str = "value"
    # The subset of a record's fields carried onto the item; empty means all.
    # A named subset is worth having because a vendor record is often far wider
    # than the flow needs, and everything downstream of here reads the item.
    include_keys: list[str] = Field(default_factory=list)


class TriggerCursorSpec(BaseModel):
    """How a declarative trigger asks the vendor for *only what is new* (H8).

    Optional, and `none` is a complete answer: dedupe by key alone re-fetches the
    same window every poll and drops what it has seen, which is correct and is
    what generic polling has always done. A cursor makes it cheap on a large feed
    rather than making it correct.

    **One mode in v1.** `newest_seen` tracks the maximum `record_field` observed
    and sends it back as `request_param`. Opaque server cursors — a token the
    vendor hands you to pass back — are the obvious next mode and are deliberately
    absent: their expiry, their behaviour on a gap, and what to do when one is
    rejected are all vendor-specific, which is the code tier's job rather than a
    field in a schema.
    """

    model_config = ConfigDict(extra="forbid")

    mode: Literal["none", "newest_seen"] = "none"
    record_field: str | None = None  # the record field the watermark reads
    request_param: str | None = None  # the query parameter it goes back in

    @model_validator(mode="after")
    def _newest_seen_needs_both_ends(self) -> "TriggerCursorSpec":
        if self.mode == "none":
            return self
        missing = [
            name for name in ("record_field", "request_param") if getattr(self, name) is None
        ]
        if missing:
            raise ValueError(
                f"cursor mode 'newest_seen' requires {', '.join(missing)} — a watermark "
                "needs both the field it reads and the parameter it is sent back in"
            )
        return self


class DeclarativeTriggerSpec(BaseModel):
    """A polling trigger authored as YAML (H8/D-H5).

    Reacting to the vendor is most of an integration's value — Zapier's model is
    trigger-first for that reason — and until now Tamtree's extension model
    covered actions only. This is a *spec over machinery that already exists*:
    the scheduler, the durable dedupe state, the per-workspace interval floor and
    trigger cap, the health surface and the fail-soft error path are the polling
    trigger's, unchanged. What the spec adds is the operation, the key, and the
    cursor.

    **Deliberate v1 exclusions**, each because of what it would drag in rather
    than because of effort:

    - **REST hooks / subscribe-unsubscribe.** Receiving a vendor callback safely
      needs an identity the vendor can be pointed at and a secret to verify it
      with — that is the app-model track's problem, not a field in a schema.
    - **Cursor modes beyond one high-watermark.** See `TriggerCursorSpec`.
    - **Per-record fan-out transforms.** Reshaping what fired is the flow's job;
      a trigger that also transformed would be two things.
    - **Backfill.** There is no opt-in to firing for records that predate
      activation, because no-backfill here is not a default that could be
      flipped — the first poll baselines and fires nothing, and the runtime
      refuses a response larger than the dedupe window specifically to keep that
      promise. Making it conditional would turn the guarantee into "unless the
      package asked otherwise", which is exactly the surprise it exists to
      prevent.
    """

    model_config = ConfigDict(extra="forbid")

    operation: HttpOperationSpec  # the poll
    # Server-clamped to the workspace's floor, so a spec asking for 10s does not
    # get 10s — it gets the floor, and the trigger says so on its health row.
    interval_s: int = Field(default=300, gt=0)
    # REQUIRED, and there is no keyless trigger. Without a stable key the runtime
    # falls back to hashing the whole record, which re-fires every time any field
    # changes — the single most common way a polling integration becomes a
    # notification storm. An author who genuinely has no id should say so by
    # picking a field, not by omitting one.
    dedupe_key: str = Field(min_length=1)
    cursor: TriggerCursorSpec = Field(default_factory=TriggerCursorSpec)

    @model_validator(mode="after")
    def _a_trigger_polls_once_per_fire(self) -> "DeclarativeTriggerSpec":
        if self.operation.per_item:
            raise ValueError(
                "trigger.operation.per_item has no meaning — a poll runs once per fire, "
                "with no input items to run per. Fan-out is `Start a run: once per new "
                "item`, which is the flow's setting, not the spec's"
            )
        return self


class DeclarativeNodeSpec(DeclarativeExtensionSpec):
    """The `spec` of a `Node` resource (§17.10)."""

    model_config = ConfigDict(extra="forbid")

    kind: str  # the palette/flow `type`, e.g. "custom.acme-tickets"
    display_name: str
    description: str = ""
    category: str = "Bring your own"
    icon: str | None = None
    params: list[ParamField] = Field(default_factory=list)
    credentials: list[CredentialRequirement] = Field(default_factory=list)
    # Exactly one of these. `operation` makes an action node, `trigger` makes a
    # polling trigger (H8) — the two are different node *kinds* on the canvas,
    # and a spec carrying both would be ambiguous about which one it is.
    operation: HttpOperationSpec | None = None
    trigger: DeclarativeTriggerSpec | None = None
    output: NodeOutputSpec = Field(default_factory=NodeOutputSpec)

    @model_validator(mode="after")
    def _is_exactly_one_kind(self) -> "DeclarativeNodeSpec":
        if (self.operation is None) == (self.trigger is None):
            raise ValueError(
                "a Node spec declares exactly one of `operation` (an action node) or "
                "`trigger` (a polling trigger) — it cannot be both, and must be one"
            )
        return self

    @property
    def poll_or_action(self) -> HttpOperationSpec:
        """The operation this spec executes, whichever kind it is.

        One accessor because most consumers — the probe, the consent summary, the
        eject renderer — care that there *is* an operation and not which block it
        came from. The ones that do care read `trigger` directly."""
        operation = self.operation or (self.trigger.operation if self.trigger else None)
        if operation is None:  # pragma: no cover — the validator above forbids it
            raise ValueError(f"{self.kind}: no operation")
        return operation

    @field_validator("kind")
    @classmethod
    def _kind_is_namespaced(cls, value: str) -> str:
        if not value.startswith(NODE_TYPE_PREFIX):
            raise ValueError(
                f"node kind {value!r} must start with {NODE_TYPE_PREFIX!r} — a workspace "
                "node type that looked like a shipped one would be indistinguishable from "
                "it in a stored flow definition"
            )
        suffix = value[len(NODE_TYPE_PREFIX) :]
        if not suffix or "." in suffix:
            raise ValueError(
                f"node kind {value!r}: expected {NODE_TYPE_PREFIX}<name> with a non-empty "
                "name and no further dots"
            )
        return value

    @model_validator(mode="after")
    def _templates_reference_declared_inputs(self) -> "DeclarativeNodeSpec":
        """Every `{param.x}` names a declared param; `{credential.y}` needs a
        credential; `{item.x}` is allowed in the operation and nowhere else.

        The asymmetry is the point. The operation runs once per input item when
        `per_item` is set, so it has an item to resolve against. A `load_options`
        operation populates a dropdown in a config form, where no run is happening
        and no item exists — admitting `{item.*}` there would be a placeholder that
        can never resolve, discovered by whoever opens the form.
        """
        declared = {param.name for param in self.params}
        # A trigger's poll has no input item either — it runs once per fire, with
        # nothing to run *per* — so it walks with the default namespaces.
        sources = [
            ("operation", self.operation, _NODE_NAMESPACES)
            if self.operation is not None
            else ("trigger.operation", self.poll_or_action, DEFAULT_NAMESPACES)
        ]
        sources += [
            (
                f"params[{param.name!r}].load_options.operation",
                param.load_options.operation,
                DEFAULT_NAMESPACES,
            )
            for param in self.params
            if param.load_options is not None
        ]
        for prefix, operation, namespaces in sources:
            for text, where in operation.templated_strings():
                for namespace, name in placeholders(text, where=where, namespaces=namespaces):
                    if namespace == NAMESPACE_PARAM and name not in declared:
                        raise ValueError(
                            f"{prefix}.{where}: {{param.{name}}} is not a declared param — "
                            f"add it to `params` (declared: {sorted(declared)})"
                        )
                    if namespace == NAMESPACE_ITEM and not (
                        self.operation is not None and self.operation.per_item
                    ):
                        raise ValueError(
                            f"{prefix}.{where}: {{item.{name}}} needs `operation.per_item: "
                            "true` — without it the operation runs once for the whole batch "
                            "and there is no single item to resolve against"
                        )
                    if namespace not in (NAMESPACE_PARAM, NAMESPACE_ITEM) and not self.credentials:
                        raise ValueError(
                            f"{prefix}.{where}: {{credential.{name}}} is used but the node "
                            "declares no credential — add one to `credentials`"
                        )
        return self

    def node_manifest(self) -> NodeManifest:
        """The §17.2 manifest the palette, the param panel and the engine read.

        The whole point of D-G2's shared field vocabulary: this returns an
        ordinary `NodeManifest`, so the editor renders a declarative node with
        **zero** new field types and the engine plans it like any other step. The
        only thing that marks it out is `tier`, which is provenance.
        """
        is_trigger = self.trigger is not None
        return NodeManifest(
            name=self.kind,
            display_name=self.display_name,
            description=self.description,
            category=self.category,
            icon=self.icon,
            version=self.version,
            tier="declarative",
            kind="trigger" if is_trigger else "action",
            # The fences, expressed: one main in, one main out, and the standard
            # error port every node has for `on_error: error_output`. A trigger
            # has no input — it is where a run starts — which is the shape every
            # shipped trigger node already has.
            inputs=[] if is_trigger else [PortSpec(name="main", type="main")],
            outputs=(
                [PortSpec(name="main", type="main")]
                if is_trigger
                else [PortSpec(name="main", type="main"), PortSpec(name="error", type="error")]
            ),
            params=list(self.params),
            credentials=list(self.credentials),
            http=self.poll_or_action,
        )

    def extension_manifest(self) -> ExtensionManifest:
        """The §17.8 manifest, for the inventory and the probe (G9/H4).

        `supports_probe` is true for the same reason it is on a declarative
        knowledge source: the generic runtime **is** the prober, so there is
        nothing an author can get wrong and nothing to declare.
        """
        return ExtensionManifest(
            name=self.kind,
            display_name=self.display_name,
            description=self.description,
            icon=self.icon,
            version=self.version,
            tier="declarative",
            supports_probe=True,
            group_label="Bring your own",
            params=list(self.params),
            credentials=list(self.credentials),
        )
