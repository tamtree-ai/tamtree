"""§17.10 what every declarative spec model is, structurally (D-H1/D-H5).

`KnowledgeSourceSpec` used to carry a docstring saying "every declarative spec
model carries `version` — copy it when you copy this file". H6 added the second
such model, which is the moment a written instruction becomes a base class: a
third family that forgets `version` would silently reintroduce the gap D-H1
closed, and a docstring cannot fail a build.

Two members, both load-bearing:

- **`version`** — author-declared, and a write whose content changed without it
  increasing is refused (`check_version_bump`). It is the field that makes a spec
  edit visible to everything already using the thing being edited.
- **`extension_manifest()`** — the §17.8 manifest the platform consumes. The
  inventory, the config form and the probe read this and never the spec, which is
  why a family can gain the declarative tier without its code tier noticing.

Deliberately *not* here: a `kind` field. Each family names its own key (`kind` for
a knowledge source, the palette type for a node) and the shapes of those names
differ — a node's is namespaced `custom.*`. Hoisting the name here would force one
grammar on families that do not share one.
"""

from pydantic import BaseModel, ConfigDict, Field
from tamtree_plugin_sdk.extension_manifest import ExtensionManifest

__all__ = ["DeclarativeExtensionSpec"]


class DeclarativeExtensionSpec(BaseModel):
    """The base every `spec` of a declarative extension resource satisfies."""

    model_config = ConfigDict(extra="forbid")

    # D-H1. Author-declared: a declarative extension is a *file* — git-sync'd,
    # packaged into templates — so a server-side counter would diverge from the
    # thing the author owns. Editing the spec without raising this is a 422.
    version: int = Field(default=1, ge=1)

    def extension_manifest(self) -> ExtensionManifest:
        """The `ExtensionManifest` this resource materializes (§17.8)."""
        raise NotImplementedError(f"{type(self).__name__}.extension_manifest")
