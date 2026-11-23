"""§17.10 `KnowledgeSource` resource — a knowledge source authored as YAML.

The declarative half of the knowledge-source family: an `ExtensionManifest`
worth of config declaration, plus an `HttpOperationSpec` (§17.3) the generic
runtime interprets, plus a mapping from a fetched record to an indexable
document. No Python, no wheel, no boot restart — it ships inside a template
package and installs at runtime, which is what makes it the one extension path
that works on a hosted, multi-tenant install.

The `params` / `credentials` / `display_name` block **is** an `ExtensionManifest`
in YAML form; `extension_manifest()` materializes one so the inventory and the
config form treat declarative and code extensions identically. `tier` is forced
to `"declarative"` there — a resource cannot claim to be a code extension.

**Every declarative spec model carries `version`** (D-H1) — this one, and the
node and trigger specs that follow it. It is the field that makes a spec edit
visible to the consumers of the thing being edited, so a new spec model without
one silently reintroduces the gap for its own family. H6 turned that instruction
into `DeclarativeExtensionSpec`, the base below.
"""

from pydantic import BaseModel, ConfigDict, Field, model_validator
from tamtree_plugin_sdk.extension_manifest import ExtensionManifest
from tamtree_plugin_sdk.manifest import CredentialRequirement, HttpOperationSpec, ParamField

from tamtree_kernel.declarative_spec import DeclarativeExtensionSpec

__all__ = ["KnowledgeSourceSpec", "RecordMapping"]


class RecordMapping(BaseModel):
    """How one fetched record becomes an indexable document."""

    model_config = ConfigDict(extra="forbid")

    id_key: str  # the record field that identifies it stably across re-fetches
    embed_keys: list[str] = Field(min_length=1)  # concatenated into the indexed text
    metadata_keys: list[str] = Field(default_factory=list)  # carried for filtering
    uri_key: str | None = None  # a link back to the record in its source system

    @model_validator(mode="after")
    def _keys_are_distinct(self) -> "RecordMapping":
        overlap = sorted(set(self.embed_keys) & set(self.metadata_keys))
        if overlap:
            raise ValueError(
                f"{overlap} appear in both embed_keys and metadata_keys — a field is either "
                "indexed text or a filterable attribute, and duplicating it silently doubles "
                "its weight in the embedding"
            )
        if len(set(self.embed_keys)) != len(self.embed_keys):
            raise ValueError("embed_keys contains duplicates")
        return self


class KnowledgeSourceSpec(DeclarativeExtensionSpec):
    """The `spec` of a `KnowledgeSource` resource (§17.10)."""

    model_config = ConfigDict(extra="forbid")

    kind: str  # the source_kind documents reference, e.g. "acme-tickets"
    display_name: str
    description: str = ""
    icon: str | None = None
    params: list[ParamField] = Field(default_factory=list)
    credentials: list[CredentialRequirement] = Field(default_factory=list)
    operation: HttpOperationSpec
    records: RecordMapping

    @model_validator(mode="after")
    def _templates_reference_declared_inputs(self) -> "KnowledgeSourceSpec":
        """Every `{param.x}` must name a declared param, and `{credential.y}` must
        have a credential to come from.

        Caught here rather than at fetch time because this is exactly the class of
        mistake that otherwise surfaces as a confusing runtime error on someone
        else's instance, days after install.

        This is also where `{item.*}` is refused (D-H5): the walk below uses the
        default namespaces, and a knowledge source has no input item to resolve one
        against. The refusal is the templating module's, so the scope rule is
        stated once and enforced everywhere the same way.
        """
        from tamtree_plugin_sdk.templating import NAMESPACE_PARAM, placeholders

        declared = {param.name for param in self.params}
        # The operation itself, plus every dropdown's operation (H5) — a
        # `load_options` spec may reference *other* declared params, which is what
        # makes "pick a project, then list its boards" expressible, and is exactly
        # why its references need checking against the same declared set.
        sources = [("operation", self.operation)]
        sources += [
            (f"params[{param.name!r}].load_options.operation", param.load_options.operation)
            for param in self.params
            if param.load_options is not None
        ]
        for prefix, operation in sources:
            for text, where in operation.templated_strings():
                for namespace, name in placeholders(text, where=where):
                    if namespace == NAMESPACE_PARAM and name not in declared:
                        raise ValueError(
                            f"{prefix}.{where}: {{param.{name}}} is not a declared param — "
                            f"add it to `params` (declared: {sorted(declared)})"
                        )
                    if namespace != NAMESPACE_PARAM and not self.credentials:
                        raise ValueError(
                            f"{prefix}.{where}: {{credential.{name}}} is used but the source "
                            "declares no credential — add one to `credentials`"
                        )
        return self

    def extension_manifest(self) -> ExtensionManifest:
        """The `ExtensionManifest` this resource materializes (§17.8).

        `tier` is forced rather than read: a resource is data installed at
        runtime, so it cannot claim to be a code extension whatever it says.

        `supports_probe` is forced true for the same reason it is *declared* by a
        code extension (D-H3): here the generic runtime **is** the prober, so
        every declarative extension can be probed by construction and there is
        nothing for an author to get wrong. The code tier's rule — a manifest
        claiming `supports_probe` must have a callable `probe` — is a registry
        check and is untouched.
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
