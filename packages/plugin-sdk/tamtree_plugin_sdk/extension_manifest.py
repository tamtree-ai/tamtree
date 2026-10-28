"""§17.8 `ExtensionManifest` — one config-declaration shape for both authoring tiers.

An extension is an `ExtensionManifest` plus an implementation (`tiers.py`). This
is the half the *platform* consumes: the inventory endpoint, the config form and
the resolution point all read the manifest, never the implementation shape. That
is why a family can gain the declarative tier later without disturbing its code
tier — and why a vendor's connection fields finally have somewhere to live
instead of being hardcoded into a frontend form per vendor.

It deliberately reuses `ParamField`, `ParamOption` and `CredentialRequirement`
from the node manifest (§17.2) rather than defining a parallel field vocabulary,
so the studio's existing param renderers work with **zero** new field types, and
`display_options.show` conditional visibility and `load_options_method` dynamic
dropdowns come free.

**How an implementation declares one.** Set a class attribute::

    class MyAdapter:
        manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
            name="myvendor", display_name="MyVendor", ...
        )

Declaring it on the family Protocol instead would make it a *required* member:
`runtime_checkable` puts every annotated name into `__protocol_attrs__`, so the
boot-time `isinstance` check would refuse every implementation written before the
manifest existed. So the registry reads it reflectively, through
`extension_manifest_of()` below — the same shape `PluginRegistry` already uses to
read a node's `NodeManifest`. An implementation without one is not an error: it
means "not yet declared", and the inventory synthesizes a minimal manifest from
the registered name so the extension still appears, flagged as undeclared.
"""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

from tamtree_plugin_sdk.manifest import CredentialRequirement, ParamField
from tamtree_plugin_sdk.tiers import ExtensionTier

__all__ = [
    "MANIFEST_ATTR",
    "ExtensionManifest",
    "RequiredService",
    "extension_manifest_of",
]

MANIFEST_ATTR: Final = "manifest"


class RequiredService(BaseModel):
    """A service an extension needs (C4): a Docker Compose profile for running
    it locally, and a link to its cloud setup."""

    model_config = ConfigDict(extra="forbid")

    docker_profile: str | None = None
    cloud_docs_url: str | None = None


class ExtensionManifest(BaseModel):
    """What an extension tells the platform about itself (§17.8)."""

    model_config = ConfigDict(extra="forbid")

    name: str  # must match the name it registers/resolves under
    display_name: str
    description: str = ""
    icon: str | None = None
    # D-H1: author-declared, and a change without a bump is refused on write.
    # Consumers *record* the version they resolved; per-use pinning is the
    # marketplace track's question, and recording is what keeps it open.
    version: int = Field(default=1, ge=1)
    tier: ExtensionTier = "code"
    group_label: str | None = None  # "Built-in" | "Bring your own" — UI sectioning
    badges: list[str] = Field(default_factory=list)  # "local hybrid", "no keyword search", ...
    params: list[ParamField] = Field(default_factory=list)
    credentials: list[CredentialRequirement] = Field(default_factory=list)
    supports_probe: bool = False  # exposes POST /api/extensions/{family}/{name}/probe
    docs_url: str | None = None
    # knowledge-plugins C4 (2.12.0): what Studio's catalogue needs to recommend
    # an extension for a use case and say what it takes to run. All optional.
    #: Use-case card ids it fits (e.g. "customer_support", "contracts").
    use_cases: list[str] = Field(default_factory=list)
    #: A service it needs running: how to start it locally, and where its
    #: managed offering is documented.
    requires_service: RequiredService | None = None
    #: What using it costs, in the one word a picker can show.
    cost_hint: Literal["free", "llm_per_chunk", "llm_per_query", "paid_api"] | None = None


def extension_manifest_of(implementation: object) -> ExtensionManifest | None:
    """The extension's declared manifest, or `None` when it declares none.

    The `isinstance` narrowing is load-bearing, not defensive: `tamtree.nodes`
    implementations already carry a `NodeManifest` under the same attribute name,
    and a node manifest is not an extension manifest. Reading one as the other
    would put a half-populated row into the inventory.
    """
    candidate = getattr(implementation, MANIFEST_ATTR, None)
    return candidate if isinstance(candidate, ExtensionManifest) else None
