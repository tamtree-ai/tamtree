"""`tamtree-plugin-sdk` — the plugin contract (D17, §20.5).

What a plugin author depends on, and all of it: the extension Protocols a
plugin implements, the data types they exchange, the `tamtree-plugin.toml`
manifest schema (§17.8), the entry-point group names, and `CONTRACTS_VERSION`,
the semver a plugin pins (`[contracts] sdk`). The contract-test bases and fakes
are in `tamtree_plugin_sdk.testing` (the `testing` extra).

Every name is *defined* in this package — the kernel (`tamtree_kernel`, never
published) imports from here, never the other way round (import-linter), so
the class a plugin implements against is the class the registry checks.
"""

from tamtree_plugin_sdk._version import CONTRACTS_VERSION
from tamtree_plugin_sdk.assets import AssetInfo, AssetSource, AssetStore
from tamtree_plugin_sdk.context import (
    ExecutionContext,
    Node,
    NodeConfigurationError,
    StepExecutionError,
)
from tamtree_plugin_sdk.contract import SCHEMA_TYPES, validate_schema
from tamtree_plugin_sdk.credential_types import CredentialFieldSpec, CredentialTypeSpec
from tamtree_plugin_sdk.curated import (
    CompiledCommand,
    CuratedBackend,
    CuratedCompileError,
    MediaLimits,
    Preset,
    PresetOutput,
)
from tamtree_plugin_sdk.embeddings import EmbeddingProvider
from tamtree_plugin_sdk.extension_manifest import ExtensionManifest, extension_manifest_of
from tamtree_plugin_sdk.extensions import (
    CredentialProvider,
    DetectorVerdict,
    EvalJudge,
    GuardrailContext,
    GuardrailDetector,
    IngestContext,
    JudgeScore,
    KnowledgeSource,
    MemoryRecord,
    MemoryStore,
    SkillDocument,
    SkillSource,
    SourceDocument,
    TelemetryExporter,
)
from tamtree_plugin_sdk.groups import (
    ENTRY_POINT_GROUPS,
    GROUP_CREDENTIAL_PROVIDERS,
    GROUP_CREDENTIAL_TYPES,
    GROUP_CURATED_BACKENDS,
    GROUP_EMBEDDING_PROVIDERS,
    GROUP_EVAL_JUDGES,
    GROUP_GUARDRAILS,
    GROUP_KNOWLEDGE_SOURCES,
    GROUP_MEMORY_STORES,
    GROUP_NODES,
    GROUP_RERANKERS,
    GROUP_SKILL_SOURCES,
    GROUP_TELEMETRY_EXPORTERS,
    GROUP_TOOLS,
    GROUP_VECTOR_STORES,
    RESERVED_ENTRY_POINT_GROUPS,
)
from tamtree_plugin_sdk.host import HostServices, ObjectStoreHandle, UsageEntry
from tamtree_plugin_sdk.http_client import (
    DEFAULT_MAX_RESPONSE_BYTES,
    ResponseTooLargeError,
    SafeHttpClient,
    get_bounded,
)
from tamtree_plugin_sdk.indexing import IndexedItem, Indexer, IndexItem, IndexResult
from tamtree_plugin_sdk.items import BinaryRef, Item
from tamtree_plugin_sdk.licensing import ManifestWarning, looks_like_spdx
from tamtree_plugin_sdk.manifest import (
    MAX_PAGES_CAP,
    CredentialRequirement,
    HttpAuthSpec,
    HttpOperationSpec,
    HttpPaginationSpec,
    HttpResponseSpec,
    LoadOptionsSpec,
    NodeManifest,
    ParamField,
    ParamOption,
    PortSpec,
)
from tamtree_plugin_sdk.nodes import ProgrammaticNode
from tamtree_plugin_sdk.plugin_manifest import (
    PluginCapabilities,
    PluginContracts,
    PluginManifest,
    PluginManifestError,
    plugin_settings_prefix,
)
from tamtree_plugin_sdk.registrar import PluginRegistrar
from tamtree_plugin_sdk.reranker import Reranker
from tamtree_plugin_sdk.retrieval import RetrievalPayload, RetrievalUsed, RetrievedChunk, Retriever
from tamtree_plugin_sdk.templating import TemplateError, render_template, validate_template
from tamtree_plugin_sdk.tiers import SUPPORTED_TIERS, ExtensionTier
from tamtree_plugin_sdk.tools import (
    BinaryPutter,
    BinaryStore,
    ToolLimits,
    ToolResult,
    ToolRuntime,
    ToolSpec,
)
from tamtree_plugin_sdk.vectorstore import (
    DEFAULT_DISTANCE_METRIC,
    DISTANCE_METRICS,
    RRF_K,
    AdapterCapabilities,
    Chunk,
    ScoredChunk,
    VectorStoreAdapter,
    VectorStoreAdapterBase,
    rrf_fuse,
)

# The distribution version *is* the contract version — see the note in
# `packages/plugin-sdk/pyproject.toml`, which reads the same constant.
__version__ = CONTRACTS_VERSION

__all__ = [
    "CONTRACTS_VERSION",
    "DEFAULT_DISTANCE_METRIC",
    "DEFAULT_MAX_RESPONSE_BYTES",
    "DISTANCE_METRICS",
    "ENTRY_POINT_GROUPS",
    "GROUP_CREDENTIAL_PROVIDERS",
    "GROUP_CREDENTIAL_TYPES",
    "GROUP_CURATED_BACKENDS",
    "GROUP_EMBEDDING_PROVIDERS",
    "GROUP_EVAL_JUDGES",
    "GROUP_GUARDRAILS",
    "GROUP_KNOWLEDGE_SOURCES",
    "GROUP_MEMORY_STORES",
    "GROUP_NODES",
    "GROUP_RERANKERS",
    "GROUP_SKILL_SOURCES",
    "GROUP_TELEMETRY_EXPORTERS",
    "GROUP_TOOLS",
    "GROUP_VECTOR_STORES",
    "MAX_PAGES_CAP",
    "RESERVED_ENTRY_POINT_GROUPS",
    "RRF_K",
    "SCHEMA_TYPES",
    "SUPPORTED_TIERS",
    "AdapterCapabilities",
    "AssetInfo",
    "AssetSource",
    "AssetStore",
    "BinaryPutter",
    "BinaryRef",
    "BinaryStore",
    "Chunk",
    "CompiledCommand",
    "CredentialFieldSpec",
    "CredentialProvider",
    "CredentialRequirement",
    "CredentialTypeSpec",
    "CuratedBackend",
    "CuratedCompileError",
    "DetectorVerdict",
    "EmbeddingProvider",
    "EvalJudge",
    "ExecutionContext",
    "ExtensionManifest",
    "ExtensionTier",
    "GuardrailContext",
    "GuardrailDetector",
    "HostServices",
    "HttpAuthSpec",
    "HttpOperationSpec",
    "HttpPaginationSpec",
    "HttpResponseSpec",
    "IndexItem",
    "IndexResult",
    "IndexedItem",
    "Indexer",
    "IngestContext",
    "Item",
    "JudgeScore",
    "KnowledgeSource",
    "LoadOptionsSpec",
    "ManifestWarning",
    "MediaLimits",
    "MemoryRecord",
    "MemoryStore",
    "Node",
    "NodeConfigurationError",
    "NodeManifest",
    "ObjectStoreHandle",
    "ParamField",
    "ParamOption",
    "PluginCapabilities",
    "PluginContracts",
    "PluginManifest",
    "PluginManifestError",
    "PluginRegistrar",
    "PortSpec",
    "Preset",
    "PresetOutput",
    "ProgrammaticNode",
    "Reranker",
    "ResponseTooLargeError",
    "RetrievalPayload",
    "RetrievalUsed",
    "RetrievedChunk",
    "Retriever",
    "SafeHttpClient",
    "ScoredChunk",
    "SkillDocument",
    "SkillSource",
    "SourceDocument",
    "StepExecutionError",
    "TelemetryExporter",
    "TemplateError",
    "ToolLimits",
    "ToolResult",
    "ToolRuntime",
    "ToolSpec",
    "UsageEntry",
    "VectorStoreAdapter",
    "VectorStoreAdapterBase",
    "extension_manifest_of",
    "get_bounded",
    "looks_like_spdx",
    "plugin_settings_prefix",
    "render_template",
    "rrf_fuse",
    "validate_schema",
    "validate_template",
]
