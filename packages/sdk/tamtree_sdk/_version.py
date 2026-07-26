"""Contract semver — the version plugins compile against (§17.8, §20.3)."""

from typing import Final

# 1.1.0 (P14 Phase 1): additive — `ExecutionContext.assets` + the `AssetStore`
# seam (§17.3).
# 1.2.0 (P14 T6): additive — `ToolResult.binary`, the `BinaryPutter` handle,
# and `ToolRuntime.execute`'s `binary_store` param (§17.6). Backward-compatible,
# so plugins pinned to `^1.0` still load.
# 1.3.0 (P14 T7): additive — the bidirectional `BinaryStore` handle (extends
# `BinaryPutter` with `get_binary`) for code-node binary materialization
# (§17.6). Backward-compatible; the `ToolRuntime.execute` signature is
# unchanged, so `^1.x` pins still load.
# 1.4.0 (P14 T7b): additive — `ToolSpec.kind` gains `"curated"`, the first-party
# curated-CLI tool family (ffmpeg Media node and future image-gen etc.) executed
# behind `CuratedCliToolRuntime`. A new enum member is backward-compatible for
# existing plugins (they never emit it); `^1.x` pins still load.
# 1.5.0 (DP-G batch 1): additive — the two-tier extension model. `tiers`
# (`ExtensionTier`, `SUPPORTED_TIERS`), `ExtensionManifest` +
# `extension_manifest_of`, `HostServices` / `UsageEntry` / `ObjectStoreHandle`
# reached through the new keyword-only `PluginRegistry(host=…)`, and the
# `database` permission (§17.8, D-G1…D-G3). Every piece is optional with a
# default: an existing `register(registry)` never looks at `registry.host`, an
# implementation that declares no `ExtensionManifest` still registers, and no
# family Protocol gained a member — so `^1.x` pins load unchanged.
# 1.6.0 (DP-G batches 2-3): additive — everything the SDK gained after 1.5.0.
# Batch 2: the declarative runtime and its vocabulary (`HttpOperationSpec` and
# friends, `templating`, `KnowledgeSourceSpec` / `RecordMapping`, the
# `tamtree.credential_types` group and `TemplateSpec.credential_types`).
# Batch 3: the two in-process families `tamtree.embedding_providers` and
# `tamtree.rerankers` — `EmbeddingProvider` / `Reranker` Protocols, their
# contract bases, and `registry.embedding_providers()` / `.rerankers()` (D-G7).
# New groups and new optional surfaces only; no existing Protocol gained a
# member, so `^1.x` pins load unchanged.
CONTRACTS_VERSION: Final = "1.6.0"
