"""Contract-test bases and fakes (§20.5).

Shipped inside `tamtree_sdk` (not the repo `tests/` tree) so that
`tamtree-plugin-sdk` (P9.8) can re-export them without a monorepo checkout.
Requires the `testing` extra (`pip install tamtree-sdk[testing]`).
"""

from tamtree_sdk.testing.contracts import (
    AssetStoreContract,
    AuditSinkContract,
    AuthProviderContract,
    CredentialProviderContract,
    CuratedBackendContract,
    EmbeddingProviderContract,
    EntitlementGateContract,
    EvalJudgeContract,
    GuardrailDetectorContract,
    IdempotencyStoreContract,
    KnowledgeSourceContract,
    MemoryStoreContract,
    NodeContract,
    RerankerContract,
    SkillSourceContract,
    TelemetryExporterContract,
    ToolRuntimeContract,
    VectorStoreAdapterContract,
    WorkspaceResolverContract,
)
from tamtree_sdk.testing.fakes import (
    FakeExecutionContext,
    FakeIndexer,
    FakeIngestContext,
    FakeRetriever,
)
from tamtree_sdk.testing.node_test_kit import Cassette, FakeContext, NodeTestKit, RecordingTransport

__all__ = [
    "AssetStoreContract",
    "AuditSinkContract",
    "AuthProviderContract",
    "Cassette",
    "CredentialProviderContract",
    "CuratedBackendContract",
    "EmbeddingProviderContract",
    "EntitlementGateContract",
    "EvalJudgeContract",
    "FakeContext",
    "FakeExecutionContext",
    "FakeIndexer",
    "FakeIngestContext",
    "FakeRetriever",
    "GuardrailDetectorContract",
    "IdempotencyStoreContract",
    "KnowledgeSourceContract",
    "MemoryStoreContract",
    "NodeContract",
    "NodeTestKit",
    "RecordingTransport",
    "RerankerContract",
    "SkillSourceContract",
    "TelemetryExporterContract",
    "ToolRuntimeContract",
    "VectorStoreAdapterContract",
    "WorkspaceResolverContract",
]
