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

- `kind: "action"` only. A trigger needs cursor state and dedupe keys that
  `HttpOperationSpec` does not carry (that is DP-H's H8); `ai_root`/`ai_sub` need
  a sub-node contract that is not a REST wrapper, and have no planned date.
- One `main` in, one `main` out, plus the standard `error` port. Custom port
  topologies are a graph-semantics change, not a connector one.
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

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from tamtree_sdk.declarative_spec import DeclarativeExtensionSpec
from tamtree_sdk.extension_manifest import ExtensionManifest
from tamtree_sdk.manifest import (
    CredentialRequirement,
    HttpOperationSpec,
    NodeManifest,
    ParamField,
    PortSpec,
)
from tamtree_sdk.templating import (
    DEFAULT_NAMESPACES,
    NAMESPACE_ITEM,
    NAMESPACE_PARAM,
    placeholders,
)

__all__ = ["NODE_TYPE_PREFIX", "DeclarativeNodeSpec", "NodeOutputSpec"]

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
    operation: HttpOperationSpec
    output: NodeOutputSpec = Field(default_factory=NodeOutputSpec)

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
        sources = [("operation", self.operation, _NODE_NAMESPACES)]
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
                    if namespace == NAMESPACE_ITEM and not self.operation.per_item:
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
        return NodeManifest(
            name=self.kind,
            display_name=self.display_name,
            description=self.description,
            category=self.category,
            icon=self.icon,
            version=self.version,
            tier="declarative",
            kind="action",
            # The fences, expressed: one main in, one main out, and the standard
            # error port every node has for `on_error: error_output`.
            inputs=[PortSpec(name="main", type="main")],
            outputs=[PortSpec(name="main", type="main"), PortSpec(name="error", type="error")],
            params=list(self.params),
            credentials=list(self.credentials),
            http=self.operation,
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
