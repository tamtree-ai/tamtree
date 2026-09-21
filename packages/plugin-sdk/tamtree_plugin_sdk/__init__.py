"""`tamtree-plugin-sdk` — the author-facing plugin authoring kit (§20.5, P9.8).

A pure facade over `tamtree-sdk`: plugin authors depend on this one package
(no monorepo checkout) and get the extension Protocols they implement, the
data types those Protocols exchange, the `tamtree-plugin.toml` manifest
schema (§17.8), and — via `tamtree_plugin_sdk.testing` (requires the
`testing` extra) — the contract-test bases that `tamtree plugin test` runs.

Every name here is re-exported unchanged from `tamtree_sdk`; the identity
`tamtree_plugin_sdk.X is tamtree_sdk.X` always holds, so implementations
authored against this facade satisfy the registry's `isinstance` contract
checks at boot.
"""

from tamtree_sdk import CONTRACTS_VERSION as CONTRACTS_VERSION
from tamtree_sdk import DEFAULT_MAX_RESPONSE_BYTES as DEFAULT_MAX_RESPONSE_BYTES
from tamtree_sdk import ENTRY_POINT_GROUPS as ENTRY_POINT_GROUPS
from tamtree_sdk import GROUP_CREDENTIAL_PROVIDERS as GROUP_CREDENTIAL_PROVIDERS
from tamtree_sdk import GROUP_CREDENTIAL_TYPES as GROUP_CREDENTIAL_TYPES
from tamtree_sdk import GROUP_CURATED_BACKENDS as GROUP_CURATED_BACKENDS
from tamtree_sdk import GROUP_EMBEDDING_PROVIDERS as GROUP_EMBEDDING_PROVIDERS
from tamtree_sdk import GROUP_EVAL_JUDGES as GROUP_EVAL_JUDGES
from tamtree_sdk import GROUP_GUARDRAILS as GROUP_GUARDRAILS
from tamtree_sdk import GROUP_KNOWLEDGE_SOURCES as GROUP_KNOWLEDGE_SOURCES
from tamtree_sdk import GROUP_MEMORY_STORES as GROUP_MEMORY_STORES
from tamtree_sdk import GROUP_NODES as GROUP_NODES
from tamtree_sdk import GROUP_RERANKERS as GROUP_RERANKERS
from tamtree_sdk import GROUP_SKILL_SOURCES as GROUP_SKILL_SOURCES
from tamtree_sdk import GROUP_TELEMETRY_EXPORTERS as GROUP_TELEMETRY_EXPORTERS
from tamtree_sdk import GROUP_TOOLS as GROUP_TOOLS
from tamtree_sdk import GROUP_VECTOR_STORES as GROUP_VECTOR_STORES
from tamtree_sdk import AdapterCapabilities as AdapterCapabilities
from tamtree_sdk import AssetInfo as AssetInfo
from tamtree_sdk import AssetSource as AssetSource
from tamtree_sdk import AssetStore as AssetStore
from tamtree_sdk import AuditEntry as AuditEntry
from tamtree_sdk import AuditSink as AuditSink
from tamtree_sdk import AuthProvider as AuthProvider
from tamtree_sdk import BinaryPutter as BinaryPutter
from tamtree_sdk import BinaryRef as BinaryRef
from tamtree_sdk import Chunk as Chunk
from tamtree_sdk import CompiledCommand as CompiledCommand
from tamtree_sdk import CredentialFieldSpec as CredentialFieldSpec
from tamtree_sdk import CredentialProvider as CredentialProvider
from tamtree_sdk import CredentialRequirement as CredentialRequirement
from tamtree_sdk import CredentialTypeSpec as CredentialTypeSpec
from tamtree_sdk import CuratedBackend as CuratedBackend
from tamtree_sdk import CuratedCompileError as CuratedCompileError
from tamtree_sdk import DetectorVerdict as DetectorVerdict
from tamtree_sdk import EmbeddingProvider as EmbeddingProvider
from tamtree_sdk import EntitlementGate as EntitlementGate
from tamtree_sdk import EvalJudge as EvalJudge
from tamtree_sdk import ExecutionContext as ExecutionContext
from tamtree_sdk import ExtensionManifest as ExtensionManifest
from tamtree_sdk import GuardrailContext as GuardrailContext
from tamtree_sdk import GuardrailDetector as GuardrailDetector
from tamtree_sdk import HttpOperationSpec as HttpOperationSpec
from tamtree_sdk import IdempotencyStore as IdempotencyStore
from tamtree_sdk import IngestContext as IngestContext
from tamtree_sdk import Item as Item
from tamtree_sdk import JudgeScore as JudgeScore
from tamtree_sdk import KnowledgeSource as KnowledgeSource
from tamtree_sdk import MediaLimits as MediaLimits
from tamtree_sdk import MemoryRecord as MemoryRecord
from tamtree_sdk import MemoryStore as MemoryStore
from tamtree_sdk import Node as Node
from tamtree_sdk import NodeConfigurationError as NodeConfigurationError
from tamtree_sdk import NodeManifest as NodeManifest
from tamtree_sdk import ParamField as ParamField
from tamtree_sdk import ParamOption as ParamOption
from tamtree_sdk import PluginCapabilities as PluginCapabilities
from tamtree_sdk import PluginContracts as PluginContracts
from tamtree_sdk import PluginManifest as PluginManifest
from tamtree_sdk import PluginManifestError as PluginManifestError
from tamtree_sdk import PluginRegistry as PluginRegistry
from tamtree_sdk import PortSpec as PortSpec
from tamtree_sdk import Preset as Preset
from tamtree_sdk import PresetOutput as PresetOutput
from tamtree_sdk import ProgrammaticNode as ProgrammaticNode
from tamtree_sdk import Reranker as Reranker
from tamtree_sdk import ResponseTooLargeError as ResponseTooLargeError
from tamtree_sdk import SafeHttpClient as SafeHttpClient
from tamtree_sdk import ScoredChunk as ScoredChunk
from tamtree_sdk import SkillDocument as SkillDocument
from tamtree_sdk import SkillSource as SkillSource
from tamtree_sdk import SourceDocument as SourceDocument
from tamtree_sdk import TelemetryExporter as TelemetryExporter
from tamtree_sdk import ToolLimits as ToolLimits
from tamtree_sdk import ToolResult as ToolResult
from tamtree_sdk import ToolRuntime as ToolRuntime
from tamtree_sdk import ToolSpec as ToolSpec
from tamtree_sdk import VectorStoreAdapter as VectorStoreAdapter
from tamtree_sdk import VectorStoreAdapterBase as VectorStoreAdapterBase
from tamtree_sdk import WorkspaceContext as WorkspaceContext
from tamtree_sdk import WorkspaceResolver as WorkspaceResolver
from tamtree_sdk import get_bounded as get_bounded

__all__ = [
    "CONTRACTS_VERSION",
    "DEFAULT_MAX_RESPONSE_BYTES",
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
    "AdapterCapabilities",
    "AssetInfo",
    "AssetSource",
    "AssetStore",
    "AuditEntry",
    "AuditSink",
    "AuthProvider",
    "BinaryPutter",
    "BinaryRef",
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
    "EntitlementGate",
    "EvalJudge",
    "ExecutionContext",
    "ExtensionManifest",
    "GuardrailContext",
    "GuardrailDetector",
    "HttpOperationSpec",
    "IdempotencyStore",
    "IngestContext",
    "Item",
    "JudgeScore",
    "KnowledgeSource",
    "MediaLimits",
    "MemoryRecord",
    "MemoryStore",
    "Node",
    "NodeConfigurationError",
    "NodeManifest",
    "ParamField",
    "ParamOption",
    "PluginCapabilities",
    "PluginContracts",
    "PluginManifest",
    "PluginManifestError",
    "PluginRegistry",
    "PortSpec",
    "Preset",
    "PresetOutput",
    "ProgrammaticNode",
    "Reranker",
    "ResponseTooLargeError",
    "SafeHttpClient",
    "ScoredChunk",
    "SkillDocument",
    "SkillSource",
    "SourceDocument",
    "TelemetryExporter",
    "ToolLimits",
    "ToolResult",
    "ToolRuntime",
    "ToolSpec",
    "VectorStoreAdapter",
    "VectorStoreAdapterBase",
    "WorkspaceContext",
    "WorkspaceResolver",
    "get_bounded",
]

__version__ = "0.1.0.dev0"
