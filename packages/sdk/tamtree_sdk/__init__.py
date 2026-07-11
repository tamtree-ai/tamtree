"""Tamtree kernel: normative contracts (§17), manifest schemas, contract-test bases.

`CONTRACTS_VERSION` is the semver plugins compile against (`[contracts] sdk`
in `tamtree-plugin.toml`, §17.8); append-only within a major (§20.3).
"""

from tamtree_sdk._version import CONTRACTS_VERSION
from tamtree_sdk.context import ExecutionContext, Node
from tamtree_sdk.events import (
    ActEvent,
    AwaitingHumanEvent,
    GuardrailEvent,
    HumanMessageEvent,
    ObserveEvent,
    RunCompleteEvent,
    RunEvent,
    RunFailedEvent,
    StepCompleteEvent,
    StepStartEvent,
    ThinkEvent,
    TokenEvent,
    UsageEvent,
    run_event_adapter,
)
from tamtree_sdk.extensions import (
    CredentialProvider,
    DetectorVerdict,
    EvalJudge,
    GuardrailContext,
    GuardrailDetector,
    IdempotencyStore,
    IngestContext,
    JudgeScore,
    KnowledgeSource,
    MemoryRecord,
    MemoryStore,
    SkillDocument,
    SkillSource,
    SourceDocument,
)
from tamtree_sdk.flowdef import (
    Connection,
    FlowDefinition,
    FlowSettings,
    NodeInstance,
    NodeSettings,
)
from tamtree_sdk.groups import (
    ENTRY_POINT_GROUPS,
    RESERVED_ENTRY_POINT_GROUPS,
)
from tamtree_sdk.guardrails import (
    GuardrailDecision,
    GuardrailEventRecord,
    GuardrailOutcome,
    GuardrailRule,
    GuardrailRunner,
    detector_tier,
)
from tamtree_sdk.hooks import (
    AuditEntry,
    AuditSink,
    AuthProvider,
    EntitlementGate,
    WorkspaceContext,
    WorkspaceResolver,
)
from tamtree_sdk.http_client import SafeHttpClient
from tamtree_sdk.ids import uuid7
from tamtree_sdk.items import BinaryRef, Item
from tamtree_sdk.manifest import (
    CredentialRequirement,
    HttpOperationSpec,
    NodeManifest,
    ParamField,
    ParamOption,
    PortSpec,
)
from tamtree_sdk.nodes import ProgrammaticNode
from tamtree_sdk.plugin_manifest import (
    PluginCapabilities,
    PluginContracts,
    PluginManifest,
    PluginManifestError,
)
from tamtree_sdk.registry import (
    LoadedPlugin,
    PluginError,
    PluginRefusedError,
    PluginRegistry,
)
from tamtree_sdk.tools import ToolLimits, ToolResult, ToolRuntime, ToolSpec
from tamtree_sdk.vectorstore import (
    RRF_K,
    AdapterCapabilities,
    Chunk,
    ScoredChunk,
    VectorStoreAdapter,
    VectorStoreAdapterBase,
    rrf_fuse,
)

__version__ = "0.1.0.dev0"

__all__ = [
    "CONTRACTS_VERSION",
    "ENTRY_POINT_GROUPS",
    "RESERVED_ENTRY_POINT_GROUPS",
    "RRF_K",
    "ActEvent",
    "AdapterCapabilities",
    "AuditEntry",
    "AuditSink",
    "AuthProvider",
    "AwaitingHumanEvent",
    "BinaryRef",
    "Chunk",
    "Connection",
    "CredentialProvider",
    "CredentialRequirement",
    "DetectorVerdict",
    "EntitlementGate",
    "EvalJudge",
    "ExecutionContext",
    "FlowDefinition",
    "FlowSettings",
    "GuardrailContext",
    "GuardrailDecision",
    "GuardrailDetector",
    "GuardrailEvent",
    "GuardrailEventRecord",
    "GuardrailOutcome",
    "GuardrailRule",
    "GuardrailRunner",
    "HttpOperationSpec",
    "HumanMessageEvent",
    "IdempotencyStore",
    "IngestContext",
    "Item",
    "JudgeScore",
    "KnowledgeSource",
    "LoadedPlugin",
    "MemoryRecord",
    "MemoryStore",
    "Node",
    "NodeInstance",
    "NodeManifest",
    "NodeSettings",
    "ObserveEvent",
    "ParamField",
    "ParamOption",
    "PluginCapabilities",
    "PluginContracts",
    "PluginError",
    "PluginManifest",
    "PluginManifestError",
    "PluginRefusedError",
    "PluginRegistry",
    "PortSpec",
    "ProgrammaticNode",
    "RunCompleteEvent",
    "RunEvent",
    "RunFailedEvent",
    "SafeHttpClient",
    "ScoredChunk",
    "SkillDocument",
    "SkillSource",
    "SourceDocument",
    "StepCompleteEvent",
    "StepStartEvent",
    "ThinkEvent",
    "TokenEvent",
    "ToolLimits",
    "ToolResult",
    "ToolRuntime",
    "ToolSpec",
    "UsageEvent",
    "VectorStoreAdapter",
    "VectorStoreAdapterBase",
    "WorkspaceContext",
    "WorkspaceResolver",
    "detector_tier",
    "rrf_fuse",
    "run_event_adapter",
    "uuid7",
]
