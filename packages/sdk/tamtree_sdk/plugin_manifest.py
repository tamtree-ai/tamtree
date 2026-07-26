"""§17.8 plugin manifest — every plugin package ships a `tamtree-plugin.toml`.

Loading convention: the manifest lives inside the plugin's root import package
(`importlib.resources.files(root_package) / "tamtree-plugin.toml"`), which
works identically for wheels and editable installs.
"""

import tomllib
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from tamtree_sdk.groups import (
    GROUP_CREDENTIAL_PROVIDERS,
    GROUP_CREDENTIAL_TYPES,
    GROUP_EMBEDDING_PROVIDERS,
    GROUP_EVAL_JUDGES,
    GROUP_GUARDRAILS,
    GROUP_KNOWLEDGE_SOURCES,
    GROUP_MEMORY_STORES,
    GROUP_MODEL_PROVIDERS,
    GROUP_NODES,
    GROUP_PLUGINS,
    GROUP_RERANKERS,
    GROUP_SKILL_SOURCES,
    GROUP_TOOLS,
    GROUP_VECTOR_STORES,
)
from tamtree_sdk.licensing import warn_if_not_spdx

# `database` (D-G3) gates `HostServices.db()`, the one host service that can
# defeat FORCE RLS — a superuser connection ignores it. Like the other three it
# is an install-time declaration, not a runtime jail (SEC-G1); what it buys is
# that the boot inventory and the marketplace listing tell the truth about which
# plugins asked for raw database access.
Permission = Literal["network", "secrets", "filesystem", "database"]

KIND_BY_GROUP: dict[str, str] = {
    GROUP_NODES: "node",
    GROUP_TOOLS: "tool",
    GROUP_GUARDRAILS: "guardrail",
    GROUP_EVAL_JUDGES: "eval_judge",
    GROUP_MEMORY_STORES: "memory_store",
    GROUP_SKILL_SOURCES: "skill_source",
    GROUP_KNOWLEDGE_SOURCES: "knowledge_source",
    GROUP_VECTOR_STORES: "vector_store",
    GROUP_EMBEDDING_PROVIDERS: "embedding_provider",
    GROUP_RERANKERS: "reranker",
    GROUP_CREDENTIAL_PROVIDERS: "credential_provider",
    GROUP_CREDENTIAL_TYPES: "credential_type",
    GROUP_MODEL_PROVIDERS: "model_provider",
    GROUP_PLUGINS: "plugin",
}


class PluginManifestError(Exception):
    """A tamtree-plugin.toml is missing, unparsable, or invalid."""


class PluginContracts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sdk: str  # semver requirement the plugin was built against, e.g. "^1.0"


class PluginCapabilities(BaseModel):
    model_config = ConfigDict(extra="forbid")

    permissions: list[Permission] = Field(default_factory=list)
    egress_allowlist: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _egress_requires_network(self) -> "PluginCapabilities":
        if self.egress_allowlist and "network" not in self.permissions:
            raise ValueError(
                "egress_allowlist declared without the 'network' permission — "
                "undeclared capability use is refused"
            )
        return self


class PluginManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    version: str
    kinds: list[str]
    contracts: PluginContracts
    capabilities: PluginCapabilities = PluginCapabilities()
    entry_points: dict[str, str] = Field(default_factory=dict)
    # R10 marketplace lifecycle metadata (append-only, §17.8). Optional so every
    # pre-R10 manifest still validates; the registry listing renders these.
    license: str | None = None
    publisher: str | None = None
    homepage: str | None = None
    repository: str | None = None

    @model_validator(mode="after")
    def _warn_non_spdx_license(self) -> "PluginManifest":
        warn_if_not_spdx(self.license, source=f"plugin {self.name!r}")
        return self

    @classmethod
    def from_toml(cls, text: str, *, source: str = "tamtree-plugin.toml") -> "PluginManifest":
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise PluginManifestError(f"{source}: not valid TOML: {exc}") from exc
        plugin_table = data.get("plugin")
        if not isinstance(plugin_table, dict):
            raise PluginManifestError(f"{source}: missing [plugin] table")
        try:
            return cls.model_validate(
                {
                    "name": plugin_table.get("name"),
                    "version": plugin_table.get("version"),
                    "kinds": plugin_table.get("kinds"),
                    "license": plugin_table.get("license"),
                    "publisher": plugin_table.get("publisher"),
                    "homepage": plugin_table.get("homepage"),
                    "repository": plugin_table.get("repository"),
                    "contracts": data.get("contracts"),
                    "capabilities": data.get("capabilities", {}),
                    "entry_points": data.get("entry_points", {}),
                }
            )
        except ValidationError as exc:
            raise PluginManifestError(f"{source}: invalid manifest: {exc}") from exc
